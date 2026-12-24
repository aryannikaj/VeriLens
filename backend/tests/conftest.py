from secrets import token_urlsafe
from uuid import uuid4
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app.core.config import settings, ROOT

if not settings.test_database_url:
    raise RuntimeError("Configure a separate TEST_DATABASE_URL")
url = make_url(settings.test_database_url.get_secret_value())
if (url.database != "verilens_test" or url.username != "verilens_test_user"
        or url.host not in ("localhost","127.0.0.1") or url.query
        or url.database == make_url(settings.database_url.get_secret_value()).database):
    raise RuntimeError("Refusing to test outside the isolated local database")
settings.database_url = settings.test_database_url
settings.jwt_secret_key = type(settings.jwt_secret_key)(token_urlsafe(48))
from app.database.session import engine, get_db
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def migrated():
    with engine.connect() as connection:
        identity = connection.execute(text("SELECT current_database(),current_user")).one()
        if tuple(identity) != ("verilens_test", "verilens_test_user"):
            raise RuntimeError("Unexpected database identity")
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")


@pytest.fixture
def db():
    with engine.connect() as conn:
        transaction = conn.begin()
        with Session(conn, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
            app.dependency_overrides[get_db] = lambda: session
            try:
                yield session
            finally:
                app.dependency_overrides.pop(get_db)
                transaction.rollback()


@pytest.fixture
def account(client, db):
    def create():
        form = dict(email=f"{uuid4()}@example.com", password=uuid4().hex)
        res = client.post("/api/v1/auth/register", json={**form, "full_name":"Test Student"})
        assert res.status_code == 201
        token = client.post("/api/v1/auth/login", json=form).json()["data"]["access_token"]
        return form, {"Authorization": "Bearer " + token}, res.json()["data"]["id"]
    return create


@pytest.fixture
def client(tmp_path, monkeypatch, db):
    monkeypatch.setattr(settings, "upload_directory", tmp_path / "uploads")
    with TestClient(app) as session:
        yield session
    assert not list(settings.upload_directory.iterdir())
