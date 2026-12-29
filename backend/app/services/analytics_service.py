from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import AnalysisRecord as Record
from app.repositories.analysis_repository import conditions
from app.schemas.history import Dates


def summary(db: Session, owner: UUID, dates: Dates) -> dict[str,int]:
    labels = ["synthetic","authentic","ai_generated","human_written","likely_authentic","likely_ai_generated","potentially_manipulated","inconclusive"]
    count = func.count(Record.id)
    query = select(count.filter(Record.status == "completed").label("total_scans"),
                   *(count.filter(Record.status=="completed", Record.classification == name).label(name) for name in labels),
                   count.filter(Record.status == "failed").label("failed"))
    return dict(db.execute(query.where(*conditions(owner, dates))).mappings().one())


def activity(db: Session, owner: UUID, dates: Dates) -> list[dict]:
    day = func.date(func.timezone("UTC", Record.created_at))
    query = select(day, func.count(Record.id)).where(*conditions(owner, dates), Record.status=="completed")
    return [{"date": key.isoformat(), "count": n} for key, n in db.execute(query.group_by(day).order_by(day))]


def distribution(db: Session, owner: UUID, dates: Dates) -> dict[str,dict[str,int]]:
    result = {}
    for field in (Record.modality, Record.classification):
        query = select(field, func.count(Record.id)).where(*conditions(owner, dates), field.is_not(None), Record.status=="completed")
        result[field.key] = dict(db.execute(query.group_by(field)).all())
    return result
