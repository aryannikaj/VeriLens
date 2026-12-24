from uuid import uuid4
import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from app.models import User, AnalysisRecord, UserPreference
from app.database.session import engine


def test_database(client, db):
    assert client.get("/api/v1/health/ready").json()["data"]["database_status"] == "connected"
    assert set(inspect(engine).get_table_names()) >= {
        "users","analysis_records","user_preferences","detection_findings","alembic_version"}
    db.add(AnalysisRecord(user_id=uuid4(), modality="image"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_unique_and_cascade(account, db):
    form, _, key = account()
    db.add(User(email=form["email"], full_name="Duplicate", password_hash="invalid"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    user = db.get(User, key)
    db.delete(user)
    db.commit()
    assert not db.scalar(select(UserPreference).where(UserPreference.user_id == key))


def test_unavailable(client, db, monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    def offline(*args):
        raise OperationalError("private", {}, Exception("internal"))
    monkeypatch.setattr(db,"scalar",offline)
    res = client.get("/api/v1/health/ready")
    assert res.status_code == 503 and "internal" not in res.text
    assert client.get("/api/v1/health").status_code == 200
