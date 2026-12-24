from typing import Annotated
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import User
from app.core.security import decode_access_token
from app.core.exceptions import Problem

DB = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def get_current_user(db: DB, token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if not token:
        raise Problem(401, "AUTHENTICATION_REQUIRED", "Please sign in.")
    user = db.get(User, decode_access_token(token.credentials))
    if not user:
        raise Problem(401, "INVALID_TOKEN", "Invalid session.")
    return user


def get_active_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_active:
        raise Problem(403, "ACCOUNT_UNAVAILABLE", "Account unavailable.")
    return user


Active = Annotated[User, Depends(get_active_user)]
