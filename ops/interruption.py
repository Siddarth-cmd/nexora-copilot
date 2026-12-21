"""Isolated Compose test. Interrupt the QA API during a blocked document write."""

import json
import subprocess
import time
import uuid

import httpx
from probe import API, DC, headers, sql
from recovery import wait_ready


def exercise():
    wait_ready()
    assert sql("select current_database()") == "postgres"
    owner, peer = uuid.uuid4(), uuid.uuid4()
    for uid in (owner, peer):
        sql(f"insert into auth.users(id,email) values ('{uid}','{uid}@example.test')")
    with httpx.Client(
        base_url=API, headers=headers(owner), trust_env=False, timeout=20
    ) as c:
        c.get("/profile/me").raise_for_status()
        c.get("/profile/me", headers=headers(peer)).raise_for_status()
        payload = {"kind": "resume", "request_id": str(uuid.uuid4())}

        def post(body):
            return c.post("/documents", json=body).raise_for_status().json()

        first = post(payload)
        path = "/tasks/" + first["id"]
        for _ in range(40):
            if c.get(path).json()["status"] == "succeeded":
                break
            time.sleep(0.2)
        assert c.get(path).json()["status"] == "succeeded"
        assert post(payload)["id"] == first["id"]
        doc = "/documents/" + first["resource"]["id"]
        assert c.get(doc, headers=headers(peer)).status_code == 404
        assert c.get(path, headers=headers(peer)).status_code == 404
        proc = subprocess.Popen(
            DC
            + [
                "exec",
                "-T",
                "db",
                "psql",
                "-XAtq",
                "-U",
                "postgres",
                "-v",
                "ON_ERROR_STOP=1",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            proc.stdin.write(
                "begin; set local idle_in_transaction_session_timeout='60s'; lock studio_versions in share mode; select 1;\n"
            )
            proc.stdin.flush()
            assert proc.stdout.readline().strip() == "1"
            task = post({"kind": "resume", "request_id": str(uuid.uuid4())})
            assert (
                int(
                    sql(
                        "select count(*) from pg_stat_activity where usename='nexora_app' and wait_event_type='Lock' and query ilike '%insert into studio_versions%'"
                    )
                )
                == 1
            )
            subprocess.run(DC + ["kill", "-s", "SIGKILL", "api"], check=True)
        finally:
            proc.communicate("rollback;\n", timeout=10)
            subprocess.run(DC + ["start", "api"], check=True)
        wait_ready()
        state = c.get("/tasks/" + task["id"]).raise_for_status().json()
        assert state["status"] == "failed" and "TASK_INTERRUPTED" in str(state)
        target = uuid.UUID(task["resource"]["id"])
        assert (
            sql(f"select count(*) from studio_versions where document_id='{target}'")
            == "0"
        )
        assert post(payload)["id"] == first["id"]
        assert c.get(doc).is_success
        assert (
            sql(f"select count(*) from studio_versions where student_id='{owner}'")
            == "1"
        )
        print(
            json.dumps(
                {
                    "interrupted": "TASK_INTERRUPTED",
                    "partial_versions": 0,
                    "duplicate_versions": 0,
                    "peer_denied": True,
                }
            ),
            flush=True,
        )
        # Delete only the two fresh synthetic identities in this isolated test.
        sql(f"delete from auth.users where id in ('{owner}','{peer}')")
        for table in ["studio_documents", "studio_versions", "tasks"]:
            assert (
                sql(f"select count(*) from {table} where student_id='{owner}'") == "0"
            )
        print("Synthetic account cascade passed")


if __name__ == "__main__":
    exercise()
