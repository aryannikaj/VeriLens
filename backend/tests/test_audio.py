from io import BytesIO
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
import wave

import numpy as np
import pytest

from app.core.config import settings
from app.core.exceptions import Problem
from app.detectors.audio import model
from app.preprocessing import audio, media

URL = "/api/v1/detect/audio"


def silence(seconds):
    buf = BytesIO()
    with wave.open(buf, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(bytes(int(8000 * seconds) * 4))
    return buf.getvalue()


def wav(data):
    return {"file": ("clip.wav", data, "audio/wav")}


def require_tools():
    try:
        media.executable("ffprobe", "audio")
        return media.executable("ffmpeg", "audio")
    except Problem as exc:
        pytest.skip(str(exc))


def test_labels():
    for index in (0, 1):
        labels = {"real": 1-index, "fake": index}
        config = SimpleNamespace(label2id=labels, id2label={v:k for k,v in labels.items()})
        assert model.mapping(config) == index
        config.id2label = {0: "unknown"}
        with pytest.raises(ValueError):
            model.mapping(config)


def test_missing_model(tmp_path, monkeypatch):
    monkeypatch.setattr(model, "DIRECTORY", tmp_path)
    monkeypatch.setattr(model, "_bundle", None)
    monkeypatch.setattr(model, "_failed", False)
    assert model.status() == "not_downloaded"
    with pytest.raises(Problem, match="download_audio_model"):
        model.load()


def test_validation(client, account):
    assert client.post(URL, files=wav(b"bad")).status_code == 401
    _, h, _ = account()
    for data, status in [(b"", 400), (b"invalid", 415), (bytes(10*1024**2+1), 413)]:
        assert client.post(URL, headers=h, files=wav(data)).status_code == status
    assert client.post(URL, headers=h, files={"file": ("bad.mp3", silence(3), "audio/mpeg")}).status_code == 415
    assert not list(settings.upload_directory.iterdir())


def test_rejected_audio(client, account):
    require_tools()
    _, h, _ = account()
    for data, code in [(b"RIFF0000WAVE", "INVALID_AUDIO"), (silence(30.01), "AUDIO_TOO_LONG")]:
        response = client.post(URL, headers=h, files=wav(data))
        assert response.status_code == 422 and response.json()["error_code"] == code
        assert not list(settings.upload_directory.iterdir())


@pytest.mark.parametrize("ext", ["wav", "mp3", "flac"])
def test_resampling_and_silence(tmp_path, ext):
    tool = require_tools()
    source = tmp_path / "stereo.wav"
    source.write_bytes(silence(30))
    path = tmp_path / ("sample." + ext)
    subprocess.run([tool, "-v", "error", "-i", str(source), "-ar", "44100", str(path)], timeout=12, check=True)
    samples = audio.decode(path, 16000, audio.probe(path))
    assert samples.shape == (480000,)
    with pytest.raises(Problem, match="silent"):
        audio.segments(samples, 16000)


def test_mp3_decoded_limit(tmp_path):
    tool = require_tools()
    source = tmp_path / "source.wav"
    source.write_bytes(silence(30.02))
    path = tmp_path / "long.mp3"
    subprocess.run([tool, "-v", "error", "-i", str(source), "-ar", "8000", str(path)],
                   timeout=12, check=True)
    with pytest.raises(Problem, match="Maximum duration"):
        audio.decode(path, 16000, audio.probe(path))


def test_short_input(tmp_path):
    require_tools()
    path = tmp_path / "short.wav"
    path.write_bytes(silence(2.49))
    with pytest.raises(Problem, match="2.5"):
        audio.decode(path, 16000, audio.probe(path))


@pytest.mark.parametrize("seconds,count", [(2.5,1), (13,1), (13.01,2), (30,3)])
def test_segments(seconds, count):
    samples = np.arange(int(seconds * 16000), dtype=np.float32)
    chunks, skipped = audio.segments(samples, 16000)
    assert len(chunks) == count and skipped == 0
    assert np.array_equal(np.concatenate(chunks), samples)
    assert all(40000 <= len(chunk) <= 208000 for chunk in chunks)


@pytest.mark.skipif(not os.getenv("AUDIO_SMOKE"), reason="Set AUDIO_SMOKE to an authorized speech clip")
def test_real_speech(client, account):
    path = Path(os.environ["AUDIO_SMOKE"])
    _, h, _ = account()
    _, other, _ = account()
    response = client.post(URL, headers=h, files={"file": (path.name, path.read_bytes())})
    assert response.status_code == 200, response.text
    report = response.json()["data"]
    print("AUDIO_SMOKE", report)
    assert report["conversion_revision"] == model.PROBE_HASH[:16]
    assert 0 <= report["conversion_score"] <= 1
    assert report["model_version"] == model.SPEC["revision"]
    assert report["classification"] == "inconclusive" and 0 <= report["model_score"] <= 1
    assert report["sample_rate"] == 16000 and report["segments_analyzed"] > 0
    assert model.status() == "ready" and model.load() is model.load()
    assert not list(settings.upload_directory.iterdir())
    url = "/api/v1/history/" + report["analysis_id"]
    assert client.get(url, headers=h).json()["data"]["metadata"] == report
    assert client.get(url, headers=other).status_code == 404
    assert client.get("/api/v1/analytics/summary", headers=h).json()["data"]["inconclusive"] == 1
    silent = client.post(URL, headers=h, files=wav(silence(3)))
    assert silent.status_code == 422 and silent.json()["error_code"] == "SILENT_AUDIO"
    assert not list(settings.upload_directory.iterdir())
