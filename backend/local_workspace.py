"""Run a standalone Windows workspace with a dedicated loopback PostgreSQL cluster."""

import asyncio
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import webbrowser
from collections import deque
from pathlib import Path
from urllib.request import urlopen

import asyncpg
import jwt
import uvicorn
from fastapi import Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from workspace_ports import select_port

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parents[1]
BIN = Path(os.getenv("NEXORA_PG_BIN", WORK / "package/native/bin")).resolve()
TEST = os.getenv("APP_ENV") == "test"
DATA = WORK / ("phase1-local" if TEST else "student-local")
STOP = DATA / "stop.request"
INSTANCE = DATA / "instance"
STATE = DATA / "startup-state.json"
RUN_ID = uuid.uuid4().hex
CLUSTER = DATA / "postgres"
DIST = ROOT.parent / "frontend/dist"
ORIGIN = "http://127.0.0.1:18080"
DB_PORT = None


def report(stage, **details):
    """Publish a non-sensitive status for the launcher and its diagnostics."""
    state = {"id": RUN_ID, "pid": os.getpid(), "stage": stage, "db_port": DB_PORT, **details}
    temporary = DATA / f"startup-{RUN_ID}.tmp"
    temporary.write_text(json.dumps(state), encoding="utf-8")
    # Windows readers can temporarily deny replacement of the status file.
    for attempt in range(12):
        try:
            temporary.replace(STATE)
            break
        except PermissionError:
            if attempt == 11:
                print("Startup status file busy; HTTP readiness remains authoritative.", flush=True)
                break
            time.sleep(0.05)
    print(f"Nexora startup: {stage}", flush=True)


def safe_diagnostic(value):
    value = re.sub(r"(?i)(postgres(?:ql)?(?:\+\w+)?://[^:\s]+:)[^@\s]+@", r"\1[redacted]@", value)
    value = re.sub(r"(?i)\b(gsk_[A-Za-z0-9_-]+|AIza[A-Za-z0-9_-]+|[0-9a-f]{64})\b", "[redacted]", value)
    return value


