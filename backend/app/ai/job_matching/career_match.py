"""Adapt confirmed career records to the existing skill assessment engine."""

import hashlib
import json
import re
from datetime import UTC, datetime

from app.ai.job_intelligence.schemas import JobListing
from app.ai.job_matching.eligibility import career_eligibility
from app.ai.job_matching.scoring import _assess_skills, _canonical_skill, _skill_dimension
from app.ai.resume_intelligence.profile_schemas import EvidenceValue, StudentProfile
from app.ai.resume_intelligence.qualification import positive_excerpt

VERSION = "career-5.alias-2"


def fingerprint(profile):
    return hashlib.sha256(json.dumps(profile, sort_keys=True, default=str).encode()).hexdigest()


def current(result, stamp, revision):
    return bool(
        result
        and result["algorithm"] == VERSION
        and result["fingerprint"] == stamp
        and result["revision"] == revision
    )


TOPICS = {
    "Testing": r"\b(testing|tests|tested|quality assurance)\b",
    "Deployment": r"\b(deploy(?:ed|ment|ing)?|released|release automation)\b",
    "Architecture": r"\b(architecture|system design|microservices)\b",
    "Research": r"\b(research|researcher|experiments?)\b",
    "Accessibility": r"\b(accessibility|accessible|wcag)\b",
    "Data analysis": r"\b(analytics|data analysis|data visualization)\b",
    "Leadership": r"\b(leadership|mentor(?:ed|ing)|team lead|led a team)\b",
    "Published research": r"\b(publication|published research|journal paper|research paper)\b",
    "Web services": r"\b(backend|api|web service|microservices)\b",
    "Containerization": r"\b(containeri[sz](?:e|ed|ation)|docker|containers)\b",
    "Hackathons": r"\b(hackathon|hackathons)\b",
    "Competitions": r"\b(competition|contest|placement)\b",
    "Academic achievement": r"\b(academic award|scholarship|honou?rs)\b",
    "Certification": r"\b(certifi(?:ed|cation)|credential)\b",
}


def related_evidence(facts, job):
    """Report shared topics with citations, separately from proficiency and scores."""
    description = " ".join(str(job.get(key) or "") for key in ("title", "description"))
    references = []
    for fact in facts:
        if fact["type"] not in {"project", "experience", "achievement", "certification"}:
            continue
        data = fact["data"]
        passages = [
            ("Description", data.get("description")),
            ("Title", data.get("name") or data.get("position")),
            *(("Contribution", text) for text in data.get("responsibilities", [])),
            *(("Outcome", text) for text in data.get("achievements", [])),
        ]
        for label, pattern in TOPICS.items():
            if not re.search(pattern, description, re.IGNORECASE):
                continue
            match = next(
                (
                    (field, text)
                    for field, text in passages
                    if isinstance(text, str)
                    and re.search(pattern, positive_excerpt(text), re.IGNORECASE)
                ),
                None,
            )
            if match:
                references.append(
                    {
                        "topic": label,
                        "field": match[0],
                        "excerpt": match[1][:240],
                        "id": fact["id"],
                        "revision": fact["revision"],
                        "type": fact["type"],
                    }
                )
    return references[:40]


def classify_relevance(related):
    project = []
    achievements = []
    for item in related:
        if item["type"] == "project":
            project.append(
                {**item, "reason": "The job and the cited project passage name the same topic."}
            )
        if item["type"] in {"achievement", "certification"}:
            wording = item["excerpt"]
            if item["type"] == "certification":
                category = "Certification"
            elif re.search(
                r"\b(won|winner|received an award|awarded|first place|second place|scholarship)\b",
                wording,
                re.IGNORECASE,
            ):
                category = "Explicit award or placement"
            elif re.search(r"\b(participated|attended|participant)\b", wording, re.IGNORECASE):
                category = "Participation"
            elif item["topic"] == "Published research" and re.search(
                r"\b(published|publication)\b", wording, re.IGNORECASE
            ):
                category = "Published research"
            elif item["topic"] == "Leadership" and re.search(
                r"\b(led|mentored|team lead)\b", wording, re.IGNORECASE
            ):
                category = "Leadership"
            else:
                category = "Confirmed activity"
            achievements.append(
                {
                    **item,
                    "category": category,
                    "reason": "The cited activity matches a topic in the reviewed job.",
                }
            )
    return {"projects": project, "achievements": achievements}


