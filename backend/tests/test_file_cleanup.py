from uuid import UUID

from app.services import file_service
from app.core.config import settings


def test_exception(client, monkeypatch, tmp_path):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    def fail(path):
        assert path.parent == settings.upload_directory
        assert UUID(path.stem).version == 4
        raise RuntimeError("private path")

    monkeypatch.setattr(file_service, "identify", fail)
    response = client.post("/api/v1/validate/image", files={"file":("name.png", b"data","image/png")})
    assert response.status_code == 500
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert "private path" not in response.text
    assert not list(settings.upload_directory.iterdir())


def test_cleanup(client, tmp_path):
    for name, data, code in [("example.png",b"\x89PNG\r\n\x1a\n",200),("bad.png",b"bad",415),
                             ("../escape.png",b"\x89PNG\r\n\x1a\n",400)]:
        response = client.post("/api/v1/validate/image", files={"file":(name,data,"image/png")})
        assert response.status_code == code
        assert not (tmp_path / "escape.png").exists()
        assert not list(settings.upload_directory.iterdir())
