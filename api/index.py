from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from api.converters import ConversionError, registry
from api.converters.base import MAX_BATCH_FILES, normalize_ext
from api.services import rate_limit, storage, tokens

app = FastAPI(title="morph", version="0.1.0")

_MIME_TYPES = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "zip": "application/zip",
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "html": "text/html; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class StorageFileInput(BaseModel):
    key: str = Field(min_length=1)
    filename: str = Field(min_length=1)


class ConvertRequest(BaseModel):
    files: list[StorageFileInput] = Field(min_length=1, max_length=MAX_BATCH_FILES)
    targetExt: str = Field(min_length=1)
    options: dict[str, Any] | None = None


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def _base_url(request: Request) -> str:
    env_base = os.environ.get("APP_BASE_URL", "").strip()
    if env_base:
        return env_base.rstrip("/")
    return str(request.base_url).rstrip("/")


@app.get("/api/py/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "morph-api"}


@app.get("/api/py/formats")
def formats() -> dict[str, Any]:
    return registry.describe_formats()


@app.post("/api/py/convert")
async def convert_files(
    payload: ConvertRequest,
    request: Request,
) -> dict[str, Any]:
    allowed, _ = await rate_limit.check_rate_limit(_client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded (10 conversions/hour/IP).",
        )

    source_keys = [item.key for item in payload.files]
    target_ext = normalize_ext(payload.targetExt)

    try:
        downloaded: list[tuple[str, bytes]] = []
        for item in payload.files:
            raw = await storage.fetch_object(item.key)
            downloaded.append((item.filename, raw))

        if len(downloaded) == 1:
            filename, raw = downloaded[0]
            stem, src_ext = os.path.splitext(os.path.basename(filename))
            if not src_ext:
                raise ConversionError(
                    "INVALID_INPUT", f"File '{filename}' has no extension."
                )
            output_bytes = registry.convert_one(
                raw, src_ext, target_ext, options=payload.options
            )
            out_name = f"{stem}.{target_ext}"
            content_type = _MIME_TYPES.get(target_ext, "application/octet-stream")
        else:
            output_bytes = registry.convert_batch_zip(
                downloaded, target_ext, options=payload.options
            )
            out_name = "morph-batch.zip"
            content_type = _MIME_TYPES["zip"]

        input_bytes_total = sum(len(raw) for _, raw in downloaded)
        output_bytes_total = len(output_bytes)

        output_key = f"outputs/{uuid.uuid4().hex}-{out_name}"
        stored_key = await storage.upload_object(output_key, output_bytes, content_type)

        await storage.schedule_object_cleanup(
            stored_key,
            delay="5m",
            base_url=_base_url(request),
        )

        token, expires_at = tokens.create_download_token(
            blob_url=stored_key,
            filename=out_name,
            content_type=content_type,
        )

        return {
            "downloadUrl": f"/api/download?token={token}",
            "filename": out_name,
            "contentType": content_type,
            "expiresAt": expires_at,
            "ttlSeconds": tokens.DOWNLOAD_TTL_SECONDS,
            "inputBytes": input_bytes_total,
            "outputBytes": output_bytes_total,
        }
    except ConversionError as exc:
        status = 413 if exc.code == "FILE_TOO_LARGE" else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc
    finally:
        # Always purge uploaded source R2 objects immediately (success or failure).
        try:
            await storage.delete_objects(source_keys)
        except Exception:
            pass