def run_child(command, name, timeout, env=None):
    # PostgreSQL and migrations must have no console association with CMD.
    # A CTRL+C/console close on the launcher must not interrupt an active COMMIT.
    # pg_ctl starts a long-lived descendant that can inherit stdout. A file
    # avoids waiting for EOF on a pipe that remains open after pg_ctl exits.
    with tempfile.TemporaryFile(mode="w+b") as output:
        try:
            result = subprocess.run(
                command, env=env, timeout=timeout, check=False,
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        finally:
            output.seek(0)
            diagnostic = output.read().decode("utf-8", errors="replace")
            if diagnostic:
                print(safe_diagnostic(diagnostic), end="", flush=True)
    print(f"Nexora subprocess: {name} exit={result.returncode}", flush=True)
    if result.returncode:
        raise RuntimeError(f"{name} exited with code {result.returncode}. See launcher.log.")
    return result


def postgres(tool, *args):
    return run_child([BIN / (tool + ".exe"), *args], tool, 120)


async def prepare(owner, runtime):
    db = await asyncpg.connect(owner)
    try:
        if not Path(await db.fetchval("SHOW data_directory")).samefile(CLUSTER):
            raise RuntimeError("Unexpected PostgreSQL cluster. Check the local DB port.")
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
            if not await db.fetchval("SELECT 1 FROM pg_roles WHERE rolname='nexora_login'"):
                await db.execute(f"CREATE ROLE nexora_login LOGIN PASSWORD '{login_password(runtime)}'")
            await db.execute("GRANT USAGE ON SCHEMA auth TO nexora_login")
            await db.execute("GRANT SELECT, INSERT ON auth.users TO nexora_login")
    finally:
        await db.close()


def login_password(runtime):
    return hashlib.sha256(("local-login:" + runtime).encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=2, maxmem=67108864)


def build_app(login_url, key):
    from app.main import app

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    sessions = {}
    attempts = deque()
    slots = asyncio.Semaphore(2)

    @app.get("/local/instance", include_in_schema=False)
    async def instance():
        return {"id": RUN_ID}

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
        if request.url.path.startswith("/api/v1/") and "authorization" in request.headers:
            token = request.headers["authorization"].removeprefix("Bearer ")
            try:
                claims = jwt.decode(token, key, algorithms=["HS256"], issuer=ORIGIN + "/auth/v1",
                                    audience="authenticated", options={"require": ["exp", "sub", "sid"]})
                if not any(hashlib.sha256(r.encode()).hexdigest() == claims["sid"]
                           for r in sessions):
                    raise jwt.InvalidTokenError
            except (jwt.PyJWTError, ValueError, TypeError):
                return JSONResponse({"error": {"code": "UNAUTHENTICATED",
                                               "message": "Sign in again."}}, 401)
        return await call_next(request)

    @app.post("/auth/v1/signup")
    @app.post("/auth/v1/token")
    async def login(request: Request):
        now = time.monotonic()
        while attempts and attempts[0] < now - 60:
            attempts.popleft()
        if len(attempts) >= 30 or slots.locked():
            return JSONResponse({"message": "Try again shortly."}, 429)
        attempts.append(now)
        for refresh, (_, expiry) in list(sessions.items()):
            if expiry <= time.time():
                sessions.pop(refresh)
        async with slots:
            return await authenticate(request)

    async def authenticate(request):
        if not request.headers.get("content-length", "").isdigit() or int(
            request.headers["content-length"]
        ) > 8192:
            return Response(status_code=413)
        try:
            body = await request.json()
        except ValueError:
            return Response(status_code=400)
        if not isinstance(body, dict):
            return Response(status_code=400)
        invalid = JSONResponse({"message": "Check your local email and password."}, status_code=400)
        if request.query_params.get("grant_type") == "refresh_token":
            session = sessions.pop(str(body.get("refresh_token", "")), None)
            return issue(session[0]) if session and session[1] > time.time() else invalid
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
        if "@" not in email or len(email) > 254 or not 6 <= len(password) <= 1024:
            return invalid
        db = await asyncpg.connect(login_url, timeout=5)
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

    @app.get("/auth/v1/user")
    async def current_user(request: Request):
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        try:
            claims = jwt.decode(token, key, algorithms=["HS256"], issuer=ORIGIN + "/auth/v1",
                                audience="authenticated", options={"require": ["exp", "sid"]})
        except (jwt.PyJWTError, ValueError, TypeError):
            return Response(status_code=401)
        for refresh, (user, expiry) in sessions.items():
            if expiry > time.time() and hashlib.sha256(refresh.encode()).hexdigest() == claims["sid"]:
                return user
        return Response(status_code=401)

    @app.post("/auth/v1/recover")
    async def recover():
        return JSONResponse({"message": "Email recovery requires hosted Supabase Auth."}, 400)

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


def ready():
    try:
        with urlopen(ORIGIN + "/local/instance", timeout=2) as response:
            if json.load(response)["id"] != INSTANCE.read_text():
                return False
        for path in ["/api/v1/health", "/api/v1/ready", "/login"]:
            with urlopen(ORIGIN + path, timeout=5) as response:
                if response.status != 200:
                    return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def occupied(port):
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


async def serve(app):
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=18080, access_log=False, proxy_headers=False, timeout_graceful_shutdown=15
    ))

    async def monitor():
        open_browser = "--open" in sys.argv
        announced = False
        while not server.should_exit:
            if not announced and server.started and await asyncio.to_thread(ready):
                try:
                    await asyncio.to_thread(report, "ready")
                except OSError as exc:
                    print("Ready status unavailable:", type(exc).__name__, flush=True)
                announced = True
            if open_browser and announced:
                webbrowser.open(ORIGIN + "/login")
                open_browser = False
            try:
                should_stop = STOP.read_text() == RUN_ID
            except OSError:
                should_stop = False
            if should_stop:
                server.should_exit = True
            await asyncio.sleep(0.3)

    watcher = asyncio.create_task(monitor())
    try:
        await server.serve()
        if not server.started and not server.should_exit:
            raise RuntimeError("Uvicorn exited before readiness.")
    finally:
        watcher.cancel()


