"""Authenticated persistent interview coaching API."""

import json
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter
from sqlalchemy import text

from app.ai.interview_intelligence.bank import BEHAVIORAL, CODING, HR, PROJECT, TECHNICAL
from app.ai.interview_intelligence.interview_service import _trend
from app.ai.interview_intelligence.workspace import (
    MODE_LABELS,
    assisted_evaluation,
    assisted_question,
    choose,
    evaluate,
    now,
    pool,
    summarize,
)
from app.ai.job_matching.career_match import calculate
from app.api.deps import CurrentUser
from app.api.v1.application_workflow import calendar
from app.api.v1.applications import _get_owned
from app.api.v1.jobs import owned, profile_for
from app.core.errors import AppError
from app.db.repositories.profile import ProfileRepository
from app.db.session import DbSession
from app.schemas.application_workflow import Event
from app.schemas.interviews import (
    AnalyticsOut,
    Answer,
    Create,
    OptionsOut,
    Recommendation,
    Schedule,
    ScheduleOut,
    SessionOut,
    SessionSummary,
    Transition,
)
from app.services.application_workflow import opportunity

router = APIRouter(prefix="/interviews", tags=["interview coach"])


async def one(db, sql, args):
    return (await db.execute(text(sql), args)).mappings().first()


async def get_owned(db, user, session_id, lock=False):
    row = await one(
        db,
        "SELECT * FROM interview_sessions WHERE student_id=:uid AND id=:id"
        + (" FOR UPDATE" if lock else ""),
        {"uid": UUID(user.id), "id": session_id},
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Interview session unavailable.")
    return row


async def turns(db, row):
    result = await db.execute(
        text(
            "SELECT id,ordinal,question,response,evaluation,created_at FROM interview_turns WHERE student_id=:uid AND session_id=:id ORDER BY ordinal"
        ),
        {"uid": row.student_id, "id": row.id},
    )
    return [dict(t) for t in result.mappings()]


def elapsed(row):
    return row.elapsed_seconds + (
        max(0, int((now() - row.active_since).total_seconds())) if row.active_since else 0
    )


def public_question(question):
    if not question:
        return None
    return {
        k: v for k, v in question.items() if k not in ("concepts", "misconceptions", "priority")
    }


async def present(db, row):
    history = await turns(db, row)
    detailed = row.config["feedback"] == "practice" or row.status in ("completed", "abandoned")
    return {
        "id": row.id,
        "status": row.status,
        "config": row.config,
        "context": row.context,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "revision": row.revision,
        "current_question": public_question(row.current_question),
        "draft": row.draft,
        "turns": [
            {
                **t,
                "question": public_question(t["question"]),
                "evaluation": t["evaluation"] if detailed else None,
            }
            for t in history
        ],
        "elapsed_seconds": elapsed(row),
        "remaining_questions": max(0, row.config["questions"] - len(history)),
        "report": row.report,
        "recommendations": row.recommendations,
    }


def require_revision(row, revision):
    if row.revision != revision:
        raise AppError(409, "STALE", "Interview changed. Reload before continuing.")


async def update(db, row, **values):
    allowed = {
        "status",
        "current_question",
        "draft",
        "elapsed_seconds",
        "active_since",
        "report",
        "recommendations",
    }
    assert set(values) <= allowed
    json_fields = {"current_question", "draft", "report", "recommendations"}
    arguments = {"uid": row.student_id, "id": row.id, "revision": row.revision}
    clauses = []
    for key, value in values.items():
        if key in json_fields:
            clauses.append(key + "=CAST(:" + key + " AS jsonb)")
            arguments[key] = json.dumps(value) if value is not None else None
        else:
            clauses.append(key + "=:" + key)
            arguments[key] = value
    result = await db.execute(
        text(
            "UPDATE interview_sessions SET "
            + ",".join(clauses)
            + ",revision=revision+1,updated_at=now() WHERE student_id=:uid AND id=:id AND revision=:revision RETURNING *"
        ),
        arguments,
    )
    new = result.mappings().first()
    if not new:
        raise AppError(409, "STALE", "Interview changed. Reload before continuing.")
    return new


async def complete(db, row, status="completed"):
    history = await turns(db, row)
    report = summarize(history)
    return await update(
        db,
        row,
        status=status,
        current_question=None,
        active_since=None,
        elapsed_seconds=elapsed(row),
        report=report,
        recommendations=report["recommendations"],
    )


@router.get("/options", response_model=OptionsOut)
async def options(user: CurrentUser):
    return {
        "modes": MODE_LABELS,
        "topics": list(TECHNICAL)
        + [t for t, _ in BEHAVIORAL + HR + PROJECT]
        + [item[0] for item in CODING],
    }


@router.get("", response_model=list[SessionSummary])
async def list_sessions(user: CurrentUser, db: DbSession):
    rows = (
        (
            await db.execute(
                text(
                    "SELECT id,status,config,created_at,updated_at,revision,report FROM interview_sessions WHERE student_id=:uid ORDER BY updated_at DESC"
                ),
                {"uid": UUID(user.id)},
            )
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


@router.get("/analytics", response_model=AnalyticsOut)
async def analytics(user: CurrentUser, db: DbSession):
    rows = (
        (
            await db.execute(
                text(
                    "SELECT status,config,report,created_at,recommendations FROM interview_sessions WHERE student_id=:uid ORDER BY created_at"
                ),
                {"uid": UUID(user.id)},
            )
        )
        .mappings()
        .all()
    )
    completed = [r for r in rows if r.status == "completed"]
    scored = [r for r in completed if r.report["average"] is not None]
    # All scored items use the same technical concept-coverage rubric.
    scores = [r.report["average"] for r in scored]
    topics = {}
    difficulty = {}
    modes = {}
    mode_scores = {}
    misconceptions = {}
    for row in completed:
        mode = row.config["mode"]
        modes[mode] = modes.get(mode, 0) + 1
        if row.report["average"] is not None:
            mode_scores.setdefault(mode, []).append(row.report["average"])
        for topic, item in row.report["topics"].items():
            target = topics.setdefault(topic, {"scores": [], "attempts": 0})
            target["scores"].extend(item["scores"])
            target["attempts"] += item["attempts"]
            for mistake in item["misconceptions"]:
                misconceptions[mistake] = misconceptions.get(mistake, 0) + 1
        for level, count in row.report["difficulty"].items():
            difficulty[level] = difficulty.get(level, 0) + count
    for entry in topics.values():
        entry["average"] = (
            round(sum(entry["scores"]) / len(entry["scores"]), 1) if entry["scores"] else None
        )
    return {
        "count": len(rows),
        "completed": len(completed),
        "incomplete": len(rows) - len(completed),
        "average": round(sum(scores) / len(scores), 1) if scores else None,
        "recent_scores": scores[-10:],
        "trend": _trend(scores[-10:]),
        "mode_performance": {
            mode: {
                "completed": count,
                "scored": len(mode_scores.get(mode, [])),
                "average": round(sum(mode_scores[mode]) / len(mode_scores[mode]), 1)
                if mode_scores.get(mode)
                else None,
            }
            for mode, count in modes.items()
        },
        "topics": topics,
        "difficulty": difficulty,
        "modes": modes,
        "misconceptions": misconceptions,
        "practice_last_7_days": sum(r.created_at >= now() - timedelta(days=7) for r in rows),
        "recommendations": [
            item for row in completed for item in row.recommendations if not item["done"]
        ][:40],
    }


@router.post("", response_model=SessionOut, status_code=201)
async def create(body: Create, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await ProfileRepository(db).get_or_create(uid, user.email)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,71))"), {"key": user.id}
    )
    existing = await one(
        db,
        "SELECT * FROM interview_sessions WHERE student_id=:uid AND request_id=:request",
        {"uid": uid, "request": body.request_id},
    )
    if existing:
        return await present(db, existing)
    count = await db.scalar(
        text(
            "SELECT count(*) FROM interview_sessions WHERE student_id=:uid AND created_at>now()-interval '1 hour'"
        ),
        {"uid": uid},
    )
    if count >= 30:
        raise AppError(429, "LIMIT", "Interview creation limit reached.")
    app = await _get_owned(db, uid, body.application_id) if body.application_id else None
    linked = await opportunity(db, app) if app else None
    job_id = body.job_id or (linked.id if linked else None)
    if linked and body.job_id and linked.id != body.job_id:
        raise AppError(422, "OPPORTUNITY", "The opportunity does not belong to this application.")
    job = await owned(db, user, job_id) if job_id else None
    if body.mode == "job" and not job:
        raise AppError(
            422, "OPPORTUNITY", "Select a reviewed opportunity for job-specific practice."
        )
    if job and job.archived:
        raise AppError(422, "OPPORTUNITY", "Restore this opportunity before practice.")
    if body.event_id:
        event = next((e for e in await calendar(user, db) if e["id"] == str(body.event_id)), None)
        if (
            not event
            or not app
            or event.get("application_id") != str(app.id)
            or event["status"] != "scheduled"
            or event["kind"]
            not in (
                "Assessment",
                "Technical interview",
                "HR interview",
                "Recruiter call",
                "Group discussion",
                "Interview",
            )
        ):
            raise AppError(404, "NOT_FOUND", "Linked employer interview unavailable.")
    profile = await profile_for(user, db)
    match = calculate(profile, job.job, job.revision) if job else None
    weak = (await analytics(user, db))["recommendations"]
    config = body.model_dump(mode="json")
    config["role"] = body.role or (
        job.job["title"] if job else next(iter(profile["preferences"].get("roles", [])), "")
    )
    config["job_id"] = str(job_id) if job_id else None
    questions = pool(config, profile, job.job if job else None, match, [r["topic"] for r in weak])
    if bool(body.retry_session_id) != bool(body.retry_question_id):
        raise AppError(422, "RETRY", "Choose both the prior session and question.")
    if body.retry_session_id and body.retry_question_id:
        prior = await get_owned(db, user, body.retry_session_id)
        if prior.status not in ("completed", "abandoned"):
            raise AppError(409, "RETRY", "Finish the prior interview before retrying a question.")
        previous_turn = next(
            (t for t in await turns(db, prior) if t["question"]["id"] == body.retry_question_id),
            None,
        )
        if not previous_turn:
            raise AppError(404, "NOT_FOUND", "Prior question unavailable.")
        old = previous_turn["question"]
        current_refs = {(f["id"], f["revision"]) for f in profile["facts"]}
        if any((ref["id"], ref["revision"]) not in current_refs for ref in old["evidence"]):
            raise AppError(409, "EVIDENCE", "Evidence changed. Start fresh preparation.")
        if old.get("requirements") and (
            prior.context.get("job_id") != config["job_id"]
            or not job
            or prior.context.get("job_revision") != job.revision
        ):
            raise AppError(
                409, "REQUIREMENTS", "Job requirements changed. Start fresh preparation."
            )
        questions = [old]
    if not questions:
        raise AppError(422, "TOPICS", "No questions match the selected mode and topics.")
    config["requested_questions"] = body.questions
    config["questions"] = min(body.questions, len(questions))
    context = {
        "job_id": str(job_id) if job_id else None,
        "job_revision": job.revision if job else None,
        "application_id": str(app.id) if app else None,
        "event_id": str(body.event_id) if body.event_id else None,
        "job_title": job.job["title"] if job else None,
        "company": job.job["company"] if job else None,
        "topics": list(dict.fromkeys(q["topic"] for q in questions)),
        "academic_branch": profile.get("branch"),
        "degree": profile.get("details", {}).get("degree"),
        "preparation_summary": "Topics reflect selected scope, reviewed job requirements, confirmed evidence and prior weak areas where available.",
        "evidence_count": sum(bool(q["evidence"]) for q in questions),
        "match_eligibility": match["eligibility"] if match else None,
        "match_compatibility": match["score"] if match else None,
        "skill_gaps": [g["name"] for g in match["gaps"] if g["group"] in ("required", "preferred")]
        if match
        else [],
    }
    session_id = uuid4()
    row = await one(
        db,
        """INSERT INTO interview_sessions(id,student_id,request_id,status,config,context,question_pool)
        VALUES(:id,:uid,:request,'draft',CAST(:config AS jsonb),CAST(:context AS jsonb),CAST(:pool AS jsonb)) RETURNING *""",
        {
            "id": session_id,
            "uid": uid,
            "request": body.request_id,
            "config": json.dumps(config),
            "context": json.dumps(context),
            "pool": json.dumps(questions),
        },
    )
    return await present(db, row)


@router.get("/{session_id}", response_model=SessionOut)
async def detail(session_id: UUID, user: CurrentUser, db: DbSession):
    return await present(db, await get_owned(db, user, session_id))


@router.post("/{session_id}/transition", response_model=SessionOut)
async def transition(session_id: UUID, body: Transition, user: CurrentUser, db: DbSession):
    row = await get_owned(db, user, session_id, True)
    require_revision(row, body.revision)
    if body.action == "start" and row.status == "draft":
        question = choose(row.question_pool, [], row.config["difficulty"])
        question = await assisted_question(row.student_id, question, row.config["assist"])
        row = await update(
            db, row, status="in_progress", current_question=question, active_since=now()
        )
    elif body.action == "pause" and row.status == "in_progress":
        row = await update(
            db, row, status="paused", elapsed_seconds=elapsed(row), active_since=None
        )
    elif body.action == "resume" and row.status == "paused":
        row = await update(db, row, status="in_progress", active_since=now())
    elif body.action == "complete" and row.status in ("in_progress", "paused"):
        row = await complete(db, row)
    elif (
        body.action == "abandon"
        and row.status in ("draft", "in_progress", "paused")
        and body.confirmed
    ):
        row = await complete(db, row, "abandoned")
    else:
        raise AppError(409, "STATE", "Interview transition is unavailable in the current state.")
    return await present(db, row)


def validate_answer(row, body):
    if (
        row.status != "in_progress"
        or not row.current_question
        or row.current_question["id"] != body.question_id
    ):
        raise AppError(409, "QUESTION", "Use the current active question.")
    require_revision(row, body.revision)
    if row.current_question["kind"] != "coding" and (body.code or body.language):
        raise AppError(422, "CODE", "Code is only available for coding questions.")
    if body.code and not body.language:
        raise AppError(422, "LANGUAGE", "Select a supported programming language.")


@router.put("/{session_id}/draft", response_model=SessionOut)
async def save_draft(session_id: UUID, body: Answer, user: CurrentUser, db: DbSession):
    row = await get_owned(db, user, session_id, True)
    validate_answer(row, body)
    row = await update(db, row, draft=body.model_dump(exclude={"revision"}))
    return await present(db, row)


@router.post("/{session_id}/answer", response_model=SessionOut)
async def answer(session_id: UUID, body: Answer, user: CurrentUser, db: DbSession):
    row = await get_owned(db, user, session_id, True)
    payload = body.model_dump(exclude={"revision"})
    history = await turns(db, row)
    previous = next((t for t in history if t["question"]["id"] == body.question_id), None)
    if previous:
        if previous["response"] == payload:
            return await present(db, row)
        raise AppError(409, "DUPLICATE", "An answer has already been recorded.")
    validate_answer(row, body)
    if elapsed(row) >= row.config["minutes"] * 60:
        row = await complete(db, row)
        return await present(db, row)
    question = row.current_question
    evaluation = evaluate(question, body.answer, body.skip, body.code, body.language)
    if not body.skip and body.answer.strip() and not evaluation["manual_review"]:
        evaluation = await assisted_evaluation(
            row.student_id, question, body.answer, evaluation, row.config["assist"]
        )
    args = {
        "id": uuid4(),
        "uid": row.student_id,
        "session": row.id,
        "ordinal": len(history) + 1,
        "qid": question["id"],
        "question": json.dumps(question),
        "response": json.dumps(payload),
        "evaluation": json.dumps(evaluation),
    }
    await db.execute(
        text("""INSERT INTO interview_turns(id,student_id,session_id,ordinal,question_id,question,response,evaluation)
        VALUES(:id,:uid,:session,:ordinal,:qid,CAST(:question AS jsonb),CAST(:response AS jsonb),CAST(:evaluation AS jsonb))"""),
        args,
    )
    history.append({"question": question, "response": payload, "evaluation": evaluation})
    next_question = (
        choose(row.question_pool, history, row.config["difficulty"])
        if len(history) < row.config["questions"]
        else None
    )
    if not next_question or elapsed(row) >= row.config["minutes"] * 60:
        report = summarize(history)
        row = await update(
            db,
            row,
            status="completed",
            current_question=None,
            draft={},
            active_since=None,
            elapsed_seconds=elapsed(row),
            report=report,
            recommendations=report["recommendations"],
        )
    else:
        next_question = await assisted_question(row.student_id, next_question, row.config["assist"])
        row = await update(db, row, current_question=next_question, draft={})
    return await present(db, row)


@router.put("/{session_id}/recommendations", response_model=SessionOut)
async def recommendation(session_id: UUID, body: Recommendation, user: CurrentUser, db: DbSession):
    row = await get_owned(db, user, session_id, True)
    require_revision(row, body.revision)
    if row.status != "completed" or not any(r["topic"] == body.topic for r in row.recommendations):
        raise AppError(404, "NOT_FOUND", "Recommendation unavailable.")
    values = [
        {**r, "done": body.done} if r["topic"] == body.topic else r for r in row.recommendations
    ]
    row = await update(db, row, recommendations=values)
    return await present(db, row)


@router.post("/{session_id}/schedule", response_model=ScheduleOut)
async def schedule(session_id: UUID, body: Schedule, user: CurrentUser, db: DbSession):
    row = await get_owned(db, user, session_id, True)
    require_revision(row, body.revision)
    if row.status in ("completed", "abandoned"):
        raise AppError(409, "STATE", "Schedule a new practice session instead.")
    try:
        event = Event(
            title="Nexora practice · " + (row.config["role"] or MODE_LABELS[row.config["mode"]]),
            kind="Mock interview",
            start=body.time,
            timezone=body.timezone,
            duration=row.config["minutes"],
        )
    except ValueError:
        raise AppError(422, "TIME", "Choose a valid date, time and timezone.") from None
    payload = {**event.model_dump(mode="json"), "practice_session_id": str(row.id)}
    # A stable event ID allows rescheduling without duplicate calendar events.
    args = {"id": row.id, "uid": row.student_id, "payload": json.dumps(payload)}
    result = await db.execute(
        text("""INSERT INTO career_calendar(id,student_id,payload) VALUES(:id,:uid,CAST(:payload AS jsonb))
        ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,updated_at=now()
        WHERE career_calendar.student_id=excluded.student_id AND career_calendar.payload->>'practice_session_id'=:session"""),
        {**args, "session": str(row.id)},
    )
    if not result.rowcount:
        raise AppError(409, "CONFLICT", "Calendar event unavailable.")
    return {"id": row.id, "practice_session_id": row.id}
