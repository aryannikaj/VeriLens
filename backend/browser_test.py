"""Run Chrome against a temporary API using only the migrated local test DB."""
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import subprocess
from threading import Thread
from time import sleep
from uuid import uuid4

import uvicorn
from sqlalchemy import delete, text
from sqlalchemy.engine import make_url

from app.core.config import ROOT, settings


def run() -> None:
    if not settings.test_database_url:
        raise RuntimeError("Missing TEST_DATABASE_URL")
    url = make_url(settings.test_database_url.get_secret_value())
    if (url.database != "verilens_test" or url.username != "verilens_test_user"
            or url.host not in ("localhost","127.0.0.1") or url.query
            or url.database == make_url(settings.database_url.get_secret_value()).database):
        raise RuntimeError("Expected a separate local test database")
    settings.database_url = settings.test_database_url
    settings.jwt_secret_key = type(settings.jwt_secret_key)(token_urlsafe(48))
    settings.allowed_origins = ["http://127.0.0.1:5181"]
    from app.main import app
    from app.database.session import engine
    from app.models import User
    with engine.connect() as conn:
        if conn.scalar(text("SELECT current_database()")) != "verilens_test":
            raise RuntimeError("Refusing to use this database")
    run_id = uuid4().hex
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(1200):
            if server.started:
                break
            sleep(.1)
        if not server.started:
            raise RuntimeError("Port 8001 unavailable")
        subprocess.run([shutil.which("node.exe") or str(Path.home()/".local/nodejs/node.exe"), "check.mjs"], cwd=ROOT.parent / "frontend",
                       env={**os.environ, "TEST_RUN":run_id}, check=True)
    finally:
        server.should_exit = True
        thread.join(5)
        with engine.begin() as conn:
            conn.execute(delete(User).where(User.email.in_(
                [f"{run_id}{i}@example.com" for i in range(2)])))


if __name__ == "__main__":
    run()
