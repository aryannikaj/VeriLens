from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import Problem
from app.database.session import SessionLocal, engine
from app.models import User, DetectionFinding
from app.schemas.auth import Register
from app.schemas.detection import DetectionResult, Finding
from app.services import auth_service as auth, analysis_service as analysis


def test_concurrent_registration(monkeypatch):
    """Uses a test double for controlled behavior. Excluded from real model checks."""
    """Both requests pass the lookup. The database must settle the race."""
    barrier = Barrier(2, timeout=10)
    form = Register(full_name="Race", email=f"{uuid4()}@example.com", password=uuid4().hex)
    original = auth.hash_password

    def hash_together(password):
        barrier.wait()
        return original(password)

    def create(_):
        with SessionLocal() as session:
            try:
                auth.register(session, form)
                return 201
            except Problem as exc:
                return exc.status

    monkeypatch.setattr(auth, "hash_password", hash_together)
    try:
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(create, range(2))) == [201, 409]
    finally:
        with engine.begin() as conn:
            conn.execute(delete(User).where(User.email == form.email))


def test_result_transaction(account, db):
    _, _, key = account()
    owner = UUID(key)
    row = analysis.create_analysis_record(db, owner, "video")
    db.commit()
    fixture = DetectionResult(
        analysis_id=row.id, modality="video", classification="inconclusive",
        model_name="test fixture", model_version="test", processing_time_ms=1,
        created_at=datetime.now(UTC),
        findings=[Finding(finding_type="test", description="fixture", severity="info", timestamp=1)]
    )
    with pytest.raises(IntegrityError):
        analysis.save_analysis_result(db, owner, fixture.model_copy(update={"model_score":1.0}))
    db.rollback()
    assert row.status == "pending"
    assert not db.scalar(select(DetectionFinding).where(DetectionFinding.analysis_id == row.id))
    analysis.save_analysis_result(db, owner, fixture)
    db.commit()
    assert row.findings[0].evidence == {"timestamp":1}
    with pytest.raises(ValueError):
        analysis.save_analysis_result(db, owner, fixture)


def test_validation_does_not_create_scans(client, account):
    _, headers, _ = account()
    assert client.post("/api/v1/validate/text", headers=headers, json={"text":"test"}).status_code == 200
    assert client.post("/api/v1/detect/text", headers=headers).status_code == 422
    assert client.get("/api/v1/history", headers=headers).json()["data"]["total"] == 0
