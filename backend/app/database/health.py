from sqlalchemy import text
from sqlalchemy.orm import Session


def ready(db: Session) -> bool:
    return db.scalar(text("SELECT 1")) == 1
