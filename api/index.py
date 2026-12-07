from typing import Any

from fastapi import FastAPI

from api.converters import registry

app = FastAPI(title="morph", version="0.1.0")


@app.get("/api/py/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "morph-api"}


@app.get("/api/py/formats")
def formats() -> dict[str, Any]:
    return registry.describe_formats()
