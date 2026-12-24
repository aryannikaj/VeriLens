from fastapi import APIRouter, Request
from app.api.dependencies import Active, DB
from app.schemas.auth import PasswordChange, Preference, Profile, ProfileUpdate
from app.schemas.common import Response
from app.services import user_service
from app.utils.response_utils import success

router = APIRouter(tags=["Account"])


@router.patch("/users/me")
def rename(request: Request, db: DB, user: Active, form: ProfileUpdate) -> Response[Profile]:
    return success(request, "Name updated", user_service.rename(db, user, form.full_name))


@router.post("/users/me/password")
def password(request: Request, db: DB, user: Active, form: PasswordChange) -> Response[dict]:
    user_service.change_password(db, user, form)
    return success(request, "Password updated", {"updated": True})


@router.get("/preferences")
def preferences(request: Request, db: DB, user: Active) -> Response[Preference]:
    return success(request, "Your preferences", user_service.preferences(db, user))


@router.patch("/preferences")
def update(request: Request, db: DB, user: Active, form: Preference) -> Response[Preference]:
    return success(request, "Theme saved", user_service.preferences(db, user, form))
