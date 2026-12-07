from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

DOWNLOAD_TTL_SECONDS = 300


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _get_secret() -> bytes:
    secret = os.environ.get("DOWNLOAD_SIGNING_SECRET", "")
    if not secret:
        raise RuntimeError("DOWNLOAD_SIGNING_SECRET is not configured.")
    return secret.encode("utf-8")


def create_download_token(
    blob_url: str,
    filename: str,
    content_type: str,
    ttl_seconds: int = DOWNLOAD_TTL_SECONDS,
    now_sec: int | None = None,
) -> tuple[str, int]:
    """Create an HMAC-SHA256 signed download token matching src/lib/tokens.ts."""
    now = int(time.time()) if now_sec is None else now_sec
    expires_at = now + ttl_seconds
    payload = {
        "u": blob_url,
        "n": filename,
        "c": content_type,
        "e": expires_at,
    }
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    sig = hmac.new(_get_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}", expires_at


def verify_download_token(
    token: str,
    now_sec: int | None = None,
) -> tuple[str, dict[str, Any] | None]:
    """Return ('valid'|'expired'|'invalid', payload_or_None)."""
    parts = token.split(".")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return "invalid", None

    payload_b64, sig_b64 = parts
    try:
        secret = _get_secret()
    except RuntimeError:
        return "invalid", None

    expected = _b64url_encode(
        hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig_b64, expected):
        return "invalid", None

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception:
        return "invalid", None

    now = int(time.time()) if now_sec is None else now_sec
    if now > int(payload.get("e", 0)):
        return "expired", payload
    return "valid", payload
