import logging

from asyncpg import PostgresError
from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import AnonDbSession

logger = logging.getLogger("nexora")

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/db")
async def health_db(db: AnonDbSession) -> dict[str, str]:
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - any failure means "unavailable"; no detail leaked
        logger.error('{"event":"database_unavailable","type":"%s"}', type(exc).__name__)
        raise AppError(503, "DB_UNAVAILABLE", "Database is unavailable.") from None
    return {"status": "ok"}


@router.get("/ready")
async def ready(db: AnonDbSession) -> dict[str, str]:
    from app.services.ai_gateway import configured
    settings = get_settings()
    try:
        revision = await db.scalar(text("SELECT nexora_private.schema_current()"))
        restricted = await db.scalar(text(
            "SELECT NOT (rolsuper OR rolbypassrls) FROM pg_roles WHERE rolname=current_user"
        ))
    except (OSError, SQLAlchemyError, PostgresError):
        logger.error('{"event":"database_unavailable"}')
        raise AppError(503, "NOT_READY", "Database unavailable or migrations pending.") from None
    if not revision or not restricted:
        raise AppError(503, "NOT_READY", "Check database role and schema.")
    return {"status": "ok", "database": "ok", "schema": "current",
            "auth": "symmetric" if settings.supabase_jwt_secret else "jwks",
            "ai": "configured" if configured(settings)=="Configured" else "disabled",
            "jobs": settings.jobs_provider}
