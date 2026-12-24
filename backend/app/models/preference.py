from uuid import UUID
from sqlalchemy import String, CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, Updated


class UserPreference(Updated, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (CheckConstraint("theme IN ('light','dark','system')", name="valid_theme"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    theme: Mapped[str] = mapped_column(String(20), server_default="system")
    user: Mapped["User"] = relationship(back_populates="preference")
