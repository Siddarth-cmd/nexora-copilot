"""Run a standalone Windows workspace with a dedicated loopback PostgreSQL cluster."""

import asyncio
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
import uuid
import webbrowser
from pathlib import Path

import asyncpg
import jwt
import uvicorn
from fastapi import Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parents[1]
BIN = WORK / "package/native/bin"
DATA = WORK / "student-local"
CLUSTER = DATA / "postgres"
DIST = ROOT.parent / "frontend/dist"
ORIGIN = "http://127.0.0.1:58123"
PORT = 55447


def postgres(tool, *args):
    subprocess.run([BIN / (tool + ".exe"), *args], check=True)


async def prepare(owner, runtime):
    db = await asyncpg.connect(owner)
    try:
        async with db.transaction():
            if not await db.fetchval("SELECT to_regclass('auth.users')"):
                await db.execute(f"""
                    CREATE ROLE anon NOLOGIN;
                    CREATE ROLE authenticated NOLOGIN;
                    CREATE ROLE service_role NOLOGIN;
                    CREATE ROLE nexora_deleter NOLOGIN NOINHERIT;
                    CREATE ROLE nexora_maintenance NOLOGIN NOINHERIT;
                    CREATE ROLE nexora_app LOGIN PASSWORD '{runtime}';
                    CREATE SCHEMA auth;
                    CREATE TABLE auth.users (
                        id uuid PRIMARY KEY, email text UNIQUE NOT NULL,
                        salt bytea NOT NULL, digest bytea NOT NULL
                    );
                """)
    finally:
        await db.close()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=2, maxmem=67108864)


def build_app(owner, key):
    from app.main import app

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    sessions = {}

    def issue(user):
        now = int(time.time())
        refresh = secrets.token_urlsafe(48)
        sessions[refresh] = (user, now + 86400)
        token = jwt.encode({
            "sub": user["id"], "email": user["email"], "aud": "authenticated",
            "iss": ORIGIN + "/auth/v1", "exp": now + 3600, "iat": now,
            "sid": hashlib.sha256(refresh.encode()).hexdigest(),
        }, key, algorithm="HS256")
        return {"user": user, "access_token": token, "refresh_token": refresh,
                "token_type": "bearer", "expires_in": 3600}

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.headers.get("origin", ORIGIN) != ORIGIN:
            return Response(status_code=403)
        return await call_next(request)

    @app.post("/auth/v1/signup")
    @app.post("/auth/v1/token")
    async def login(request: Request):
        body = await request.json()
        invalid = JSONResponse({"message": "Check your local email and password."}, status_code=400)
        if request.query_params.get("grant_type") == "refresh_token":
            session = sessions.pop(body.get("refresh_token", ""), None)
            return issue(session[0]) if session and session[1] > time.time() else invalid
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
        if "@" not in email or len(email) > 254 or not 6 <= len(password) <= 1024:
            return invalid
        db = await asyncpg.connect(owner)
        try:
            if request.url.path.endswith("/signup"):
                salt = secrets.token_bytes(16)
                digest = await asyncio.to_thread(derive, password, salt)
                uid = uuid.uuid4()
                try:
                    await db.execute("INSERT INTO auth.users VALUES ($1,$2,$3,$4)",
                                     uid, email, salt, digest)
                except asyncpg.UniqueViolationError:
                    return JSONResponse({"message": "Account already exists. Sign in instead."}, 400)
            else:
                row = await db.fetchrow("SELECT * FROM auth.users WHERE email=$1", email)
                if not row:
                    return invalid
                digest = await asyncio.to_thread(derive, password, row["salt"])
                if not secrets.compare_digest(digest, row["digest"]):
                    return invalid
                uid = row["id"]
        finally:
            await db.close()
        return issue({"id": str(uid), "email": email, "aud": "authenticated",
                      "role": "authenticated", "app_metadata": {}, "user_metadata": {}})

    @app.post("/auth/v1/logout")
    async def logout(request: Request):
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        try:
            claims = jwt.decode(token, key, algorithms=["HS256"], audience="authenticated")
        except jwt.InvalidTokenError:
            return Response(status_code=401)
        for refresh in list(sessions):
            if hashlib.sha256(refresh.encode()).hexdigest() == claims.get("sid"):
                sessions.pop(refresh)
        return Response(status_code=204)

    app.mount("/assets", StaticFiles(directory=DIST / "assets"))
    app.mount("/images", StaticFiles(directory=DIST / "images"))

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        if path.startswith(("api/", "auth/")):
            return Response(status_code=404)
        return FileResponse(DIST / ("nexora-icon.svg" if path == "nexora-icon.svg" else "index.html"))

    return app


def main():
    os.chdir(ROOT)
    if "--open" in sys.argv:
        from urllib.request import urlopen
        try:
            with urlopen(ORIGIN + "/api/v1/health/db", timeout=3) as response:
                if response.status == 200:
                    webbrowser.open(ORIGIN + "/login")
                    return
        except OSError:
            pass
    DATA.mkdir(exist_ok=True)
    config = DATA / "credentials.json"
    if not config.exists():
        with config.open("x") as file:
            json.dump([secrets.token_hex(32) for _ in range(3)], file)
    admin, runtime, key = json.loads(config.read_text())
    if not (CLUSTER / "PG_VERSION").exists():
        password_file = DATA / "init-password"
        password_file.write_text(admin)
        try:
            postgres("initdb", "-D", CLUSTER, "-U", "postgres", "-A", "scram-sha-256",
                     "--pwfile", password_file, "--no-locale", "-E", "UTF8")
        finally:
            password_file.unlink(missing_ok=True)
    owner = f"postgresql://postgres:{admin}@127.0.0.1:{PORT}/postgres"
    os.environ.update(
        SUPABASE_URL=ORIGIN, SUPABASE_JWT_SECRET=key, SUPABASE_JWT_AUDIENCE="authenticated",
        CORS_ORIGINS=ORIGIN, GEMINI_API_KEY="",
        DATABASE_URL=f"postgresql://nexora_app:{runtime}@127.0.0.1:{PORT}/postgres",
        MIGRATION_DATABASE_URL=owner,
    )
    postgres("pg_ctl", "start", "-D", CLUSTER, "-l", DATA / "postgres.log",
             "-o", f"-h 127.0.0.1 -p {PORT}", "-w")
    try:
        asyncio.run(prepare(owner, runtime))
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        app = build_app(owner, key)
        if "--open" in sys.argv:
            import threading
            threading.Timer(2, webbrowser.open, args=[ORIGIN + "/login"]).start()
        uvicorn.run(app, host="127.0.0.1", port=58123)
    finally:
        postgres("pg_ctl", "stop", "-D", CLUSTER, "-m", "fast")


if __name__ == "__main__":
    main()
