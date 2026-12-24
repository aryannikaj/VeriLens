import codecs
import contextlib
import io
import os

import pytest

from app.detectors.text import model
from app.schemas.text_detection import ChunkScore
from app.services.text_detection_service import aggregate

URL = "/api/v1/detect/text"
# Original AI-written smoke fixture. No accuracy assertions.
GENERATED = (
    "Before the first train arrived, the station gardener unlocked the greenhouse. "
    "She had spent the winter collecting seeds from the small plots along the railway. "
    "By April the windows were crowded with pots. Each carried a handwritten label "
    "with the name of the village where the seeds had been gathered. "
    "The passengers waiting on the platform could see the seedlings through the glass."
)


def test_auth_validation(client, account):
    assert client.post(URL, json={"text": GENERATED}).status_code == 401
    _, h, _ = account()
    for value, status in [("", 400), (" \t\n", 400), ("\u2003", 400), (None, 422),
                          (True, 422), (["private"], 422), ("a\x00b", 422),
                          ("x " * 5001, 413), ("🌏" * 50001, 413)]:
        response = client.post(URL, headers=h, json={"text": value})
        assert response.status_code == status
        assert "private" not in response.text
    assert client.post(URL, headers=h, json={"text": "hi", "extra": 1}).status_code == 422
    assert client.get("/api/v1/history", headers=h).json()["data"]["total"] == 0


def test_inconclusive_and_ownership(client, account):
    _, h, _ = account()
    _, other, _ = account()
    for text in ["Private🌏 café!\n一", "Ceci est un exemple de texte écrit en français pour cette vérification. " * 5]:
        response = client.post(URL, headers=h, json={"text": text})
        assert response.status_code == 200, response.text
        result = response.json()["data"]
        assert result["classification"] == "inconclusive" and result["reason"]
        assert result["model_score"] is result["aggregate_score"] is None
        assert result["chunk_count"] == 0 and not result["chunks"]
        assert result["character_count"] == len(text) and result["word_count"] == len(text.split())
        url = "/api/v1/history/" + result["analysis_id"]
        assert client.get(url, headers=other).status_code == 404
        saved = client.get(url, headers=h).json()["data"]
        assert saved["metadata"] == result and saved["original_filename"] is None
        assert text.split()[0] not in str(saved)


def test_weighted_mean():
    assert aggregate([]) is None
    chunks = [ChunkScore(token_count=3, score=.2), ChunkScore(token_count=1, score=1)]
    assert aggregate(chunks) == pytest.approx(.4)


def test_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(model, "DIRECTORY", tmp_path)
    monkeypatch.setattr(model, "_bundle", None)
    monkeypatch.setattr(model, "_failed", False)
    assert model.status() == "not_downloaded"
    from app.core.exceptions import Problem
    with pytest.raises(Problem, match="download_text_model"):
        model.load()


@pytest.mark.skipif(not (model.DIRECTORY / "tokenizer.json").exists(), reason="Install the text tokenizer")
def test_tokenizer_round_trip():
    from transformers import RobertaTokenizerFast
    tokenizer = RobertaTokenizerFast.from_pretrained(model.DIRECTORY, local_files_only=True)
    text = ("“Café!” she said.\nWhy—really?  🌎\t" * 90) + "End."
    pieces = list(model.chunks(text, tokenizer))
    assert len(pieces) > 1
    assert all(0 < len(ids) <= 510 for ids in pieces)
    ids = [i for piece in pieces for i in piece]
    assert tokenizer.decode(ids, clean_up_tokenization_spaces=False) == text
    assert ids == tokenizer.encode(text, add_special_tokens=False, truncation=False, verbose=False)


@pytest.mark.skipif(not os.getenv("TEXT_SMOKE"), reason="Set TEXT_SMOKE=1 for real CPU inference")
def test_real_text(client, account):
    with contextlib.redirect_stdout(io.StringIO()):
        import this
    human = codecs.decode(this.s, "rot13")  # Tim Peters, The Zen of Python
    _, h, _ = account()
    _, other, _ = account()
    for label, text in [("human", human), ("generated", GENERATED), ("multi", (GENERATED + "\n") * 9)]:
        response = client.post(URL, headers=h, json={"text": text})
        assert response.status_code == 200, response.text
        report = response.json()["data"]
        print("TEXT_SMOKE", label, report["chunk_count"], report["aggregate_score"], report["processing_time_ms"])
        assert report["classification"] == "inconclusive" and report["reason"] is None
        assert report["chunk_count"] == len(report["chunks"]) > 0
        if label == "multi":
            assert report["chunk_count"] > 1
        count = sum(c["token_count"] for c in report["chunks"])
        tokenizer, classifier = model.load()
        assert not classifier.training and classifier.device.type == "cpu"
        assert count == len(tokenizer.encode(text, add_special_tokens=False, verbose=False))
        expected = sum(c["score"] * c["token_count"] for c in report["chunks"]) / count
        assert report["aggregate_score"] == report["model_score"] == pytest.approx(expected)
        url = "/api/v1/history/" + report["analysis_id"]
        assert client.get(url, headers=other).status_code == 404
        saved = client.get(url, headers=h).json()["data"]
        assert saved["metadata"] == report and text[:20] not in str(saved)
        assert all(set(chunk) == {"token_count", "score"} for chunk in saved["metadata"]["chunks"])
    assert client.get("/api/v1/analytics/summary", headers=h).json()["data"]["inconclusive"] == 3
    modules = client.get("/api/v1/detect/modules").json()["data"]
    assert next(m for m in modules if m["id"] == "text")["model_status"] == "available"
