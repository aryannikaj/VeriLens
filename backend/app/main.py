from contextlib import asynccontextmanager
from tempfile import TemporaryFile
from typing import AsyncIterator

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.api.v1.health import root
from app.api.v1.router import router
from app.core.config import settings
from app.core.exceptions import Problem, handle_error
from app.core.logging_config import configure_logging, logger
from app.core.middleware import RequestContext


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings.upload_directory.mkdir(parents=True, exist_ok=True)
    with TemporaryFile(dir=settings.upload_directory) as probe:
        probe.write(b"ok")
    from app.detectors.text import model as text_model
    text_model.preload()
    logger.info("Starting %s %s", settings.app_name, settings.app_version)
    try:
        yield
    finally:
        logger.info("Stopping %s", settings.app_name)


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan,
              description="Authenticated local image, video and text analysis and public preliminary input validation.")
app.add_api_route("/", root, methods=["GET"], tags=["System"])
app.include_router(router, prefix=settings.api_prefix)
for exception in (Problem, RequestValidationError, HTTPException, SQLAlchemyError, Exception):
    app.add_exception_handler(exception, handle_error)

app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                   allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"], allow_headers=["Content-Type","Authorization"],
                   expose_headers=["X-Request-ID", "X-Process-Time-Ms"])
app.add_middleware(RequestContext)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
