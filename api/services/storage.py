from __future__ import annotations

import os
from typing import Sequence

import httpx
from vercel import blob

BLOB_ACCESS = os.environ.get("BLOB_ACCESS_MODE", "public")


async def fetch_blob(url: str) -> bytes:
    """Download a Vercel Blob into memory."""
    result = await blob.get_blob(url, access=BLOB_ACCESS)  # type: ignore[arg-type]
    return bytes(result.body)


async def upload_blob(
    pathname: str,
    data: bytes,
    content_type: str,
) -> str:
    """Upload converted bytes to Vercel Blob and return the delivery URL."""
    uploaded = await blob.put_blob(
        pathname,
        data,
        access=BLOB_ACCESS,  # type: ignore[arg-type]
        content_type=content_type,
        add_random_suffix=True,
    )
    return str(uploaded.url)


async def delete_blobs(urls: Sequence[str]) -> None:
    """Best-effort delete of one or more Vercel Blobs."""
    targets = [u for u in urls if u]
    if not targets:
        return
    await blob.delete_blob(targets)


async def schedule_blob_cleanup(
    blob_url: str,
    delay: str = "5m",
    base_url: str | None = None,
) -> bool:
    """Schedule a delayed QStash callback to /api/cleanup for 5-minute TTL purge."""
    qstash_token = os.environ.get("QSTASH_TOKEN", "")
    app_base = (base_url or os.environ.get("APP_BASE_URL", "")).rstrip("/")
    if not qstash_token or not app_base:
        return False

    cleanup_url = f"{app_base}/api/cleanup"
    publish_url = f"https://qstash.upstash.io/v2/publish/{cleanup_url}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            publish_url,
            headers={
                "Authorization": f"Bearer {qstash_token}",
                "Content-Type": "application/json",
                "Upstash-Delay": delay,
            },
            json={"url": blob_url},
        )
        res.raise_for_status()
    return True
