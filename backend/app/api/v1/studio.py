"""Authenticated document preparation, version review and export."""

import json
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from app.ai.resume_tailoring.studio import (
    Draft,
    alternatives,
    build,
    digest,
    revise,
    validate,
)
from app.api.deps import CurrentUser
from app.api.v1.jobs import owned
from app.api.v1.profile import get_workspace
from app.core.errors import AppError
from app.db.repositories.student_data import TaskRepository
from app.db.session import DbSession, get_sessionmaker, set_rls_identity
from app.schemas.student_data import task_out
from app.services.ai_features import eligible, rewrite
from app.services.ai_gateway import metadata, sanitize
from app.services.studio_render import render

router = APIRouter(prefix="/documents", tags=["studio"])


class Generate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["resume", "letter"]
    job_id: UUID | None = None
    request_id: UUID
    gemini: bool = False
    tone: Literal["Professional", "Concise", "Formal", "Enthusiastic"] = "Professional"
    length: Literal["Short", "Standard", "Extended"] = "Standard"


async def one(db, sql, params):
    return (await db.execute(text(sql), params)).mappings().first()


async def material(db, user, kind, job_id, options):
    view = await get_workspace(user, db)
    job = await owned(db, user, job_id) if job_id else None
    try:
        content = build(
            view.profile.model_dump(mode="json"),
            [f.model_dump(mode="json") for f in view.facts],
            job,
            kind,
            options.get("tone", "Professional"),
            options.get("length", "Standard"),
        )
    except ValueError as exc:
        raise AppError(422, "SIZE", "Shorten your profile before generation.") from exc
    content["context"] = [
        sanitize(str(v))[:350]
        for v in ([job.job["title"], job.job["company"], job.job["description"]] if job else [])
        + list(view.profile.preferences.roles[:3])
    ]
    return content, job


async def append(db, uid, doc, number, content):
    args = {
        "uid": uid,
        "doc": doc,
        "num": number,
        "payload": json.dumps(content),
        "digest": digest(content),
    }
    await db.execute(
        text("""INSERT INTO studio_versions(student_id,document_id,number,content,digest)
        VALUES(:uid,:doc,:num,CAST(:payload AS jsonb),:digest)"""),
        args,
    )
    result = await db.execute(
        text(
            "UPDATE studio_documents SET head=:num WHERE student_id=:uid AND id=:doc AND head=:num-1"
        ),
        args,
    )
    if result.rowcount != 1:
        raise AppError(409, "STALE", "Reload this document.")


async def worker(uid, task_id, doc, content, ai):
    async with get_sessionmaker()() as db:
        repo = TaskRepository(db)
        async with db.begin():
            await set_rls_identity(db, str(uid))
            if not await repo.start(uid, task_id):
                return
        try:
            meta = metadata()
            if ai:
                proposals, meta = await rewrite(uid, content)
                for block in content["blocks"]:
                    if block["key"] in proposals:
                        block["text"] = proposals[block["key"]]
                content["mode"] = meta["actual"]
                content["model"] = meta["model"]
                content["note"] = meta["reason"] or ""
            content["execution"] = meta
            async with db.begin():
                await set_rls_identity(db, str(uid))
                if not await repo.succeed(uid, task_id):
                    return
                await append(db, uid, doc, 1, content)
        except Exception:  # noqa: BLE001
            async with db.begin():
                await set_rls_identity(db, str(uid))
                await repo.fail(uid, task_id, error_code="STUDIO_FAILED", retryable=False)


@router.post("", status_code=202)
async def generate(body: Generate, user: CurrentUser, db: DbSession, background: BackgroundTasks):
    if body.kind == "letter" and not body.job_id:
        raise AppError(422, "JOB", "Select an opportunity for your letter.")
    uid = UUID(user.id)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,5))"), {"key": user.id}
    )
    old = await one(
        db,
        "SELECT id FROM studio_documents WHERE student_id=:uid AND request_id=:key",
        {"uid": uid, "key": body.request_id},
    )
    repo = TaskRepository(db)
    if old:
        tid = await db.scalar(
            text(
                "SELECT id FROM tasks WHERE student_id=:uid AND resource_id=:id AND kind='document_generation'"
            ),
            {"uid": uid, "id": old.id},
        )
        return task_out(await repo.get(uid, tid))
    if (
        await repo.count_since(
            uid,
            kind="document_generation",
            trigger=None,
            since=datetime.now(UTC) - timedelta(hours=1),
        )
        >= 30
        or await repo.count_live_for_student(uid, kind="document_generation") >= 2
    ):
        raise AppError(429, "LIMIT", "Generation limit reached. Retry later.")
    content, job = await material(db, user, body.kind, body.job_id, body.model_dump())
    doc = uuid4()
    title = (
        ("Resume" if body.kind == "resume" else "Cover letter")
        + " - "
        + (job.job["title"] + " at " + job.job["company"] if job else "General")
    )
    await db.execute(
        text("""INSERT INTO studio_documents(id,student_id,request_id,kind,job_id,title)
        VALUES(:id,:uid,:key,:kind,:job,:title)"""),
        {
            "id": doc,
            "uid": uid,
            "key": body.request_id,
            "kind": body.kind,
            "job": body.job_id,
            "title": title,
        },
    )
    task = await repo.create(
        uid,
        kind="document_generation",
        resource_type="document",
        resource_id=doc,
        timeout_seconds=60,
    )
    background.add_task(worker, uid, task.id, doc, content, body.gemini)
    return task_out(task)


