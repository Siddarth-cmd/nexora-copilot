"""Application packages, lifecycle operations, calendar and reminders."""

import json
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Response
from sqlalchemy import select, text

from app.api.deps import CurrentUser
from app.api.v1.applications import _append_event, _get_owned, _student_id
from app.core.errors import AppError
from app.db.models.applications import TrackedApplication
from app.db.repositories.profile import ProfileRepository
from app.db.session import DbSession
from app.schemas.application_workflow import (
    AnalyticsOut,
    Approve,
    Attachment,
    CalendarEventOut,
    CalendarUpdate,
    Command,
    Draft,
    FollowUp,
    Interview,
    Item,
    NoticeOut,
    Settings,
    Submission,
    WorkspaceOut,
)
from app.services.ai_gateway import metadata, request_ai
from app.services.application_workflow import (
    CHECKLIST,
    TRANSITIONS,
    evaluate,
    now,
    opportunity,
    state,
    template,
)

router = APIRouter(tags=["application workflow"])
PREFIX = "/applications/{application_id}"


async def locked(db, user, application_id, command):
    row = await _get_owned(db, _student_id(user), application_id, lock=True)
    if row.updated_at != command.expected_updated_at:
        raise AppError(409, "STALE", "Application changed. Reload before continuing.")
    return row, state(row)


def touch(db, row, data, event):
    row.workspace = data
    row.updated_at = now()
    _append_event(db, row, event)


async def snapshots(db, row):
    rows = (
        (
            await db.execute(
                text(
                    "SELECT id,kind,payload,created_at FROM application_snapshots WHERE student_id=:uid AND application_id=:app ORDER BY created_at,id"
                ),
                {"uid": row.student_id, "app": row.id},
            )
        )
        .mappings()
        .all()
    )
    return [dict(item) for item in rows]


async def snapshot(db, row, kind, payload):
    key = uuid4()
    await db.execute(
        text(
            "INSERT INTO application_snapshots(id,student_id,application_id,kind,payload) VALUES(:id,:uid,:app,:kind,CAST(:payload AS jsonb))"
        ),
        {
            "id": key,
            "uid": row.student_id,
            "app": row.id,
            "kind": kind,
            "payload": json.dumps(payload),
        },
    )
    return str(key)


async def invalidate(db, row, data, reason):
    if data["approval"]:
        await snapshot(db, row, "revocation", {"approval": data["approval"], "reason": reason})
        data["approval"] = None
        if row.stage == "Approved":
            row.stage = "Preparing"


async def view(db, user, row):
    data = state(row)
    readiness = await evaluate(db, user, row, data)
    history = await snapshots(db, row)
    active = next((item for item in history if str(item["id"]) == data["approval"]), None)
    approved = bool(
        active
        and not data["archived"]
        and readiness["ready"]
        and active["payload"]["fingerprint"] == readiness["fingerprint"]
    )
    job = await opportunity(db, row)
    return {
        "id": row.id,
        "stage": row.stage,
        "updated_at": row.updated_at,
        "workspace": data,
        "opportunity": dict(job) if job else None,
        "readiness": readiness,
        "approved": approved,
        "snapshots": history,
        "transitions": sorted(TRANSITIONS.get(row.stage, set())),
    }


@router.get(PREFIX + "/workspace", response_model=WorkspaceOut)
async def workspace(application_id: UUID, user: CurrentUser, db: DbSession):
    return await view(db, user, await _get_owned(db, _student_id(user), application_id))


@router.put(PREFIX + "/settings", response_model=WorkspaceOut)
async def settings(application_id: UUID, body: Settings, user: CurrentUser, db: DbSession):
    row, data = await locked(db, user, application_id, body)
    values = body.model_dump(mode="json", exclude={"expected_updated_at"})
    if any(data.get(k) != v for k, v in values.items()):
        if any(data[key] != values[key] for key in ("required_resume", "required_letter")):
            await invalidate(db, row, data, "Mandatory document requirements changed.")
        data.update(values)
        touch(db, row, data, "Application settings updated.")
    return await view(db, user, row)


