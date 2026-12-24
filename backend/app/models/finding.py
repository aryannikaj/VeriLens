from uuid import UUID
from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


class DetectionFinding(Base):
    __tablename__ = "detection_findings"
    __table_args__ = (CheckConstraint("severity IN ('info','low','medium','high')", name="valid_severity"),)
    analysis_id: Mapped[UUID] = mapped_column(ForeignKey("analysis_records.id", ondelete="CASCADE"), index=True)
    finding_type: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20))
    evidence: Mapped[dict | None] = mapped_column(JSONB)
    analysis: Mapped["AnalysisRecord"] = relationship(back_populates="findings")
