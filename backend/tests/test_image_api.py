import os
from io import BytesIO
from pathlib import Path
import pytest
from types import SimpleNamespace
from PIL import Image

from app.core.config import settings
from app.services import image_detection_service as svc

URL = "/api/v1/detect/image"


@pytest.mark.skipif(not os.getenv("IMAGE_PHONE_JPEG"), reason="Optional known phone photo")
def test_phone_disagreement(client, account):
    _, headers, _ = account()
    response = client.post(URL, headers=headers, data={"mode":"general"},
        files={"file":("phone.jpeg", Path(os.environ["IMAGE_PHONE_JPEG"]).read_bytes(), "image/jpeg")})
    assert response.status_code == 200
    report = response.json()["data"]
    saved = client.get("/api/v1/history/"+report["analysis_id"], headers=headers).json()["data"]
    assert saved["classification"] == report["classification"] == "inconclusive"
    assert any(f["finding_type"] == "conflict" for f in saved["findings"])
    print(report["synthetic_score"], next(f["description"] for f in saved["findings"] if f["finding_type"] == "comparison"))


@pytest.mark.skipif(not os.getenv("IMAGE_PAIR_PNG"), reason="Optional local generated PNG comparison")
def test_real_image_pair(client, account):
    _, headers, _ = account()
    photo = Path(__file__).resolve().parents[2] / "ml/datasets/image/NHQ202604090002.jpg"
    for mode in ("general", "facial"):
        low, high = settings.thresholds(mode)
        for path, mime in [(photo, "image/jpeg"), (Path(os.environ["IMAGE_PAIR_PNG"]), "image/png")]:
            response = client.post(URL, headers=headers, data={"mode":mode},
                                   files={"file":("sample"+path.suffix, path.read_bytes(), mime)})
            assert response.status_code == 200
            report = response.json()["data"]
            score = report["synthetic_score"]
            assert report["thresholds"]["low"] == low and report["thresholds"]["high"] == high
            assert score == report["model_score"] and report["raw_model_label"]
            expected = "synthetic" if score >= high else "authentic" if score <= low else "inconclusive"
            conflict = any(f["finding_type"] == "conflict" for f in report["findings"])
            assert report["classification"] == ("inconclusive" if conflict else expected)
            if mode == "general":
                assert report["model_name"] == "Organika/sdxl-detector"
                assert report["model"]["architecture"] == "Swin Transformer"
                if path == photo:
                    assert score == pytest.approx(.07808719, abs=1e-4)
            if conflict:
                kind = "whole_image" if mode == "facial" else "comparison"
                saved = client.get("/api/v1/history/"+report["analysis_id"],headers=headers).json()["data"]
                assert saved["classification"] == "inconclusive"
                print("CONFLICT", next(f["description"] for f in saved["findings"] if f["finding_type"] == kind))
            print("IMAGE_PAIR", mode, mime, response.status_code, report["classification"], score, report["raw_model_label"])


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
    from contextlib import nullcontext
    source = root/"ml/datasets/Deepfake and real images"
    with (nullcontext() if source.is_dir() else zipfile.ZipFile(source.with_suffix(".zip"))) as z:
        for usable in ("True","False"):
            row = next(r for r in cases if r["usable"]==usable)
            path = paths[row["sha256"]]
            raw = z.read(path) if z else (source/path).read_bytes()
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
            low, high = settings.thresholds(mode)
            expected = "synthetic" if report["model_score"] >= high else "authentic" if report["model_score"] <= low else "inconclusive"
            assert report["classification"] == saved["classification"] == expected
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


def test_conflicting_signals_are_saved_as_inconclusive(client, account, monkeypatch):
    """Unit doubles for opposing detector scores and a fixed face box."""
    import torch
    _, headers, _ = account()
    bundle = SimpleNamespace(device="cpu", positive=0, labels={0:"fake",1:"real"},
                             model=lambda **kw: SimpleNamespace(logits=torch.tensor([[-4., 4.]])))
    monkeypatch.setattr(svc.model_loader, "load", lambda mode: bundle)
    monkeypatch.setattr(svc.detector, "locate", lambda _: (1, (10,10,70,70)))
    monkeypatch.setattr(svc.detector, "preprocess", lambda *args: None)
    monkeypatch.setattr(svc.whole_image, "predict", lambda *args: {"synthetic_score":.98})
    report = client.post(URL, headers=headers, files=upload(), data={"mode":"facial"}).json()["data"]
    assert report["classification"] == "inconclusive" and report["synthetic_score"] < .01
    saved = client.get("/api/v1/history/"+report["analysis_id"], headers=headers).json()["data"]
    assert saved["classification"] == "inconclusive"
    assert any(f["finding_type"] == "conflict" for f in saved["findings"])


