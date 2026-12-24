from app.core.config import settings


def test_modules(client):
    rows = client.get("/api/v1/detect/modules").json()["data"]
    assert len(rows) == 6
    assert {r["id"] for r in rows} == {"image","video","text","screenshot","document","audio"}
    for row in rows:
        if row["id"]=="image":
            assert set(row["modes"])=={"general","facial"}
            assert set(row["modes"].values()) <= {"ready","not_loaded","not_downloaded","unavailable","loading"}
        elif row["id"] == "document":
            assert {"pdf", "docx", "ocr", "image", "text"} <= set(row["modes"])
        elif row["id"] == "text":
            assert set(row["modes"]) == {"roberta", "language"}
        elif row["id"] == "audio":
            assert set(row["modes"]) == {"speech", "ffmpeg", "ffprobe"}
        elif row["id"] == "video":
            assert set(row["modes"]) == {"facial", "ffmpeg", "ffprobe", "locator"}
        else:
            assert row["id"] == "screenshot"
            assert set(row["modes"]) == {"image", "text", "language", "ocr"}
        if row["id"] != "text":
            assert row["max_size_mb"] == getattr(settings, "max_" + row["id"] + "_size_mb")
        else:
            assert row["max_words"] == settings.max_text_words
            assert row["max_characters"] == settings.max_text_characters
