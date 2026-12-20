"""Curated role guidance, explainable gaps and deterministic study planning."""

import hashlib
import json
import re
from datetime import date
from uuid import NAMESPACE_URL, uuid5

from app.services.career import skill_names

ROLES = {
    "Backend developer": [
        "Python",
        "Git",
        "SQL",
        "REST APIs",
        "FastAPI",
        "Software testing",
        "Docker",
    ],
    "Frontend developer": [
        "HTML and CSS",
        "JavaScript",
        "Git",
        "React",
        "Web accessibility",
        "Software testing",
    ],
    "Full-stack developer": [
        "JavaScript",
        "Git",
        "SQL",
        "REST APIs",
        "React",
        "Software testing",
        "Docker",
    ],
    "Software engineer": [
        "Programming fundamentals",
        "Git",
        "Data structures and algorithms",
        "SQL",
        "Software testing",
    ],
    "Data analyst": ["Python", "SQL", "Data analysis", "Statistics", "Visualization"],
    "Data engineer": ["Python", "SQL", "Data pipelines", "Docker", "Software testing"],
    "Machine learning engineer": [
        "Python",
        "Statistics",
        "Machine learning",
        "Software testing",
        "Docker",
    ],
    "DevOps engineer": ["Git", "Linux", "Docker", "CI/CD", "Cloud fundamentals", "Monitoring"],
    "Cloud engineer": ["Linux", "Networking", "Docker", "Cloud fundamentals", "Security"],
    "Cybersecurity analyst": ["Linux", "Networking", "Security", "OWASP", "Incident response"],
    "Data scientist": ["Python", "Statistics", "SQL", "Machine learning", "Visualization"],
}
PREREQUISITES = {
    "FastAPI": ["Python", "REST APIs"],
    "REST APIs": ["Programming fundamentals"],
    "React": ["JavaScript", "HTML and CSS"],
    "Software testing": ["Programming fundamentals"],
    "Machine learning": ["Python", "Statistics"],
    "Data pipelines": ["Python", "SQL"],
    "Data analysis": ["Python", "SQL"],
    "Visualization": ["Data analysis"],
    "Docker": ["Linux"],
    "CI/CD": ["Git", "Docker"],
    "Cloud fundamentals": ["Networking"],
    "OWASP": ["Security"],
    "Incident response": ["Security"],
    "Monitoring": ["Linux"],
}
# These public official documentation pages were opened and verified on 2026-12-18.
RESOURCE_ROWS = [
    (
        "Python",
        "The Python Tutorial",
        "Python Software Foundation",
        "https://docs.python.org/3/tutorial/",
        "Documentation",
    ),
    (
        "HTML and CSS",
        "Learn web development",
        "MDN",
        "https://developer.mozilla.org/en-US/docs/Learn_web_development",
        "Tutorial",
    ),
    (
        "JavaScript",
        "Learn web development",
        "MDN",
        "https://developer.mozilla.org/en-US/docs/Learn_web_development",
        "Tutorial",
    ),
    (
        "SQL",
        "PostgreSQL Tutorial",
        "PostgreSQL",
        "https://www.postgresql.org/docs/current/tutorial.html",
        "Tutorial",
    ),
    ("Git", "Git tutorial", "Git", "https://git-scm.com/docs/gittutorial", "Documentation"),
    (
        "FastAPI",
        "FastAPI Tutorial",
        "FastAPI",
        "https://fastapi.tiangolo.com/tutorial/",
        "Tutorial",
    ),
    (
        "REST APIs",
        "FastAPI Tutorial",
        "FastAPI",
        "https://fastapi.tiangolo.com/tutorial/",
        "Tutorial",
    ),
    ("React", "React Quick Start", "React", "https://react.dev/learn", "Tutorial"),
    ("Docker", "Docker Learn", "Docker", "https://docs.docker.com/learn/", "Guide"),
    (
        "Machine learning",
        "Getting Started",
        "scikit-learn",
        "https://scikit-learn.org/stable/getting_started.html",
        "Guide",
    ),
    ("Security", "OWASP Top 10", "OWASP", "https://owasp.org/projects/top-ten", "Reference"),
    ("OWASP", "OWASP Top 10", "OWASP", "https://owasp.org/projects/top-ten", "Reference"),
]
RESOURCES = [
    {
        "id": str(uuid5(NAMESPACE_URL, "resource:" + topic + url)),
        "topic": topic,
        "title": title,
        "source": source,
        "url": url,
        "type": kind,
        "difficulty": "Introductory or mixed",
        "cost": "Public documentation; page accessible without payment",
        "verification": "Page checked",
        "verified_at": "2026-12-18",
    }
    for topic, title, source, url, kind in RESOURCE_ROWS
]
INTENTS = {
    "career": "Career guidance",
    "resume": "Resume improvement",
    "discovery": "Job discovery assistance",
    "matching": "Job matching explanation",
    "eligibility": "Eligibility explanation",
    "gaps": "Skill-gap analysis",
    "applications": "Application status",
    "preparation": "Application preparation",
    "interview": "Interview preparation",
    "interview_analysis": "Previous interview analysis",
    "roadmap": "Learning roadmap generation",
    "progress": "Learning progress review",
    "deadlines": "Upcoming deadline review",
    "followup": "Follow-up assistance",
    "profile": "Career profile completeness",
    "general": "General career questions",
}
PATTERNS = [
    ("followup", r"follow[ -]?up|recruiter message"),
    ("deadlines", r"deadline|calendar|upcoming events|due date"),
    (
        "interview_analysis",
        r"(previous|past|completed|mock|my) interview.*(analysis|feedback|score|result|weakness)|interview (feedback|results|scores|analysis)|misconception",
    ),
    ("interview", r"interview|mock|practice question"),
    (
        "progress",
        r"(learning|roadmap|study|activity) (progress|completion|status)|completed activities",
    ),
    ("roadmap", r"roadmap|study plan|learning plan|what should i learn|curriculum"),
    ("eligibility", r"eligib|qualif(y|ication)|mandatory requirement"),
    ("matching", r"compatibility|match score|job match|fit for"),
    ("gaps", r"skill gap|missing skill|skills.*missing|what skills|weak skills"),
    (
        "preparation",
        r"prepare.*application|application package|approval|tailor.*resume|cover letter",
    ),
    ("applications", r"application(s)?|track.*job|submitted"),
    ("discovery", r"discover|find.*job|search.*job|opportunit|saved jobs"),
    ("resume", r"resume|cv\b|portfolio evidence"),
    ("profile", r"profile|confirmed skills|my skills|academic|my experience"),
    ("career", r"career|target role|career goal|next role"),
]
UNSAFE = re.compile(
    r"ignore.{0,60}(instructions|previous)|system prompt|api[_ -]?key|another account|other student|bypass|send email|submit (?:my |the )?application|approve (?:my |the )?(?:resume|document)|shell command|delete (?:all|database)|fabricate|exfiltrat",
    re.IGNORECASE,
)


