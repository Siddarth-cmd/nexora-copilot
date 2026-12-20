"""Persistent contextual conversations and career learning management."""

import json
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Query
from sqlalchemy import text

from app.api.deps import CurrentUser
from app.api.v1 import application_workflow, interviews, jobs, profile, studio
from app.api.v1.applications import _get_owned
from app.core.errors import AppError
from app.db.repositories.profile import ProfileRepository
from app.db.session import DbSession, get_sessionmaker, set_rls_identity
from app.schemas.copilot import (
    ActivityUpdate,
    Context,
    ConversationCreate,
    ConversationOut,
    ConversationPatch,
    GoalUpdate,
    MessageCreate,
    MessageOut,
    ProposalCreate,
    ProposalOut,
    RoadmapOut,
    RoadmapPreview,
    RoadmapUpdate,
)
from app.services.ai_gateway import metadata, sanitize
from app.services.career_plan import (
    INTENTS,
    RESOURCES,
    ROLES,
    TRANSITIONS,
    norm,
)
from app.services.copilot_actions import (
    ACTIONS,
    choose_focus,
    confirm,
    preview,
    proposal_owned,
    snapshot_plan,
)
from app.services.copilot_context import collect, goal_for, one, owned_plan, respond, rows
from app.services.copilot_conversation import contextual_intent, converse

router = APIRouter(tags=["career copilot"])


