from datetime import datetime
from io import BytesIO
import os
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from PIL import Image, ImageDraw, ImageFont
import pymupdf
import pytest

from app.core.config import settings
from app.preprocessing import document
from app.services.document_detection_service import findings

URL = "/api/v1/detect/document"
PASSAGE = ("At sunrise the gardener unlocked the gate to the courtyard. "
           "She carried a small wooden box of seeds and a watering can. "
           "The neighbours arrived after breakfast and helped her plant the first row of beans.")


def picture(scan=False, shade=0):
    image = Image.new("RGB", (1300, 360), "white")
    draw = ImageDraw.Draw(image)
    if scan:
        import textwrap
        draw.multiline_text((24, 18), textwrap.fill(PASSAGE, 55), fill="black",
                            font=ImageFont.load_default(size=36), spacing=14)
    else:
        draw.rectangle((100, 45, 1100, 280), fill=(10+shade, 110, 220))
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def pdf(pages=1, scan=False, encrypted=False, images=0, text=PASSAGE):
    with pymupdf.open() as doc:
        for _ in range(pages):
            page = doc.new_page()
            if scan:
                page.insert_image(pymupdf.Rect(20, 40, 570, 210), stream=picture(True))
            else:
                page.insert_textbox(pymupdf.Rect(15, 10, 570, 220), text)
                for i in range(images):
                    page.insert_image(pymupdf.Rect(20, 250+60*i, 180, 300+60*i), stream=picture(shade=i))
        doc.set_metadata({"author": "PrivateAuthor", "creationDate": "D:20250101000000Z",
                          "modDate": "D:20240101000000Z", "producer": "Test application"})
        if encrypted:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="locked")
        return doc.tobytes()


def docx(text=PASSAGE, image=True):
    doc = Document()
    doc.add_paragraph(text)
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "PrivateTableValue"
    doc.core_properties.created = datetime(2025, 1, 1)
    doc.core_properties.modified = datetime(2024, 1, 1)
    if image:
        doc.add_picture(BytesIO(picture()))
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def upload(client, h, data, kind="pdf"):
    return client.post(URL, headers=h, files={"file": ("sample."+kind, data, "application/octet-stream")})


def test_rejection_and_cleanup(client, account):
    assert upload(client, {}, pdf()).status_code == 401
    _, h, _ = account()
    for body, status in [(bytes(20*1024**2+1), 413), (b"bad", 415), (b"%PDF-broken", 422),
                         (pdf(11), 422), (pdf(encrypted=True), 422)]:
        response = upload(client, h, body)
        assert response.status_code == status, response.text
        assert not list(settings.upload_directory.iterdir())
    assert client.get("/api/v1/history", headers=h).json()["data"]["total"] == 0


def test_unsafe_docx(client, account):
    _, h, _ = account()
    for payload in [b"broken", b'<!DOCTYPE x [<!ENTITY a "x">]><x>&a;</x>', b"x"*2_000_000]:
        out = BytesIO()
        with ZipFile(out, "w", ZIP_DEFLATED) as dest:
            with ZipFile(BytesIO(docx("hello", False))) as source:
                for name in source.namelist():
                    dest.writestr(name, payload if name=="word/document.xml" else source.read(name))
        assert upload(client, h, out.getvalue(), "docx").status_code == 422
        assert not list(settings.upload_directory.iterdir())


def test_unavailable_ocr(client, account, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "tesseract_cmd", str(tmp_path/"absent.exe"))
    _, h, _ = account()
    response = upload(client, h, pdf(10, text=""))
    assert response.status_code == 200, response.text
    report = response.json()["data"]
    assert report["partial"] and report["page_count"] == 10 and not report["ocr_pages"]
    assert "OCR unavailable" in str(report["warnings"])
    assert report["text_score"] is None and report["model_score"] is None


def test_limits(tmp_path):
    folder = tmp_path / "output"
    folder.mkdir()
    path = tmp_path / "sample.pdf"
    path.write_bytes(pdf(images=7))
    data = document.extract(path, folder, 0)
    assert len(data["images"]) == 5 and data["candidates"] == 7 and data["warnings"]
    path = tmp_path / "sample.docx"
    path.write_bytes(docx("a "*28000, False))
    data = document.extract(path, folder, 0)
    assert len(data["text"]) == 50000 and data["warnings"]


def test_missing_internal_image(tmp_path):
    path = tmp_path / "missing.docx"
    with ZipFile(path, "w", ZIP_DEFLATED) as dest, ZipFile(BytesIO(docx())) as source:
        for name in source.namelist():
            if not name.startswith("word/media/"):
                dest.writestr(name, source.read(name))
    data = document.extract(path, tmp_path, 0)
    assert data["issues"] and data["warnings"] and not data["images"]


def test_word_limit():
    from app.services.document_detection_service import score
    data = {"warnings": [], "text": "123 " * 5001, "images": [], "candidates": 0}
    report = score(data, None, 0)
    assert report["extracted_word_count"] == 5001
    assert "5,000 words" in data["warnings"][0]
    assert report["text_score"] is None


def test_metadata():
    assert all(f.severity == "info" for f in findings({"producer":"Office"}, []))
    assert any(f.finding_type == "date_order" for f in findings(
        {"creationDate":"D:20250101000000+01'00'", "modDate":"2023-01-01T00:00:00Z"}, []))


@pytest.mark.skipif(not os.getenv("DOCUMENT_SMOKE"), reason="Enable real document OCR and model smoke")
def test_real_documents(client, account):
    _, h, _ = account()
    _, other, _ = account()
    assert document.ocr_command()
    for name, body in [("pdf", pdf(images=1)), ("scan", pdf(scan=True)), ("docx", docx())]:
        response = upload(client, h, body, "docx" if name == "docx" else "pdf")
        assert response.status_code == 200, response.text
        result = response.json()["data"]
        print("DOC_SMOKE", name, result["text_score"], result["extracted_word_count"],
              result["ocr_pages"], result["image_scores"], result["warnings"])
        assert result["classification"] == "inconclusive" and result["model_score"] is None
        assert result["page_count"] == (None if name == "docx" else 1)
        assert result["ocr_pages"] == ([1] if name == "scan" else [])
        assert result["analyzed_image_count"] == 1 and 0 <= result["image_scores"][0]["score"] <= 1
        assert 0 <= result["text_score"] <= 1 and result["analyzed_word_count"] >= 30
        if name == "docx":
            assert result["extracted_word_count"] == len(PASSAGE.split()) + 1
        assert any(f["finding_type"] == "date_order" for f in result["findings"])
        assert not list(settings.upload_directory.iterdir())
        url = "/api/v1/history/" + result["analysis_id"]
        assert client.get(url, headers=other).status_code == 404
        saved = client.get(url, headers=h).json()["data"]
        assert saved["metadata"]["image_scores"] == result["image_scores"] and saved["findings"]
        assert all(s not in str(saved) for s in ["PrivateTableValue", "PrivateAuthor", "gardener"])
    assert client.get("/api/v1/analytics/summary", headers=h).json()["data"]["inconclusive"] == 3
