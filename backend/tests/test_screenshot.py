from io import BytesIO
import os
import subprocess

from PIL import Image
import pytest

from app.core.config import settings
from app.preprocessing import screenshot
from app.services import screenshot_detection_service as svc
from tests.test_document import picture

URL = "/api/v1/detect/screenshot"


def upload(client, headers, data, ext="png"):
    return client.post(URL, headers=headers,
                       files={"file": ("capture." + ext, data, "application/octet-stream")})


def test_auth_limits_and_cleanup(client, account, monkeypatch):
    assert upload(client, {}, b"invalid").status_code == 401
    _, h, _ = account()
    for body, status in [(b"bad", 415), (b"\x89PNG\r\n\x1a\nbad", 400), (bytes(10*1024**2+1), 413)]:
        assert upload(client, h, body).status_code == status
        assert not list(settings.upload_directory.iterdir())
    monkeypatch.setattr(settings, "max_image_pixels", 200)
    assert upload(client, h, picture()).status_code == 413
    with svc.slots:
        assert upload(client, h, picture()).status_code == 503
    assert client.get("/api/v1/history", headers=h).json()["data"]["total"] == 0


def test_version_required(monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    monkeypatch.setattr(screenshot, "ocr_command", lambda: "tesseract")
    def broken(args, **kwargs):
        assert args == ["tesseract", "--version"]
        raise subprocess.CalledProcessError(1, args)
    monkeypatch.setattr(screenshot.subprocess, "run", broken)
    assert screenshot.verified_ocr() is None


@pytest.mark.parametrize("state", ["unavailable", "failed", "no_text", "completed"])
def test_partial_unit(monkeypatch, state, caplog):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    monkeypatch.setattr(svc, "verified_ocr", lambda: None if state == "unavailable" else "local")
    monkeypatch.setattr(svc.model_loader, "status", lambda mode: "not_downloaded")
    monkeypatch.setattr(svc.model, "status", lambda: "unavailable")
    def recognize(*args):
        if state == "failed":
            raise RuntimeError("private-ocr-content")
        return "" if state == "no_text" else "private-ocr-content"
    monkeypatch.setattr(svc, "recognize", recognize)
    result = svc.inspect(Image.new("RGB", (32, 32)))
    assert result["partial"] and result["warnings"] and result["ocr_status"] == state
    assert result["image_score"] is result["text_score"] is None
    assert "private-ocr-content" not in str(result) + caplog.text
    if state in ("failed", "unavailable"):
        assert result["extracted_character_count"] is None


@pytest.mark.parametrize("ext", ["jpg", "jpeg", "png", "webp"])
def test_formats_unit(client, account, ext, monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    _, h, _ = account()
    monkeypatch.setattr(svc, "verified_ocr", lambda: None)
    monkeypatch.setattr(svc.model_loader, "status", lambda mode: "unavailable")
    jpeg = ext in ("jpeg", "jpg")
    buf = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    source = Image.new("RGB" if jpeg else "RGBA", (120, 80))
    source.save(buf, "JPEG" if jpeg else ext.upper(), exif=exif)
    response = upload(client, h, buf.getvalue(), ext)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["width"], data["height"]) == (80, 120)
    assert data["partial"] and not data["ocr_available"]
    assert not list(settings.upload_directory.iterdir())


def test_failure_cleanup_unit(client, account, monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    _, h, _ = account()
    def fail(image):
        raise RuntimeError("not public")
    monkeypatch.setattr(svc, "inspect", fail)
    result = upload(client, h, picture())
    assert result.status_code == 503 and "not public" not in result.text
    assert not list(settings.upload_directory.iterdir())
    assert client.get("/api/v1/analytics/summary", headers=h).json()["data"]["failed"] == 1


@pytest.mark.skipif(not os.getenv("SCREENSHOT_SMOKE"), reason="Enable real screenshot OCR and models")
def test_real_screenshot(client, account, caplog):
    _, h, _ = account()
    _, other, _ = account()
    response = upload(client, h, picture(True))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert not data["partial"] and data["ocr_status"] == "completed"
    assert data["extracted_word_count"] >= 30 and data["extracted_character_count"] > 100
    assert data["model_score"] is None and data["classification"] == "inconclusive"
    assert 0 <= data["image_score"] <= 1 and 0 <= data["text_score"] <= 1
    assert data["text_model_status"] == data["image_model_status"] == "ready"
    assert not list(settings.upload_directory.iterdir())
    url = "/api/v1/history/" + data["analysis_id"]
    assert client.get(url, headers=other).status_code == 404
    saved = client.get(url, headers=h).json()["data"]
    assert saved["metadata"] == data and saved["model_score"] is None
    assert "gardener" not in str(saved) + response.text + caplog.text
    assert client.get("/api/v1/analytics/summary", headers=h).json()["data"]["inconclusive"] == 1
    print("SCREENSHOT_SMOKE", data["extracted_character_count"], data["image_score"], data["text_score"])
