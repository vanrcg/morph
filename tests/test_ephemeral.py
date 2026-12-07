from __future__ import annotations

import io
import zipfile
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from api.index import app
from api.services import rate_limit, storage, tokens

client = TestClient(app)


@pytest.fixture(autouse=True)
def _ephemeral_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOWNLOAD_SIGNING_SECRET", "test-secret-key-for-morph-32chars!")
    monkeypatch.delenv("UPSTASH_REDIS_REST_URL", raising=False)
    monkeypatch.delenv("UPSTASH_REDIS_REST_TOKEN", raising=False)
    rate_limit.reset_memory_limits()


def test_convert_single_purges_source_and_schedules_5m_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    blobs: dict[str, bytes] = {
        "https://blob.example/src-1.md": b"# Hello Morph\n\nEphemeral test."
    }
    uploaded: dict[str, bytes] = {}
    deleted: list[list[str]] = []
    scheduled: list[tuple[str, str]] = []

    async def fake_fetch(url: str) -> bytes:
        return blobs[url]

    async def fake_upload(pathname: str, data: bytes, content_type: str) -> str:
        out_url = f"https://blob.example/{pathname}"
        uploaded[out_url] = data
        return out_url

    async def fake_delete(urls: list[str]) -> None:
        deleted.append(list(urls))

    async def fake_schedule(
        blob_url: str, delay: str = "5m", base_url: str | None = None
    ) -> bool:
        scheduled.append((blob_url, delay))
        return True

    monkeypatch.setattr(storage, "fetch_blob", fake_fetch)
    monkeypatch.setattr(storage, "upload_blob", fake_upload)
    monkeypatch.setattr(storage, "delete_blobs", fake_delete)
    monkeypatch.setattr(storage, "schedule_blob_cleanup", fake_schedule)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [{"url": "https://blob.example/src-1.md", "filename": "doc.md"}],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.10"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["filename"] == "doc.pdf"
    assert body["contentType"] == "application/pdf"
    assert body["ttlSeconds"] == 300

    # Source blob was purged immediately
    assert deleted == [["https://blob.example/src-1.md"]]

    # Output blob is valid PDF and scheduled for 5m QStash cleanup
    assert len(uploaded) == 1
    out_url, out_bytes = next(iter(uploaded.items()))
    assert out_bytes.startswith(b"%PDF-")
    assert scheduled == [(out_url, "5m")]

    # Signed download token is valid now and expires after 5m
    parsed = urlparse(body["downloadUrl"])
    assert parsed.path == "/api/download"
    token = parse_qs(parsed.query)["token"][0]
    status, payload = tokens.verify_download_token(token)
    assert status == "valid"
    assert payload is not None and payload["u"] == out_url

    expired_status, expired_payload = tokens.verify_download_token(
        token, now_sec=body["expiresAt"] + 1
    )
    assert expired_status == "expired"
    assert expired_payload is not None and expired_payload["u"] == out_url


def test_convert_batch_outputs_zip_and_purges_all_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    blobs = {
        "https://blob.example/a.md": b"# A",
        "https://blob.example/b.txt": b"B",
    }
    uploaded: dict[str, bytes] = {}
    deleted: list[list[str]] = []

    async def fake_fetch(url: str) -> bytes:
        return blobs[url]

    async def fake_upload(pathname: str, data: bytes, content_type: str) -> str:
        out_url = f"https://blob.example/{pathname}"
        uploaded[out_url] = data
        return out_url

    async def fake_delete(urls: list[str]) -> None:
        deleted.append(list(urls))

    async def fake_schedule(*args: Any, **kwargs: Any) -> bool:
        return True

    monkeypatch.setattr(storage, "fetch_blob", fake_fetch)
    monkeypatch.setattr(storage, "upload_blob", fake_upload)
    monkeypatch.setattr(storage, "delete_blobs", fake_delete)
    monkeypatch.setattr(storage, "schedule_blob_cleanup", fake_schedule)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [
                {"url": "https://blob.example/a.md", "filename": "a.md"},
                {"url": "https://blob.example/b.txt", "filename": "b.txt"},
            ],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.11"},
    )
    assert res.status_code == 200
    assert res.json()["filename"] == "morph-batch.zip"
    assert deleted == [["https://blob.example/a.md", "https://blob.example/b.txt"]]

    out_bytes = next(iter(uploaded.values()))
    with zipfile.ZipFile(io.BytesIO(out_bytes)) as zf:
        assert sorted(zf.namelist()) == ["a.pdf", "b.pdf"]


def test_source_purged_even_when_conversion_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deleted: list[list[str]] = []

    async def fake_fetch(url: str) -> bytes:
        return b"not-a-real-png"

    async def fake_delete(urls: list[str]) -> None:
        deleted.append(list(urls))

    monkeypatch.setattr(storage, "fetch_blob", fake_fetch)
    monkeypatch.setattr(storage, "delete_blobs", fake_delete)

    res = client.post(
        "/api/py/convert",
        json={
            "files": [{"url": "https://blob.example/bad.png", "filename": "bad.png"}],
            "targetExt": "pdf",
        },
        headers={"x-forwarded-for": "203.0.113.12"},
    )
    assert res.status_code == 400
    assert deleted == [["https://blob.example/bad.png"]]


def test_rate_limit_blocks_11th_request(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch(url: str) -> bytes:
        return b"hello"

    async def fake_upload(pathname: str, data: bytes, content_type: str) -> str:
        return f"https://blob.example/{pathname}"

    async def fake_delete(urls: list[str]) -> None:
        return None

    async def fake_schedule(*args: Any, **kwargs: Any) -> bool:
        return True

    monkeypatch.setattr(storage, "fetch_blob", fake_fetch)
    monkeypatch.setattr(storage, "upload_blob", fake_upload)
    monkeypatch.setattr(storage, "delete_blobs", fake_delete)
    monkeypatch.setattr(storage, "schedule_blob_cleanup", fake_schedule)

    payload = {
        "files": [{"url": "https://blob.example/x.txt", "filename": "x.txt"}],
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
        "https://blob.example/out.pdf", "out.pdf", "application/pdf"
    )
    status, payload = tokens.verify_download_token(token + "tamper")
    assert status == "invalid"
    assert payload is None
