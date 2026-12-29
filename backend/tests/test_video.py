import json
import os
import subprocess
from pathlib import Path
from statistics import median

import pytest
from PIL import Image

from app.core.config import settings
from app.core.exceptions import Problem
from app.preprocessing import video, media
from app.services import video_detection_service as svc

URL = "/api/v1/detect/video"


def test_video_locator_blank_frames():
    from app.detectors.image.face_locator import locate_video
    for size in ((474, 850), (640, 360)):
        with Image.new("RGB", size) as image:
            assert locate_video(image) == (0, None)
CLIP = {"file": ("clip.mp4", b"\0\0\0\x18ftypisom", "video/mp4")}


@pytest.mark.parametrize("duration,code", [
    (20, None), (20.001, "VIDEO_TOO_LONG"), ("N/A", "INVALID_VIDEO"),
    (0, "INVALID_VIDEO"), ("NaN", "INVALID_VIDEO"), (None, "INVALID_VIDEO")])
def test_duration(monkeypatch, duration, code):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    data = {"format": {"duration": duration}, "streams": [
        {"width": 640, "height": 480, "codec_name": "h264"}]}
    monkeypatch.setattr(video, "run", lambda *args: json.dumps(data))
    if code:
        with pytest.raises(Problem) as error:
            video.probe(Path("clip.mp4"))
        assert error.value.code == code
    else:
        assert video.probe(Path("clip.mp4")) == (20, 20)


def test_sampling_webm(tmp_path, monkeypatch):
    try:
        ffmpeg = video.executable("ffmpeg")
        video.executable("ffprobe")
    except Problem as error:
        pytest.skip(str(error))
    clip = tmp_path / "clip.webm"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=s=160x120:r=7:d=2",
                    "-c:v", "libvpx-vp9", "-threads", "1", str(clip)], check=True, timeout=15)
    monkeypatch.setattr(settings, "video_max_frames", 4)
    duration, track = video.probe(clip)
    assert duration == 2
    frames = video.extract(clip, tmp_path, track)
    assert [t for t, _ in frames] == pytest.approx([0, .571, 1, 1.571], abs=.001)


