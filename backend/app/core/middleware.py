from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException, Request
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.responses import Response

from app.core.config import settings
from app.core.constants import MIB
from app.core.exceptions import Problem, failure, handle_error
from app.core.logging_config import logger
from app.detectors.registry import MODULES


def body_limit(path: str) -> int:
    module = MODULES.get(path.rstrip("/").split("/")[-1])
    if module and module.max_size_mb:
        return module.max_size_mb * MIB + 64 * 1024
    # Allow even escaped supplementary Unicode code points in JSON.
    return settings.max_text_characters * 12 + 4096


class RequestContext:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = perf_counter()
        request = Request(scope)
        request.state.request_id = str(uuid4())
        limit = body_limit(scope["path"])
        consumed = 0
        sent = False

        async def bounded() -> Message:
            nonlocal consumed
            message = await receive()
            consumed += len(message.get("body", b""))
            if consumed > limit:
                raise HTTPException(413)
            return message

        async def respond(message: Message) -> None:
            nonlocal sent
            if message["type"] == "http.response.start":
                sent = True
                elapsed = (perf_counter() - started) * 1000
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Request-ID"] = request.state.request_id
                headers["X-Process-Time-Ms"] = f"{elapsed:.3f}"
                log = logger.warning if message["status"] >= 400 else logger.info
                log("%s %s %s %d %.3fms", request.state.request_id, request.method,
                    getattr(scope.get("route"), "path", "unmatched"), message["status"], elapsed)
            await send(message)

        async def send_error(response: Response) -> None:
            # Early failures bypass the inner CORS middleware.
            origin = request.headers.get("origin")
            if origin in settings.allowed_origins:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Expose-Headers"] = "X-Request-ID, X-Process-Time-Ms"
                response.add_vary_header("Origin")
            await response(scope, receive, respond)

        try:
            if request.method == "POST" and scope["path"].startswith((settings.api_prefix + "/validate/", settings.api_prefix + "/detect/image", settings.api_prefix + "/detect/video", settings.api_prefix + "/detect/audio", settings.api_prefix + "/detect/document", settings.api_prefix + "/detect/screenshot")):
                length = request.headers.get("content-length")
                if length is not None:
                    if not length.isascii() or not length.isdigit() or len(length) > 20:
                        raise Problem(400, "INVALID_LENGTH", "Invalid content length.")
                    if int(length) > limit:
                        raise Problem(413, "BODY_TOO_LARGE", "Request exceeds the size limit.")
            await self.app(scope, bounded, respond)
        except Problem as exc:
            await send_error(failure(request, exc))
        except Exception as exc:
            logger.error("%s processing failed (%s)", request.state.request_id, type(exc).__name__)
            if sent:
                raise
            response = await handle_error(request, exc)
            await send_error(response)
