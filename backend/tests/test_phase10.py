from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.db.url import prepare_async_url
from app.services.ai_gateway import BudgetExceeded, ProviderBudget


def hosted(**patch):
    return Settings(
        _env_file=None,
        **{
            "app_env": "staging",
            "supabase_url": "https://qa.example.org",
            "supabase_jwt_secret": None,
            "cors_origins": "https://app.example.org",
            "database_url": "postgresql://nexora_app:fixture@db.example.org/app",
            **patch,
        },
    )


@pytest.mark.parametrize(
    "patch",
    [
        {"jobs_provider": "mock"},
        {"supabase_jwt_secret": "fixture"},
        {"cors_origins": "https://*.example.org"},
        {"supabase_jwt_audience": "anon"},
        {"database_url": "postgresql://nexora_app:p@localhost/app"},
        {"database_url": "postgresql://nexora_app:p@db.example.org/app?ssl=disable"},
        {"app_env": "production", "database_url": "postgresql://postgres:p@db.example.org/app"},
    ],
)
def test_hosted_rejects_unsafe_defaults(patch):
    with pytest.raises(ValidationError):
        hosted(**patch)


def test_tls_and_pooler():
    url, args = prepare_async_url(hosted().database_url.replace("/app", ":6543/app"))
    assert args == {
        "ssl": "verify-full",
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
    }
    assert not url.query


def test_shared_budget_counts_failures_and_releases_slots():
    budget = ProviderBudget()
    s = SimpleNamespace(ai_global_concurrency=1, ai_global_per_minute=2, ai_global_per_day=2)

    def nested():
        with pytest.raises(BudgetExceeded):
            budget.call(s, lambda: None)
        raise TimeoutError

    with pytest.raises(TimeoutError):
        budget.call(s, nested)
    assert budget.call(s, lambda: 42) == 42
    with pytest.raises(BudgetExceeded):
        budget.call(s, lambda: None)
    assert budget.active == 0


async def test_error_boundary_and_chunked_limit(caplog):
    from fastapi import FastAPI

    from app.main import RequestLog

    api = FastAPI()
    api.add_middleware(RequestLog, hosted=True)

    @api.post("/items/{item}")
    async def fail(item: str):
        raise RuntimeError("PRIVATE_FIXTURE")

    async def body():
        for _ in range(3):
            yield b"x" * 1048576

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api), base_url="https://test"
    ) as c:
        bad = await c.post("/items/PRIVATE_FIXTURE")
        large = await c.post("/items/PRIVATE_FIXTURE", content=body())
    assert bad.status_code == 500 and large.status_code == 413
    assert "PRIVATE_FIXTURE" not in bad.text + caplog.text
    assert bad.headers["x-request-id"] != large.headers["x-request-id"]
    assert bad.headers["x-content-type-options"] == "nosniff"
    assert "strict-transport-security" in large.headers


async def test_hosted_identity_claims(monkeypatch):
    from app.core.errors import AppError
    from app.core.security import TokenVerifier

    verifier = TokenVerifier(hosted())
    claims = {"sub": "00000000-0000-4000-8000-000000000001", "role": "authenticated"}
    monkeypatch.setattr(verifier, "_verify_sync", lambda _: claims)
    assert (await verifier.verify("fixture")).id == claims["sub"]
    claims["role"] = "service_role"
    with pytest.raises(AppError):
        await verifier.verify("fixture")
    claims.update(role="authenticated", sub="malformed")
    with pytest.raises(AppError):
        await verifier.verify("fixture")


def test_hosted_api_rejects_migrator(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "get_settings", lambda: hosted(migration_database_url="fixture"))
    with pytest.raises(RuntimeError, match="Migration credentials"):
        main.create_app()


async def test_admission_timeout_release_and_health():
    from fastapi import FastAPI

    from app.main import Admission

    inner = FastAPI()

    @inner.get("/api/v1/health")
    async def live():
        return True

    app = Admission(inner, slots=1, wait=.01)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        async with app.slots:
            assert (await c.get("/api/v1/health")).status_code == 200
            busy = await c.get("/work")
            assert busy.status_code == 503 and busy.headers["retry-after"] == "2"
        assert (await c.get("/work")).status_code == 404
        assert not app.slots.locked()


@pytest.mark.parametrize("target", [
    "nexora_app.other:p@aws-0.pooler.supabase.com",
    "nexora_app:p@db.other.supabase.co",
    "nexora_app.qa:p@aws-0.pooler.supabase.com:6543",
    "nexora_app.qa:p@unrelated.example.org",
])
def test_supabase_project_boundary(target):
    with pytest.raises(ValidationError):
        hosted(supabase_url="https://qa.supabase.co", database_url=f"postgresql://{target}/postgres")


@pytest.mark.parametrize("target", [
    "nexora_app:p@db.qa.supabase.co",
    "nexora_app.qa:p@aws-0.pooler.supabase.com:5432",
])
def test_matching_project(target):
    hosted(supabase_url="https://qa.supabase.co", database_url=f"postgresql://{target}/postgres")


def test_hosted_regional_provider_requires_secret():
    with pytest.raises(ValidationError):
        hosted(jooble_india_enabled=True, jooble_india_api_key=" ")