def test_limits(client, account, monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    assert client.post(URL, files=CLIP).status_code == 401
    _, headers, _ = account()
    oversized = client.build_request("POST", URL, headers=headers)
    oversized.headers["Content-Length"] = str(51 * 1024**2)
    assert client.send(oversized).status_code == 413
    assert client.post(URL, headers=headers, files={"file": ("clip.mp4", bytes(50*1024**2+1), "video/mp4")}).json()["error_code"] == "FILE_TOO_LARGE"
    assert client.post(URL, headers=headers, files={"file": ("clip.mp4", b"bad", "video/mp4")}).status_code == 415
    monkeypatch.setattr(media.shutil, "which", lambda *a, **kw: None)
    response = client.post(URL, headers=headers, files=CLIP)
    assert response.status_code == 503 and "PATH" in response.text
    assert not list(settings.upload_directory.iterdir())


def test_video_unit_cleanup(client, account, monkeypatch, db):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    _, headers, owner = account()
    _, other, _ = account()
    monkeypatch.setattr(video, "executable", lambda name: name)
    monkeypatch.setattr(video, "probe", lambda path: (2, 2))

    def samples(path, folder, duration):
        image = folder / "0.png"
        Image.new("RGB", (90, 90)).save(image)
        return [(t, image) for t in (0, .6, 1.3)]

    monkeypatch.setattr(video, "extract", samples)
    monkeypatch.setattr(svc.model_loader, "load", lambda mode: object())
    scores = iter([None]*3 + [0, None, .8])
    monkeypatch.setattr(svc.detector, "predict", lambda image, mode, *args, **kwargs: {"synthetic_score": next(scores) if mode == "facial" else .3})
    for usable, mean in ((0, None), (2, .4)):
        data = client.post(URL + "?mode=facial", headers=headers, files=CLIP).json()["data"]
        assert data["classification"] == "inconclusive"
        assert data["usable_frames"] == usable and data["skipped_frames"] == 3-usable
        assert data["model_score"] == data["aggregate_score"] == mean
        assert any("YuNet" in line for line in data["limitations"])
        url = "/api/v1/history/" + data["analysis_id"]
        assert client.get(url, headers=other).status_code == 404
        assert client.get(url, headers=headers).json()["data"]["metadata"] == data
        assert not list(settings.upload_directory.iterdir())
    # Exhausted iterator raises in inference after frame files exist.
    assert client.post(URL, headers=headers, files=CLIP).status_code == 503
    assert client.get("/api/v1/analytics/summary", headers=headers).json()["data"]["failed"] == 1
    from app.models import AnalysisRecord
    db.expunge_all()
    failed = db.query(AnalysisRecord).filter_by(status="failed", modality="video", user_id=owner).one()
    assert failed.attributes == {"reason": "Video processing failed."}
    assert failed.processing_time_ms > 0
    assert not list(settings.upload_directory.iterdir())


@pytest.mark.skipif(not os.getenv("VIDEO_SMOKE"), reason="Set VIDEO_SMOKE to an authorized short face clip")
@pytest.mark.parametrize("mode", ["general", "facial", "combined"])
def test_real_video(client, account, mode):
    path = Path(os.environ["VIDEO_SMOKE"])
    _, headers, _ = account()
    _, other, _ = account()
    assert client.post(URL, headers=headers, files=CLIP).status_code == 422
    response = client.post(URL, params={"mode": mode}, headers=headers, files={"file": (path.name, path.read_bytes(), "video/" + path.suffix[1:])})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    print("VIDEO_SMOKE", data)
    times = [f["timestamp_seconds"] for f in data["frames"]]
    valid = [f["score"] for f in data["frames"] if f["score"] is not None]
    assert times == sorted(set(times)) and 0 <= times[0] <= times[-1] <= data["duration_seconds"]
    assert 0 < len(valid) == data["usable_frames"] <= len(times) == data["sampled_frames"] <= settings.video_max_frames
    assert data["aggregate_score"] == median(valid) and data["classification"] == "inconclusive"
    swaps = [f["swap_score"] for f in data["frames"] if f["score"] is not None]
    assert data["mode"] == mode
    if mode == "facial":
        assert data["general"] is None
        assert all(f["general_status"] == "disabled" for f in data["frames"])
    else:
        assert data["general"]["analyzed_frames"] == len(times)
        assert data["general"]["median_score"] == median(f["general_score"] for f in data["frames"])
    if mode == "combined":
        assert data["swap_score"] == median(x for x in swaps if x is not None)
        faces = [f["facial_score"] for f in data["frames"] if f["facial_score"] is not None]
        assert data["facial"]["faces_analyzed"] == len(faces)
        assert data["facial"]["median_score"] == median(faces)
        assert data["aggregate_score"] == data["general"]["median_score"]
    elif mode == "general":
        assert data["usable_frames"] == len(times)
        assert data["score_type"] == "uncalibrated_median_full_frame_score"
        assert data["swap_score"] is None and all(s is None for s in swaps)
    else:
        assert all(0 <= score <= 1 for score in swaps)
        assert data["swap_score"] == median(swaps)
    assert not list(settings.upload_directory.iterdir())
    url = "/api/v1/history/" + data["analysis_id"]
    assert client.get(url, headers=headers).json()["data"]["metadata"] == data
    assert client.get(url, headers=other).status_code == 404
    assert client.get("/api/v1/analytics/summary", headers=headers).json()["data"]["inconclusive"] == 1


@pytest.mark.parametrize("missing", [None, "general", "facial", "both"])
def test_independent_signals_unit(tmp_path, monkeypatch, missing):
    """Unit doubles for independent model readiness and zero scores."""
    image = tmp_path / "sample.png"
    Image.new("RGB", (100, 100)).save(image)
    calls = []
    def load(mode):
        if missing in (mode, "both"):
            raise Problem(503, "MODEL_UNAVAILABLE", "Missing model")
        return mode

    def predict(image, mode, bundle, video):
        assert bundle == mode and video == (mode == "facial")
        calls.append(mode)
        scores = [0, .4, 1] if mode == "general" else [None, .8, 1]
        return {"synthetic_score": scores[calls.count(mode)-1]}

    monkeypatch.setattr(svc.model_loader, "load", load)
    monkeypatch.setattr(svc.detector, "predict", predict)
    frames, signals, warnings = svc.score_frames([(t, image) for t in (0, .5, 1)])
    assert bool(warnings) == bool(missing)
    for name, mean in (("general", .4), ("facial", .9)):
        result = signals[name]
        if missing in (name, "both"):
            assert result.status == "unavailable" and result.median_score is None
            assert name not in calls
        else:
            assert calls.count(name) == 3
            assert result.median_score == pytest.approx(mean)
    assert frames[1].score == frames[1].general_score


def test_no_face_unit(tmp_path, monkeypatch):
    """Real locator on a blank frame. No facial classifier may run."""
    image = tmp_path / "blank.png"
    Image.new("RGB", (320, 320)).save(image)
    monkeypatch.setattr(svc.model_loader, "load", lambda name: object())
    real = svc.detector.predict
    def predict(image, mode, bundle, **kwargs):
        if mode == "general":
            return {"synthetic_score": .3}
        return real(image, mode, bundle, **kwargs)
    monkeypatch.setattr(svc.detector, "predict", predict)
    frames, signals, warnings = svc.score_frames([(0, image)])
    assert not warnings and frames[0].general_score == .3
    assert signals["facial"].status == "no_faces"
    assert signals["facial"].faces_analyzed == 0
    assert signals["facial"].median_score is None

@pytest.mark.parametrize("mode", ["general", "facial"])
def test_single_signal_recovers_after_bad_frame(tmp_path, monkeypatch, mode):
    loaded = []
    good = tmp_path / "good.png"
    Image.new("RGB", (100, 100)).save(good)
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"invalid")
    monkeypatch.setattr(svc.model_loader, "load", loaded.append)
    scores = iter([.2, .8])
    monkeypatch.setattr(svc.detector, "predict", lambda *a, **kw: {"synthetic_score": next(scores)})
    frames, signals, warnings = svc.score_frames([(0, good), (1, bad), (2, good)], mode)
    assert loaded == [mode] and list(signals) == [mode]
    assert [f.score for f in frames] == [.2, None, .8]
    assert signals[mode].median_score == .5 and signals[mode].status == "partial"
    assert warnings and signals[mode].skipped_frames == 1


def test_uppercase_and_vfr(tmp_path, monkeypatch):
    def run(tool, args, timeout):
        assert args[args.index("-f")+1] == "mov"
        if tool == "ffprobe":
            return json.dumps({"format":{"duration":2},"streams":[{"width":200,"height":200,"codec_name":"h264"}]})
    monkeypatch.setattr(video, "run", run)
    path = tmp_path / "clip.MP4"
    assert video.probe(path) == (2, 2)
    (tmp_path / "2030000.png").touch()
    assert video.extract(path, tmp_path, 2)[0][0] == 2.03
    (tmp_path / "2200000.png").touch()
    with pytest.raises(Problem):
        video.extract(path, tmp_path, 2)


def test_video_capacity_independent_of_images():
    from app.services.image_detection_service import slots as image_slots
    assert svc.slots is not image_slots