def main():
    import msvcrt

    os.chdir(ROOT)
    if os.getenv("APP_ENV", "development") not in {"development", "test"}:
        raise RuntimeError("Local launcher requires development or test mode.")
    DATA.mkdir(exist_ok=True)
    if "--background" in sys.argv:
        # Use file handles owned by the child even after PowerShell exits.
        with (DATA / "launcher.log").open("ab") as log:
            child = subprocess.Popen(
                [sys.executable, "-u", str(Path(__file__).resolve())],
                stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            print(child.pid)
        return
    if "--stop" in sys.argv:
        # Only the holder of this workspace lock may be asked to stop.
        with (DATA / "launch.lock").open("a+b") as lock:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                pass
            else:
                INSTANCE.unlink(missing_ok=True)
                STOP.unlink(missing_ok=True)
                return
        if INSTANCE.exists():
            STOP.write_text(INSTANCE.read_text())
            for _ in range(350):
                if not INSTANCE.exists():
                    return
                time.sleep(0.2)
            raise RuntimeError("Stop not acknowledged. Inspect local logs.")
        raise RuntimeError("Workspace is starting; retry Stop after its identity is published.")
    if ready():
        print("Nexora already running", ORIGIN)
        if "--open" in sys.argv:
            webbrowser.open(ORIGIN + "/login")
        return
    if "--check" in sys.argv:
        sys.exit(1)
    with (DATA / "launch.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if occupied(18080):
            raise RuntimeError("Port 18080 busy. Check existing workspace and readiness.")
        if not (DIST / "index.html").is_file():
            raise RuntimeError("Build the local frontend first.")
        # Publish identity before starting PostgreSQL so Stop can target this run.
        STOP.unlink(missing_ok=True)
        INSTANCE.write_text(RUN_ID)
        report("starting")
        try:
            start()
        except BaseException as exc:
            report("failed", error=safe_diagnostic(f"{type(exc).__name__}: {exc}"))
            raise
        finally:
            if INSTANCE.exists() and INSTANCE.read_text() == RUN_ID:
                INSTANCE.unlink()
            if STOP.exists() and STOP.read_text() == RUN_ID:
                STOP.unlink()


async def verify_existing(admin, port, identity):
    # The workspace lock is held. Require the authenticated server itself to
    # report the same data directory and postmaster identity before adoption.
    db = await asyncpg.connect(host="127.0.0.1", port=port, user="postgres",
                               database="postgres", password=admin, timeout=5)
    try:
        directory = await db.fetchval("SHOW data_directory")
        remote = await db.fetchval("SELECT pg_read_file('postmaster.pid')")
        if not Path(directory).samefile(CLUSTER) or remote.splitlines()[:4] != identity:
            raise RuntimeError("Existing database identity mismatch. No process stopped.")
    finally:
        await db.close()


def start():
    global DB_PORT
    pidfile = CLUSTER / "postmaster.pid"
    existing = None
    if pidfile.exists():
        # Never remove a server lock or adopt an existing process based on a PID.
        # pg_ctl status 3 means down. PostgreSQL checks stale locks on start.
        status = subprocess.run(
            [BIN / "pg_ctl.exe", "status", "-D", CLUSTER],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=10, check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if status.returncode == 0:
            lines = pidfile.read_text().splitlines()
            if (len(lines) < 8 or not Path(lines[1]).samefile(CLUSTER)
                    or lines[5] != "127.0.0.1" or lines[7].strip() != "ready"
                    or not lines[0].isdigit() or not lines[3].isdigit()):
                raise RuntimeError("Unverified local server. No process stopped.")
            existing = lines[:4]
        elif status.returncode != 3:
            raise RuntimeError("Cluster status uncertain. No process stopped.")
    DB_PORT = int(existing[3]) if existing else select_port(TEST)
    print(f"Local PostgreSQL endpoint 127.0.0.1:{DB_PORT}", flush=True)
    config = DATA / "credentials.json"
    if not config.exists():
        if (CLUSTER / "PG_VERSION").exists():
            raise RuntimeError("Missing credentials for existing cluster. Restore credentials.json.")
        with config.open("x") as file:
            json.dump([secrets.token_hex(32) for _ in range(3)], file)
    admin, runtime, key = json.loads(config.read_text())
    if not all(re.fullmatch("[0-9a-f]{64}", value) for value in (admin, runtime, key)):
        raise RuntimeError("Invalid local credentials format.")
    if not (CLUSTER / "PG_VERSION").exists():
        password_file = DATA / "init-password"
        password_file.write_text(admin)
        try:
            postgres("initdb", "-D", CLUSTER, "-U", "postgres", "-A", "scram-sha-256",
                     "--pwfile", password_file, "--no-locale", "-E", "UTF8")
        finally:
            password_file.unlink(missing_ok=True)
    owner = f"postgresql://postgres:{admin}@127.0.0.1:{DB_PORT}/postgres"
    login_url = f"postgresql://nexora_login:{login_password(runtime)}@127.0.0.1:{DB_PORT}/postgres"
    os.environ.update(
        APP_ENV="test" if TEST else "development",
        SUPABASE_URL=ORIGIN, SUPABASE_JWT_SECRET=key, SUPABASE_JWT_AUDIENCE="authenticated",
        CORS_ORIGINS=ORIGIN, JOBS_PROVIDER="disabled" if os.getenv("NEXORA_OFFLINE")=="1" else "remotive",
        DATABASE_URL=f"postgresql://nexora_app:{runtime}@127.0.0.1:{DB_PORT}/postgres",
    )
    from app.core.config import get_settings
    get_settings()
    report("postgresql")
    if existing:
        asyncio.run(verify_existing(admin, DB_PORT, existing))
        print("Rejoining verified local PostgreSQL cluster.", flush=True)
    else:
        postgres("pg_ctl", "start", "-D", CLUSTER, "-l", DATA / f"postgres-{RUN_ID}.log",
                 "-o", f"-h 127.0.0.1 -p {DB_PORT}", "-w", "-t", "40")
    started = pidfile.read_text().splitlines()[:4]
    if ((existing and started != existing) or len(started) != 4 or not Path(started[1]).samefile(CLUSTER)
            or started[3] != str(DB_PORT) or not started[0].isdigit()):
        raise RuntimeError("Cannot verify PostgreSQL startup identity. No process stopped.")
    try:
        report("database preparation")
        asyncio.run(prepare(owner, runtime))
        report("alembic")
        run_child([sys.executable, "-m", "alembic", "upgrade", "head"],
                  "alembic upgrade head", 180, env={**os.environ, "MIGRATION_DATABASE_URL": owner})
        if STOP.exists() and STOP.read_text() == RUN_ID:
            report("stopping")
            return
        report("loading FastAPI")
        app = build_app(login_url, key)
        report("starting Uvicorn")
        asyncio.run(serve(app))
    finally:
        if pidfile.exists() and pidfile.read_text().splitlines()[:4] == started:
            postgres("pg_ctl", "stop", "-D", CLUSTER, "-m", "fast", "-w")
        report("stopped")

if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(safe_diagnostic(str(exc)))
    except (OSError, ValueError, asyncpg.PostgresError, subprocess.SubprocessError) as exc:
        sys.exit(safe_diagnostic(f"{type(exc).__name__}: {exc}"))




