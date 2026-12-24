from sqlalchemy import String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, Updated


class User(Updated, Base):
    __tablename__ = "users"
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    preference: Mapped["UserPreference"] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    analyses: Mapped[list["AnalysisRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
