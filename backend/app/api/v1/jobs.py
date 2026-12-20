"""Opportunity workspace. Public feed has no student context."""

import json
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text

from app.ai.job_intelligence.jooble import JoobleIndiaProvider
from app.ai.job_intelligence.opportunities import Opening, extract, feed
from app.ai.job_intelligence.providers import JobProviderError
from app.ai.job_intelligence.requirements import (
    job_requirements,
    sign_review,
    update_requirement_ledger,
    verify_review,
)
from app.ai.job_matching.career_match import calculate, current, fingerprint
from app.api.deps import CurrentUser
from app.api.v1.applications import create_application
from app.api.v1.profile import get_career
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import DbSession
from app.schemas.applications import ApplicationCreate

router = APIRouter(prefix="/jobs", tags=["opportunities"])
india_provider = JoobleIndiaProvider()


@router.get("/india-search")
async def india_search(user: CurrentUser, q: str = Query("internship", max_length=100)):
    settings = get_settings()
    if not settings.jooble_india_enabled or not settings.jooble_india_api_key:
        raise AppError(503, "DISABLED", "Jooble India is awaiting an authorized India API key.")
    try:
        return await run_in_threadpool(
            india_provider.search, q, limit=20, key=settings.jooble_india_api_key
        )
    except JobProviderError as exc:
        raise AppError(503, "PROVIDER", str(exc)) from None


@router.get("/providers")
def providers():
    enabled = get_settings().jobs_provider == "remotive"
    return {
        "enabled": enabled,
        "india_enabled": bool(
            get_settings().jooble_india_enabled and get_settings().jooble_india_api_key
        ),
        "provider": "Remotive",
        "checked": feed.checked,
        "state": "Disabled"
        if not enabled
        else "Unavailable"
        if feed.error
        else "Cached"
        if feed.checked
        else "Not checked",
    }


@router.get("/public")
def public(q: str = Query("", max_length=100)):
    if not providers()["enabled"]:
        raise AppError(503, "DISABLED", "External jobs are disabled.")
    rows = feed.read()
    return [
        r
        for r in rows
        if q.casefold() in " ".join([r["company"], r["title"], r["description"]]).casefold()
    ]


async def profile_for(user, db):
    result = (await get_career(user, db)).model_dump(mode="json")
    result["facts"] = sorted(
        [f for f in result["facts"] if f["status"] == "confirmed"], key=lambda f: f["id"]
    )
    return result


def present(row, stamp):
    job = row["job"]
    now = datetime.now(UTC)
    state = "Availability unknown"
    if row["archived"]:
        state = "Archived"
    elif job.get("deadline") and job["deadline"] < now.date().isoformat():
        state = "Expired"
    elif job.get("retrieved"):
        state = (
            "Potentially stale"
            if now - datetime.fromisoformat(job["retrieved"]) > timedelta(hours=6)
            else "Listed at retrieval"
        )
    stale = bool(row["result"] and not current(row["result"], stamp, row["revision"]))
    return {
        **{
            k: row[k]
            for k in (
                "id",
                "saved",
                "archived",
                "application_id",
                "revision",
                "source",
                "job",
                "created_at",
            )
        },
        "state": state,
        "requirements": job.get("requirement_evidence")
        or job_requirements(job, row["id"], row["source"]),
        "stale": stale,
        "result": None if stale else row["result"],
    }


async def owned(db, user, job_id, lock=False):
    sql = "SELECT * FROM opportunities WHERE student_id=:uid AND id=:id"
    row = (
        (
            await db.execute(
                text(sql + " FOR UPDATE" if lock else sql), {"uid": UUID(user.id), "id": job_id}
            )
        )
        .mappings()
        .first()
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Opportunity unavailable.")
    return row


@router.get("")
async def jobs(user: CurrentUser, db: DbSession):
    stamp = fingerprint(await profile_for(user, db))
    rows = (
        await db.execute(
            text("SELECT * FROM opportunities WHERE student_id=:uid ORDER BY created_at DESC"),
            {"uid": UUID(user.id)},
        )
    ).mappings()
    return [present(row, stamp) for row in rows]


@router.post("/review-ai")
async def review_ai(body: Opening, user: CurrentUser):
    from app.services.ai_features import job_ai

    result, meta = await job_ai(UUID(user.id), body.description)
    local = extract(body.description)
    remote = (result or {}).get("fields", {})
    fields = {**local, **remote}
    for group in ("required", "preferred"):
        values = [*local.get(group, []), *remote.get(group, [])]
        if values:
            fields[group] = list({value.casefold(): value for value in reversed(values)}.values())[
                ::-1
            ][:80]
    citations = (result or {}).get("citations", [])
    return {
        "fields": fields,
        "citations": citations,
        "execution": meta,
        "receipt": sign_review(user.id, body.description, citations) if citations else None,
    }


@router.post("/review")
async def review(body: Opening, user: CurrentUser):
    return extract(body.description)


async def insert(db, user, job, source, key, citations=()):
    uid = UUID(user.id)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:uid,4))"), {"uid": user.id}
    )
    if (
        await db.scalar(
            text(
                "SELECT count(*) FROM opportunities WHERE student_id=:uid AND created_at>now()-interval '1 minute'"
            ),
            {"uid": uid},
        )
        >= 30
    ):
        raise AppError(429, "LIMIT", "Wait a minute before adding more jobs.")
    existing = (
        (
            await db.execute(
                text(
                    "SELECT id,job FROM opportunities WHERE student_id=:uid AND source=:source AND external_id=:key FOR UPDATE"
                ),
                {"uid": uid, "source": source, "key": key},
            )
        )
        .mappings()
        .first()
    )
    opportunity_id = existing["id"] if existing else uuid4()
    reviewed_job = update_requirement_ledger(
        job, opportunity_id, source, existing["job"] if existing else None, citations
    )
    params = {
        "uid": uid,
        "id": opportunity_id,
        "source": source,
        "key": key,
        "data": json.dumps(reviewed_job),
    }
    job_id = await db.scalar(
        text("""INSERT INTO opportunities(id,student_id,source,external_id,job)
    VALUES(:id,:uid,:source,:key,CAST(:data AS jsonb))
    ON CONFLICT(student_id,source,external_id) DO UPDATE SET archived=false,
    revision=opportunities.revision+CASE WHEN opportunities.job=excluded.job THEN 0 ELSE 1 END,
    job=excluded.job RETURNING id"""),
        params,
    )
    return {"id": job_id}