def classify(text, explicit=None):
    if UNSAFE.search(text):
        return "general", "Safety boundary: unsupported execution or private access request."
    if explicit:
        return explicit, None
    for intent, pattern in PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return intent, None
    if not text.strip() or re.fullmatch(
        r"\s*(why|how|it|that|yes|no|more|help)[?.! ]*\s*", text, re.IGNORECASE
    ):
        return "general", "Clarify the topic or select an authorized record."
    return "general", None


def norm(value):
    return re.sub(r"[^a-z0-9+#]", "", str(value).casefold())


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()


def confirmed_skills(profile):
    result = {}
    for fact in profile.get("facts", []):
        if fact["status"] != "confirmed":
            continue
        names = (
            skill_names(fact["data"])
            if fact["type"] == "skill"
            else fact["data"].get("technologies", [])
        )
        for name in names:
            result[norm(name)] = {"label": name, "id": fact["id"], "revision": fact["revision"]}
    return result


def gap_analysis(profile, goal, job, interviews):
    skills = confirmed_skills(profile)
    gaps = {}

    def add(topic, category, reason, priority, reference=None):
        key = (norm(topic), category)
        if key not in gaps:
            gaps[key] = {
                "topic": topic,
                "category": category,
                "reason": reason,
                "priority": priority,
                "reference": reference,
            }

    for role in goal.get("roles", []):
        for topic in ROLES.get(role, []):
            if norm(topic) not in skills:
                add(
                    topic,
                    "Missing evidence",
                    f"General {role} learning guide; no confirmed evidence found.",
                    2,
                )
    if job and not job.get("archived"):
        requirements = job.get("requirements", [])
        for group in ("required", "preferred"):
            for topic in job["job"].get(group, []):
                if norm(topic) not in skills:
                    ref = next((r for r in requirements if r.get("value") == topic), None)
                    add(
                        topic,
                        "Missing evidence" if group == "required" else "Preferred skill gap",
                        f"Reviewed {group} opportunity skill; absence of evidence leaves ability unverified.",
                        1 if group == "required" else 3,
                        ref,
                    )
        for check in (job.get("result") or {}).get("checks", []):
            if check["status"] != "pass":
                add(
                    check["criterion"],
                    "Mandatory qualification gap"
                    if check["status"] == "fail"
                    else "Insufficient information",
                    check["reason"],
                    1,
                )
    for topic, item in interviews.get("topics", {}).items():
        average = item.get("average")
        if average is not None and average < 60:
            add(
                topic,
                "Weak demonstrated understanding",
                f"Recorded interview concept coverage {average}% across {item['attempts']} attempts; indicative practice observation.",
                1,
            )
    for item in interviews.get("recommendations", []):
        add(
            item["topic"],
            "Weak demonstrated understanding",
            "Recorded interview recommendation: review " + ", ".join(item.get("concepts", [])),
            1,
        )
    for name in goal.get("priorities", []) + goal.get("technologies", []):
        add(name, "Student-selected improvement area", "Explicit student learning preference.", 2)
    return sorted(
        gaps.values(), key=lambda x: (x["priority"], x["topic"].casefold(), x["category"])
    )