def calculate(profile, job, revision):
    facts = [f for f in profile["facts"] if f["status"] == "confirmed"]
    eligibility, checks = career_eligibility(profile, job, facts)
    student = StudentProfile()
    refs = {}
    for f in facts:
        data = f["data"]
        values = []
        if f["type"] == "skill":
            values = (
                [data["name"]]
                if data.get("name")
                else [v for group in data.values() if isinstance(group, list) for v in group]
            )
        elif f["type"] in {"project", "experience"}:
            values = data.get("technologies", [])
        for value in values:
            if not isinstance(value, str) or not value.strip():
                continue
            student.skills.tools.append(
                EvidenceValue[str](value=value, source_text=value, evidence_status="explicit")
            )
            refs.setdefault(_canonical_skill(value), []).append(
                {
                    **{k: f[k] for k in ["id", "revision", "type", "source"]},
                    "label": data.get("name") or data.get("company") or value,
                    "value": value,
                }
            )
    listing = JobListing(
        job_id="reviewed",
        source_provider=job.get("source", "manual"),
        required_skills=job.get("required", []),
        preferred_skills=job.get("preferred", []),
    )
    assessed = _assess_skills(student, listing)
    components = []
    evidence = []
    gaps = []

    def component(name, score, weight, why):
        if score is not None:
            components.append(
                {"name": name, "score": round(score, 2), "weight": weight, "reason": why}
            )

    for group, skills, weight in [
        ("required", listing.required_skills, 70),
        ("preferred", listing.preferred_skills, 20),
    ]:
        dimension = _skill_dimension(group, skills, assessed, weight / 100)
        if skills:
            component(group, dimension.score or 0, weight, dimension.explanation)
        for skill in skills:
            matches = refs.get(_canonical_skill(skill), [])
            if matches and skill not in assessed["missing_" + group]:
                evidence.append({"skill": skill, "group": group, "references": matches})
            else:
                gaps.append(
                    {
                        "name": skill,
                        "group": group,
                        "reason": "No matching confirmed evidence",
                        "action": "Add a genuine skill or document its use in a project.",
                    }
                )
    prefs = profile.get("preferences", {})
    for field, key in [("mode", "work_modes"), ("employment", "employment_types")]:
        if prefs.get(key) and job.get(field):
            component(
                field,
                100 if job[field].casefold() in [v.casefold() for v in prefs[key]] else 0,
                5,
                "Profile preferences " + ", ".join(prefs[key]),
            )
    for check in checks:
        if check["status"] != "pass":
            gaps.append(
                {
                    "name": check["criterion"],
                    "group": "mandatory",
                    "reason": check["reason"],
                    "action": "Review the source and confirm your academic or experience details.",
                }
            )
    preference_notes = []
    location = job.get("location")
    preferred_locations = profile.get("eligible_locations") or []
    if location and preferred_locations:
        preferred = location.casefold() in {name.casefold() for name in preferred_locations}
        preference_notes.append({"field": "Location", "value": location, "aligned": preferred})
    title = job.get("title")
    roles = prefs.get("roles", [])
    if title and roles:
        preferred = title.casefold() in {role.casefold() for role in roles}
        preference_notes.append({"field": "Role", "value": title, "aligned": preferred})
    total = sum(c["weight"] for c in components)
    score = round(sum(c["weight"] * c["score"] for c in components) / total, 1) if total else None
    related = related_evidence(facts, job)
    return {
        "eligibility": eligibility,
        "checks": checks,
        "components": components,
        "score": score,
        "evidence": evidence,
        "gaps": gaps,
        "preferences": preference_notes,
        "related": related,
        "relevance": classify_relevance(related),
        "fingerprint": fingerprint(profile),
        "revision": revision,
        "algorithm": VERSION,
        "calculated": datetime.now(UTC).isoformat(),
    }