@pytest.mark.parametrize("mode", ["general", "facial"])
def test_service_ignores_incompatible_flags(client, account, monkeypatch, mode):
    """Inject an invalid internal flag with a model double, bypassing router safeguards."""
    import torch
    from app.api.v1 import image_detection as route
    _, headers, _ = account()
    bundle = SimpleNamespace(device="cuda", positive=0, labels={0:"fake",1:"real"},
                             model=lambda **kw: SimpleNamespace(logits=torch.tensor([[0., 0.]])))
    monkeypatch.setattr(svc.model_loader, "load", lambda key: bundle)
    monkeypatch.setattr(svc.detector, "locate", lambda _: (0, None))
    monkeypatch.setattr(svc.detector, "preprocess", lambda *args: None)
    monkeypatch.setattr(route, "analyze", lambda *args, **kwargs: svc.analyze(
        *args, cropped=mode == "general", spectrum=mode == "facial"))
    response = client.post(URL, headers=headers, files=upload(), data={"mode":mode})
    assert response.status_code == 200
    report = response.json()["data"]
    assert report["model"]["device"] == "cuda"
    assert report["model"]["architecture"] == ("SigLIP" if mode == "general" else "Vision Transformer (ViT-B/16)")
    assert "256" not in report["limitations"][0]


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


@pytest.mark.skipif(not os.getenv("SPECTRUM_SMOKE"), reason="Requires extracted portrait photos")
def test_real_spectrum(client, account):
    import csv
    import hashlib
    root = Path(__file__).resolve().parents[2]
    _, headers, _ = account()
    mode = {"mode":"portrait_256"}
    assert client.post(URL, headers=headers, data=mode, files=upload()).status_code == 422
    with (root/"ml/evaluation/spectrum/predictions.csv").open() as f:
        scores = {r["sha256"]:float(r["score"]) for r in csv.DictReader(f)}
    for label in ("Fake","Real"):
        folder = root/"ml/datasets/Deepfake and real images/Dataset/Test"/label
        for path in sorted(folder.glob("*.jpg")):
            raw = path.read_bytes()
            key = hashlib.sha256(raw).hexdigest()
            if key in scores:
                break
        else:
            pytest.fail("Missing held-out portrait")
        response = client.post(URL, headers=headers, data=mode, files={"file":("face.jpg",raw,"image/jpeg")})
        assert response.status_code == 200, response.text
        report = response.json()["data"]
        assert report["model_name"] == "VeriLens/portrait256"
        assert report["synthetic_score"] == pytest.approx(scores[key],abs=1e-5)
        saved = client.get("/api/v1/history/"+report["analysis_id"],headers=headers).json()["data"]
        assert saved["model_score"] == report["synthetic_score"]


@pytest.mark.skipif(not os.getenv("SPECTRUM_SMOKE"), reason="Requires extracted portrait photos")
def test_auto_portrait(client, account):
    from app.detectors.image.whole_image import has_portrait
    root = Path(__file__).resolve().parents[2]
    _, headers, _ = account()
    for label in ("Real", "Fake"):
        folder = root / "ml/datasets/Deepfake and real images/Dataset/Test" / label
        for path in sorted(folder.glob("*.jpg"))[:20]:
            with Image.open(path) as image:
                if has_portrait(image):
                    break
        else:
            pytest.fail("No detected portrait")
        files = {"file": ("sample.jpg", path.read_bytes(), "image/jpeg")}
        auto = client.post(URL, headers=headers, files=files).json()["data"]
        forced = client.post(URL, headers=headers, files=files, data={"mode":"portrait_256"}).json()["data"]
        assert auto["model_name"] == "VeriLens/portrait256"
        assert auto["synthetic_score"] == pytest.approx(forced["synthetic_score"])
        assert auto["classification"] == forced["classification"]


def test_review_size(client, account):
    _, headers, _ = account()
    response = client.post(URL, headers=headers, data={"mode":"general_review"}, files=upload())
    assert response.status_code == 422
    assert response.json()["error_code"] == "REVIEW_SIZE"


@pytest.mark.skipif(not os.getenv("REVIEW_SMOKE"), reason="Requires optional review weights and public pilot images")
def test_review_saved(client, account):
    import json
    root = Path(__file__).resolve().parents[2]
    _, headers, _ = account()
    for sample in json.loads((root/"ml/evaluation/openfake/legacy.json").read_text())[:2]:
        photo = root/"ml/datasets/image"/(sample["id"]+".jpg")
        response = client.post(URL, headers=headers, data={"mode":"general_review"},
            files={"file":("photo.jpeg", photo.read_bytes(), "image/jpeg")})
        assert response.status_code == 200, response.text
        report = response.json()["data"]
        saved = client.get("/api/v1/history/"+report["analysis_id"], headers=headers).json()["data"]
        assert saved["classification"] == report["classification"]
        assert report["model_score"] == pytest.approx(sample["scores"]["sdxl"]["score"],abs=.0001)
        finding = next(f for f in saved["findings"] if f["finding_type"]=="ensemble")
        assert saved["metadata"]["review_score"] == report["review_score"]
        assert report["review_score"] == pytest.approx(sample["scores"]["ensemble"]["score"],abs=1e-5)
        assert f'{report["review_score"]:.4%}' in finding["description"]
        primary, extra = [sample["scores"][name]["decision"] for name in ("sdxl","ensemble")]
        expected = -1 if {primary,extra}=={0,1} else primary
        assert report["classification"] == {-1:"inconclusive",0:"authentic",1:"synthetic"}[expected]
