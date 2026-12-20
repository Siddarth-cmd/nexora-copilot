"""Deterministic application lifecycle and package evaluation."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text

from app.ai.resume_tailoring.studio import digest, validate
from app.core.errors import AppError

TRANSITIONS = {
    "Interested": {"Preparing", "Withdrawn", "Closed"},
    "Preparing": {"Interested", "Ready for review", "Withdrawn", "Closed"},
    "Ready for review": {"Preparing", "Withdrawn", "Closed"},
    "Approved": {"Preparing", "Withdrawn", "Closed"},
    "Applied": {"Assessment", "Interview", "Offer", "Rejected", "Withdrawn", "Closed"},
    "Assessment": {"Interview", "Offer", "Rejected", "Withdrawn", "Closed"},
    "Interview": {"Assessment", "Offer", "Rejected", "Withdrawn", "Closed"},
    "Offer": {"Offer accepted", "Offer declined", "Withdrawn", "Closed"},
    "Offer accepted": {"Closed"},
    "Offer declined": {"Closed"},
    "Rejected": {"Closed"},
    "Withdrawn": {"Closed"},
    "Closed": set(),
}
CHECKLIST = {
    "requirements": "Review job requirements",
    "eligibility": "Review eligibility",
    "deadline": "Review deadline",
    "instructions": "Review employer instructions",
    "package": "Review final package",
}
TEMPLATES = {
    "status inquiry": "I am writing to ask whether there is an update on my application.",
    "recruiter introduction": "I would like to introduce myself and express my interest in the role.",
    "post-interview thank-you": "Thank you for considering my application.",
    "requested documents": "I am writing regarding the application documentation.",
    "offer clarification": "I would appreciate clarification about the terms of the opportunity.",
    "interview confirmation": "I am writing regarding interview arrangements.",
    "custom": "I would appreciate any information you can share regarding this opportunity.",
}


def now():
    return datetime.now(UTC)


def transition_allowed(previous, next_stage):
    return previous == next_stage or next_stage in TRANSITIONS.get(previous, set())


def state(row):
    data = dict(row.workspace or {})
    for key, value in {
        "checklist": {},
        "attachments": {},
        "followups": {},
        "interviews": {},
        "required_resume": True,
        "required_letter": False,
        "archived": False,
        "notes": "",
        "employment": "",
        "location": "",
        "approval": None,
        "submission": None,
        "offer_deadline": None,
    }.items():
        data.setdefault(key, value)
    return data


def checklist(data):
    return [
        {
            "id": key,
            "label": label,
            "required": True,
            "done": bool(data["checklist"].get(key)),
            "system": False,
        }
        for key, label in CHECKLIST.items()
    ] + [
        {"id": key, **item, "system": False}
        for key, item in data["checklist"].items()
        if key not in CHECKLIST
    ]


async def opportunity(db, row):
    return (
        (
            await db.execute(
                text(
                    "SELECT id,source,job,revision,archived FROM opportunities WHERE student_id=:uid AND application_id=:id"
                ),
                {"uid": row.student_id, "id": row.id},
            )
        )
        .mappings()
        .first()
    )


async def evaluate(db, user, row, data):
    from app.ai.job_intelligence.requirements import job_requirements
    from app.ai.job_matching.career_match import calculate
    from app.api.v1.jobs import profile_for
    from app.api.v1.studio import load, material

    job = await opportunity(db, row)
    profile = await profile_for(user, db)
    blockers, recommendations = [], []
    match = None
    requirements = []
    if job:
        match = calculate(profile, job.job, job.revision)
        requirements = job.job.get("requirement_evidence") or job_requirements(
            job.job, job.id, job.source
        )
        if job.archived:
            blockers.append("Opportunity is archived.")
        if match["eligibility"] == "Ineligible" or any(
            check["status"] != "pass" for check in match["checks"]
        ):
            blockers.append("Mandatory eligibility is " + match["eligibility"].lower() + ".")
        elif not match["checks"]:
            recommendations.append(
                "No explicit machine-checkable eligibility criteria; review employer instructions."
            )
        if any(g["group"] == "required" for g in match["gaps"]):
            blockers.append("Required skill evidence is missing.")
    else:
        blockers.append("Link a reviewed opportunity before package approval.")
    if job and (
        row.company != job.job["company"]
        or row.role != job.job["title"]
        or str(row.posting_url or "").rstrip("/") != str(job.job.get("url") or "").rstrip("/")
    ):
        blockers.append("Application company, role and URL must correspond to the opportunity.")
    if not row.company or not row.role or not row.posting_url:
        blockers.append("Company, role and external application URL are required.")
    if row.deadline and row.deadline < now().date():
        blockers.append("Application deadline has passed.")
    if job and job.job.get("deadline") and job.job["deadline"] < now().date().isoformat():
        blockers.append("Opportunity deadline has passed.")
    items = checklist(data)
    for item in items:
        if item["required"] and not item["done"]:
            blockers.append("Checklist: " + item["label"])
    docs = {}
    for kind in ("resume", "letter"):
        required = data["required_" + kind]
        ref = data["attachments"].get(kind)
        if not ref:
            if required:
                blockers.append("Attach a " + kind + " version.")
            else:
                recommendations.append("Optional " + kind + " is not attached.")
            continue
        try:
            document, version, _ = await load(db, user, UUID(ref["id"]), ref["version"])
            fresh, _ = await material(db, user, document.kind, document.job_id, version.content)
            report = validate(version.content, fresh)
            valid = bool(
                document.kind == kind
                and not document.archived
                and document.head == version.number
                and version.digest == digest(version.content)
                and version.approved_at
                and report == version.report
                and not report["errors"]
                and job
                and (document.job_id == job.id or (kind == "resume" and document.job_id is None))
            )
            docs[kind] = {
                **ref,
                "title": document.title,
                "digest": version.digest,
                "report": report,
                "approved": valid,
                "approved_at": version.approved_at.isoformat() if version.approved_at else None,
                "evidence": [
                    block["ref"]
                    for block in version.content["blocks"]
                    if block["visible"] and block.get("ref")
                ],
            }
        except AppError:
            valid = False
            docs[kind] = {**ref, "approved": False}
        if not valid:
            blockers.append(
                "Attached "
                + kind
                + " needs current validation, approval and opportunity correspondence."
            )
    system_items = [
        {
            "id": "sys-" + kind,
            "label": kind.capitalize() + " prepared and approved",
            "required": data["required_" + kind],
            "done": bool(docs.get(kind, {}).get("approved")),
            "system": True,
        }
        for kind in ("resume", "letter")
    ]
    system_items.extend(
        [
            {
                "id": "sys-validation",
                "label": "Document validation",
                "required": False,
                "done": bool(docs) and all(doc["approved"] for doc in docs.values()),
                "system": True,
            },
            {
                "id": "sys-external",
                "label": "External submission confirmed by student",
                "required": False,
                "done": bool(data["submission"]),
                "system": True,
            },
            {
                "id": "sys-record",
                "label": "Record submission",
                "required": False,
                "done": bool(data["submission"]),
                "system": True,
            },
        ]
    )
    snapshot = {
        "application": str(row.id),
        "student": str(row.student_id),
        "opportunity": str(job.id) if job else None,
        "job_revision": job.revision if job else None,
        "requirements": requirements,
        "match": {k: v for k, v in match.items() if k != "calculated"} if match else None,
        "profile_evidence": [{"id": f["id"], "revision": f["revision"]} for f in profile["facts"]],
        "documents": docs,
        "checklist": items + system_items,
        "required_resume": data["required_resume"],
        "required_letter": data["required_letter"],
        "company": row.company,
        "role": row.role,
        "url": row.posting_url,
        "deadline": row.deadline.isoformat() if row.deadline else None,
    }
    relevant = {
        **snapshot,
        "checklist": [
            item
            for item in snapshot["checklist"]
            if item["required"] or item["id"] in ("sys-resume", "sys-letter", "sys-validation")
        ],
    }
    return {
        "ready": not blockers,
        "blockers": blockers,
        "recommendations": recommendations,
        "fingerprint": digest(relevant),
        "package": snapshot,
        "eligibility": match["eligibility"] if match else "Uncertain",
        "compatibility": match["score"] if match else None,
    }


def template(kind, company, role):
    return f"Hello,\n\n{TEMPLATES[kind]} The position is {role} at {company}.\n\nThank you for your time.\nKind regards"