@router.post("/manual")
async def manual(body: Opening, user: CurrentUser, db: DbSession, key: UUID):
    citations = verify_review(body.review_receipt, user.id, body.description)
    return await insert(db, user, body.model_dump(mode="json"), "manual", str(key), citations)


@router.post("/import/{external_id}")
async def import_job(external_id: str, user: CurrentUser, db: DbSession):
    if not providers()["enabled"]:
        raise AppError(503, "DISABLED", "Provider disabled.")
    rows = await run_in_threadpool(feed.read)
    item = next((x for x in rows if x["external_id"] == external_id), None)
    if not item:
        raise AppError(404, "NOT_FOUND", "Listing is no longer in this feed.")
    return await insert(db, user, item, "Remotive", external_id)


@router.get("/{job_id}")
async def detail(job_id: UUID, user: CurrentUser, db: DbSession):
    row = await owned(db, user, job_id)
    return present(row, fingerprint(await profile_for(user, db)))


@router.get("/{job_id}/requirement-history")
async def requirement_history(job_id: UUID, user: CurrentUser, db: DbSession):
    row = await owned(db, user, job_id)
    job = row["job"]
    return (
        job.get("requirement_history")
        or job.get("requirement_evidence")
        or job_requirements(job, job_id, row["source"])
    )


@router.put("/{job_id}")
async def edit(job_id: UUID, body: Opening, revision: int, user: CurrentUser, db: DbSession):
    row = await owned(db, user, job_id, True)
    if row["source"] != "manual" or row["revision"] != revision:
        raise AppError(409, "STALE", "Only current manual records can be edited.")
    data = body.model_dump(mode="json")
    citations = verify_review(body.review_receipt, user.id, body.description)
    data = update_requirement_ledger(data, job_id, "manual", row["job"], citations)
    await db.execute(
        text(
            "UPDATE opportunities SET job=CAST(:data AS jsonb),revision=revision+1 WHERE id=:id AND student_id=:uid"
        ),
        {"data": json.dumps(data), "id": job_id, "uid": UUID(user.id)},
    )
    return {"id": job_id}


@router.post("/{job_id}/{action}")
async def action(
    job_id: UUID,
    action: Literal["save", "unsave", "archive", "restore", "match", "track"],
    user: CurrentUser,
    db: DbSession,
):
    row = await owned(db, user, job_id, True)
    params = {"id": job_id, "uid": UUID(user.id)}
    if action == "track":
        if row["application_id"]:
            raise AppError(409, "DUPLICATE", "Already tracked.")
        job = row["job"]
        app = await create_application(
            ApplicationCreate(
                company=job["company"],
                role=job["title"],
                posting_url=job.get("url"),
                deadline=job.get("deadline"),
                note="Interested only. Source: " + row["source"],
            ),
            user,
            db,
        )
        await db.execute(
            text(
                "UPDATE opportunities SET application_id=:app,snapshot=job WHERE id=:id AND student_id=:uid"
            ),
            {**params, "app": app.id},
        )
        return {"id": app.id}
    if action == "match":
        profile = await profile_for(user, db)
        if not current(row["result"], fingerprint(profile), row["revision"]):
            result = calculate(profile, row["job"], row["revision"])
            active = row["job"].get("requirement_evidence") or job_requirements(
                row["job"], job_id, row["source"]
            )
            result["requirement_references"] = [
                {"id": record["id"], "revision": record["revision"]} for record in active
            ]
            await db.execute(
                text(
                    "UPDATE opportunities SET result=CAST(:result AS jsonb) WHERE id=:id AND student_id=:uid"
                ),
                {**params, "result": json.dumps(result)},
            )
    else:
        await db.execute(
            text(
                """UPDATE opportunities SET saved=:saved,archived=:archived WHERE id=:id AND student_id=:uid"""
            ),
            {
                **params,
                "saved": action == "save" if action in {"save", "unsave"} else row["saved"],
                "archived": action == "archive"
                if action in {"archive", "restore"}
                else row["archived"],
            },
        )
    return {"id": job_id}
