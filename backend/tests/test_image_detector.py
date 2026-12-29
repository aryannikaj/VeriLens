from types import SimpleNamespace
import pytest
import torch
from PIL import Image
from app.detectors.image import model_loader as loader, detector
from app.detectors.image.face_locator import select
from app.detectors.image.result_processor import classify, scores
from app.preprocessing.image_preprocessing import preprocess


def test_whole_image_selection(monkeypatch):
    """Unit double for face localization. No model weights required."""
    from app.detectors.image import whole_image as whole
    square = Image.new("RGB", (256, 256))
    monkeypatch.setattr(whole, "has_portrait", lambda image: True)
    assert whole.select_model(square, "JPEG") == "portrait_256"
    assert whole.select_model(square, "PNG") == "general"
    monkeypatch.setattr(whole, "has_portrait", lambda image: False)
    assert whole.select_model(square, "JPEG") == "general"
    assert whole.select_model(Image.new("RGB", (224, 400)), "WEBP") == "sdxl"
    assert whole.select_model(Image.new("RGB", (400, 223)), "PNG") == "general"
    assert loader.mapping("sdxl", {0:"artificial", 1:"human"}) == 0


def test_missing_sdxl_fallback(monkeypatch):
    """Unit doubles for an existing installation with only SigLIP available."""
    from app.detectors.image import whole_image as whole
    monkeypatch.setattr(loader, "status", lambda key: "not_downloaded")
    monkeypatch.setattr(loader, "load", lambda key: key)
    key, bundle, spec, warning = whole.prepare(Image.new("RGB", (320, 320)), "PNG")
    assert key == bundle == "general" and spec == loader.SPECS["general"]
    assert "SigLIP" in warning


def test_portrait_routing():
    thumb = Image.new("RGB", (256, 200))
    half = (0, 0, 128, 200)
    assert detector.use_portrait_head(thumb, 1, half)
    assert not detector.use_portrait_head(thumb, 1, (0, 0, 127, 200))
    assert not detector.use_portrait_head(thumb, 2, half)
    assert not detector.use_portrait_head(thumb, 0, None)
    large = Image.new("RGB", (300, 200))
    assert not detector.use_portrait_head(large, 1, (0, 0, 239, 200))
    assert detector.use_portrait_head(large, 1, (0, 0, 240, 200))


def test_boxes():
    assert select([],100,100) is None
    assert select([(10,5,20,20)],100,100) is None
    assert select([(25,25,49,49),(1,1,90,90)],100,100)==(0,0,100,100)


def test_absent(monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    monkeypatch.setattr(detector,"locate",lambda _: (0,None))
    result = detector.predict(None,"facial",None)
    assert result["classification"] == "inconclusive" and result["model_score"] is None


@pytest.mark.parametrize("mode,low,high", [("general", .25, .90), ("facial", .20, .80)])
def test_thresholds(mode, low, high):
    assert classify(None, mode) == "inconclusive"
    assert classify(0, mode) == classify(low, mode) == "authentic"
    assert classify(low+.001, mode) == classify(high-.001, mode) == "inconclusive"
    assert classify(high, mode) == classify(1, mode) == "synthetic"
    for bad in [-1,float("nan"),float("inf"),1.1]:
        with pytest.raises(ValueError):
            classify(bad,"general")


@pytest.mark.parametrize("score,band", [(.25,"Low"),(.8,"Intermediate"),(.9,"High")])
def test_general_signal(score, band):
    from app.detectors.image.explanation import explain
    findings, _ = explain(dict(width=300,height=400,format="PNG"),
                          {"synthetic_score":score}, "general", .25, .9)
    assert [f.description for f in findings if f.finding_type=="signal"] == [band+" AI-generation signal"]


def test_logits():
    assert loader.mapping("general",{0:"ai",1:"hum"}) == 0
    assert loader.mapping("general",{0:"hum",1:"ai"}) == 1
    with pytest.raises(ValueError):
        loader.mapping("general",{0:"human",1:"AI-generated"})
    assert loader.mapping("facial",{1:"real",0:"fake"}) == 0
    with pytest.raises(ValueError):
        loader.mapping("facial",{0:"real",1:"other"})
    bundle = SimpleNamespace(positive=0,labels={0:"fake",1:"real"})
    assert scores(torch.tensor([[1.,0.]]),bundle)["synthetic_score"] == pytest.approx(.7310586)
    for bad in [[[float("nan"),0.]], [[float("inf"),0.]], [[0.]]]:
        with pytest.raises(ValueError):
            scores(torch.tensor(bad),bundle)


def test_lifecycle(monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    calls=[]
    monkeypatch.setattr(loader,"_cache",{})
    monkeypatch.setattr(loader,"_load",lambda mode:calls.append(mode) or object())
    assert not calls
    assert loader.load("general") is loader.load("general")
    assert calls == ["general"]


def test_processor():
    from transformers import ViTImageProcessor
    bundle = SimpleNamespace(model=SimpleNamespace(config=SimpleNamespace(image_size=224),
                             dtype=torch.float32),processor=ViTImageProcessor(),device="cpu")
    pixels=preprocess(Image.new("RGB",(120,80),"white"),bundle)
    assert pixels.shape == (1,3,224,224) and torch.allclose(pixels,torch.ones_like(pixels))
