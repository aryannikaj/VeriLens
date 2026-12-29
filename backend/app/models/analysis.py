from uuid import UUID
from sqlalchemy import String, BigInteger, ForeignKey, CheckConstraint, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


class AnalysisRecord(Base):
    __tablename__ = "analysis_records"
    __table_args__ = (
        CheckConstraint("modality IN ('image','video','text','audio','screenshot','document')", name="valid_modality"),
        CheckConstraint("status IN ('pending','processing','completed','failed')", name="valid_status"),
        CheckConstraint("classification IN ('likely_authentic','likely_ai_generated','potentially_manipulated','inconclusive','analysis_failed') OR (modality = 'text' AND classification IN ('ai_generated','human_written')) OR (modality = 'image' AND classification IN ('synthetic','authentic'))", name="valid_classification"),
        CheckConstraint("file_size_bytes >= 0 AND processing_time_ms >= 0", name="nonnegative_metrics"),
        CheckConstraint("model_score IS NULL OR score_type IS NOT NULL", name="score_semantics"),
        Index("ix_owner_date", "user_id", "created_at", "id"),
        Index("ix_owner_modality", "user_id", "modality"),
        Index("ix_owner_class", "user_id", "classification"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    modality: Mapped[str] = mapped_column(String(30))
    original_filename: Mapped[str | None] = mapped_column(String(255))
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    file_format: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), server_default="pending")
    classification: Mapped[str | None] = mapped_column(String(50))
    model_score: Mapped[float | None]
    score_type: Mapped[str | None] = mapped_column(String(50))
    model_name: Mapped[str | None] = mapped_column(String(150))
    model_version: Mapped[str | None] = mapped_column(String(50))
    processing_time_ms: Mapped[float | None]
    attributes: Mapped[dict | None] = mapped_column("metadata", JSONB)
    user: Mapped["User"] = relationship(back_populates="analyses")
    findings: Mapped[list["DetectionFinding"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True)
