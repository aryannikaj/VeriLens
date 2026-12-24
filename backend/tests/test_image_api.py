import os
from io import BytesIO
from pathlib import Path
import pytest
from types import SimpleNamespace
from PIL import Image

from app.core.config import settings
from app.services import image_detection_service as svc

URL = "/api/v1/detect/image"


@pytest.mark.skipif(not os.getenv("CROP_SMOKE"), reason="Requires supplied image archive and local audit")
def test_real_crop(client, account):
    import csv, zipfile
    root = Path(__file__).resolve().parents[2]
    _, h, _ = account()
    mode = {"mode":"facial_crop"}
    assert client.post(URL, files=upload(), headers=h, data=mode).status_code == 422
    with (root/"ml/evaluation/kaggle/Test.csv").open() as f:
        cases = list(csv.DictReader(f))
    with (root/".local/unique_images.csv").open() as f:
        paths = {r[0]:r[3] for r in csv.reader(f) if r[1]=="Test"}
    with zipfile.ZipFile(root/"ml/datasets/Deepfake and real images.zip") as z:
        for usable in ("True","False"):
            row = next(r for r in cases if r["usable"]==usable)
            raw = z.read(paths[row["sha256"]])
            res = client.post(URL, files={"file":("crop.jpg",raw,"image/jpeg")}, headers=h, data=mode)
            assert res.status_code==200
            report=res.json()["data"]
            assert report["model"]["name"]=="VeriLens/face16"
            if usable=="True":
                assert report["model_score"]==pytest.approx(float(row["candidate"]),abs=.0001)
            else:
                assert report["model_score"] is None and report["classification"]=="inconclusive"
            saved=client.get("/api/v1/history/"+report["analysis_id"],headers=h).json()["data"]
            assert saved["model_name"]=="VeriLens/face16"


@pytest.mark.skipif(not os.getenv("PORTRAIT_SMOKE"), reason="Requires local research subset")
@pytest.mark.parametrize("subset", ["tight", "medium", "confirm"])
def test_real_portrait(client, account, subset):
    import csv, hashlib, zipfile
    root = Path(__file__).resolve().parents[2]
    with (root / f"ml/evaluation/portrait14/{subset}.csv").open() as f:
        row = next(csv.DictReader(f))
    with zipfile.ZipFile(root / ".local/real_faces_celeba.zip") as z:
        sample = next(raw for raw in map(z.read, z.namelist())
                      if hashlib.sha256(raw).hexdigest() == row["sha256"])
    _, headers, _ = account()
    response = client.post(URL, headers=headers, data={"mode":"facial"},
                           files={"file":("portrait.jpg", sample, "image/jpeg")})
    assert response.status_code == 200
    report = response.json()["data"]
    assert report["model"]["name"] == "VeriLens/portrait14"
    assert report["model_score"] == pytest.approx(float(row["portrait"]), abs=.0001)
    saved = client.get("/api/v1/history/"+report["analysis_id"], headers=headers).json()["data"]
    assert saved["model_name"] == report["model"]["name"]
    assert saved["model_version"] == report["model"]["revision"]


@pytest.mark.skipif(not os.getenv("IMAGE_SMOKE"), reason="Enable offline image smoke")
def test_real_image(client, account):
    path = Path(__file__).resolve().parents[2] / "ml/datasets/image/NHQ202604090002.jpg"
    _, headers, _ = account()
    _, other, _ = account()
    for mode, files in [
        ("general", {"file": (path.name, path.read_bytes(), "image/jpeg")}),
        ("facial", {"file": (path.name, path.read_bytes(), "image/jpeg")}),
        ("facial", upload()),
    ]:
        result = client.post(URL, files=files, data={"mode": mode}, headers=headers)
        assert result.status_code == 200
        report = result.json()["data"]
        assert not list(settings.upload_directory.iterdir())
        link = "/api/v1/history/" + report["analysis_id"]
        assert client.get(link, headers=other).status_code == 404
        saved = client.get(link, headers=headers).json()["data"]
        assert saved["status"] == "completed" and saved["metadata"]["mode"] == mode
        assert saved["model_score"] == report["model_score"]
        assert saved["model_version"] == report["model"]["revision"]
        if mode == "facial" and report["selected_face_bounding_box"]:
            assert report["classification"] == "inconclusive"
            assert any(f["finding_type"] == "whole_image" and "uncalibrated" in f["description"]
                       for f in saved["findings"])
        if files["file"][0] == "photo.png":
            assert saved["classification"] == "inconclusive" and saved["model_score"] is None
            assert saved["metadata"]["selected_face_bounding_box"] is None
        else:
            assert 0 <= saved["model_score"] <= 1
            assert bool(saved["metadata"]["selected_face_bounding_box"]) == (mode == "facial")
    assert client.get("/api/v1/history", headers=headers).json()["data"]["total"] == 3


