"""Exercise a separate API process in the QA container, leaving the server alone."""

import asyncio
import os
import sys

if (
    os.getenv("APP_ENV") != "test"
    or os.getenv("SUPABASE_URL") != "http://127.0.0.1:18081"
):
    sys.exit("Run inside the isolated QA API only")


async def run():
    import httpx
    from sqlalchemy import text

    from app.db.session import get_sessionmaker
    from app.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1"
    ) as client:
        live = await client.get("/health")
        ready = await client.get("/ready")
        print("health", live.status_code, "ready", ready.status_code)
        assert live.status_code == 200
        if "unavailable" in sys.argv:
            assert ready.status_code == 503
            return
        assert ready.status_code == 200
        async with get_sessionmaker()() as session:
            await session.execute(text("select 1"))
            await session.invalidate()
        assert (await client.get("/ready")).status_code == 200
        print("Recovered after connection invalidation")


if __name__ == "__main__":
    if "unavailable" in sys.argv:
        os.environ["DATABASE_URL"] = (
            "postgresql+asyncpg://nexora_app@127.0.0.1:1/unavailable"
        )
    asyncio.run(run())
