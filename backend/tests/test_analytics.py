from uuid import UUID
from datetime import UTC, datetime
from app.models import AnalysisRecord


def test_analytics(client, account, db):
    _,a,key = account()
    _,b,_ = account()
    url = "/api/v1/analytics/"
    db.add(AnalysisRecord(user_id=UUID(key), modality="text",status="completed",classification="inconclusive"))
    db.commit()
    def read(name,h=a):
        return client.get(url+name,headers=h).json()["data"]
    assert not any(read("summary",b).values())
    assert read("summary")["inconclusive"] == 1
    assert read("distribution")["modality"] == {"text":1}
    assert read("activity")[0]["count"] == 1
    assert read("activity?end_date=2001-01-01") == []
    assert read("distribution",b)["classification"] == {}
    assert client.get(url+"activity?start_date=2000-01-01",headers=a).status_code == 422


def test_daily_report_counts(client, account, db):
    _, headers, key = account()
    _, other, _ = account()
    for instant, status, label in [
        ("2025-12-31T23:59:59", "completed", "likely_authentic"),
        ("2026-01-01T00:00:00", "completed", "inconclusive"),
        ("2026-01-01T11:00:00", "pending", None),
        ("2026-01-01T12:00:00", "processing", None),
        ("2026-01-01T13:00:00", "failed", "analysis_failed"),
        ("2026-01-01T23:59:59.999999", "completed", "likely_ai_generated"),
        ("2026-01-02T00:00:00", "completed", "likely_authentic"),
    ]:
        db.add(AnalysisRecord(user_id=UUID(key), modality="image", status=status,
                              classification=label, created_at=datetime.fromisoformat(instant).replace(tzinfo=UTC)))
    db.commit()

    def read(path, auth=headers):
        return client.get("/api/v1/" + path + "?start_date=2026-01-01&end_date=2026-01-01",
                          headers=auth).json()["data"]

    assert read("analytics/summary") == dict(total_scans=2, failed=1, inconclusive=1,
        synthetic=0, authentic=0, ai_generated=0, human_written=0, likely_ai_generated=1, likely_authentic=0, potentially_manipulated=0)
    assert read("analytics/activity") == [{"date": "2026-01-01", "count": 2}]
    assert read("analytics/distribution") == {"modality": {"image": 2},
        "classification": {"inconclusive": 1, "likely_ai_generated": 1}}
    assert read("analytics/activity", other) == []
    rows = read("history")["items"]
    assert len(rows) == 5
    link = "history/" + next(row["id"] for row in rows if row["status"] == "failed")
    detail = client.get("/api/v1/" + link, headers=headers).json()["data"]
    assert detail["model_score"] is None and not detail["findings"]
    assert client.get("/api/v1/" + link, headers=other).status_code == 404
