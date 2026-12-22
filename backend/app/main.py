import asyncio
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.formparsers import MultiPartParser

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import error_response, register_error_handlers
from app.db.session import get_sessionmaker

logger = logging.getLogger("nexora.tasks")


async def _recover_tasks(*, overdue_only: bool, grace_seconds: int) -> int:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('nexora.task_watchdog_grace_seconds', :grace, true)"),
            {"grace": str(grace_seconds)},
        )
        result = await session.execute(
            text("SELECT nexora_private.recover_tasks(:overdue_only)"),
            {"overdue_only": overdue_only},
        )
        return int(result.scalar_one())


async def _task_watchdog(*, interval_seconds: int, grace_seconds: int, recovered: bool) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            changed = await _recover_tasks(
                overdue_only=recovered,
                grace_seconds=grace_seconds,
            )
            if not recovered:
                recovered = True
            if changed:
                logger.info("Recovered %d background task(s).", changed)
        except Exception as exc:  # noqa: BLE001 - keep liveness when DB is briefly unavailable
            logger.warning("Task recovery failed (%s).", type(exc).__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    root = logging.getLogger("nexora")
    if not root.handlers:
        root.addHandler(logging.StreamHandler())
    root.setLevel(settings.log_level)
    logger.info('{"event":"startup"}')
    recovered = False
    try:
        count = await _recover_tasks(
            overdue_only=False,
            grace_seconds=settings.task_watchdog_grace_seconds,
        )
        recovered = True
        if count:
            logger.info("Marked %d interrupted background task(s) failed at startup.", count)
    except Exception as exc:  # noqa: BLE001 - health endpoints must remain available
        logger.warning("Startup task recovery failed (%s); watchdog will retry.", type(exc).__name__)

    watchdog = asyncio.create_task(
        _task_watchdog(
            interval_seconds=settings.task_watchdog_interval_seconds,
            grace_seconds=settings.task_watchdog_grace_seconds,
            recovered=recovered,
        )
    )
    try:
        yield
    finally:
        logger.info('{"event":"shutdown"}')
        watchdog.cancel()
        try:
            await watchdog
        except asyncio.CancelledError:
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.app_env in {"production", "staging"} and settings.migration_database_url:
        raise RuntimeError("Migration credentials must be isolated from the API")
    # Starlette defaults to a 1 MiB disk-spooling threshold. Valid resume uploads
    # must remain memory-only under the MVP retention contract.
    MultiPartParser.spool_max_size = settings.resume_max_bytes + 64 * 1024
    app = FastAPI(
        title="NEXORA API",
        version="0.1.0",
        openapi_url=None if settings.app_env in {"production", "staging"} else "/api/v1/openapi.json",
        docs_url="/docs",
        lifespan=lifespan,
    )
    register_error_handlers(app)
    app.add_middleware(
        ResumeBodyLimitMiddleware,
        max_bytes=settings.resume_max_bytes + 64 * 1024,
        max_concurrent=settings.resume_parse_max_concurrency,
    )
    app.add_middleware(Admission, hosted=settings.app_env in {"staging", "production"})
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(RequestLog, hosted=settings.app_env in {"staging", "production"})
    app.include_router(api_router)
    return app


class Admission:
    """Bound active work before buffering bodies. Uvicorn caps open connections."""

    def __init__(self, app, hosted=False, slots=21, wait=8):
        self.app = app
        self.hosted = hosted
        self.slots = asyncio.Semaphore(slots)
        self.wait = wait

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in {"/api/v1/health", "/api/v1/ready"}:
            return await self.app(scope, receive, send)
        if self.hosted and scope["method"] == "POST" and scope["path"] == "/api/v1/resumes":
            return await error_response(503, "PARSER_UNAVAILABLE", "Resume processing unavailable.")(
                scope, receive, send
            )
        try:
            await asyncio.wait_for(self.slots.acquire(), self.wait)
        except TimeoutError:
            response = error_response(503, "BUSY", "Server busy. Try again shortly.")
            response.headers["Retry-After"] = "2"
            return await response(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            self.slots.release()


class RequestLog:
    def __init__(self, app, hosted=False):
        self.hosted = hosted
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid.uuid4().hex
        start = time.monotonic()
        started = False

        async def respond(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = message.setdefault("headers", [])
                headers.extend([
                    (b"x-request-id", request_id.encode()),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                ])
                if self.hosted:
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                status = message["status"]
                logger.info(json.dumps({
                    "event": "authentication_failure" if status == 401 else "request",
                    "id": request_id, "status": status,
                    "route": getattr(scope.get("route"), "path", "unmatched"),
                    "duration_ms": round((time.monotonic() - start) * 1000, 2),
                }, separators=(",", ":")))
            await send(message)

        try:
            # Bound ordinary API bodies before the JSON parser, including chunked input.
            if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"} and not (
                scope["method"] == "POST" and scope["path"] == "/api/v1/resumes"
            ):
                body = bytearray()
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    if len(body) + len(message.get("body", b"")) > 2 * 1024**2:
                        response = error_response(413, "PAYLOAD_TOO_LARGE", "Request too large.")
                        return await response(scope, receive, respond)
                    body.extend(message.get("body", b""))
                    if not message.get("more_body"):
                        break
                delivered = False

                async def replay():
                    nonlocal delivered
                    if delivered:
                        return await receive()
                    delivered = True
                    return {"type": "http.request", "body": bytes(body)}

                return await self.app(scope, replay, respond)
            await self.app(scope, receive, respond)
        except Exception as exc:
            if started:
                raise
            logger.error(json.dumps({"event": "internal_error", "id": request_id,
                                     "type": type(exc).__name__}))
            response = error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")
            await response(scope, receive, respond)


class ResumeBodyLimitMiddleware:
    """Bound multipart request bytes before Starlette parses or spools a file."""

    def __init__(self, app, *, max_bytes: int, max_concurrent: int) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self._upload_slots = asyncio.Semaphore(max_concurrent)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") != "/api/v1/resumes":
            await self.app(scope, receive, send)
            return

        if self._upload_slots.locked():
            body = (
                b'{"error":{"code":"RATE_LIMITED",'
                b'"message":"Resume parsing is at capacity. Try again shortly.","details":[]}}'
            )
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [(b"content-type", b"application/json"), (b"retry-after", b"2")],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        await self._upload_slots.acquire()
        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _ResumeBodyTooLarge
            return message

        try:
            await self.app(scope, bounded_receive, send)
        except _ResumeBodyTooLarge:
            body = (
                b'{"error":{"code":"PAYLOAD_TOO_LARGE",'
                b'"message":"The resume exceeds the 5 MiB limit.","details":[]}}'
            )
            await send(
                {"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json")]}
            )
            await send({"type": "http.response.body", "body": body})
        finally:
            self._upload_slots.release()


class _ResumeBodyTooLarge(Exception):
    pass


app = create_app()
