from __future__ import annotations

import os
import time

import httpx

WINDOW_SECONDS = 3600
MAX_CONVERSIONS_PER_HOUR = 10

_memory_buckets: dict[str, list[float]] = {}


def reset_memory_limits() -> None:
    _memory_buckets.clear()


async def check_rate_limit(
    ip: str,
    namespace: str = "convert",
    limit: int = MAX_CONVERSIONS_PER_HOUR,
) -> tuple[bool, int]:
    """Return (allowed, remaining) for the current 1-hour window."""
    redis_url = os.environ.get("UPSTASH_REDIS_REST_URL", "")
    redis_token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
    now = int(time.time())
    bucket = now // WINDOW_SECONDS

    if redis_url and redis_token:
        key = f"morph:rl:{namespace}:{ip}:{bucket}"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.post(
                    f"{redis_url}/pipeline",
                    headers={
                        "Authorization": f"Bearer {redis_token}",
                        "Content-Type": "application/json",
                    },
                    json=[
                        ["INCR", key],
                        ["EXPIRE", key, WINDOW_SECONDS],
                    ],
                )
                if res.is_success:
                    data = res.json()
                    count = int(data[0].get("result", 1))
                    return count <= limit, max(0, limit - count)
        except Exception:
            pass

    mem_key = f"{namespace}:{ip}"
    cutoff = now - WINDOW_SECONDS
    timestamps = [ts for ts in _memory_buckets.get(mem_key, []) if ts > cutoff]
    if len(timestamps) >= limit:
        _memory_buckets[mem_key] = timestamps
        return False, 0

    timestamps.append(float(now))
    _memory_buckets[mem_key] = timestamps
    return True, max(0, limit - len(timestamps))