@router.get("")
async def library(user: CurrentUser, db: DbSession):
    return (
        (
            await db.execute(
                text(
                    "SELECT id,title,head,kind,created_at,job_id,archived FROM studio_documents WHERE student_id=:uid AND head>0 ORDER BY created_at DESC"
                ),
                {"uid": UUID(user.id)},
            )
        )
        .mappings()
        .all()
    )


async def load(db, user, doc, version=None, lock=False):
    args = {"uid": UUID(user.id), "doc": doc}
    row = await one(
        db,
        "SELECT * FROM studio_documents WHERE student_id=:uid AND id=:doc AND head>0"
        + (" FOR UPDATE" if lock else ""),
        args,
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Document unavailable.")
    if lock and (version != row.head or row.archived):
        raise AppError(409, "STALE", "Use the current active version.")
    args["num"] = version or row.head
    item = await one(
        db,
        """SELECT v.*,r.report,r.approved_at,r.application_id FROM studio_versions v
      LEFT JOIN studio_reviews r USING(student_id,document_id,number,digest)
      WHERE student_id=:uid AND document_id=:doc AND number=:num""",
        args,
    )
    if not item:
        raise AppError(404, "NOT_FOUND", "Version unavailable.")
    return row, item, args


@router.get("/{doc}")
async def detail(doc: UUID, user: CurrentUser, db: DbSession, version: int | None = None):
    row, item, args = await load(db, user, doc, version)
    fresh, job = await material(db, user, row.kind, row.job_id, item.content)
    report = validate(item.content, fresh)
    history = (
        (
            await db.execute(
                text("""SELECT v.number,v.created_at,r.approved_at,r.application_id FROM studio_versions v
    LEFT JOIN studio_reviews r USING(student_id,document_id,number,digest)
    WHERE student_id=:uid AND document_id=:doc ORDER BY number DESC"""),
                args,
            )
        )
        .mappings()
        .all()
    )
    return {
        **dict(item),
        "head": row.head,
        "title": row.title,
        "history": history,
        "findings": report,
        "approved": bool(
            item.approved_at
            and not report["errors"]
            and row.head == item.number
            and not row.archived
        ),
        "archived": row.archived,
        "tracker": job.application_id if job else None,
    }


@router.put("/{doc}")
async def save(doc: UUID, body: Draft, user: CurrentUser, db: DbSession):
    row, item, args = await load(db, user, doc, body.version, True)
    try:
        fresh = (
            (await material(db, user, row.kind, row.job_id, item.content))[0]
            if body.additions
            else None
        )
        content = revise(item.content, body, fresh)
    except ValueError as exc:
        raise AppError(422, "INVALID", "Check selected sections.") from exc
    if digest(content) != item.digest:
        await append(db, args["uid"], doc, row.head + 1, content)
    return {"saved": True}


@router.post("/{doc}/{action}")
async def review(
    doc: UUID,
    action: Literal["restore", "validate", "approve", "attach", "archive", "unarchive"],
    version: int,
    user: CurrentUser,
    db: DbSession,
    previous: int | None = None,
):
    if action in {"archive", "unarchive"}:
        row, _, args = await load(db, user, doc, version)
        if row.head != version:
            raise AppError(409, "STALE", "Archive only the latest document.")
        await db.execute(
            text(
                "UPDATE studio_documents SET archived=:value WHERE id=:doc AND student_id=:uid AND head=:num"
            ),
            {**args, "value": action == "archive"},
        )
        return {"ok": True}
    attached_application = None
    if action == "attach":
        from app.api.v1.applications import _get_owned

        preliminary, _, _ = await load(db, user, doc, version)
        opportunity = await owned(db, user, preliminary.job_id) if preliminary.job_id else None
        if not opportunity or not opportunity.application_id:
            raise AppError(409, "TRACKER", "Approve and track this opportunity first.")
        # Match package approval's lock ordering: application before document.
        attached_application = await _get_owned(
            db, UUID(user.id), opportunity.application_id, lock=True
        )
    row, item, args = await load(db, user, doc, version, True)
    if action == "restore":
        if not previous or previous >= version:
            raise AppError(422, "VERSION", "Choose an earlier version.")
        _, prior, _ = await load(db, user, doc, previous)
        await append(db, args["uid"], doc, version + 1, prior.content)
        return {"restored": previous}
    fresh, job = await material(db, user, row.kind, row.job_id, item.content)
    report = validate(item.content, fresh)
    if action == "validate":
        await db.execute(
            text("""INSERT INTO studio_reviews(student_id,document_id,number,digest,report)
          VALUES(:uid,:doc,:num,:hash,CAST(:report AS jsonb)) ON CONFLICT(student_id,document_id,number)
          DO UPDATE SET report=excluded.report,approved_at=NULL"""),
            {**args, "hash": item.digest, "report": json.dumps(report)},
        )
        return report
    if report["errors"] or report != item.report or item.digest != digest(item.content):
        raise AppError(409, "VALIDATION", "Validate this version against current evidence first.")
    if action == "approve":
        await db.execute(
            text(
                "UPDATE studio_reviews SET approved_at=now() WHERE student_id=:uid AND document_id=:doc AND number=:num"
            ),
            args,
        )
    else:
        if not item.approved_at or not job or not job.application_id:
            raise AppError(409, "TRACKER", "Approve and track this opportunity first.")
        await db.execute(
            text(
                "UPDATE studio_reviews SET application_id=:app WHERE student_id=:uid AND document_id=:doc AND number=:num"
            ),
            {**args, "app": job.application_id},
        )
        from app.api.v1.application_workflow import set_attachment
        from app.services.application_workflow import state

        if attached_application is None or attached_application.id != job.application_id:
            raise AppError(409, "TRACKER", "Application changed. Reload this document.")
        await set_attachment(
            db,
            attached_application,
            state(attached_application),
            row.kind,
            {"id": str(doc), "version": version},
        )
    return {"ok": True}


@router.get("/{doc}/preview.pdf")
async def preview_pdf(doc: UUID, version: int, user: CurrentUser, db: DbSession):
    row, item, _ = await load(db, user, doc, version)
    fresh, _ = await material(db, user, row.kind, row.job_id, item.content)
    if validate(item.content, fresh)["errors"]:
        raise AppError(409, "EVIDENCE", "Resolve evidence warnings before rendering the preview.")
    try:
        data = await run_in_threadpool(render, item.content, "pdf")
    except ValueError as exc:
        raise AppError(422, "RENDER", "Shorten long entries before rendering.") from exc
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{doc}/export/{fmt}")
async def export(
    doc: UUID, fmt: Literal["pdf", "docx"], version: int, user: CurrentUser, db: DbSession
):
    row, item, _ = await load(db, user, doc, version, True)
    fresh, _ = await material(db, user, row.kind, row.job_id, item.content)
    report = validate(item.content, fresh)
    if (
        not item.approved_at
        or report["errors"]
        or report != item.report
        or digest(item.content) != item.digest
    ):
        raise AppError(409, "APPROVAL", "Approve the current supported version before export.")
    try:
        data = await run_in_threadpool(render, item.content, fmt)
    except ValueError as exc:
        raise AppError(422, "RENDER", "Shorten long entries before exporting.") from exc
    mime = (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return Response(
        content=data,
        media_type=mime,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="Nexora-{row.kind}-v{version}.{fmt}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


class Regeneration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    key: str
    gemini: bool = False


@router.post("/{doc}/sections/regenerate")
async def regenerate(doc: UUID, body: Regeneration, user: CurrentUser, db: DbSession):
    row, item, args = await load(db, user, doc, body.version)
    if row.head != body.version or row.archived:
        raise AppError(409, "STALE", "Reload the latest version.")
    block = next((b for b in item.content["blocks"] if b["key"] == body.key and b["visible"]), None)
    if not block or not eligible(block, row.kind == "letter"):
        raise AppError(422, "SCOPE", "Select a visible narrative.")
    fresh, _ = await material(db, user, row.kind, row.job_id, item.content)
    if validate(item.content, fresh)["errors"]:
        raise AppError(409, "STALE", "Resolve evidence issues first.")
    suggestions, meta = (
        await rewrite(args["uid"], item.content, body.key) if body.gemini else ({}, metadata())
    )
    choices = [s for s in [*alternatives(block), block["original"]] if s != block["text"]]
    value = suggestions.get(body.key) or (choices[0] if choices else None)
    check = await one(
        db, "SELECT head,archived FROM studio_documents WHERE id=:doc AND student_id=:uid", args
    )
    if check.head != row.head or check.archived:
        raise AppError(409, "STALE", "Document changed. Reload.")
    return {
        "version": row.head,
        "key": body.key,
        "previous": block["text"],
        "suggestion": value,
        "execution": meta,
        "evidence": block["ref"],
    }
