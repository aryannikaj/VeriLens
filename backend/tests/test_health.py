from pathlib import Path
from uuid import UUID
import pytest

from app.core.config import ROOT, Settings, settings


def test_health(client):
    assert client.get("/").json()["data"]["health"] == "/api/v1/health"
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data"] == dict(application=settings.app_name,
        version=settings.app_version, environment=settings.app_env, status="healthy",
        database_status="not_checked", model_status="not_checked")
    assert UUID(response.headers["x-request-id"]).version == 4
    assert float(response.headers["x-process-time-ms"]) >= 0


def test_docs(client):
    assert client.get("/docs").status_code == client.get("/redoc").status_code == 200
    schema = client.get("/openapi.json").json()
    assert schema["openapi"].startswith("3.")
    assert len(schema["paths"]) == 28
    assert schema["paths"]["/api/v1/detect/screenshot"]["post"]["security"]
    assert schema["paths"]["/api/v1/detect/document"]["post"]["security"]
    assert schema["paths"]["/api/v1/detect/text"]["post"]["security"]
    assert schema["paths"]["/api/v1/detect/audio"]["post"]["security"]
    video = schema["paths"]["/api/v1/detect/video"]["post"]
    assert video["security"] and "multipart/form-data" in video["requestBody"]["content"]
    assert "multipart/form-data" in schema["paths"]["/api/v1/validate/image"]["post"]["requestBody"]["content"]
    assert "http://localhost:8000/api/v1" in (ROOT.parent / "frontend/src/services/api.ts").read_text()


@pytest.mark.parametrize("origin", settings.allowed_origins)
def test_cors(client, origin):
    response = client.options("/api/v1/validate/text", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "x-request-id" in response.headers
    assert "access-control-allow-origin" not in client.get("/", headers={"Origin":"http://other.invalid"}).headers


def test_config(monkeypatch):
    monkeypatch.setenv("MAX_IMAGE_SIZE_MB", "2")
    assert Settings(upload_directory=Path("uploads")).upload_directory == ROOT / "uploads"
    assert Settings().max_image_size_mb == 2
    with pytest.raises(ValueError):
        Settings(port=0)
