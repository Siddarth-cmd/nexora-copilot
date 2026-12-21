"""Synthetic Compose only. No production URLs, user tokens or external AI."""

import asyncio
import json
import math
import os
import statistics
import subprocess
import sys
import time
import uuid
from collections import Counter

import httpx
import jwt

ORIGIN = "http://127.0.0.1:18081"
API = ORIGIN + "/api/v1"
KEY = os.environ["NEXORA_QA_SIGNING_KEY"]
assert len(KEY) >= 32
DC = ["docker", "compose", "--env-file", ".env.example"]


def sql(statement):
    return subprocess.check_output(
        DC
        + [
            "exec",
            "-T",
            "db",
            "psql",
            "-XAtq",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-c",
            statement,
        ],
        text=True,
    ).strip()


def headers(uid, ttl=3600):
    claims = {
        "iss": ORIGIN + "/auth/v1",
        "sub": str(uid),
        "aud": "authenticated",
        "exp": int(time.time()) + ttl,
        "email": f"{uid}@example.test",
    }
    return {"Authorization": "Bearer " + jwt.encode(claims, KEY, algorithm="HS256")}


async def main(levels):
    async with httpx.AsyncClient(base_url=API, trust_env=False, timeout=45) as c:
        ready = (await c.get("/ready")).json()
        assert (
            ready.get("auth") == "symmetric"
            and ready["jobs"] == "mock"
            and ready["ai"] == "disabled"
        )
        users = [uuid.uuid4() for _ in range(max(2, *levels))]
        sql(
            "INSERT INTO auth.users(id,email) VALUES "
            + ",".join(f"('{u}','{u}@example.test')" for u in users)
        )
        auth = [headers(u) for u in users]
        assert (
            await c.get("/profile/me", headers=headers(users[0], -5))
        ).status_code == 401
        assert (await c.get("/profile/me")).status_code == 401
        for h in auth:
            (await c.get("/profile/me", headers=h)).raise_for_status()
        conv = (
            (await c.post("/copilot/conversations", headers=auth[0], json={}))
            .raise_for_status()
            .json()["id"]
        )
        assert (
            await c.get("/copilot/conversations/" + conv, headers=auth[1])
        ).status_code == 404
        assert (
            await c.delete("/copilot/conversations/" + conv, headers=auth[1])
        ).status_code == 404
        assert (
            await c.delete("/copilot/conversations/" + conv, headers=auth[0])
        ).is_success
        assert (
            await c.get("/copilot/conversations/" + conv, headers=auth[0])
        ).status_code == 404
        print(
            "Expired, anonymous, cross-account read/delete and owner conversation deletion passed",
            flush=True,
        )
        for n in levels:
            samples = {}
            status = Counter()

            async def hit(i, name, path, data=None, status=status, samples=samples):
                start = time.perf_counter()
                try:
                    r = await c.request(
                        "POST" if data is not None else "GET",
                        path,
                        headers=auth[i],
                        json=data,
                    )
                    category = str(r.status_code)
                    if category == "503" and "x-request-id" not in r.headers:
                        category = "503_before_app"
                    status[category] += 1
                    return r.json() if r.is_success else {}
                except (httpx.HTTPError, ValueError):
                    status["transport"] += 1
                    return {}
                finally:
                    samples.setdefault(name, []).append(
                        round((time.perf_counter() - start) * 1000, 2)
                    )

            async def journey(i, hit=hit, status=status):
                for label, path in [
                    ("jwt_preferences", "/ai/preferences"),
                    ("dashboard", "/career/analytics"),
                    ("profile", "/profile/me"),
                    ("discovery", "/jobs"),
                    ("tracker", "/applications"),
                    ("calendar", "/career/calendar"),
                ]:
                    await hit(i, label, path)
                task = await hit(
                    i,
                    "resume_queue",
                    "/documents",
                    {"kind": "resume", "request_id": str(uuid.uuid4())},
                )
                chat = await hit(i, "conversation", "/copilot/conversations", {})
                if chat:
                    await hit(
                        i,
                        "local_guidance_queue",
                        "/copilot/conversations/" + chat["id"] + "/messages",
                        {
                            "request_id": str(uuid.uuid4()),
                            "text": "How do I prepare?",
                            "assist": False,
                        },
                    )
                if task and task.get("resource"):
                    for _ in range(20):
                        await asyncio.sleep(0.25)
                        result = await hit(i, "task_status", "/tasks/" + task["id"])
                        if not result:
                            return
                        if result["status"] == "succeeded":
                            await hit(
                                i, "resume_read", "/documents/" + task["resource"]["id"]
                            )
                            return
                        if result["status"] not in {"queued", "running", "pending"}:
                            break
                    status["incomplete"] += 1

            start = time.perf_counter()
            await asyncio.gather(*(journey(i) for i in range(n)))
            seconds = time.perf_counter() - start
            count = sum(status.values())
            errors = sum(v for k, v in status.items() if not k.startswith("2"))

            def distribution(values):
                return {
                    "median": statistics.median(values),
                    "p99": sorted(values)[math.ceil(.99 * len(values))-1],
                    "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
                }

            print(
                json.dumps(
                    {
                        "users": n,
                        "seconds": round(seconds, 2),
                        "rps": round(count / seconds, 2),
                        "status": status,
                        "error_rate": errors / count,
                        "aggregate_ms": distribution([v for group in samples.values() for v in group]),
                        "ms": {k: distribution(v) for k, v in samples.items()},
                        "db_connections": int(
                            sql(
                                "select count(*) from pg_stat_activity where datname=current_database()"
                            )
                        ),
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    asyncio.run(main([int(n) for n in sys.argv[1:]] or [10, 25, 50, 100]))
