from fastapi.testclient import TestClient

from api.index import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/py/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "morph-api"}
