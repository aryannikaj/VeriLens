from uuid import UUID
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import Problem
from app.detectors.registry import MODULES
from app.models import AnalysisRecord as Record, DetectionFinding
from app.repositories.analysis_repository import conditions, owned
from app.schemas.history import Filters, Page, Detail, Finding
from app.schemas.detection import DetectionResult


def history(db: Session, owner: UUID, filters: Filters) -> Page:
    where = conditions(owner, filters)
    if filters.modality:
        where.append(Record.modality == filters.modality)
    if filters.classification:
        where.append(Record.classification == filters.classification)
    if filters.search:
        where.append(Record.original_filename.icontains(filters.search, autoescape=True))
    total = db.scalar(select(func.count(Record.id)).where(*where))
    size = filters.page_size
    query = select(Record).where(*where).order_by(Record.created_at.desc(), Record.id.desc())
    items = db.scalars(query.offset((filters.page-1)*size).limit(size)).all()
    return Page(items=items, total=total, page=filters.page, page_size=size,
                total_pages=ceil(total / size))


def detail(db: Session, owner: UUID, key: UUID) -> Detail:
    return Detail.model_validate(owned(db, owner, key))


def delete(db: Session, owner: UUID, key: UUID) -> None:
    db.delete(owned(db, owner, key, lock=True))
    db.commit()


# Internal writes flush only. The engine's transaction owns commit/rollback.
def create_analysis_record(db: Session, owner: UUID, modality: str,
                           filename: str | None = None, size: int | None = None,
                           file_format: str | None = None) -> Record:
    if modality not in MODULES:
        raise ValueError("Unsupported modality")
    record = Record(user_id=owner, modality=modality, original_filename=filename,
                    file_size_bytes=size, file_format=file_format)
    db.add(record)
    db.flush()
    return record


def writable(db: Session, owner: UUID, key: UUID) -> Record:
    record = owned(db, owner, key, lock=True)
    if record.status not in ("pending", "processing"):
        raise ValueError("Analysis already finalized")
    return record


def update_analysis_status(db: Session, owner: UUID, key: UUID, status: str) -> None:
    if status != "processing":
        raise ValueError("Use a result or failure to finalize")
    writable(db, owner, key).status = status
    db.flush()


def save_detection_findings(db: Session, owner: UUID, key: UUID, items: list[Finding]) -> None:
    record = writable(db, owner, key)
    if record.findings:
        raise ValueError("Findings already recorded")
    record.findings = [DetectionFinding(**item.model_dump()) for item in items]
    db.flush()


def save_analysis_result(db: Session, owner: UUID, result: DetectionResult, *, metadata: dict | None = None) -> None:
    record = writable(db, owner, result.analysis_id)
    if record.modality != result.modality or result.classification == "analysis_failed":
        raise ValueError("Invalid result")
    findings = [Finding(finding_type=f.finding_type, description=f.description,
                        severity=f.severity, evidence=f.model_dump(
                            include={"timestamp","page_number","bounding_box"}, exclude_none=True))
                for f in result.findings]
    if findings:
        save_detection_findings(db, owner, record.id, findings)
    if metadata is not None:
        record.attributes = metadata
    record.status = "completed"
    for field in ("classification","model_score","score_type","model_name","model_version","processing_time_ms"):
        setattr(record, field, getattr(result, field))
    db.flush()


def mark_analysis_failed(db: Session, owner: UUID, key: UUID, *, reason: str | None = None,
                         processing_time_ms: float | None = None) -> None:
    record = writable(db, owner, key)
    if processing_time_ms is not None:
        record.processing_time_ms = processing_time_ms
    record.status = "failed"
    record.classification = "analysis_failed"
    if reason is not None:
        record.attributes = {"reason": reason}
    db.flush()