@router.put(PREFIX + "/checklist/{item_id}", response_model=WorkspaceOut)
async def update_checklist(
    application_id: UUID, item_id: str, body: Item, user: CurrentUser, db: DbSession
):
    row, data = await locked(db, user, application_id, body)
    value = body.done
    if item_id not in CHECKLIST:
        if (
            len(item_id) > 80
            or not body.label
            or (item_id not in data["checklist"] and len(data["checklist"]) >= 100)
        ):
            raise AppError(422, "ITEM", "Provide a custom checklist label.")
        value = {"label": body.label.strip(), "required": body.required, "done": body.done}
    if data["checklist"].get(item_id) != value:
        prior = data["checklist"].get(item_id)
        if (
            item_id in CHECKLIST
            or body.required
            or (isinstance(prior, dict) and prior.get("required"))
        ):
            await invalidate(db, row, data, "Required checklist changed.")
        data["checklist"] = {**data["checklist"], item_id: value}
        touch(db, row, data, "Checklist changed.")
    return await view(db, user, row)


async def set_attachment(db, row, data, kind, ref):
    if data["archived"]:
        raise AppError(409, "ARCHIVED", "Restore the application before attaching a document.")
    refs = dict(data["attachments"])
    if ref:
        refs[kind] = ref
    else:
        refs.pop(kind, None)
    if refs != data["attachments"]:
        await invalidate(db, row, data, "Attached documents changed.")
        data["attachments"] = refs
        touch(db, row, data, "Document attachment changed.")


@router.put(PREFIX + "/attachments/{kind}", response_model=WorkspaceOut)
async def attachment(
    application_id: UUID,
    kind: Literal["resume", "letter"],
    body: Attachment,
    user: CurrentUser,
    db: DbSession,
):
    from app.api.v1.studio import load

    row, data = await locked(db, user, application_id, body)
    ref = None
    if body.document_id:
        document, _, _ = await load(db, user, body.document_id, body.version)
        job = await opportunity(db, row)
        if (
            document.kind != kind
            or document.archived
            or not job
            or (document.job_id != job.id and not (kind == "resume" and document.job_id is None))
        ):
            raise AppError(422, "DOCUMENT", "Choose an active document for this opportunity.")
        ref = {"id": str(body.document_id), "version": body.version}
    await set_attachment(db, row, data, kind, ref)
    return await view(db, user, row)


async def lock_package(db, row, data):
    # Serialize evidence, opportunity, profile and Studio changes with package evaluation.
    from app.services.career import lock_facts

    await lock_facts(db, row.student_id)
    await db.execute(
        text("SELECT id FROM profiles WHERE id=:uid FOR UPDATE"), {"uid": row.student_id}
    )
    await db.execute(
        text(
            "SELECT id FROM opportunities WHERE student_id=:uid AND application_id=:app FOR UPDATE"
        ),
        {"uid": row.student_id, "app": row.id},
    )
    for ref in sorted(data["attachments"].values(), key=lambda item: item["id"]):
        await db.execute(
            text("SELECT id FROM studio_documents WHERE student_id=:uid AND id=:id FOR UPDATE"),
            {"uid": row.student_id, "id": UUID(ref["id"])},
        )


@router.post(PREFIX + "/approve", response_model=WorkspaceOut)
async def approve(application_id: UUID, body: Approve, user: CurrentUser, db: DbSession):
    row, data = await locked(db, user, application_id, body)
    if data["archived"] or row.stage not in ("Preparing", "Ready for review", "Approved"):
        raise AppError(409, "STAGE", "Prepare this application before approving.")
    await lock_package(db, row, data)
    current = await view(db, user, row)
    ready = current["readiness"]
    if body.fingerprint != ready["fingerprint"] or not ready["ready"]:
        raise AppError(409, "READINESS", "The current package is incomplete or changed.")
    if current["approved"]:
        return current
    data["approval"] = await snapshot(
        db, row, "approval", {"fingerprint": ready["fingerprint"], **ready["package"]}
    )
    row.stage = "Approved"
    touch(db, row, data, "Application package approved.")
    return await view(db, user, row)