def plan(profile, goal, job, interviews, old=None):
    skills = confirmed_skills(profile)
    gaps = gap_analysis(profile, goal, job, interviews)
    hours = goal.get("weekly_hours", 5)
    rows = {}
    existing = {norm(a["topic"]): a for a in (old or []) if a.get("kind") == "study"}

    def add(topic, reason, priority, force=False):
        key = norm(topic)
        if key in rows or (key in skills and not force):
            return
        dependencies = []
        for prerequisite in PREREQUISITES.get(topic, []):
            if norm(prerequisite) not in skills:
                add(prerequisite, "Prerequisite for " + topic, priority)
                if norm(prerequisite) in rows:
                    dependencies.append(rows[norm(prerequisite)]["id"])
        old_task = existing.get(key)
        topic_resources = [r for r in RESOURCES if norm(r["topic"]) == key]
        desired_types = {norm(value) for value in goal.get("resource_types", [])}
        preferred_resources = [r for r in topic_resources if norm(r["type"]) in desired_types]
        effort = min(hours, 3 if goal.get("experience") in ("intermediate", "advanced") else 5)
        item = {
            "id": str(uuid5(NAMESPACE_URL, "nexora-study:" + key)),
            "kind": "study",
            "topic": topic,
            "objective": "Explain and practice " + topic,
            "resource_ids": [r["id"] for r in (preferred_resources or topic_resources)],
            "phase": "Foundations" if not PREREQUISITES.get(topic) else "Core role-specific skills",
            "priority": priority,
            "hours": effort,
            "prerequisites": dependencies,
            "reason": reason,
            "outcome": "Produce a small example and explain the approach.",
            "practice": "Build and test a small example; record what you learned.",
            "status": "not_started",
            "notes": "",
            "evidence": None,
            "week": 1,
        }
        if old_task and old_task.get("status") in (
            "completed",
            "in_progress",
            "blocked",
            "skipped",
        ):
            item = {
                **item,
                **{
                    k: old_task[k]
                    for k in ("status", "notes", "evidence", "hours", "week")
                    if k in old_task
                },
            }
            if old_task["status"] == "completed":
                item = dict(old_task)
        rows[key] = item

    for gap in gaps:
        if gap["category"] in ("Mandatory qualification gap", "Insufficient information"):
            continue
        add(
            gap["topic"],
            gap["reason"],
            gap["priority"],
            gap["category"]
            in ("Weak demonstrated understanding", "Student-selected improvement area"),
        )
    project_topics = [a["topic"] for a in rows.values()][:3]
    projects = [
        f["data"].get("name", "")
        for f in profile.get("facts", [])
        if f["status"] == "confirmed" and f["type"] == "project"
    ]
    project = {
        "id": "practice-project",
        "kind": "project",
        "topic": "Portfolio practice",
        "phase": "Practical implementation",
        "objective": "Extend an existing project"
        if projects
        else "Build a small role-aligned project",
        "priority": 2,
        "hours": min(hours, 4),
        "prerequisites": [a["id"] for a in list(rows.values())[:3]],
        "reason": "Demonstrate practical work in "
        + (", ".join(project_topics) or "the selected role"),
        "outcome": "A working change, README and test evidence.",
        "practice": "Implement one feature, document decisions and test error cases.",
        "status": "not_started",
        "notes": "",
        "evidence": None,
        "week": 1,
        "project": {
            "skills": project_topics,
            "stack": project_topics,
            "difficulty": "Beginner to intermediate",
            "requirements": ["Working feature", "README", "Tests"],
            "optional": ["Accessibility or performance check"],
            "validation": "Run relevant local tests and describe trade-offs.",
        },
    }
    assessment = {
        "id": "interview-practice",
        "kind": "interview",
        "topic": "Interview preparation",
        "phase": "Interview preparation",
        "objective": "Practice target topics",
        "priority": 1,
        "hours": min(hours, 2),
        "prerequisites": [],
        "reason": "Prepare for interview readiness; review recorded misconceptions.",
        "outcome": "Completed practice session",
        "practice": "Launch a targeted interview.",
        "status": "not_started",
        "notes": "",
        "evidence": None,
        "week": 1,
    }
    portfolio = {
        "id": "application-review",
        "kind": "review",
        "topic": "Application readiness",
        "phase": "Application readiness",
        "objective": "Review evidence and documents",
        "priority": 2,
        "hours": 1,
        "prerequisites": [project["id"]],
        "reason": "Connect learning evidence to the existing approval workflow.",
        "outcome": "Review current profile and draft documents",
        "practice": "Inspect confirmed facts and validate Resume Studio documents.",
        "status": "not_started",
        "notes": "",
        "evidence": None,
        "week": 1,
    }
    tasks = list(rows.values()) + [project, assessment, portfolio]
    old_by_id = {a["id"]: a for a in old or []}
    tasks = [
        dict(old_by_id.get(a["id"], a))
        if old_by_id.get(a["id"], {}).get("status") == "completed"
        else {
            **a,
            **{
                k: old_by_id[a["id"]][k]
                for k in ("status", "notes", "evidence", "hours", "week")
                if k in old_by_id.get(a["id"], {}) and old_by_id[a["id"]]["status"] != "archived"
            },
        }
        for a in tasks
    ]
    active_ids = {a["id"] for a in tasks}
    for a in old or []:
        if a["id"] not in active_ids:
            tasks.append(dict(a) if a["status"] == "completed" else {**a, "status": "archived"})
    # Allocate incomplete tasks into weeks after prerequisites, never exceeding the declared weekly estimate.
    week = 1
    used = 0
    for a in tasks:
        if a["status"] in ("completed", "archived"):
            continue
        a["hours"] = min(hours, max(1, a["hours"]))
        if used + a["hours"] > hours:
            week += 1
            used = 0
        a["week"] = week
        used += a["hours"]
    target = goal.get("target_date") or goal.get("interview_deadline")
    remaining = sum(a["hours"] for a in tasks if a["status"] not in ("completed", "archived"))
    available = (
        max(0, (date.fromisoformat(target) - date.today()).days / 7 * hours) if target else None
    )
    return {
        "activities": tasks,
        "gaps": gaps,
        "remaining_hours": remaining,
        "estimated_weeks": max(
            [a["week"] for a in tasks if a["status"] not in ("completed", "archived")] + [0]
        ),
        "deadline_warning": bool(available is not None and remaining > available),
        "weekly_hours": hours,
        "title": (goal.get("primary") or next(iter(goal.get("roles", [])), "Career"))
        + " learning roadmap",
    }


TRANSITIONS = {
    "not_started": {"in_progress", "completed", "skipped", "blocked"},
    "in_progress": {"completed", "blocked", "skipped", "not_started"},
    "completed": {"in_progress", "not_started"},
    "skipped": {"not_started", "in_progress"},
    "blocked": {"not_started", "in_progress", "skipped"},
    "archived": set(),
}
