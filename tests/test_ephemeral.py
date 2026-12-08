from __future__ import annotations

import datetime as dt
import io
import zipfile
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api.index import app
from api.services import rate_limit, storage, tokens

client = TestClient(app)


def _tiny_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(245, 158, 11)).save(buf, format="PNG")
    return buf.getvalue()


def _tiny_jpg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(28, 25, 23)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def _ephemeral_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOWNLOAD_SIGNING_SECRET", "test-secret-key-for-morph-32chars!")
    monkeypatch.setenv("R2_ACCOUNT_ID", "acct123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "ak_test")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "sk_test")
    monkeypatch.setenv("R2_BUCKET_NAME", "morph")
    monkeypatch.delenv("UPSTASH_REDIS_REST_URL", raising=False)
    monkeypatch.delenv("UPSTASH_REDIS_REST_TOKEN", raising=False)
    rate_limit.reset_memory_limits()


def test_r2_sigv4_signing_builds_valid_headers() -> None:
    fixed_time = dt.datetime(2026, 12, 8, 0, 0, 0, tzinfo=dt.timezone.utc)
    url, headers = storage.sign_r2_request(
        "PUT",
        "outputs/test doc.pdf",
        payload=b"%PDF-1.4",
        content_type="application/pdf",
        now=fixed_time,
    )
    assert url == "https://acct123.r2.cloudflarestorage.com/morph/outputs/test%20doc.pdf"
    assert headers["x-amz-date"] == "20261208T000000Z"
    assert headers["Content-Type"] == "application/pdf"
    assert headers["Authorization"].startswith(
        "AWS4-HMAC-SHA256 Credential=ak_test/20261208/auto/s3/aws4_request, "
        "SignedHeaders=content-type;host;x-amz-content-sha256;x-amz-date, Signature="
    )


def test_convert_single_purges_source_and_schedules_5m_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    objects: dict[str, bytes] = {
        "uploads/src-1.png": _tiny_png()
    }
    uploaded: dict[str, bytes] = {}
    deleted: list[list[str]] = []
    scheduled: list[tuple[str, str]] = []

    async def fake_fetch(key: str) -> bytes:
        return objects[key]

    async def fake_upload(key: str, data: bytes, content_type: str) -> str:
        uploaded[key] = data
        return key

    async def fake_delete(keys: list[str]) -> None:
        deleted.append(list(keys))

    async def fake_schedule(
        object_key: str, delay: str = "5m", base_url: str | None = None
    ) -> bool:
        scheduled.append((object_key, delay))
        return True

    monkeypatch.setattr(storage, "fetch_object", fake_fetch)
    monkeypatch.setattr(storage, "upload_object", fake_upload)
    monkeypatch.setattr(storage, "delete_objects", fake_delete)
    monkeypatch.setattr(storage, "schedule_object_cleanup", fake_schedule)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [{"key": "uploads/src-1.png", "filename": "doc.png"}],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.10"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["filename"] == "doc.pdf"
    assert body["contentType"] == "application/pdf"
    assert body["ttlSeconds"] == 300

    # Source R2 object purged immediately
    assert deleted == [["uploads/src-1.png"]]

    # Output R2 object is valid PDF and scheduled for 5m QStash cleanup
    assert len(uploaded) == 1
    out_key, out_bytes = next(iter(uploaded.items()))
    assert out_bytes.startswith(b"%PDF-")
    assert scheduled == [(out_key, "5m")]

    # Signed download token carries R2 key, valid now, expired after 5m
    parsed = urlparse(body["downloadUrl"])
    assert parsed.path == "/api/download"
    token = parse_qs(parsed.query)["token"][0]
    status, payload = tokens.verify_download_token(token)
    assert status == "valid"
    assert payload is not None and payload["u"] == out_key

    expired_status, expired_payload = tokens.verify_download_token(
        token, now_sec=body["expiresAt"] + 1
    )
    assert expired_status == "expired"
    assert expired_payload is not None and expired_payload["u"] == out_key


def test_convert_batch_outputs_zip_and_purges_all_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    objects = {
        "uploads/a.png": _tiny_png(),
        "uploads/b.jpg": _tiny_jpg(),
    }
    uploaded: dict[str, bytes] = {}
    deleted: list[list[str]] = []

    async def fake_fetch(key: str) -> bytes:
        return objects[key]

    async def fake_upload(key: str, data: bytes, content_type: str) -> str:
        uploaded[key] = data
        return key

    async def fake_delete(keys: list[str]) -> None:
        deleted.append(list(keys))

    async def fake_schedule(*args: Any, **kwargs: Any) -> bool:
        return True

    monkeypatch.setattr(storage, "fetch_object", fake_fetch)
    monkeypatch.setattr(storage, "upload_object", fake_upload)
    monkeypatch.setattr(storage, "delete_objects", fake_delete)
    monkeypatch.setattr(storage, "schedule_object_cleanup", fake_schedule)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [
                {"key": "uploads/a.png", "filename": "a.png"},
                {"key": "uploads/b.jpg", "filename": "b.jpg"},
            ],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.11"},
    )
    assert res.status_code == 200
    assert res.json()["filename"] == "morph-batch.zip"
    assert deleted == [["uploads/a.png", "uploads/b.jpg"]]

    out_bytes = next(iter(uploaded.values()))
    with zipfile.ZipFile(io.BytesIO(out_bytes)) as zf:
        assert sorted(zf.namelist()) == ["a.pdf", "b.pdf"]


def test_source_purged_even_when_conversion_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deleted: list[list[str]] = []

    async def fake_fetch(key: str) -> bytes:
        return b"not-a-real-png"

    async def fake_delete(keys: list[str]) -> None:
        deleted.append(list(keys))

    monkeypatch.setattr(storage, "fetch_object", fake_fetch)
    monkeypatch.setattr(storage, "delete_objects", fake_delete)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [{"key": "uploads/bad.png", "filename": "bad.png"}],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.12"},
    )
    assert res.status_code == 400
    assert deleted == [["uploads/bad.png"]]


def test_rate_limit_blocks_11th_request(monkeypatch: pytest.MonkeyPatch) -> None:
    png_bytes = _tiny_png()

    async def fake_fetch(key: str) -> bytes:
        return png_bytes

    async def fake_upload(key: str, data: bytes, content_type: str) -> str:
        return key

    async def fake_delete(keys: list[str]) -> None:
        return None

    async def fake_schedule(*args: Any, **kwargs: Any) -> bool:
        return True

    monkeypatch.setattr(storage, "fetch_object", fake_fetch)
    monkeypatch.setattr(storage, "upload_object", fake_upload)
    monkeypatch.setattr(storage, "delete_objects", fake_delete)
    monkeypatch.setattr(storage, "schedule_object_cleanup", fake_schedule)

    payload = {
        "files": [{"key": "uploads/x.png", "filename": "x.png"}],
        "targetExt": "pdf",
    }
    headers = {"x-forwarded-for": "198.51.100.7"}

    for _ in range(10):
        res = client.post("/api/py/convert", json=payload, headers=headers)
        assert res.status_code == 200

    blocked = client.post("/api/py/convert", json=payload, headers=headers)
    assert blocked.status_code == 429


def test_tampered_token_rejected() -> None:
    token, _ = tokens.create_download_token(
        "outputs/out.pdf", "out.pdf", "application/pdf"
    )
    status, payload = tokens.verify_download_token(token + "tamper")
    assert status == "invalid"
    assert payload is None
