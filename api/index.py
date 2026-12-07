from fastapi import FastAPI

app = FastAPI(title="morph", version="0.1.0")


@app.get("/api/py/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "morph-api"}
