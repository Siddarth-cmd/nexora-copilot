"""Durable source attribution for reviewed opportunity requirements."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import UTC, datetime
from uuid import UUID, uuid5

from app.ai.job_intelligence.opportunities import extract, requirement_lines

_REVIEW_KEY = secrets.token_bytes(32)

MANDATORY = {
    "required",
    "qualifications",
    "degree",
    "branch",
    "year",
    "cgpa",
    "scale",
    "backlogs",
    "years",
    "max_years",
    "authorization",
    "availability",
    "relocation",
    "required_mode",
    "certificate",
    "residence",
    "deadline",
    "experience_kind",
    "experience_focus",
}
PREFERRED = {"preferred", "preferred_qualifications"}
INFORMATION = {"location", "mode", "employment", "salary"}


def normalized(value):
    return " ".join(str(value).split()).casefold()


def sign_review(uid, description, citations):
    # A short-lived, owner-bound proof of review. It is never persisted.
    payload = json.dumps(
        {
            "owner": str(uid),
            "description": hashlib.sha256(description.encode()).hexdigest(),
            "expires": int(time.time()) + 1800,
            "citations": [item for item in citations if not item["uncertain"]][:60],
        },
        separators=(",", ":"),
    ).encode()
    if len(payload) > 18_000:
        return None
    encoded = base64.urlsafe_b64encode(payload)
    return (encoded + b"." + hmac.digest(_REVIEW_KEY, encoded, "sha256").hex().encode()).decode()


def verify_review(receipt, uid, description):
    if not receipt:
        return []
    try:
        encoded, signature = receipt.encode().split(b".", 1)
        expected = hmac.digest(_REVIEW_KEY, encoded, "sha256").hex().encode()
        if not hmac.compare_digest(signature, expected):
            return []
        value = json.loads(base64.urlsafe_b64decode(encoded))
        if (
            value["owner"] != str(uid)
            or value["expires"] < time.time()
            or value["description"] != hashlib.sha256(description.encode()).hexdigest()
        ):
            return []
        return value["citations"]
    except (ValueError, UnicodeError):
        return []


def job_requirements(job, opportunity_id, source, previous=(), citations=(), preserve_ai=False):
    prior = {row["id"]: row for row in previous}
    explicit = {}
    if source == "manual":
        for line in requirement_lines(job["description"]):
            for field, result in extract(line).items():
                for value in result if isinstance(result, list) else [result]:
                    explicit.setdefault((field, normalized(value)), line.strip())
    assisted = {(item["field"], normalized(item["value"])): item["excerpt"] for item in citations}
    updated = datetime.now(UTC).isoformat()
    records = []
    for field in sorted(MANDATORY | PREFERRED | INFORMATION):
        values = job.get(field)
        if values is None:
            continue
        for value in values if isinstance(values, list) else [values]:
            key = normalized(value) if isinstance(values, list) else "field"
            requirement_id = str(uuid5(UUID(str(opportunity_id)), f"{field}:{key}"))
            excerpt = explicit.get((field, normalized(value)))
            if isinstance(value, (int, float)) and not excerpt:
                excerpt = explicit.get((field, normalized(float(value))))
            old = prior.get(requirement_id)
            ai_excerpt = assisted.get((field, normalized(value)))
            if (
                not ai_excerpt
                and preserve_ai
                and old
                and old.get("method") == "assisted_review"
                and old["value"] == value
            ):
                ai_excerpt = old["excerpt"]
            method = (
                "explicit_parser"
                if excerpt
                else "assisted_review"
                if ai_excerpt
                else ("manual_review" if source == "manual" else "feed")
            )
            excerpt = excerpt or ai_excerpt
            item = {
                "id": requirement_id,
                "opportunity_id": str(opportunity_id),
                "category": field,
                "value": value,
                "classification": (
                    "mandatory"
                    if field in MANDATORY
                    else "preferred"
                    if field in PREFERRED
                    else "informational"
                ),
                "excerpt": excerpt,
                "source_type": "manual_description"
                if excerpt
                else ("student_entry" if source == "manual" else "provider_reference"),
                "source_url": job.get("url"),
                "method": method,
                "review_state": "reviewed" if source == "manual" else "unreviewed",
                "status": "active",
                "removed_at": None,
            }
            if old and all(old.get(name) == value for name, value in item.items()):
                records.append(old)
            else:
                records.append(
                    {
                        **item,
                        "revision": old["revision"] + 1 if old else 1,
                        "updated_at": updated,
                    }
                )
    return records


def update_requirement_ledger(job, opportunity_id, source, previous=None, citations=()):
    """Append immutable snapshots while keeping only active criteria in matching."""
    previous = previous or {}
    active = previous.get("requirement_evidence")
    if active is None:
        active = job_requirements(previous, opportunity_id, source) if previous else []
    active = [{**row, "status": "active", "removed_at": None} for row in active]
    history = list(previous.get("requirement_history", []))
    versioned = {(row["id"], row["revision"]) for row in history}
    for row in active:
        if (row["id"], row["revision"]) not in versioned:
            history.append(row)
    by_id = {row["id"]: row for row in history}
    reviewed = job_requirements(
        job,
        opportunity_id,
        source,
        by_id.values(),
        citations,
        previous.get("description") == job.get("description"),
    )
    reviewed = list({row["id"]: row for row in reviewed}.values())
    new = {row["id"] for row in reviewed}
    for row in reviewed:
        if row != by_id.get(row["id"]):
            history.append(row)
    timestamp = datetime.now(UTC).isoformat()
    for row in active:
        if row["id"] not in new:
            history.append(
                {
                    **row,
                    "revision": row["revision"] + 1,
                    "status": "archived",
                    "removed_at": timestamp,
                    "updated_at": timestamp,
                }
            )
    return {**job, "requirement_evidence": reviewed, "requirement_history": history}
