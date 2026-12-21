"""Rehearse only against the local Compose fixture. Leave restored data for inspection."""

import json
import subprocess
import time
import uuid

import httpx
from probe import API, DC, headers, sql


def db(*args):
    return subprocess.check_output(DC + ["exec", "-T", "db", *args], text=True).strip()


def wait_ready():
    for _ in range(60):
        try:
            r = httpx.get(API + "/ready", trust_env=False, timeout=2)
            if r.is_success:
                assert r.json()["auth"] == "symmetric" and r.json()["jobs"] == "mock"
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise RuntimeError("QA readiness timed out")


if __name__ == "__main__":
    wait_ready()
    name = "qa_restore_" + uuid.uuid4().hex
    archive = "/tmp/" + name + ".dump"
    uid = uuid.UUID(sql("SELECT id FROM auth.users LIMIT 1"))
    check = """SELECT version_num, (SELECT count(*) FROM auth.users),
        (SELECT count(*) FROM pg_constraint WHERE contype='f' AND convalidated)
        FROM alembic_version"""
    before = sql(check)
    assert before.startswith("0017|")
    start = time.monotonic()
    db("pg_dump", "-Fc", "-U", "postgres", "-f", archive, "postgres")
    dumped = time.monotonic()
    db("createdb", "-U", "postgres", name)
    db("pg_restore", "--exit-on-error", "-U", "postgres", "-d", name, archive)
    restored = time.monotonic()
    assert db("psql", "-XAtq", "-U", "postgres", "-d", name, "-c", check) == before
    code = """
import os,sys
os.environ["DATABASE_URL"]=os.environ["DATABASE_URL"].rsplit("/",1)[0]+"/"+sys.argv[1]
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as c:
    h={"Authorization":sys.stdin.read().strip()}
    assert c.get("/api/v1/ready").status_code==200
    assert c.get("/api/v1/profile/me",headers=h).status_code==200
    r=c.post("/api/v1/copilot/conversations",headers=h,json={})
    r.raise_for_status()
    assert c.get("/api/v1/copilot/conversations/"+r.json()["id"],headers=h).status_code==200
"""
    subprocess.run(
        DC + ["exec", "-T", "api", "python", "-c", code, name],
        input=headers(uid)["Authorization"],
        text=True,
        check=True,
    )
    restart = time.monotonic()
    subprocess.run(DC + ["restart", "api"], check=True)
    wait_ready()
    assert (
        httpx.get(
            API + "/profile/me", headers=headers(uid), trust_env=False
        ).status_code
        == 200
    )
    print(
        json.dumps(
            {
                "snapshot": before,
                "dump_s": dumped - start,
                "restore_s": restored - dumped,
                "restart_s": time.monotonic() - restart,
                "restored_read_write": True,
            }
        )
    )
