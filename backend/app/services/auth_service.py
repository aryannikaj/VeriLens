from secrets import token_urlsafe
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.security import create_access_token, hash_password, hasher, verify_password
from app.models import User, UserPreference
from app.repositories.user_repository import by_email
from app.schemas.auth import Credentials, Login, Profile, Register

DUMMY = hash_password(token_urlsafe(32))


def register(db: Session, form: Register) -> Profile:
    conflict = Problem(409, "EMAIL_ALREADY_REGISTERED", "Email already registered.")
    if by_email(db, form.email):
        raise conflict
    user = User(email=form.email, full_name=form.full_name,
                password_hash=hash_password(form.password), preference=UserPreference())
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505" and by_email(db, form.email):
            raise conflict from None
        raise
    return Profile.model_validate(user)


def login(db: Session, form: Credentials) -> Login:
    user = by_email(db, form.email)
    valid = verify_password(form.password, user.password_hash if user else DUMMY)
    if not valid or not user or not user.is_active:
        raise Problem(401, "INVALID_CREDENTIALS", "Invalid email or password.")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hash_password(form.password)
        db.commit()
    return Login(user=Profile.model_validate(user), access_token=create_access_token(user.id),
                 expires_in=settings.access_token_expire_minutes * 60)