def upload():
    out=BytesIO()
    Image.new("RGB",(120,120),"blue").save(out,"PNG")
    return {"file":("photo.png",out.getvalue(),"image/png")}


def test_protection(client, account):
    assert client.post(URL,files=upload()).status_code==401
    _,h,_=account()
    assert client.post(URL,headers=h,files=upload(),data={"mode":"invalid"}).status_code==422
    assert client.post(URL,headers=h,files={"file":("bad.png",b"bad","image/png")}).status_code==415
    assert client.post(URL,headers=h,files={"file":("bad.png",b"\x89PNG\r\n\x1a\n","image/png")}).status_code==400
    with svc.slots:
        assert client.post(URL,headers=h,files=upload()).json()["error_code"]=="DETECTOR_BUSY"
    assert client.get("/api/v1/history",headers=h).json()["data"]["total"]==0


def test_missing(client,account,monkeypatch,tmp_path):
    _,h,_=account()
    monkeypatch.setattr(settings,"image_model_general_path",tmp_path)
    monkeypatch.setattr(svc.model_loader,"_cache",{})
    monkeypatch.setattr(svc.model_loader,"_failed",set())
    response=client.post(URL,files=upload(),headers=h)
    assert response.status_code==503 and response.json()["error_code"]=="MODEL_UNAVAILABLE"


def test_image_route_and_status(client, monkeypatch, tmp_path):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    monkeypatch.setattr(svc.model_loader, "_cache", {})
    monkeypatch.setattr(settings, "image_model_general_path", tmp_path)
    schema = client.get("/openapi.json").json()["paths"]["/api/v1/detect/image"]["post"]
    assert schema["security"] and "multipart/form-data" in schema["requestBody"]["content"]
    assert client.get("/api/v1/health/ready").json()["data"]["image_models"]["general"] == "not_downloaded"
    monkeypatch.setattr(svc.model_loader, "_cache", {"general": object(), "facial": object()})
    assert client.post("/api/v1/validate/image", files=upload()).json()["data"]["model_status"] == "available"
    assert client.get("/api/v1/detect/modules").json()["data"][0]["modes"]["facial"] == "ready"


def test_inconclusive_and_failure(client,account,monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    _,h,_=account()
    _,other,_=account()
    monkeypatch.setattr(svc.model_loader,"load",lambda mode:SimpleNamespace(device="cpu"))
    monkeypatch.setattr(svc.detector,"locate",lambda image:(0,None))
    res=client.post(URL,headers=h,files=upload(),data={"mode":"facial"})
    assert res.status_code==200
    data=res.json()["data"]
    assert data["model_score"] is None and data["classification"]=="inconclusive"
    path="/api/v1/history/"+data["analysis_id"]
    assert client.get(path,headers=other).status_code==404
    assert client.get(path,headers=h).json()["data"]["metadata"]["mode"]=="facial"
    def fail(*args):
        raise RuntimeError("private details")
    monkeypatch.setattr(svc.detector,"predict",fail)
    failure=client.post(URL,headers=h,files=upload())
    assert failure.status_code==503 and "private details" not in failure.text
    summary=client.get("/api/v1/analytics/summary",headers=h).json()["data"]
    assert summary["total_scans"]==1 and summary["failed"]==1
    assert not list(settings.upload_directory.iterdir())