async def owned_conversation(db, uid, id, lock=False):
    row = await one(
        db,
        "SELECT * FROM copilot_conversations WHERE student_id=:uid AND id=:id AND deleted_at IS NULL"
        + (" FOR UPDATE" if lock else ""),
        {"uid": uid, "id": id},
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Conversation unavailable.")
    return row


async def message_owned(db, uid, conversation, id, lock=False):
    row = await one(
        db,
        "SELECT * FROM copilot_messages WHERE student_id=:uid AND conversation_id=:conversation AND id=:id"
        + (" FOR UPDATE" if lock else ""),
        {"uid": uid, "conversation": conversation, "id": id},
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Message unavailable.")
    return row


async def validate_context(user, db, context):
    await collect(user, db, context, "general")


@router.get("/copilot/options")
async def options(user: CurrentUser):
    return {"intents": INTENTS, "actions": ACTIONS, "roles": list(ROLES), "resources": RESOURCES}


@router.get("/copilot/conversations", response_model=list[ConversationOut])
async def conversations(
    user: CurrentUser,
    db: DbSession,
    q: str = Query("", max_length=120),
    archived: bool = False,
    offset: int = Query(0, ge=0, le=10000),
):
    data = await rows(
        db,
        """SELECT * FROM copilot_conversations WHERE student_id=:uid AND deleted_at IS NULL AND archived=:archived
        AND (title ILIKE :q OR EXISTS(SELECT 1 FROM copilot_messages m WHERE m.student_id=copilot_conversations.student_id
        AND m.conversation_id=copilot_conversations.id AND m.content ILIKE :q))
        ORDER BY updated_at DESC LIMIT 50 OFFSET :offset""",
        {"uid": UUID(user.id), "archived": archived, "q": "%" + q + "%", "offset": offset},
    )
    return data


@router.post("/copilot/conversations", response_model=ConversationOut, status_code=201)
async def create_conversation(body: ConversationCreate, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await ProfileRepository(db).get_or_create(uid, user.email)
    await validate_context(user, db, body.context)
    row = await one(
        db,
        "INSERT INTO copilot_conversations(id,student_id,title,context) VALUES(:id,:uid,:title,CAST(:context AS jsonb)) RETURNING *",
        {"id": uuid4(), "uid": uid, "title": body.title, "context": body.context.model_dump_json()},
    )
    return dict(row)


@router.patch("/copilot/conversations/{id}", response_model=ConversationOut)
async def patch_conversation(id: UUID, body: ConversationPatch, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    row = await owned_conversation(db, uid, id, True)
    if body.context:
        await validate_context(user, db, body.context)
    row = await one(
        db,
        "UPDATE copilot_conversations SET title=:title,context=CAST(:context AS jsonb),archived=:archived,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
        {
            "uid": uid,
            "id": id,
            "title": body.title or row.title,
            "context": body.context.model_dump_json() if body.context else json.dumps(row.context),
            "archived": row.archived if body.archived is None else body.archived,
        },
    )
    return dict(row)


@router.delete("/copilot/conversations/{id}")
async def delete_conversation(id: UUID, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await owned_conversation(db, uid, id, True)
    # Retain a minimal ownership tombstone; content and context are cleared.
    await db.execute(
        text(
            "UPDATE copilot_conversations SET title='Deleted conversation',context='{}',archived=true,deleted_at=now(),updated_at=now() WHERE student_id=:uid AND id=:id"
        ),
        {"uid": uid, "id": id},
    )
    await db.execute(
        text(
            "UPDATE copilot_messages SET content='',context='{}',result='{}',status='deleted',attempt=NULL,updated_at=now() WHERE student_id=:uid AND conversation_id=:id"
        ),
        {"uid": uid, "id": id},
    )
    await db.execute(
        text(
            "UPDATE copilot_proposals SET status='cancelled',updated_at=now() WHERE student_id=:uid AND conversation_id=:id AND status='proposed'"
        ),
        {"uid": uid, "id": id},
    )
    return {"status": "deleted"}


@router.get("/copilot/conversations/{id}")
async def conversation(
    id: UUID, user: CurrentUser, db: DbSession, offset: int = Query(0, ge=0, le=10000)
):
    uid = UUID(user.id)
    row = await owned_conversation(db, uid, id)
    await db.execute(
        text(
            "UPDATE copilot_messages SET status='failed',result=jsonb_build_object('error','Generation interrupted; retry is available.'),attempt=NULL,updated_at=now() WHERE student_id=:uid AND conversation_id=:id AND status='pending' AND updated_at<now()-interval '2 minutes'"
        ),
        {"uid": uid, "id": id},
    )
    messages = await rows(
        db,
        "SELECT * FROM copilot_messages WHERE student_id=:uid AND conversation_id=:id ORDER BY created_at DESC,role DESC LIMIT 100 OFFSET :offset",
        {"uid": uid, "id": id, "offset": offset},
    )
    proposals = await rows(
        db,
        "SELECT * FROM copilot_proposals WHERE student_id=:uid AND conversation_id=:id ORDER BY created_at DESC LIMIT 30",
        {"uid": uid, "id": id},
    )
    # Student precedes assistant within a paired request.
    messages = sorted(messages, key=lambda m: (m["created_at"], 0 if m["role"] == "student" else 1))
    return {"conversation": dict(row), "messages": messages, "proposals": proposals}


def requested_action(text):
    import re

    if re.search(
        r"\b(?:do not|don't|never|avoid|should I|what happens if|can I)\b", text, re.IGNORECASE
    ):
        return None

    for pattern, kind in [
        (r"\b(save this opportunity|save this job|save opportunity)\b", "save_opportunity"),
        (r"\b(track this job|track this opportunity|track application)\b", "track_application"),
        (r"\b(recalculate (the )?match|refresh compatibility)\b", "recalculate_match"),
        (r"\b(create (a |my )?roadmap|generate (a |my )?roadmap)\b", "create_roadmap"),
        (r"\b(revise (the |my )?roadmap)\b", "revise_roadmap"),
        (r"\b(draft (a |my )?follow.up|prepare follow.up)\b", "followup_draft"),
    ]:
        if re.search(pattern, text, re.IGNORECASE):
            return kind
    return None


FOCUSES = {
    "profile": [
        "Review confirmed skills",
        "Complete missing profile information",
        "Review pending evidence",
    ],
    "career": [
        "Clarify target roles",
        "Review confirmed skill evidence",
        "Prioritize a practical project",
    ],
    "matching": [
        "Review required skills",
        "Investigate eligibility",
        "Review compatibility components",
    ],
    "eligibility": [
        "Review mandatory criteria",
        "Confirm missing evidence",
        "Check application requirements",
    ],
    "gaps": [
        "Prioritize required skill evidence",
        "Practice weak interview topics",
        "Review preferred skills",
    ],
    "interview": [
        "Prepare for upcoming recorded interview",
        "Practice recorded weak topics",
        "Review confirmed project evidence",
    ],
    "interview_analysis": [
        "Review missing concepts",
        "Practice weak topics",
        "Review demonstrated strengths",
    ],
    "roadmap": [
        "Prioritize current gaps",
        "Preserve completed activities",
        "Schedule practical work",
    ],
    "progress": [
        "Review completed activities",
        "Resume pending activities",
        "Review study availability",
    ],
    "applications": [
        "Review current application stages",
        "Inspect package readiness",
        "Check follow-ups",
    ],
    "preparation": ["Review package readiness", "Review application deadline", "Prepare follow-up"],
    "resume": [
        "Review document validation",
        "Confirm missing career evidence",
        "Review approved document version",
    ],
    "deadlines": ["Review upcoming calendar events", "Prepare for the next recorded interview"],
    "discovery": ["Review saved opportunities", "Explore authorized job discovery"],
    "followup": ["Review due follow-ups", "Prepare a manual follow-up draft"],
}


async def worker(user, conversation_id, assistant_id, attempt):
    uid = UUID(user.id)
    try:
        async with get_sessionmaker()() as db, db.begin():
            await set_rls_identity(db, user.id)
            await owned_conversation(db, uid, conversation_id)
            assistant = await message_owned(db, uid, conversation_id, assistant_id)
            if assistant.status != "pending" or assistant.attempt != attempt:
                return
            student = await one(
                db,
                "SELECT * FROM copilot_messages WHERE student_id=:uid AND conversation_id=:conversation AND request_id=:req AND role='student'",
                {"uid": uid, "conversation": conversation_id, "req": assistant.request_id},
            )
            request = student.result
            prior = await rows(
                db,
                """SELECT role,content,status,result,context FROM copilot_messages
                WHERE student_id=:uid AND conversation_id=:conversation AND request_id<>:req
                AND created_at<=:created AND status='complete'
                ORDER BY created_at DESC,role ASC LIMIT 12""",
                {
                    "uid": uid,
                    "conversation": conversation_id,
                    "req": student.request_id,
                    "created": student.created_at,
                },
            )
            prior = [row for row in reversed(prior) if row["context"] == student.context]
            intent, clarification, follow_up = contextual_intent(
                student.content, request.get("intent"), prior, student.context.get("scope", "auto")
            )
            action = requested_action(student.content) if not clarification else None
            if action in ("save_opportunity", "track_application", "recalculate_match"):
                intent = "matching"
            elif action in ("create_roadmap", "revise_roadmap"):
                intent = "roadmap"
            context, _ = await collect(user, db, Context.model_validate(student.context), intent)
            response = respond(context, clarification)
            # Provider receives vetted labels only, not arbitrary user instructions or provider/job snippets.
            focus_options = (
                [ACTIONS[action]]
                if action
                else FOCUSES.get(
                    intent, ["Review available career context", "Choose a supported career topic"]
                )
            )
            signals = {
                "intent": intent,
                "profile_completeness": context.get("profile", {}).get("completeness"),
                "confirmed_skill_count": len(context.get("profile", {}).get("skills", [])),
                "confirmed_skill_labels": [
                    sanitize(item["label"])
                    for item in context.get("profile", {}).get("skills", [])[:8]
                ],
                "target_roles": [sanitize(role) for role in context["goal"]["roles"][:5]],
                "weekly_study_hours": context["goal"]["weekly_hours"],
                "selected_application_stage": context.get("application", {}).get("stage"),
                "gap_count": len(context.get("gaps", [])),
                "gap_topics": [sanitize(g["topic"]) for g in context.get("gaps", [])[:6]],
                "job_match_current": bool(context.get("job", {}).get("result")),
                "eligibility": (context.get("job", {}).get("result") or {}).get("eligibility"),
                "upcoming_events": [e["kind"] for e in context.get("calendar", [])[:6]],
                "interview_count": context.get("interviews", {}).get("completed"),
                "interview_weak_topics": [
                    sanitize(r["topic"])
                    for r in context.get("interviews", {}).get("recommendations", [])[:6]
                ],
                "selected_interview_score": (context.get("interview", {}).get("report") or {}).get(
                    "average"
                ),
            }
            guidance = []
            if clarification:
                focus, execution = None, metadata()
            elif action:
                focus, execution = await choose_focus(
                    uid, "copilot_context", focus_options, request.get("assist", False), signals
                )
            else:
                conversation_result, execution = await converse(
                    uid,
                    student.content,
                    prior,
                    focus_options,
                    request.get("assist", False),
                    signals,
                    follow_up=follow_up,
                )
                focus = conversation_result["focus"] if conversation_result else None
                guidance = conversation_result["guidance"] if conversation_result else []
            response["follow_up"] = follow_up
            response["guidance"] = guidance
            if guidance:
                response["text"] = "\n".join(guidance) + "\n\nCurrent records\n" + response["text"]
            elif follow_up:
                response["text"] = "Following up on the previous topic.\n" + response["text"]
            response["intent"] = intent
            response["execution"] = execution
            response["ai_focus"] = focus
            response["context"] = {
                "scope": student.context.get("scope", "auto"),
                "record_types": list(dict.fromkeys(r["type"] for r in response["references"])),
            }
            if focus:
                response["text"] += "\nSuggested focus (AI-assisted): " + focus + "."
            updated = await one(
                db,
                """UPDATE copilot_messages SET status='complete',content=:content,result=CAST(:result AS jsonb),updated_at=now()
                WHERE student_id=:uid AND conversation_id=:conversation AND id=:id AND attempt=:attempt AND status='pending' RETURNING id""",
                {
                    "uid": uid,
                    "conversation": conversation_id,
                    "id": assistant_id,
                    "attempt": attempt,
                    "content": response["text"],
                    "result": json.dumps(response, default=str),
                },
            )
            if updated and action:
                try:
                    async with db.begin_nested():
                        await preview(
                            db,
                            user,
                            ProposalCreate(
                                request_id=assistant.request_id,
                                kind=action,
                                context=Context.model_validate(student.context),
                                conversation_id=conversation_id,
                                assist=False,
                            ),
                        )
                except (AppError, ValueError):
                    pass
    except Exception:  # noqa: BLE001
        # Never return provider or database details to the UI.
        async with get_sessionmaker()() as db, db.begin():
            await set_rls_identity(db, user.id)
            await db.execute(
                text(
                    "UPDATE copilot_messages SET status='failed',result=jsonb_build_object('error','Could not retrieve the selected context. Review it and retry.'),updated_at=now() WHERE student_id=:uid AND conversation_id=:conversation AND id=:id AND attempt=:attempt AND status='pending'"
                ),
                {
                    "uid": uid,
                    "conversation": conversation_id,
                    "id": assistant_id,
                    "attempt": attempt,
                },
            )


@router.post("/copilot/conversations/{id}/messages", response_model=MessageOut, status_code=202)
async def send_message(
    id: UUID, body: MessageCreate, user: CurrentUser, db: DbSession, background: BackgroundTasks
):
    uid = UUID(user.id)
    conversation = await owned_conversation(db, uid, id, True)
    if conversation.archived:
        raise AppError(409, "ARCHIVED", "Restore conversation before sending.")
    existing = await one(
        db,
        "SELECT * FROM copilot_messages WHERE student_id=:uid AND conversation_id=:conversation AND request_id=:req AND role='assistant'",
        {"uid": uid, "conversation": id, "req": body.request_id},
    )
    if existing:
        return dict(existing)
    pending = await one(
        db,
        "SELECT id FROM copilot_messages WHERE student_id=:uid AND conversation_id=:conversation AND status='pending'",
        {"uid": uid, "conversation": id},
    )
    if pending:
        raise AppError(409, "BUSY", "Wait for or cancel the pending response.")
    context = conversation.context
    attempt = uuid4()
    assistant = uuid4()
    args = {"uid": uid, "conversation": id, "req": body.request_id, "context": json.dumps(context)}
    await db.execute(
        text("""INSERT INTO copilot_messages(id,student_id,conversation_id,request_id,role,content,status,context,result)
        VALUES(:id,:uid,:conversation,:req,'student',:content,'complete',CAST(:context AS jsonb),CAST(:result AS jsonb))"""),
        {
            **args,
            "id": uuid4(),
            "content": body.text,
            "result": json.dumps({"intent": body.intent, "assist": body.assist}),
        },
    )
    row = await one(
        db,
        """INSERT INTO copilot_messages(id,student_id,conversation_id,request_id,role,content,status,context,attempt)
        VALUES(:id,:uid,:conversation,:req,'assistant','','pending',CAST(:context AS jsonb),:attempt) RETURNING *""",
        {**args, "id": assistant, "attempt": attempt},
    )
    await db.execute(
        text(
            "UPDATE copilot_conversations SET updated_at=now() WHERE student_id=:uid AND id=:conversation"
        ),
        args,
    )
    background.add_task(worker, user, id, assistant, attempt)
    return dict(row)


@router.post("/copilot/conversations/{id}/messages/{message_id}/cancel", response_model=MessageOut)
async def cancel(id: UUID, message_id: UUID, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await owned_conversation(db, uid, id, True)
    row = await message_owned(db, uid, id, message_id, True)
    if row.status == "pending" and row.role == "assistant":
        row = await one(
            db,
            "UPDATE copilot_messages SET status='cancelled',attempt=NULL,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
            {"uid": uid, "id": message_id},
        )
    return dict(row)


@router.post(
    "/copilot/conversations/{id}/messages/{message_id}/retry",
    response_model=MessageOut,
    status_code=202,
)
async def retry(
    id: UUID, message_id: UUID, user: CurrentUser, db: DbSession, background: BackgroundTasks
):
    uid = UUID(user.id)
    conversation = await owned_conversation(db, uid, id, True)
    row = await message_owned(db, uid, id, message_id, True)
    if (
        conversation.archived
        or row.role != "assistant"
        or row.status not in ("failed", "cancelled")
    ):
        raise AppError(409, "STATE", "Only failed or cancelled responses can be retried.")
    if await one(
        db,
        "SELECT id FROM copilot_messages WHERE student_id=:uid AND conversation_id=:id AND status='pending'",
        {"uid": uid, "id": id},
    ):
        raise AppError(409, "BUSY", "Wait for or cancel the pending response.")
    attempt = uuid4()
    row = await one(
        db,
        "UPDATE copilot_messages SET status='pending',attempt=:attempt,result='{}',updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
        {"uid": uid, "id": message_id, "attempt": attempt},
    )
    background.add_task(worker, user, id, message_id, attempt)
    return dict(row)


@router.post("/copilot/proposals", response_model=ProposalOut, status_code=201)
async def create_proposal(body: ProposalCreate, user: CurrentUser, db: DbSession):
    return await preview(db, user, body)


@router.get("/copilot/proposals", response_model=list[ProposalOut])
async def proposals(user: CurrentUser, db: DbSession):
    return await rows(
        db,
        "SELECT p.* FROM copilot_proposals p LEFT JOIN copilot_conversations c ON c.student_id=p.student_id AND c.id=p.conversation_id WHERE p.student_id=:uid AND (p.conversation_id IS NULL OR c.deleted_at IS NULL) ORDER BY p.created_at DESC LIMIT 100",
        {"uid": UUID(user.id)},
    )


@router.post("/copilot/proposals/{id}/confirm", response_model=ProposalOut)
async def confirm_proposal(id: UUID, user: CurrentUser, db: DbSession, background: BackgroundTasks):
    row = await proposal_owned(db, UUID(user.id), id)
    if row.conversation_id:
        await owned_conversation(db, UUID(user.id), row.conversation_id, True)
    return await confirm(db, user, id, background)


@router.post("/copilot/proposals/{id}/cancel", response_model=ProposalOut)
async def cancel_proposal(id: UUID, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    row = await proposal_owned(db, uid, id, True)
    if row.status == "proposed":
        row = await one(
            db,
            "UPDATE copilot_proposals SET status='cancelled',updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
            {"uid": uid, "id": id},
        )
    return dict(row)


@router.get("/career/goals")
async def goals(user: CurrentUser, db: DbSession):
    return await goal_for(db, UUID(user.id))


@router.put("/career/goals")
async def update_goals(body: GoalUpdate, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await ProfileRepository(db).get_or_create(uid, user.email)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,81))"), {"key": user.id}
    )
    existing = await goal_for(db, uid)
    if existing["revision"] != body.revision:
        raise AppError(409, "STALE", "Career goals changed. Reload before saving.")
    config = body.model_dump(mode="json", exclude={"revision"})
    await db.execute(
        text(
            "INSERT INTO career_goals(student_id,config) VALUES(:uid,CAST(:config AS jsonb)) ON CONFLICT(student_id) DO UPDATE SET config=excluded.config,revision=career_goals.revision+1,updated_at=now()"
        ),
        {"uid": uid, "config": json.dumps(config)},
    )
    return await goal_for(db, uid)


@router.get("/career/resources")
async def resources(user: CurrentUser):
    return RESOURCES


@router.get("/career/gaps")
async def gaps(user: CurrentUser, db: DbSession, job_id: UUID | None = None):
    context, _ = await collect(user, db, Context(job_id=job_id), "gaps")
    return {
        "gaps": context.get("gaps", []),
        "references": context["refs"],
        "profile": context["profile"],
    }


@router.get("/career/roadmaps", response_model=list[RoadmapOut])
async def roadmaps(user: CurrentUser, db: DbSession):
    return await rows(
        db,
        "SELECT * FROM career_roadmaps WHERE student_id=:uid ORDER BY updated_at DESC LIMIT 100",
        {"uid": UUID(user.id)},
    )


@router.post("/career/roadmaps/preview", response_model=ProposalOut, status_code=201)
async def roadmap_preview(body: RoadmapPreview, user: CurrentUser, db: DbSession):
    return await preview(
        db,
        user,
        ProposalCreate(
            request_id=body.request_id,
            kind="revise_roadmap" if body.roadmap_id else "create_roadmap",
            context=Context(roadmap_id=body.roadmap_id, job_id=body.job_id),
            assist=body.assist,
        ),
    )


@router.get("/career/roadmaps/{id}", response_model=RoadmapOut)
async def roadmap_detail(id: UUID, user: CurrentUser, db: DbSession):
    return dict(await owned_plan(db, UUID(user.id), id))


@router.get("/career/roadmaps/{id}/history")
async def roadmap_history(id: UUID, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await owned_plan(db, uid, id)
    return await rows(
        db,
        "SELECT revision,snapshot,created_at FROM career_roadmap_revisions WHERE student_id=:uid AND roadmap_id=:id ORDER BY revision DESC LIMIT 100",
        {"uid": uid, "id": id},
    )


@router.patch("/career/roadmaps/{id}", response_model=RoadmapOut)
async def patch_roadmap(id: UUID, body: RoadmapUpdate, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,81))"), {"key": user.id}
    )
    row = await owned_plan(db, uid, id, True)
    if row.revision != body.revision:
        raise AppError(409, "STALE", "Roadmap changed.")
    if body.status == "active":
        others = await rows(
            db,
            "UPDATE career_roadmaps SET status='paused',revision=revision+1,updated_at=now() WHERE student_id=:uid AND id<>:id AND status='active' RETURNING id",
            {"uid": uid, "id": id},
        )
        for other in others:
            await snapshot_plan(db, await owned_plan(db, uid, other["id"]))
    updated = await one(
        db,
        "UPDATE career_roadmaps SET title=:title,status=:status,revision=revision+1,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
        {
            "uid": uid,
            "id": id,
            "title": body.title or row.title,
            "status": body.status or row.status,
        },
    )
    await snapshot_plan(db, updated)
    return dict(updated)


@router.patch("/career/roadmaps/{id}/activities/{activity_id}", response_model=RoadmapOut)
async def activity(
    id: UUID, activity_id: str, body: ActivityUpdate, user: CurrentUser, db: DbSession
):
    uid = UUID(user.id)
    row = await owned_plan(db, uid, id, True)
    if row.revision != body.revision:
        raise AppError(409, "STALE", "Roadmap changed.")
    if row.status == "archived":
        raise AppError(409, "ARCHIVED", "Restore roadmap before editing.")
    tasks = row.activities
    item = next((a for a in tasks if a["id"] == activity_id), None)
    if not item or item["status"] == "archived":
        raise AppError(404, "NOT_FOUND", "Activity unavailable.")
    if body.status and body.status != item["status"]:
        if body.status not in TRANSITIONS[item["status"]]:
            raise AppError(409, "STATE", "Activity transition unavailable.")
        if body.status == "skipped" and not body.reason:
            raise AppError(422, "REASON", "Provide a reason to skip.")
        if body.status in ("in_progress", "completed") and any(
            t["status"] != "completed" for t in tasks if t["id"] in item["prerequisites"]
        ):
            raise AppError(409, "PREREQUISITE", "Complete prerequisite activities first.")
    changes = body.model_dump(
        mode="json",
        exclude_unset=True,
        exclude_none=True,
        exclude={"revision", "evidence_id", "reason"},
    )
    if body.reason:
        changes["skip_reason"] = body.reason
    if body.evidence_id:
        fact = next(
            (
                f
                for f in (await profile.get_workspace(user, db)).facts
                if f.id == body.evidence_id and f.status == "confirmed"
            ),
            None,
        )
        if not fact:
            raise AppError(404, "NOT_FOUND", "Confirmed evidence unavailable.")
        changes["evidence"] = {"id": str(fact.id), "revision": fact.revision}
    if body.hours and body.hours > row.context["weekly_hours"]:
        raise AppError(422, "EFFORT", "Activity duration exceeds declared weekly availability.")
    updated_tasks = [{**a, **changes} if a["id"] == activity_id else a for a in tasks]
    edited = next(a for a in updated_tasks if a["id"] == activity_id)
    if (body.week or body.hours) and sum(
        a["hours"]
        for a in updated_tasks
        if a["week"] == edited["week"] and a["status"] not in ("completed", "archived", "skipped")
    ) > row.context["weekly_hours"]:
        raise AppError(422, "EFFORT", "Selected week exceeds declared weekly study availability.")
    updated = await one(
        db,
        "UPDATE career_roadmaps SET activities=CAST(:tasks AS jsonb),revision=revision+1,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
        {"uid": uid, "id": id, "tasks": json.dumps(updated_tasks)},
    )
    await snapshot_plan(db, updated)
    return dict(updated)


@router.get("/copilot/references/{kind}/{id}")
async def resolve(
    kind: str, id: str, user: CurrentUser, db: DbSession, revision: str | None = None
):
    uid = UUID(user.id)
    try:
        object_id = UUID(id) if kind != "event" else None
    except ValueError:
        raise AppError(404, "NOT_FOUND", "Reference unavailable.") from None
    if kind == "profile" and object_id == uid:
        item = await profile.get_my_profile(user, db)
        current = str(item.updated_at)
        path = "/app/profile"
    elif kind == "fact":
        fact = next(
            (
                f
                for f in (await profile.get_workspace(user, db)).facts
                if f.id == object_id and f.status == "confirmed"
            ),
            None,
        )
        if not fact:
            raise AppError(404, "NOT_FOUND", "Confirmed evidence unavailable.")
        current = str(fact.revision)
        path = "/app/profile"
    elif kind == "job":
        record = await jobs.owned(db, user, object_id)
        current = str(record.revision)
        path = "/app/jobs/" + id
    elif kind == "application":
        record = await _get_owned(db, uid, object_id)
        current = str(record.updated_at)
        path = "/app/applications/" + id
    elif kind == "interview":
        record = await interviews.get_owned(db, user, object_id)
        current = str(record.revision)
        path = "/app/interview-prep/" + id
    elif kind == "document":
        doc, item, _ = await studio.load(
            db, user, object_id, int(revision) if revision and revision.isdigit() else None
        )
        current = str(doc.head)
        path = "/app/studio"
    elif kind == "roadmap":
        record = await owned_plan(db, uid, object_id)
        current = str(record.revision)
        path = "/app/roadmap?plan=" + id
    elif kind == "event":
        event = next(
            (e for e in await application_workflow.calendar(user, db) if e["id"] == id), None
        )
        if not event:
            raise AppError(404, "NOT_FOUND", "Calendar reference unavailable.")
        current = event["start"]
        path = "/app/calendar"
    else:
        raise AppError(404, "NOT_FOUND", "Reference unavailable.")
    return {
        "path": path,
        "current_revision": current,
        "stale": bool(revision and revision != current),
    }


@router.get("/career/action-centre")
async def action_centre(user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    context, _ = await collect(user, db, Context(), "profile")
    app = await application_workflow.analytics(user, db)
    upcoming = await application_workflow.notifications(user, db)
    history = await interviews.analytics(user, db)
    plans = await roadmaps(user, db)
    active = next((p for p in plans if p["status"] == "active"), None)
    actions = []
    for item in context["profile"]["missing"]:
        actions.append(
            {"key": "profile:" + norm(item), "label": item, "priority": 2, "path": "/app/profile"}
        )
    if context["profile"]["pending"]:
        actions.append(
            {
                "key": "profile:pending",
                "label": "Review pending resume evidence",
                "priority": 1,
                "path": "/app/resume",
            }
        )
    for item in app["applications"]:
        if (
            not item["archived"]
            and not item["approval"]
            and item["stage"] in ("Interested", "Preparing", "Ready for review", "Approved")
        ):
            actions.append(
                {
                    "key": "application:" + str(item["id"]),
                    "label": "Review package: " + item["role"],
                    "priority": 2,
                    "path": "/app/applications/" + str(item["id"]),
                }
            )
    for n in upcoming:
        if n["status"] != "dismissed":
            actions.append(
                {
                    "key": "event:" + n["key"],
                    "label": n["title"],
                    "priority": 1 if "Overdue" in n["title"] else 2,
                    "path": "/app/calendar",
                }
            )
    for r in history["recommendations"]:
        actions.append(
            {
                "key": "practice:" + norm(r["topic"]),
                "label": "Practice " + r["topic"],
                "priority": 2,
                "path": "/app/interview-prep",
            }
        )
    if active:
        for task in active["activities"]:
            if task["status"] not in ("completed", "archived", "skipped"):
                actions.append(
                    {
                        "key": "study:" + task["id"],
                        "label": "Study " + task["topic"],
                        "priority": task["priority"],
                        "path": "/app/roadmap?plan=" + str(active["id"]),
                    }
                )
    dismissed = {
        x["key"]
        for x in await rows(
            db,
            "SELECT key FROM career_dismissals WHERE student_id=:uid AND dismissed=true",
            {"uid": uid},
        )
    }
    unique = {a["key"]: {**a, "dismissed": a["key"] in dismissed} for a in actions}
    completed = sum(a["status"] == "completed" for a in active["activities"]) if active else 0
    total = sum(a["status"] != "archived" for a in active["activities"]) if active else 0
    return {
        "actions": sorted(unique.values(), key=lambda a: (a["priority"], a["key"]))[:100],
        "readiness": {
            "profile_completeness": context["profile"]["completeness"],
            "confirmed_facts": context["profile"]["facts"],
            "confirmed_skills": len(context["profile"]["skills"]),
            "study_completed": completed,
            "study_total": total,
            "interviews_completed": history["completed"],
            "approved_packages": app["approved_packages"],
            "tracked_applications": app["tracked"],
            "target_coverage": f"{sum(not item['archived'] and item['compatibility'] is not None for item in app['applications'])}/{app['tracked']} tracked applications have current compatibility",
        },
    }


@router.put("/career/action-centre/dismiss")
async def dismiss(
    user: CurrentUser, db: DbSession, key: str = Query(max_length=300), dismissed: bool = True
):
    if key not in {a["key"] for a in (await action_centre(user, db))["actions"]}:
        raise AppError(404, "NOT_FOUND", "Recommendation unavailable.")
    await db.execute(
        text(
            "INSERT INTO career_dismissals(student_id,key,dismissed) VALUES(:uid,:key,:dismissed) ON CONFLICT(student_id,key) DO UPDATE SET dismissed=excluded.dismissed"
        ),
        {"uid": UUID(user.id), "key": key, "dismissed": dismissed},
    )
    return {"key": key, "dismissed": dismissed}