@router.post(PREFIX + "/revoke", response_model=WorkspaceOut)
async def revoke(application_id: UUID, body: Command, user: CurrentUser, db: DbSession):
    row, data = await locked(db, user, application_id, body)
    if data["approval"]:
        await invalidate(db, row, data, "Student revoked approval.")
        touch(db, row, data, "Local package approval revoked.")
    return await view(db, user, row)


@router.post(PREFIX + "/submit", response_model=WorkspaceOut)
async def record_submission(
    application_id: UUID, body: Submission, user: CurrentUser, db: DbSession
):
    row = await _get_owned(db, _student_id(user), application_id, lock=True)
    data = state(row)
    if data["submission"]:
        prior = next(
            item for item in await snapshots(db, row) if str(item["id"]) == data["submission"]
        )
        if (
            prior["payload"]["submitted_at"] == body.submitted_at.isoformat()
            and prior["payload"]["reference"] == body.reference
            and prior["payload"]["notes"] == body.notes
        ):
            return await view(db, user, row)
        raise AppError(409, "SUBMITTED", "A submission has already been recorded.")
    if row.updated_at != body.expected_updated_at:
        raise AppError(409, "STALE", "Application changed. Reload before continuing.")
    if body.submitted_at > now() + timedelta(minutes=1):
        raise AppError(422, "DATE", "Submission must have already occurred.")
    if data["archived"] or row.stage not in (
        "Interested",
        "Preparing",
        "Ready for review",
        "Approved",
        "Applied",
    ):
        raise AppError(409, "STAGE", "Submission cannot be recorded at this stage.")
    await lock_package(db, row, data)
    current = await view(db, user, row)
    if not body.historical and not current["approved"]:
        raise AppError(
            409,
            "APPROVAL",
            "Approve the current package or explicitly record an external historical submission.",
        )
    package = current["readiness"]["package"] if current["approved"] else None
    payload = {
        "approval": data["approval"] if package else None,
        "documents": package["documents"] if package else {},
        "requirements": package["requirements"] if package else [],
        "submitted_at": body.submitted_at.isoformat(),
        "reference": body.reference,
        "notes": body.notes,
        "historical": body.historical,
        "source": "student-recorded",
    }
    data["submission"] = await snapshot(db, row, "submission", payload)
    row.stage = "Applied"
    touch(db, row, data, "Student confirmed external submission.")
    return await view(db, user, row)


@router.post(PREFIX + "/archive/{archived}", response_model=WorkspaceOut)
async def archive(
    application_id: UUID, archived: bool, body: Command, user: CurrentUser, db: DbSession
):
    row, data = await locked(db, user, application_id, body)
    if data["archived"] != archived:
        data["archived"] = archived
        touch(db, row, data, "Application archived." if archived else "Application restored.")
    return await view(db, user, row)


@router.put(PREFIX + "/interviews/{event_id}", response_model=WorkspaceOut)
async def interview(
    application_id: UUID, event_id: UUID, body: Interview, user: CurrentUser, db: DbSession
):
    row, data = await locked(db, user, application_id, body)
    value = body.event.model_dump(mode="json")
    value["id"] = str(event_id)
    if body.event.kind in ("Custom", "Mock interview", "Study session"):
        raise AppError(422, "INTERVIEW", "Select an interview or assessment type.")
    if len(data["interviews"]) >= 100 and str(event_id) not in data["interviews"]:
        raise AppError(422, "LIMIT", "Interview limit reached.")
    data["interviews"] = {**data["interviews"], str(event_id): value}
    touch(db, row, data, "Interview schedule updated.")
    return await view(db, user, row)


@router.put(PREFIX + "/followups/{task_id}", response_model=WorkspaceOut)
async def followup(
    application_id: UUID, task_id: UUID, body: FollowUp, user: CurrentUser, db: DbSession
):
    row, data = await locked(db, user, application_id, body)
    if len(data["followups"]) >= 100 and str(task_id) not in data["followups"]:
        raise AppError(422, "LIMIT", "Follow-up limit reached.")
    prior = data["followups"].get(str(task_id), {})
    value = {
        **prior,
        **body.model_dump(mode="json", exclude={"expected_updated_at"}),
        "id": str(task_id),
    }
    data["followups"] = {**data["followups"], str(task_id): value}
    touch(db, row, data, "Follow-up task updated.")
    return await view(db, user, row)


