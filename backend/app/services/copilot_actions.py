"""Allowlisted, exact action previews and transactional confirmation."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4, uuid5

from sqlalchemy import text

from app.ai.interview_intelligence.workspace import canonical_topic
from app.api.v1 import application_workflow, interviews, jobs, studio
from app.core.errors import AppError
from app.db.repositories.profile import ProfileRepository
from app.schemas.application_workflow import CalendarUpdate, Draft, FollowUp
from app.schemas.copilot import Context, Goal
from app.schemas.interviews import Create, Schedule
from app.services.ai_gateway import metadata, request_ai, sanitize
from app.services.career_plan import fingerprint, norm, plan
from app.services.copilot_context import collect, one, owned_plan, rows

ACTIONS = {
    "save_opportunity": "Save opportunity",
    "track_application": "Track application interest",
    "recalculate_match": "Recalculate compatibility",
    "followup_draft": "Prepare a follow-up draft",
    "schedule_mock": "Schedule a mock interview",
    "targeted_practice": "Create targeted practice draft",
    "create_roadmap": "Create learning roadmap",
    "revise_roadmap": "Revise learning roadmap",
    "add_activity": "Add learning activity",
    "update_goal": "Change primary career goal",
    "resume_draft": "Generate tailored resume draft",
    "calendar_reminder": "Create calendar reminder",
    "schedule_study": "Schedule study activity",
}


async def choose_focus(uid, operation, options, assist, signals=None):
    clean = [str(o)[:180] for o in options if o and sanitize(str(o)) == str(o)[:2000]][:8]
    if not assist or not clean:
        return None, metadata()
    choices = [{"index": i, "id": f"C{i}", "focus": value} for i, value in enumerate(clean)]
    selected, meta = await request_ai(
        uid,
        operation,
        "Select the most useful focus from these verified options. Return exactly one item in items. Set field to choice, index to the chosen option integer index, and value to the exact option ID such as C0. For the first option, return an items array containing index 0, field choice, and value C0. Do not return the focus text, invent references or actions.",
        {"choices": choices, "context_signals": signals or {}},
        lambda output: next(
            (
                {"index": i.index}
                for i in output.items
                if i.field in ("choice", "focus")
                and 0 <= i.index < len(choices)
                and i.value.casefold() == choices[i.index]["id"].casefold()
            ),
            None,
        ),
    )
    return (clean[selected["index"]] if selected else None), meta


def state_stamp(kind, context):
    parts = {"kind": kind}
    if kind in (
        "save_opportunity",
        "track_application",
        "recalculate_match",
        "resume_draft",
        "targeted_practice",
        "schedule_mock",
        "create_roadmap",
        "revise_roadmap",
    ):
        parts["job"] = (
            {
                k: context["job"][k]
                for k in ("id", "revision", "saved", "archived", "application_id", "stale")
            }
            if context.get("job")
            else None
        )
    if kind in (
        "recalculate_match",
        "resume_draft",
        "targeted_practice",
        "schedule_mock",
        "create_roadmap",
        "revise_roadmap",
    ):
        parts["profile"] = context["profile_stamp"]
    if kind in ("followup_draft", "targeted_practice", "schedule_mock"):
        parts["application"] = context.get("application", {}).get("revision")
    if kind in ("create_roadmap", "revise_roadmap", "add_activity", "schedule_study"):
        parts["roadmap"] = (
            {k: context["roadmap"][k] for k in ("id", "revision", "status")}
            if context.get("roadmap")
            else None
        )
    if kind in ("create_roadmap", "revise_roadmap", "update_goal"):
        parts["goal"] = context["goal"]
    if kind in ("create_roadmap", "revise_roadmap"):
        parts["interviews"] = context.get("interviews")
    return fingerprint(parts)


def intent_for(kind):
    if kind in ("create_roadmap", "revise_roadmap", "add_activity", "schedule_study"):
        return "roadmap"
    if kind in ("followup_draft", "targeted_practice", "schedule_mock"):
        return "preparation"
    if kind in ("save_opportunity", "track_application", "recalculate_match", "resume_draft"):
        return "matching"
    return "career"


async def proposal_owned(db, uid, id, lock=False):
    row = await one(
        db,
        "SELECT * FROM copilot_proposals WHERE student_id=:uid AND id=:id"
        + (" FOR UPDATE" if lock else ""),
        {"uid": uid, "id": id},
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Proposal unavailable.")
    return row


async def preview(db, user, body):
    uid = UUID(user.id)
    await ProfileRepository(db).get_or_create(uid, user.email)
    old = await one(
        db,
        "SELECT * FROM copilot_proposals WHERE student_id=:uid AND request_id=:req",
        {"uid": uid, "req": body.request_id},
    )
    if old:
        if old.kind != body.kind:
            raise AppError(409, "DUPLICATE", "Request ID already belongs to another action.")
        return dict(old)
    if body.conversation_id:
        conversation = await one(
            db,
            "SELECT id FROM copilot_conversations WHERE student_id=:uid AND id=:id AND deleted_at IS NULL",
            {"uid": uid, "id": body.conversation_id},
        )
        if not conversation:
            raise AppError(404, "NOT_FOUND", "Conversation unavailable.")
    context, career = await collect(user, db, body.context, intent_for(body.kind))
    job = context.get("job")
    app = context.get("application")
    roadmap = context.get("roadmap")
    if body.kind in (
        "save_opportunity",
        "track_application",
        "recalculate_match",
        "resume_draft",
    ) and (not job or job["archived"]):
        raise AppError(422, "TARGET", "Select a current reviewed opportunity.")
    if body.kind == "track_application" and job["application_id"]:
        raise AppError(409, "DUPLICATE", "Opportunity is already tracked.")
    if body.kind == "followup_draft" and (not app or app["archived"]):
        raise AppError(422, "TARGET", "Select an active application.")
    if body.kind in ("schedule_mock", "calendar_reminder", "schedule_study") and (
        not body.time or not body.time.tzinfo
    ):
        raise AppError(422, "TIME", "Choose a date, time and timezone.")
    if (
        body.kind in ("add_activity", "update_goal", "targeted_practice", "schedule_study")
        and not body.topic
    ):
        raise AppError(422, "TOPIC", "Select an explicit topic or role.")
    if body.kind in ("revise_roadmap", "add_activity", "schedule_study") and (
        not roadmap or roadmap["status"] == "archived"
    ):
        raise AppError(422, "ROADMAP", "Select a current roadmap.")
    if body.kind == "create_roadmap" and not context["goal"]["roles"]:
        raise AppError(422, "GOAL", "Save a career goal before creating a roadmap.")
    payload = body.model_dump(mode="json", exclude={"request_id", "conversation_id"})
    if body.kind == "targeted_practice":
        topic = canonical_topic(body.topic) or {
            "html/css": "Web development",
            "html": "Web development",
            "css": "Web development",
        }.get(body.topic.casefold())
        if not topic:
            raise AppError(
                422,
                "TOPIC",
                "Choose a supported technical interview topic from the Interview Centre.",
            )
        payload["topic"] = topic
    payload["label"] = ACTIONS[body.kind]
    payload["target"] = (
        job["job"]["title"]
        if job
        else app["role"]
        if app
        else roadmap["title"]
        if roadmap
        else body.topic or body.title or "Career workspace"
    )
    # Fix implicit selected IDs in the preview so subsequent confirmation cannot follow a different active plan.
    payload["context"] = {
        **payload["context"],
        "job_id": job["id"] if job else None,
        "application_id": app["id"] if app else None,
        "roadmap_id": roadmap["id"] if roadmap else None,
    }
    if body.kind in ("create_roadmap", "revise_roadmap"):
        generated = plan(
            career,
            context["goal"],
            job,
            context.get("interviews", {}),
            roadmap["activities"] if roadmap and body.kind == "revise_roadmap" else None,
        )
        focus, execution = await choose_focus(
            uid,
            "copilot_roadmap",
            [
                a["topic"]
                for a in generated["activities"]
                if a["status"] not in ("completed", "archived")
            ],
            body.assist,
            {
                "weekly_hours": context["goal"]["weekly_hours"],
                "gap_count": len(generated["gaps"]),
                "topics": [sanitize(a["topic"]) for a in generated["activities"][:12]],
                "revision": body.kind == "revise_roadmap",
            },
        )
        generated["ai_focus"] = focus
        generated["execution"] = execution
        old_ids = (
            {a["id"]: a for a in roadmap["activities"]}
            if roadmap and body.kind == "revise_roadmap"
            else {}
        )
        generated["changes"] = {
            "added": [a["topic"] for a in generated["activities"] if a["id"] not in old_ids],
            "archived": [a["topic"] for a in generated["activities"] if a["status"] == "archived"],
            "completed_preserved": [
                a["topic"] for a in generated["activities"] if a["status"] == "completed"
            ],
            "changed_effort": [
                {
                    "topic": a["topic"],
                    "previous_hours": old_ids[a["id"]]["hours"],
                    "hours": a["hours"],
                }
                for a in generated["activities"]
                if a["id"] in old_ids and old_ids[a["id"]]["hours"] != a["hours"]
            ],
        }
        payload["plan"] = generated
    if body.kind == "schedule_study":
        task = next(
            (
                a
                for a in roadmap["activities"]
                if a["id"] == body.topic and a["status"] != "archived"
            ),
            None,
        )
        if not task:
            raise AppError(404, "NOT_FOUND", "Activity unavailable.")
        payload["activity"] = task
    if body.kind == "followup_draft":
        payload["due"] = (
            body.time.date().isoformat() if body.time else datetime.now(UTC).date().isoformat()
        )
    if body.kind == "update_goal":
        payload["roles"] = list(dict.fromkeys(context["goal"]["roles"] + [body.topic]))[:10]
        if body.topic not in payload["roles"]:
            raise AppError(422, "GOAL", "Remove an existing role before adding another.")
    row = await one(
        db,
        """INSERT INTO copilot_proposals(id,student_id,conversation_id,kind,request_id,payload,fingerprint,status)
        VALUES(:id,:uid,:conversation,:kind,:req,CAST(:payload AS jsonb),:stamp,'proposed')
        ON CONFLICT(student_id,request_id) DO NOTHING RETURNING *""",
        {
            "id": uuid4(),
            "uid": uid,
            "conversation": body.conversation_id,
            "kind": body.kind,
            "req": body.request_id,
            "payload": json.dumps(payload, default=str),
            "stamp": state_stamp(body.kind, context),
        },
    )
    return (
        dict(row)
        if row
        else dict(
            await one(
                db,
                "SELECT * FROM copilot_proposals WHERE student_id=:uid AND request_id=:req",
                {"uid": uid, "req": body.request_id},
            )
        )
    )


async def snapshot_plan(db, row):
    snapshot = {
        k: v for k, v in dict(row).items() if k in ("title", "status", "context", "activities")
    }
    await db.execute(
        text(
            "INSERT INTO career_roadmap_revisions(student_id,roadmap_id,revision,snapshot) VALUES(:uid,:id,:revision,CAST(:snapshot AS jsonb))"
        ),
        {
            "uid": row.student_id,
            "id": row.id,
            "revision": row.revision,
            "snapshot": json.dumps(snapshot, default=str),
        },
    )


async def store_plan(db, uid, proposal, context):
    data = proposal.payload["plan"]
    prior = context.get("roadmap")
    trace = {
        "job_id": context.get("job", {}).get("id"),
        "profile_stamp": context["profile_stamp"],
        "goal_revision": context["goal"]["revision"],
        "gaps": data["gaps"],
        "weekly_hours": data["weekly_hours"],
        "estimated_weeks": data["estimated_weeks"],
        "deadline_warning": data["deadline_warning"],
        "ai_focus": data["ai_focus"],
        "execution": data["execution"],
    }
    params = {
        "uid": uid,
        "id": UUID(prior["id"]) if proposal.kind == "revise_roadmap" else proposal.id,
        "title": data["title"],
        "context": json.dumps(trace, default=str),
        "activities": json.dumps(data["activities"]),
    }
    if proposal.kind == "revise_roadmap":
        row = await one(
            db,
            "UPDATE career_roadmaps SET title=:title,context=CAST(:context AS jsonb),activities=CAST(:activities AS jsonb),revision=revision+1,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
            params,
        )
    else:
        current = await rows(
            db,
            "UPDATE career_roadmaps SET status='paused',revision=revision+1,updated_at=now() WHERE student_id=:uid AND status='active' RETURNING *",
            {"uid": uid},
        )
        for item in current:
            old = await owned_plan(db, uid, item["id"])
            await snapshot_plan(db, old)
        row = await one(
            db,
            "INSERT INTO career_roadmaps(id,student_id,title,status,revision,context,activities) VALUES(:id,:uid,:title,'active',1,CAST(:context AS jsonb),CAST(:activities AS jsonb)) RETURNING *",
            params,
        )
    await snapshot_plan(db, row)
    return {"id": str(row.id), "path": "/app/roadmap?plan=" + str(row.id), "revision": row.revision}


async def perform(db, user, proposal, context, background):
    uid = UUID(user.id)
    kind = proposal.kind
    p = proposal.payload
    job = context.get("job")
    app = context.get("application")
    roadmap = context.get("roadmap")
    if kind in ("save_opportunity", "track_application", "recalculate_match"):
        result = await jobs.action(
            UUID(job["id"]),
            {
                "save_opportunity": "save",
                "track_application": "track",
                "recalculate_match": "match",
            }[kind],
            user,
            db,
        )
        return {
            "id": str(result["id"]),
            "path": "/app/applications/" + str(result["id"])
            if kind == "track_application"
            else "/app/jobs/" + job["id"],
        }
    if kind == "followup_draft":
        task = proposal.id
        current = await application_workflow.followup(
            UUID(app["id"]),
            task,
            FollowUp(
                expected_updated_at=datetime.fromisoformat(app["revision"]),
                kind="status inquiry",
                due=p["due"],
            ),
            user,
            db,
        )
        await application_workflow.draft(
            UUID(app["id"]),
            task,
            Draft(expected_updated_at=current["updated_at"], action="generate", assist=False),
            user,
            db,
        )
        return {"id": str(task), "path": "/app/applications/" + app["id"]}
    if kind in ("targeted_practice", "schedule_mock"):
        session = await interviews.create(
            Create(
                request_id=proposal.id,
                mode="weakness" if kind == "targeted_practice" else "job" if job else "general",
                topics=[p["topic"]] if p.get("topic") else [],
                job_id=UUID(job["id"]) if job else None,
                application_id=UUID(app["id"]) if app else None,
                assist=False,
            ),
            user,
            db,
        )
        if kind == "schedule_mock":
            await interviews.schedule(
                session["id"],
                Schedule(
                    revision=session["revision"],
                    time=datetime.fromisoformat(p["time"]),
                    timezone=p["timezone"],
                ),
                user,
                db,
            )
        return {"id": str(session["id"]), "path": "/app/interview-prep/" + str(session["id"])}
    if kind in ("create_roadmap", "revise_roadmap"):
        return await store_plan(db, uid, proposal, context)
    if kind == "add_activity":
        tasks = list(roadmap["activities"])
        if any(norm(a["topic"]) == norm(p["topic"]) and a["status"] != "archived" for a in tasks):
            raise AppError(409, "DUPLICATE", "This topic is already on the roadmap.")
        task = {
            "id": str(proposal.id),
            "kind": "study",
            "topic": p["topic"],
            "objective": p["title"] or "Practice " + p["topic"],
            "phase": "Core role-specific skills",
            "priority": 2,
            "hours": min(p["hours"] or 2, roadmap["context"]["weekly_hours"]),
            "prerequisites": [],
            "reason": "Student-confirmed learning activity",
            "outcome": "Review and record learning",
            "practice": "Complete a practical exercise.",
            "status": "not_started",
            "notes": "",
            "evidence": None,
            "week": max([a["week"] for a in tasks] + [0]) + 1,
        }
        tasks.append(task)
        updated = await one(
            db,
            "UPDATE career_roadmaps SET activities=CAST(:tasks AS jsonb),revision=revision+1,updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
            {"uid": uid, "id": UUID(roadmap["id"]), "tasks": json.dumps(tasks)},
        )
        await snapshot_plan(db, updated)
        return {"id": task["id"], "path": "/app/roadmap?plan=" + roadmap["id"]}
    if kind == "update_goal":
        goal = {k: v for k, v in context["goal"].items() if k != "revision"}
        goal.update(roles=p["roles"], primary=p["topic"])
        config = Goal.model_validate(goal).model_dump(mode="json")
        await db.execute(
            text(
                "INSERT INTO career_goals(student_id,config) VALUES(:uid,CAST(:config AS jsonb)) ON CONFLICT(student_id) DO UPDATE SET config=excluded.config,revision=career_goals.revision+1,updated_at=now()"
            ),
            {"uid": uid, "config": json.dumps(config)},
        )
        return {"path": "/app/roadmap", "goal": config["primary"]}
    if kind == "resume_draft":
        result = await studio.generate(
            studio.Generate(
                kind="resume", job_id=UUID(job["id"]), request_id=proposal.id, gemini=False
            ),
            user,
            db,
            background,
        )
        return {
            "id": str(result.id if hasattr(result, "id") else result["id"]),
            "path": "/app/studio",
        }
    if kind in ("calendar_reminder", "schedule_study"):
        task = p.get("activity")
        event_id = uuid5(UUID(roadmap["id"]), task["id"]) if task else proposal.id
        existing = await one(
            db,
            "SELECT updated_at FROM career_calendar WHERE student_id=:uid AND id=:id FOR UPDATE",
            {"uid": uid, "id": event_id},
        )
        body = CalendarUpdate(
            title=("Study: " + task["topic"]) if task else p["title"] or "Career reminder",
            kind="Study session" if task else "Custom",
            start=datetime.fromisoformat(p["time"]),
            timezone=p["timezone"],
            duration=min(task["hours"] * 60, 1440) if task else 30,
            expected_updated_at=existing.updated_at if existing else None,
        )
        await application_workflow.save_calendar(event_id, body, user, db)
        if task:
            await db.execute(
                text(
                    "UPDATE career_calendar SET payload=payload||CAST(:link AS jsonb) WHERE student_id=:uid AND id=:id"
                ),
                {
                    "uid": uid,
                    "id": event_id,
                    "link": json.dumps({"roadmap_id": roadmap["id"], "activity_id": task["id"]}),
                },
            )
        return {"id": str(event_id), "path": "/app/calendar"}
    raise AppError(422, "ACTION", "Unsupported action.")


async def confirm(db, user, id, background):
    uid = UUID(user.id)
    row = await proposal_owned(db, uid, id, True)
    if row.status != "proposed":
        return dict(row)
    if datetime.now(UTC) - row.created_at > timedelta(hours=24):
        status, result = "expired", {"reason": "Proposal is older than 24 hours."}
    else:
        # Serializes plan/goal creation and the state comparison for this owner.
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,81))"), {"key": user.id}
        )
        try:
            async with db.begin_nested():
                context, _ = await collect(
                    user,
                    db,
                    Context.model_validate(row.payload["context"]),
                    intent_for(row.kind),
                    lock=True,
                )
                if state_stamp(row.kind, context) != row.fingerprint:
                    status, result = (
                        "expired",
                        {"reason": "Source records changed. Preview the action again."},
                    )
                else:
                    result = await perform(db, user, row, context, background)
                    status = "executed"
        except AppError:
            status, result = (
                "failed",
                {"reason": "Action no longer satisfies current domain rules."},
            )
        except ValueError:
            status, result = "failed", {"reason": "Action inputs could not be validated."}
    updated = await one(
        db,
        "UPDATE copilot_proposals SET status=:status,result=CAST(:result AS jsonb),updated_at=now() WHERE student_id=:uid AND id=:id RETURNING *",
        {"uid": uid, "id": id, "status": status, "result": json.dumps(result)},
    )
    return dict(updated)
