"""Bounded context retrieval through existing owner-scoped domain services."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text

from app.ai.job_matching.career_match import fingerprint as profile_stamp
from app.api.v1 import application_workflow, interviews, jobs, profile, studio
from app.api.v1.applications import _get_owned
from app.core.errors import AppError
from app.services.application_workflow import opportunity, state
from app.services.career_plan import confirmed_skills, gap_analysis


async def one(db, sql, args):
    return (await db.execute(text(sql), args)).mappings().first()


async def rows(db, sql, args):
    return [dict(r) for r in (await db.execute(text(sql), args)).mappings()]


async def goal_for(db, uid):
    row = await one(db, "SELECT * FROM career_goals WHERE student_id=:uid", {"uid": uid})
    return (
        {"revision": row.revision, **row.config}
        if row
        else {
            "revision": 0,
            "roles": [],
            "primary": None,
            "experience": "fresher",
            "weekly_hours": 5,
            "technologies": [],
            "priorities": [],
            "target_date": None,
            "interview_deadline": None,
            "resource_types": [],
            "budget": "free-first",
        }
    )


async def owned_plan(db, uid, plan_id, lock=False):
    row = await one(
        db,
        "SELECT * FROM career_roadmaps WHERE student_id=:uid AND id=:id"
        + (" FOR UPDATE" if lock else ""),
        {"uid": uid, "id": plan_id},
    )
    if not row:
        raise AppError(404, "NOT_FOUND", "Roadmap unavailable.")
    return row


def ref(kind, id, label, revision, path):
    return {
        "type": kind,
        "id": str(id),
        "label": str(label),
        "revision": str(revision),
        "path": path,
    }


async def collect(user, db, context, intent, lock=False):
    uid = UUID(user.id)
    ctx = context.model_dump(mode="json") if hasattr(context, "model_dump") else context
    result = {"intent": intent, "refs": []}
    # Confirm each explicitly selected object, including when it is irrelevant to this particular intent.
    career = await jobs.profile_for(user, db)
    record = await profile.get_workspace(user, db)
    prof = record.profile
    goal = await goal_for(db, uid)
    result["goal"] = goal
    result["profile_stamp"] = profile_stamp(career)
    if intent in (
        "profile",
        "resume",
        "career",
        "gaps",
        "roadmap",
        "matching",
        "eligibility",
        "preparation",
    ):
        facts = [fact for fact in record.facts if fact.status == "confirmed"]
        result["profile"] = {
            "name": prof.full_name,
            "branch": prof.branch,
            "degree": prof.details.degree,
            "roles": prof.preferences.roles,
            "completeness": record.completeness.percentage,
            "missing": record.completeness.recommendations,
            "skills": list(confirmed_skills(career).values())[:40],
            "facts": len(facts),
            "pending": sum(f.status == "pending_confirmation" for f in record.facts),
        }
        result["refs"].append(
            ref("profile", uid, "Career profile", prof.updated_at, "/app/profile")
        )
        for fact in facts[:30]:
            label = (
                fact.data.get("name")
                or fact.data.get("title")
                or fact.data.get("position")
                or fact.type
            )
            result["refs"].append(ref("fact", fact.id, label, fact.revision, "/app/profile"))
    app = None
    if ctx.get("application_id"):
        app = await _get_owned(db, uid, UUID(ctx["application_id"]), lock=lock)
        linked = await opportunity(db, app)
        if linked and ctx.get("job_id") and str(linked.id) != ctx["job_id"]:
            raise AppError(422, "CONTEXT", "Select the same application and opportunity.")
        if linked:
            ctx = {**ctx, "job_id": str(linked.id)}
    if ctx.get("job_id"):
        job = await jobs.owned(db, user, UUID(ctx["job_id"]), lock)
        presented = jobs.present(job, result["profile_stamp"])
        # Deliberately select reviewed fields; descriptions and external snippets are excluded.
        result["job"] = {
            "id": str(job.id),
            "revision": job.revision,
            "saved": job.saved,
            "archived": job.archived,
            "application_id": str(job.application_id) if job.application_id else None,
            "source": job.source,
            "state": presented["state"],
            "stale": presented["stale"],
            "job": {
                key: job.job.get(key)
                for key in (
                    "title",
                    "company",
                    "required",
                    "preferred",
                    "deadline",
                    "employment",
                    "location",
                )
            },
            "requirements": [
                {k: v for k, v in r.items() if k in ("id", "revision", "value", "status")}
                for r in presented["requirements"]
            ][:50],
            "result": presented["result"],
        }
        result["refs"].append(
            ref(
                "job",
                job.id,
                job.job["title"] + " at " + job.job["company"],
                job.revision,
                "/app/jobs/" + str(job.id),
            )
        )
    if app:
        workspace = await application_workflow.view(db, user, app)
        data = state(app)
        result["application"] = {
            "id": str(app.id),
            "role": app.role,
            "company": app.company,
            "stage": app.stage,
            "revision": app.updated_at.isoformat(),
            "deadline": str(app.deadline) if app.deadline else None,
            "archived": data["archived"],
            "approved": workspace["approved"],
            "readiness": {
                k: workspace["readiness"][k] for k in ("ready", "blockers", "eligibility")
            },
            "followups": [
                {"id": t["id"], "kind": t["kind"], "due": t["due"], "status": t["status"]}
                for t in data["followups"].values()
            ][:20],
        }
        result["refs"].append(
            ref(
                "application",
                app.id,
                app.role + " at " + app.company,
                app.updated_at,
                "/app/applications/" + str(app.id),
            )
        )
    if ctx.get("interview_id"):
        interview = await interviews.get_owned(db, user, UUID(ctx["interview_id"]), lock)
        result["interview"] = {
            "id": str(interview.id),
            "revision": interview.revision,
            "status": interview.status,
            "mode": interview.config["mode"],
            "report": interview.report,
        }
        result["refs"].append(
            ref(
                "interview",
                interview.id,
                "Interview " + interview.config["mode"],
                interview.revision,
                "/app/interview-prep/" + str(interview.id),
            )
        )
    if ctx.get("document_id"):
        doc, item, _ = await studio.load(
            db, user, UUID(ctx["document_id"]), ctx.get("document_version")
        )
        view = await studio.detail(doc.id, user, db, item.number)
        result["document"] = {
            "id": str(doc.id),
            "title": doc.title,
            "version": item.number,
            "head": doc.head,
            "approved": view["approved"],
            "archived": doc.archived,
            "findings": view["findings"],
        }
        result["refs"].append(ref("document", doc.id, doc.title, item.number, "/app/studio"))
    plan_row = (
        await owned_plan(db, uid, UUID(ctx["roadmap_id"]), lock) if ctx.get("roadmap_id") else None
    )
    if not plan_row and intent in ("roadmap", "progress", "gaps"):
        plan_row = await one(
            db,
            "SELECT * FROM career_roadmaps WHERE student_id=:uid AND status='active'",
            {"uid": uid},
        )
    if plan_row:
        result["roadmap"] = {
            "id": str(plan_row.id),
            "revision": plan_row.revision,
            "status": plan_row.status,
            "title": plan_row.title,
            "activities": plan_row.activities,
            "context": plan_row.context,
        }
        result["refs"].append(
            ref(
                "roadmap",
                plan_row.id,
                plan_row.title,
                plan_row.revision,
                "/app/roadmap?plan=" + str(plan_row.id),
            )
        )
    if intent in ("applications", "preparation", "followup"):
        result["applications"] = (await application_workflow.analytics(user, db))["applications"][
            :30
        ]
        for item in result["applications"]:
            result["refs"].append(
                ref(
                    "application",
                    item["id"],
                    item["role"],
                    item["updated_at"],
                    "/app/applications/" + str(item["id"]),
                )
            )
    if intent in ("interview", "deadlines", "roadmap", "preparation", "followup"):
        today = datetime.now(UTC).date()
        events = await application_workflow.calendar(user, db)
        result["calendar"] = [
            {
                k: v
                for k, v in e.items()
                if k
                in (
                    "id",
                    "title",
                    "kind",
                    "start",
                    "status",
                    "application_id",
                    "practice_session_id",
                    "timezone",
                )
            }
            for e in events
            if e["status"] == "scheduled" and e["start"][:10] >= str(today)
        ][:20]
        for e in result["calendar"]:
            result["refs"].append(ref("event", e["id"], e["title"], e["start"], "/app/calendar"))
    if intent in ("interview", "interview_analysis", "roadmap", "gaps", "career", "progress"):
        result["interviews"] = await interviews.analytics(user, db)
    if intent in ("roadmap", "gaps", "career", "matching", "preparation"):
        result["gaps"] = gap_analysis(
            career, goal, result.get("job"), result.get("interviews", {})
        )[:50]
    if intent == "discovery":
        result["jobs"] = [
            {**dict(row), "id": str(row["id"])}
            for row in await rows(
                db,
                "SELECT id,revision,saved,archived,job->>'title' AS title, job->>'company' AS company FROM opportunities WHERE student_id=:uid AND archived=false ORDER BY created_at DESC LIMIT 30",
                {"uid": uid},
            )
        ]
        for job in result["jobs"]:
            result["refs"].append(
                ref("job", job["id"], job["title"], job["revision"], "/app/jobs/" + job["id"])
            )
    unique = {}
    for r in result["refs"]:
        unique[(r["type"], r["id"])] = r
    result["refs"] = list(unique.values())[:60]
    return result, career


def respond(context, clarification=None):
    intent = context["intent"]
    job = context.get("job")
    app = context.get("application")
    doc = context.get("document")
    prof = context.get("profile", {})
    interview = context.get("interview")
    roadmap = context.get("roadmap")
    output = []
    suggestions = []
    if clarification:
        return {
            "text": clarification
            + " You can select a career profile, opportunity, application, interview, resume version or roadmap.",
            "suggestions": [],
            "references": [],
        }
    if intent in ("career", "profile", "resume"):
        output.append(f"Career profile completeness: {prof.get('completeness', 0)}%.")
        output.append(
            "Confirmed skills: "
            + (
                ", ".join(str(s["label"]) for s in prof.get("skills", []))
                or "No confirmed skills recorded"
            )
            + "."
        )
        output.append(
            f"Confirmed facts: {prof.get('facts', 0)}. Pending facts: {prof.get('pending', 0)}; they require student review."
        )
        output.extend(prof.get("missing", [])[:4])
        if doc:
            output.append(
                f"{doc['title']} v{doc['version']}: "
                + ("currently approved." if doc["approved"] else "review or validation is needed.")
            )
        suggestions.append({"label": "Review profile", "path": "/app/profile"})
    elif intent in ("matching", "eligibility", "gaps"):
        if not job and intent in ("matching", "eligibility"):
            return {
                "text": "Select the reviewed opportunity you want to discuss.",
                "suggestions": [{"label": "Choose opportunity", "path": "/app/jobs"}],
                "references": [],
            }
        if job:
            output.append(f"{job['job']['title']} at {job['job']['company']}.")
            if job["stale"] or not job["result"]:
                output.append(
                    "Compatibility has changed or has not been calculated. Recalculate against current confirmed evidence."
                )
                suggestions.append({"label": "Recalculate match", "action": "recalculate_match"})
            else:
                result = job["result"]
                output.append(
                    f"Recorded compatibility: {result['score'] if result['score'] is not None else 'Unavailable'}. Eligibility: {result['eligibility']}."
                )
                for check in result["checks"][:8]:
                    output.append(f"{check['criterion']}: {check['status']} — {check['reason']}.")
            output.append(
                "Reviewed required skills: "
                + (", ".join(job["job"].get("required") or []) or "No explicit required skills")
                + "."
            )
            suggestions.extend(
                [
                    {"label": "Save opportunity", "action": "save_opportunity"},
                    {"label": "Track application", "action": "track_application"},
                ]
            )
        for gap in context.get("gaps", [])[:10]:
            output.append(f"{gap['topic']} — {gap['category']}. {gap['reason']}")
        if not context.get("gaps") and intent == "gaps":
            output.append(
                "No gap is recorded for the selected context. Select a target role or reviewed opportunity."
            )
        suggestions.append({"label": "Open Roadmap Centre", "path": "/app/roadmap"})
    elif intent == "discovery":
        output.append("Authorized opportunities already in your workspace:")
        output.extend(
            f"{j['title']} at {j['company']} ({'saved' if j['saved'] else 'reviewed'})"
            for j in context.get("jobs", [])
        )
        if not context.get("jobs"):
            output.append("No reviewed opportunities yet.")
        suggestions.append({"label": "Explore job discovery", "path": "/app/jobs"})
    elif intent in ("applications", "preparation", "followup"):
        if app:
            output.append(f"{app['role']} at {app['company']}: {app['stage']}.")
            output.append(
                "Package approval is current."
                if app["approved"]
                else "Package approval is not current."
            )
            output.extend(app["readiness"]["blockers"][:8])
            for task in app["followups"]:
                output.append(f"Follow-up: {task['kind']}, due {task['due']}, {task['status']}.")
            suggestions.append({"label": "Prepare follow-up draft", "action": "followup_draft"})
            suggestions.append(
                {"label": "Open application", "path": "/app/applications/" + app["id"]}
            )
        else:
            output.extend(
                f"{a['role']} at {a['company']}: {a['stage']}."
                for a in context.get("applications", [])
                if not a["archived"]
            )
            if not output:
                output.append(
                    "No active applications are recorded. Select or track an opportunity."
                )
            suggestions.append({"label": "Open tracker", "path": "/app/applications"})
    elif intent in ("interview", "interview_analysis"):
        if interview:
            report = interview["report"]
            output.append(f"Selected interview is {interview['status']}.")
            if report:
                output.append(
                    f"Observed technical concept coverage: {report['average'] if report['average'] is not None else 'Unscored'}. Recorded responses: {report['answers']}."
                )
                output.append(
                    "Recorded improvement areas: "
                    + (", ".join(report["weaknesses"]) or "None listed")
                    + "."
                )
            else:
                output.append("No completed report is available.")
        elif intent == "interview_analysis":
            return {
                "text": "Select the completed interview you want to review.",
                "suggestions": [{"label": "Interview history", "path": "/app/interview-prep"}],
                "references": [],
            }
        for event in context.get("calendar", [])[:5]:
            if "interview" in event["kind"].lower() or event["kind"] == "Assessment":
                output.append(f"{event['title']} on {event['start']}.")
        for rec in context.get("interviews", {}).get("recommendations", [])[:5]:
            output.append("Recorded practice topic: " + rec["topic"] + ".")
        if not output:
            output.append(
                "No upcoming interview or recorded practice recommendation found; choose a role or job to prepare."
            )
        suggestions.extend(
            [
                {"label": "Open targeted practice", "action": "targeted_practice"},
                {"label": "Schedule mock interview", "path": "/app/interview-prep"},
            ]
        )
    elif intent in ("roadmap", "progress"):
        if roadmap:
            tasks = roadmap["activities"]
            active = [a for a in tasks if a["status"] != "archived"]
            output.append(
                f"{roadmap['title']}: {sum(a['status'] == 'completed' for a in active)}/{len(active)} activities completed."
            )
            output.extend(
                f"{a['topic']}: {a['status']}, estimated {a['hours']} hours." for a in active[:8]
            )
            suggestions.append({"label": "Preview roadmap revision", "action": "revise_roadmap"})
        else:
            output.append(
                "No active learning roadmap. Choose a role and weekly availability to create a personalized plan."
            )
        output.extend(
            f"{g['topic']} — {g['category']}: {g['reason']}" for g in context.get("gaps", [])[:5]
        )
        suggestions.append({"label": "Create roadmap preview", "action": "create_roadmap"})
    elif intent == "deadlines":
        output.extend(
            f"{e['title']} ({e['kind']}) — {e['start']}." for e in context.get("calendar", [])[:12]
        )
        if not output:
            output.append("No upcoming scheduled events or deadlines are recorded.")
        suggestions.append({"label": "Open Calendar", "path": "/app/calendar"})
    else:
        output.append(
            "Ask about your profile, a reviewed opportunity, applications, interviews, deadlines or learning plan. Select the relevant context for personal facts. For an unsupported open-ended request, use one of these structured topics."
        )
        suggestions.extend(
            [
                {"label": "Review profile", "path": "/app/profile"},
                {"label": "Learning roadmap", "path": "/app/roadmap"},
            ]
        )
    return {"text": "\n".join(output), "suggestions": suggestions, "references": context["refs"]}