@router.post(PREFIX + "/followups/{task_id}/draft", response_model=WorkspaceOut)
async def draft(application_id: UUID, task_id: UUID, body: Draft, user: CurrentUser, db: DbSession):
    row, data = await locked(db, user, application_id, body)
    task = dict(data["followups"].get(str(task_id), {}))
    if not task:
        raise AppError(404, "NOT_FOUND", "Follow-up unavailable.")
    if body.action == "generate":
        baseline = template(task["kind"], row.company, row.role)
        options = [
            baseline,
            baseline.replace("Hello,", "Dear hiring team,").replace(
                "Thank you for your time.", "Thank you for your consideration."
            ),
        ]
        task["draft"] = baseline
        task["execution"] = metadata()
        if body.assist:
            # Send only fixed generic alternatives; contextual details are inserted locally.
            generic = template(task["kind"], "COMPANY", "ROLE")
            variants = [
                generic,
                generic.replace("Hello,", "Dear hiring team,").replace(
                    "Thank you for your time.", "Thank you for your consideration."
                ),
            ]
            selected, task["execution"] = await request_ai(
                row.student_id,
                "followup",
                "Choose a professional alternative. Return one item with field='draft', index and the exact complete supplied alternative.",
                variants,
                lambda output: next(
                    (
                        {"index": item.index}
                        for item in output.items
                        if item.field == "draft"
                        and 0 <= item.index < len(variants)
                        and item.value == variants[item.index]
                    ),
                    None,
                ),
            )
            if selected:
                task["draft"] = options[selected["index"]]
        task["sent_at"] = None
    elif body.action == "save":
        task["draft"] = body.text
        task["sent_at"] = None
    else:
        if not task.get("draft"):
            raise AppError(422, "DRAFT", "Save a draft before recording manual sending.")
        task["sent_at"] = now().isoformat()
    data["followups"] = {**data["followups"], str(task_id): task}
    touch(db, row, data, "Follow-up draft updated.")
    return await view(db, user, row)


async def applications(db, user):
    return list(
        await db.scalars(
            select(TrackedApplication)
            .where(TrackedApplication.student_id == _student_id(user))
            .order_by(TrackedApplication.updated_at.desc())
        )
    )


@router.get("/career/analytics", response_model=AnalyticsOut)
async def analytics(user: CurrentUser, db: DbSession):
    rows = await applications(db, user)
    result = []
    for row in rows:
        data = state(row)
        job = await opportunity(db, row)
        assessment = await evaluate(db, user, row, data)
        current_approval = False
        if data["approval"]:
            current_approval = (
                any(
                    str(item["id"]) == data["approval"]
                    and item["payload"].get("fingerprint") == assessment["fingerprint"]
                    for item in await snapshots(db, row)
                )
                and assessment["ready"]
                and not data["archived"]
            )
        result.append(
            {
                "id": row.id,
                "company": row.company,
                "role": row.role,
                "stage": row.stage,
                "transitions": sorted(TRANSITIONS.get(row.stage, set())),
                "deadline": row.deadline,
                "updated_at": row.updated_at,
                "archived": data["archived"],
                "employment": data["employment"] or (job.job.get("employment") if job else ""),
                "location": data["location"] or (job.job.get("location") if job else ""),
                "approval": data["approval"] if current_approval else None,
                "eligibility": assessment["eligibility"],
                "ready": assessment["ready"],
                "compatibility": assessment["compatibility"],
                "followups": list(data["followups"].values()),
                "submitted": bool(data["submission"]),
            }
        )
    active = [row for row in result if not row["archived"]]
    counts = {stage: sum(row["stage"] == stage for row in active) for stage in TRANSITIONS}
    return {
        "applications": result,
        "counts": counts,
        "tracked": len(active),
        "recorded_submissions": sum(row["submitted"] for row in active),
        "approved_packages": sum(bool(row["approval"]) for row in active),
        "pending_reviews": sum(
            row["stage"] in ("Preparing", "Ready for review", "Approved") and not row["approval"]
            for row in active
        ),
        "pending_followups": sum(
            t["status"] == "pending" for row in active for t in row["followups"]
        ),
    }


