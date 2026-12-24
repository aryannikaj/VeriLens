from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings as cfg
from app.core.exceptions import Problem

hasher = PasswordHasher(type=Type.ID)


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (InvalidHashError, VerificationError):
        return False


def create_access_token(user_id: UUID) -> str:
    now = datetime.now(UTC)
    claims = dict(sub=str(user_id), iat=now, jti=str(uuid4()),
                  exp=now + timedelta(minutes=cfg.access_token_expire_minutes),
                  aud=cfg.jwt_audience, iss=cfg.jwt_issuer)
    return jwt.encode(claims, cfg.jwt_secret_key.get_secret_value(), algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str) -> UUID:
    try:
        claims = jwt.decode(token, cfg.jwt_secret_key.get_secret_value(),
                            algorithms=[cfg.jwt_algorithm], audience=cfg.jwt_audience,
                            issuer=cfg.jwt_issuer,
                            options={"require": ["sub","iat","exp","iss","aud","jti"]})
        UUID(claims["jti"])
        return UUID(claims["sub"])
    except jwt.ExpiredSignatureError:
        raise Problem(401, "TOKEN_EXPIRED", "Session expired. Please sign in again.") from None
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError, OverflowError):
        raise Problem(401, "INVALID_TOKEN", "Invalid session.") from None
