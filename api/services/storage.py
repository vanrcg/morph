from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import os
from typing import Sequence
from urllib.parse import quote

import httpx


def _get_r2_config() -> tuple[str, str, str, str]:
    account_id = os.environ.get("R2_ACCOUNT_ID", "").strip()
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = os.environ.get("R2_BUCKET_NAME", "").strip()
    if not (account_id and access_key and secret_key and bucket):
        raise RuntimeError(
            "Cloudflare R2 env vars (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME) are not configured."
        )
    return account_id, access_key, secret_key, bucket


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sign_r2_request(
    method: str,
    key: str,
    payload: bytes = b"",
    content_type: str | None = None,
    now: dt.datetime | None = None,
) -> tuple[str, dict[str, str]]:
    """Build URL and AWS SigV4 headers for a Cloudflare R2 S3 request (0 external deps)."""
    account_id, access_key, secret_key, bucket = _get_r2_config()
    host = f"{account_id}.r2.cloudflarestorage.com"
    canonical_uri = f"/{quote(bucket, safe='')}/{quote(key.lstrip('/'), safe='/')}"
    url = f"https://{host}{canonical_uri}"

    timestamp = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    amz_date = timestamp.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = timestamp.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()

    headers_to_sign: dict[str, str] = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
    }
    if content_type:
        headers_to_sign["content-type"] = content_type

    sorted_keys = sorted(headers_to_sign.keys())
    canonical_headers = "".join(f"{k}:{headers_to_sign[k]}\n" for k in sorted_keys)
    signed_headers = ";".join(sorted_keys)

    canonical_request = (
        f"{method.upper()}\n"
        f"{canonical_uri}\n"
        "\n"
        f"{canonical_headers}\n"
        f"{signed_headers}\n"
        f"{payload_hash}"
    )

    credential_scope = f"{date_stamp}/auto/s3/aws4_request"
    string_to_sign = (
        "AWS4-HMAC-SHA256\n"
        f"{amz_date}\n"
        f"{credential_scope}\n"
        f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
    )

    k_date = _hmac_sha256(f"AWS4{secret_key}".encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, "auto")
    k_service = _hmac_sha256(k_region, "s3")
    k_signing = _hmac_sha256(k_service, "aws4_request")
    signature = hmac.new(
        k_signing, string_to_sign.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    req_headers = {
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
        "Authorization": (
            f"AWS4-HMAC-SHA256 Credential={access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        ),
    }
    if content_type:
        req_headers["Content-Type"] = content_type

    return url, req_headers


async def fetch_object(key: str) -> bytes:
    """Download an object from Cloudflare R2 into memory."""
    url, headers = sign_r2_request("GET", key)
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.get(url, headers=headers)
        res.raise_for_status()
        return res.content


async def upload_object(
    key: str,
    data: bytes,
    content_type: str,
) -> str:
    """Upload converted bytes to Cloudflare R2 and return the object key."""
    url, headers = sign_r2_request("PUT", key, payload=data, content_type=content_type)
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.put(url, headers=headers, content=data)
        res.raise_for_status()
    return key


async def delete_objects(keys: Sequence[str]) -> None:
    """Best-effort delete of one or more Cloudflare R2 objects."""
    targets = [k for k in keys if k]
    if not targets:
        return
    async with httpx.AsyncClient(timeout=15.0) as client:
        for key in targets:
            url, headers = sign_r2_request("DELETE", key)
            await client.delete(url, headers=headers)


async def schedule_object_cleanup(
    object_key: str,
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
            json={"key": object_key},
        )
        res.raise_for_status()
    return True