@router.get("/career/calendar", response_model=list[CalendarEventOut])
async def calendar(user: CurrentUser, db: DbSession):
    records = (
        (
            await db.execute(
                text("SELECT id,payload,updated_at FROM career_calendar WHERE student_id=:uid"),
                {"uid": _student_id(user)},
            )
        )
        .mappings()
        .all()
    )
    events = [
        {**item.payload, "id": str(item.id), "updated_at": item.updated_at} for item in records
    ]
    for row in await applications(db, user):
        data = state(row)
        if data["archived"]:
            continue
        for kind, due in (
            ("Application deadline", row.deadline),
            ("Offer deadline", data["offer_deadline"]),
        ):
            if due:
                events.append(
                    {
                        "id": str(row.id) + "-" + kind,
                        "title": row.role + " at " + row.company,
                        "kind": kind,
                        "start": str(due),
                        "all_day": True,
                        "duration": 1,
                        "timezone": "UTC",
                        "status": "scheduled",
                        "application_id": str(row.id),
                    }
                )
        for event in data["interviews"].values():
            events.append({**event, "application_id": str(row.id)})
        for task in data["followups"].values():
            if task["status"] == "pending":
                events.append(
                    {
                        "id": task["id"],
                        "title": task["kind"] + " · " + row.company,
                        "kind": "Follow-up",
                        "start": task["due"],
                        "all_day": True,
                        "duration": 1,
                        "timezone": "UTC",
                        "status": "scheduled",
                        "application_id": str(row.id),
                    }
                )
    return sorted(events, key=lambda event: event["start"])


@router.put("/career/calendar/{event_id}", response_model=list[CalendarEventOut])
async def save_calendar(event_id: UUID, body: CalendarUpdate, user: CurrentUser, db: DbSession):
    uid = _student_id(user)
    await ProfileRepository(db).get_or_create(uid, user.email)
    args = {
        "uid": uid,
        "id": event_id,
        "payload": json.dumps(body.model_dump(mode="json", exclude={"expected_updated_at"})),
    }
    existing = (
        await db.execute(
            text(
                "SELECT updated_at,payload FROM career_calendar WHERE student_id=:uid AND id=:id FOR UPDATE"
            ),
            args,
        )
    ).first()
    if existing:
        if existing.updated_at != body.expected_updated_at:
            raise AppError(409, "STALE", "Calendar event changed.")
        if existing.payload.get("practice_session_id"):
            if body.kind != "Mock interview":
                raise AppError(
                    422, "EVENT", "Keep linked practice events distinct from employer interviews."
                )
            payload = json.loads(args["payload"])
            payload["practice_session_id"] = existing.payload["practice_session_id"]
            args["payload"] = json.dumps(payload)
        if existing.payload.get("roadmap_id"):
            if body.kind != "Study session":
                raise AppError(422, "EVENT", "Keep linked study events distinct.")
            payload = json.loads(args["payload"])
            payload.update(
                roadmap_id=existing.payload["roadmap_id"],
                activity_id=existing.payload["activity_id"],
            )
            args["payload"] = json.dumps(payload)
        await db.execute(
            text(
                "UPDATE career_calendar SET payload=CAST(:payload AS jsonb),updated_at=now() WHERE student_id=:uid AND id=:id"
            ),
            args,
        )
    else:
        result = await db.execute(
            text(
                "INSERT INTO career_calendar(id,student_id,payload) VALUES(:id,:uid,CAST(:payload AS jsonb)) ON CONFLICT DO NOTHING"
            ),
            args,
        )
        if not result.rowcount:
            raise AppError(409, "CONFLICT", "Choose a new calendar event ID.")
    return await calendar(user, db)


