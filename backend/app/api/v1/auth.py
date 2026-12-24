from fastapi import APIRouter, Request
from app.api.dependencies import Active, DB
from app.schemas.auth import Credentials, Login, Profile, Register
from app.schemas.common import Response
from app.services import auth_service
from app.utils.response_utils import success

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=201)
def register(request: Request, db: DB, form: Register) -> Response[Profile]:
    return success(request, "Account created successfully", auth_service.register(db, form))


@router.post("/login")
def login(request: Request, db: DB, form: Credentials) -> Response[Login]:
    return success(request, "Login successful", auth_service.login(db, form))


@router.get("/me")
def me(request: Request, user: Active) -> Response[Profile]:
    return success(request, "Your profile", Profile.model_validate(user))
