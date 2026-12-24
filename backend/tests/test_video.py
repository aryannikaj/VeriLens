import json
import os
import subprocess
from pathlib import Path
from statistics import fmean

import pytest
from PIL import Image

from app.core.config import settings
from app.core.exceptions import Problem
from app.preprocessing import video, media
from app.services import video_detection_service as svc

URL = "/api/v1/detect/video"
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
    assert client.post(URL, headers={**headers, "Content-Length": str(51*1024**2)}).status_code == 413
    assert client.post(URL, headers=headers, files={"file": ("clip.mp4", bytes(50*1024**2+1), "video/mp4")}).json()["error_code"] == "FILE_TOO_LARGE"
    assert client.post(URL, headers=headers, files={"file": ("clip.mp4", b"bad", "video/mp4")}).status_code == 415
    monkeypatch.setattr(media.shutil, "which", lambda *a, **kw: None)
    response = client.post(URL, headers=headers, files=CLIP)
    assert response.status_code == 503 and "PATH" in response.text
    assert not list(settings.upload_directory.iterdir())


def test_video_unit_cleanup(client, account, monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    _, headers, _ = account()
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
    monkeypatch.setattr(svc.detector, "predict", lambda *args, **kwargs: {"synthetic_score": next(scores)})
    for usable, mean in ((0, None), (2, .4)):
        data = client.post(URL, headers=headers, files=CLIP).json()["data"]
        assert data["classification"] == "inconclusive"
        assert data["usable_frames"] == usable and data["skipped_frames"] == 3-usable
        assert data["model_score"] == data["aggregate_score"] == mean
        url = "/api/v1/history/" + data["analysis_id"]
        assert client.get(url, headers=other).status_code == 404
        assert client.get(url, headers=headers).json()["data"]["metadata"] == data
        assert not list(settings.upload_directory.iterdir())
    # Exhausted iterator raises in inference after frame files exist.
    assert client.post(URL, headers=headers, files=CLIP).status_code == 503
    assert client.get("/api/v1/analytics/summary", headers=headers).json()["data"]["failed"] == 1
    assert not list(settings.upload_directory.iterdir())


@pytest.mark.skipif(not os.getenv("VIDEO_SMOKE"), reason="Set VIDEO_SMOKE to an authorized short face clip")
def test_real_video(client, account):
    path = Path(os.environ["VIDEO_SMOKE"])
    _, headers, _ = account()
    _, other, _ = account()
    assert client.post(URL, headers=headers, files=CLIP).status_code == 422
    response = client.post(URL, headers=headers, files={"file": (path.name, path.read_bytes(), "video/" + path.suffix[1:])})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    print("VIDEO_SMOKE", data)
    times = [f["timestamp_seconds"] for f in data["frames"]]
    valid = [f["score"] for f in data["frames"] if f["score"] is not None]
    assert times == sorted(set(times)) and 0 <= times[0] <= times[-1] <= data["duration_seconds"]
    assert 0 < len(valid) == data["usable_frames"] <= len(times) == data["sampled_frames"] <= settings.video_max_frames
    assert data["aggregate_score"] == fmean(valid) and data["classification"] == "inconclusive"
    swaps = [f["swap_score"] for f in data["frames"] if f["score"] is not None]
    assert all(0 <= score <= 1 for score in swaps)
    assert data["swap_score"] == fmean(swaps)
    assert not list(settings.upload_directory.iterdir())
    url = "/api/v1/history/" + data["analysis_id"]
    assert client.get(url, headers=headers).json()["data"]["metadata"] == data
    assert client.get(url, headers=other).status_code == 404
    assert client.get("/api/v1/analytics/summary", headers=headers).json()["data"]["inconclusive"] == 1