def escape_ics(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r", "")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def event_ics(event):
    if event["all_day"]:
        start = date.fromisoformat(event["start"])
        times = [
            "DTSTART;VALUE=DATE:" + start.strftime("%Y%m%d"),
            "DTEND;VALUE=DATE:" + (start + timedelta(days=1)).strftime("%Y%m%d"),
        ]
    else:
        start = datetime.fromisoformat(event["start"]).astimezone(UTC)
        times = [
            "DTSTART:" + start.strftime("%Y%m%dT%H%M%SZ"),
            "DTEND:" + (start + timedelta(minutes=event["duration"])).strftime("%Y%m%dT%H%M%SZ"),
        ]
    lines = [
        "BEGIN:VEVENT",
        "UID:"
        + escape_ics((event.get("application_id", "") + "-" + event["id"]).replace(" ", "-"))
        + "@nexora.local",
        "DTSTAMP:" + now().strftime("%Y%m%dT%H%M%SZ"),
        *times,
        "SUMMARY:" + escape_ics(event["title"]),
        "DESCRIPTION:" + escape_ics(event.get("notes", "")),
        "LOCATION:" + escape_ics(event.get("location", "")),
        "STATUS:" + ("CANCELLED" if event["status"] == "cancelled" else "CONFIRMED"),
        "END:VEVENT",
    ]
    return lines


def fold_ics(line):
    chunks, current = [], ""
    for char in line:
        if len((current + char).encode("utf-8")) > 75:
            chunks.append(current)
            current = " "
        current += char
    return "\r\n".join([*chunks, current])


@router.get("/career/calendar.ics")
async def export_calendar(user: CurrentUser, db: DbSession):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Nexora//Career Calendar//EN"]
    for event in await calendar(user, db):
        lines.extend(event_ics(event))
    lines.append("END:VCALENDAR")
    return Response(
        "\r\n".join(map(fold_ics, lines)) + "\r\n",
        media_type="text/calendar",
        headers={
            "Content-Disposition": 'attachment; filename="nexora-calendar.ics"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/career/notifications", response_model=list[NoticeOut])
async def notifications(user: CurrentUser, db: DbSession):
    uid = _student_id(user)
    statuses = dict(
        (
            await db.execute(
                text("SELECT key,status FROM career_notifications WHERE student_id=:uid"),
                {"uid": uid},
            )
        ).all()
    )
    result = []
    today = now().date()
    for event in await calendar(user, db):
        due = date.fromisoformat(event["start"][:10])
        if event["status"] == "scheduled" and due <= today + timedelta(days=7):
            key = event.get("application_id", "") + ":" + event["id"] + ":" + event["start"]
            result.append(
                {
                    "key": key,
                    "title": ("Overdue " if due < today else "Upcoming ")
                    + event["kind"]
                    + " · "
                    + event["title"],
                    "status": statuses.get(key, "unread"),
                    "application_id": event.get("application_id"),
                }
            )
    for row in await applications(db, user):
        data = state(row)
        if (data["approval"] or data["attachments"]) and not data["archived"]:
            current = await view(db, user, row)
            if data["approval"] and not current["approved"]:
                key = str(row.id) + ":stale:" + data["approval"]
                result.append(
                    {
                        "key": key,
                        "title": "Stale approval or document · " + row.role,
                        "status": statuses.get(key, "unread"),
                        "application_id": str(row.id),
                    }
                )
            for kind, doc in current["readiness"]["package"]["documents"].items():
                if not doc["approved"]:
                    key = str(row.id) + ":doc:" + kind + ":" + doc["id"] + ":" + str(doc["version"])
                    result.append(
                        {
                            "key": key,
                            "title": "Document requiring revalidation · " + row.role + " · " + kind,
                            "status": statuses.get(key, "unread"),
                            "application_id": str(row.id),
                        }
                    )
    return result


@router.put("/career/notifications/{key:path}")
async def notification(
    key: str, status: Literal["read", "unread", "dismissed"], user: CurrentUser, db: DbSession
):
    if not any(item["key"] == key for item in await notifications(user, db)):
        raise AppError(404, "NOT_FOUND", "Notification unavailable.")
    await ProfileRepository(db).get_or_create(_student_id(user), user.email)
    await db.execute(
        text(
            "INSERT INTO career_notifications(student_id,key,status) VALUES(:uid,:key,:status) ON CONFLICT(student_id,key) DO UPDATE SET status=excluded.status"
        ),
        {"uid": _student_id(user), "key": key, "status": status},
    )
    return {"key": key, "status": status}
