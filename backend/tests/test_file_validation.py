import hashlib
from io import BytesIO
from zipfile import ZipFile

import pytest
from app.detectors.registry import MODULES

BASE = "/api/v1/validate/"
PNG = b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("key,name,body,mime", [
    ("image","test.PNG",PNG,"image/png"),
    ("image","photo.jpeg",b"\xff\xd8\xff\xe0","image/jpeg"),
    ("screenshot","screen.webp",b"RIFF0000WEBP","application/octet-stream"),
    ("audio","sample.wav",b"RIFF0000WAVE","audio/x-wav"),
    ("audio","sample.flac",b"fLaC","audio/flac"),
    ("audio","sample.mp3",b"ID3\x04","audio/mpeg"),
    ("video","clip.mp4",b"\0\0\0\x18ftypisom","video/mp4"),
    ("video","clip.webm",b"\x1aE\xdf\xa3\x84webm","video/webm"),
    ("document","memo.pdf",b"%PDF-1.7","application/pdf"),
])
def test_signatures(client,key,name,body,mime):
    response = client.post(BASE + key, files={"file":(name,body,mime)})
    assert response.status_code == 200
    report = response.json()["data"]
    assert report["sha256"] == hashlib.sha256(body).hexdigest()
    assert report["size_bytes"] == len(body)
    assert not report["stored_permanently"]
    assert report["validation_status"] == "partial"
    if key in ("video","audio"):
        assert report["configured_max_duration_seconds"] == (20 if key == "video" else 30)
        assert report["actual_duration_seconds"] is None
        assert report["duration_validation"] == "pending"


@pytest.mark.parametrize("name,data,mime,status", [
    ("bad.exe",PNG,"image/png",415), ("bad.png",b"","image/png",400),
    ("bad.png",PNG,"audio/mpeg",415), ("bad.png",b"%PDF-","application/octet-stream",415),
    ("../bad.png",PNG,"image/png",400), ("bad.png",b"bad","image/png",415)])
def test_reject(client,name,data,mime,status):
    response = client.post(BASE+"image",files={"file":(name,data,mime)})
    assert response.status_code == status
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert response.json()["error_code"]


@pytest.mark.parametrize("part,status", [("word/document.xml",200),("unrelated.xml",415),("../word/document.xml",415)])
def test_docx(client,part,status):
    buf = BytesIO()
    with ZipFile(buf,"w") as archive:
        archive.writestr("[Content_Types].xml","<Types/>")
        archive.writestr(part,"<doc/>")
    response = client.post(BASE+"document",files={"file":("notes.docx",buf.getvalue(),"application/zip")})
    assert response.status_code == status


def test_limits(client,monkeypatch):
    monkeypatch.setattr(MODULES["image"], "max_size_mb", 1)
    data = PNG + bytes(1024**2-len(PNG))
    for extra,code in [(0,200),(1,413),(70000,413)]:
        response = client.post(BASE+"image",files={"file":("x.png",data+bytes(extra),"image/png")})
        assert response.status_code == code
    response = client.post(BASE+"text",content=iter([b"x"*320000,b"x"*320000]),
                           headers={"Content-Type":"application/json"})
    assert response.status_code == 413


def test_malformed(client):
    assert client.post(BASE+"image").status_code == 422
    response = client.post(BASE+"image",content=b"broken",headers={"Content-Type":"multipart/form-data"})
    assert response.status_code == 400


def test_streaming_multipart_limit(client, monkeypatch):
    monkeypatch.setattr(MODULES["image"], "max_size_mb", 1)
    headers = {"Content-Type": "multipart/form-data; boundary=demo",
               "Origin": "http://localhost:5173"}
    prefix = (b'--demo\r\nContent-Disposition: form-data; name="file"; filename="x.png"\r\n'
              b'Content-Type: image/png\r\n\r\n')
    chunks = iter([prefix, PNG, bytes(1024**2), bytes(65536), b"\r\n--demo--\r\n"])
    response = client.post(BASE + "image", headers=headers, content=chunks)
    assert "content-length" not in response.request.headers
    assert response.status_code == 413
    assert response.json()["error_code"] == "BODY_TOO_LARGE"
    assert response.headers["access-control-allow-origin"] == headers["Origin"]
