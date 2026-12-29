from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AnalysisRecord as Record
from app.core.exceptions import Problem
from app.schemas.history import Dates, Modality
from typing import get_args

ACTIVE = get_args(Modality)


def conditions(owner: UUID, dates: Dates) -> list:
    clauses = [Record.user_id == owner, Record.modality.in_(ACTIVE)]
    if dates.start_date:
        clauses.append(Record.created_at >= datetime.combine(dates.start_date, time.min, UTC))
    if dates.end_date:
        clauses.append(Record.created_at < datetime.combine(dates.end_date + timedelta(days=1), time.min, UTC))
    return clauses


def owned(db: Session, owner: UUID, key: UUID, lock: bool = False) -> Record:
    query = select(Record).where(Record.id == key, Record.user_id == owner, Record.modality.in_(ACTIVE))
    record = db.scalar(query.with_for_update() if lock else query)
    if record is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Analysis not found.")
    return record
