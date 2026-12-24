from sqlalchemy.orm import Session
from app.core.exceptions import Problem
from app.core.security import hash_password, verify_password
from app.models import User
from app.schemas.auth import Profile, PasswordChange, Preference


def rename(db: Session, user: User, name: str) -> Profile:
    user.full_name = name
    db.commit()
    return Profile.model_validate(user)


def change_password(db: Session, user: User, form: PasswordChange) -> None:
    if not verify_password(form.current_password, user.password_hash):
        raise Problem(400, "INVALID_CREDENTIALS", "Current password is incorrect.")
    user.password_hash = hash_password(form.new_password)
    db.commit()


def preferences(db: Session, user: User, form: Preference | None = None) -> Preference:
    if form:
        user.preference.theme = form.theme
        db.commit()
    return Preference(theme=user.preference.theme)
