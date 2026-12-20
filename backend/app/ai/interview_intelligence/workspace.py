"""Persistent-coach question selection and bounded evidence evaluation."""

import re
from collections import Counter
from datetime import UTC, datetime

from app.ai.interview_intelligence.bank import (
    BEHAVIORAL,
    HR,
    LEVELS,
    PROJECT,
    TECHNICAL,
    VERSION,
    coding_bank,
    discussion_bank,
    technical_bank,
)
from app.ai.interview_intelligence.interview_service import _adjust_difficulty
from app.services.ai_gateway import metadata, request_ai, sanitize
from app.services.career import skill_names

MODE_LABELS = {
    "general": "General mock interview",
    "technical": "Technical interview",
    "hr": "HR interview",
    "behavioral": "Behavioral interview",
    "project": "Project defense",
    "resume": "Resume-based interview",
    "job": "Job-specific interview",
    "coding": "Coding and problem-solving",
    "mixed": "Mixed interview",
    "weakness": "Targeted weakness practice",
}
ALIASES = {
    "fastapi": "REST APIs",
    "django": "REST APIs",
    "flask": "REST APIs",
    "api": "REST APIs",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "postgresql": "SQL",
    "mysql": "SQL",
    "sqlite": "SQL",
    "database": "Database management systems",
    "javascript": "JavaScript and TypeScript",
    "typescript": "JavaScript and TypeScript",
    "react": "Web development",
    "html": "Web development",
    "css": "Web development",
    "docker": "DevOps fundamentals",
    "kubernetes": "DevOps fundamentals",
    "aws": "Cloud fundamentals",
    "dsa": "Data structures and algorithms",
    "oop": "Object-oriented programming",
    "os": "Operating systems",
    "networking": "Computer networks",
    "testing": "Software testing",
    "security": "Cybersecurity fundamentals",
}
RUBRIC_VERSION = "concept-and-structure-1"


def now():
    return datetime.now(UTC)


def canonical_topic(value):
    key = value.casefold().strip()
    return ALIASES.get(key) or next((topic for topic in TECHNICAL if topic.casefold() == key), None)


def evidence_ref(fact):
    data = fact["data"]
    return {
        "id": fact["id"],
        "revision": fact["revision"],
        "type": fact["type"],
        "label": str(
            data.get("name")
            or data.get("title")
            or data.get("position")
            or data.get("institution")
            or fact["type"]
        )[:160],
    }


def pool(config, profile, job, match, weak):
    mode = config["mode"]
    facts = [f for f in profile["facts"] if f["status"] == "confirmed"]
    technical = technical_bank()
    skill_refs = {}
    for fact in facts:
        data = fact["data"]
        names = skill_names(data) if fact["type"] == "skill" else data.get("technologies", [])
        for skill in names:
            topic = canonical_topic(skill)
            if topic:
                skill_refs.setdefault(topic, []).append(evidence_ref(fact))
    requirements = {}
    if job:
        for group in ("required", "preferred"):
            for value in job.get(group, []):
                topic = canonical_topic(value)
                if topic:
                    reference = next(
                        (
                            r
                            for r in job.get("requirement_evidence", [])
                            if r.get("value") == value and r.get("status", "active") == "active"
                        ),
                        None,
                    )
                    requirements.setdefault(topic, []).append(
                        {
                            "value": value,
                            "group": group,
                            **(
                                {"id": reference["id"], "revision": reference["revision"]}
                                if reference
                                else {}
                            ),
                        }
                    )
    gaps = {canonical_topic(g["name"]) for g in (match or {}).get("gaps", [])}
    requested = [canonical_topic(t) or t for t in config["topics"]]
    role = config.get("role", "").casefold()
    role_topics = [
        topic
        for keyword, topic in {
            "backend": "REST APIs",
            "front": "Web development",
            "data": "SQL",
            "python": "Python",
            "java": "Java",
            "devops": "DevOps fundamentals",
            "cloud": "Cloud fundamentals",
            "security": "Cybersecurity fundamentals",
            "test": "Software testing",
        }.items()
        if keyword in role
    ]
    target = list(
        dict.fromkeys(
            requested
            or (weak if mode == "weakness" else [])
            or list(requirements)
            or list(skill_refs)
            or role_topics
        )
    )
    if target and (requested or mode in ("job", "weakness", "resume")):
        selected = [q for q in technical if q["topic"] in target]
        technical = selected or technical
    for question in technical:
        topic = question["topic"]
        question["evidence"] = skill_refs.get(topic, [])
        question["requirements"] = requirements.get(topic, [])
        question["priority"] = (
            3 * (topic in gaps)
            + 2 * bool(question["requirements"])
            + bool(question["evidence"])
            + 4 * (topic in target)
            + 2 * (topic in weak)
        )
    projects = []
    for fact in facts:
        if fact["type"] not in (
            "project",
            "experience",
            "achievement",
            "certification",
            "education",
        ):
            continue
        if mode == "project" and fact["type"] != "project":
            continue
        ref = evidence_ref(fact)
        for i, (topic, prompt) in enumerate(PROJECT if fact["type"] == "project" else PROJECT[:4]):
            projects.append(
                {
                    "id": f"evidence-{fact['id']}-{i}",
                    "topic": topic,
                    "kind": "project",
                    "difficulty": LEVELS[i % 3],
                    "text": f"Regarding your confirmed {fact['type']} record “{ref['label']}”: {prompt}",
                    "concepts": [],
                    "misconceptions": [],
                    "evidence": [ref],
                    "requirements": [],
                    "priority": 5,
                }
            )
    if not projects and mode in ("project", "resume"):
        projects = [
            {**q, "text": "Consider a project or practical task you know. " + q["text"]}
            for q in discussion_bank(PROJECT, "project")
        ]
    behavioral = discussion_bank(BEHAVIORAL, "behavioral")
    hr = discussion_bank(HR, "hr")
    coding = coding_bank()
    if mode == "technical":
        questions = technical
    elif mode == "job":
        questions = technical + (hr if not requested else [])
    elif mode == "behavioral":
        questions = behavioral
    elif mode == "hr":
        questions = hr + behavioral
    elif mode == "project":
        questions = projects
    elif mode == "resume":
        questions = projects + technical
    elif mode == "coding":
        questions = coding
    elif mode == "weakness":
        questions = technical + [
            q for q in behavioral + hr + coding + projects if q["topic"] in target
        ]
        if requested:
            questions = [q for q in questions if q["topic"] in requested]
    else:
        questions = (
            technical
            + behavioral
            + hr
            + (projects if mode == "mixed" else [])
            + (coding if mode == "mixed" else [])
        )
    if requested and mode != "weakness":
        questions = [q for q in questions if q["topic"] in requested]
    return [
        {
            **q,
            "bank_version": VERSION,
            "evidence": q.get("evidence", []),
            "requirements": q.get("requirements", []),
            "priority": q.get("priority", 0),
        }
        for q in questions[:200]
    ]


def choose(questions, history, configured_difficulty):
    used = {turn["question"]["id"] for turn in history}
    available = [q for q in questions if q["id"] not in used]
    if not available:
        return None
    difficulty = configured_difficulty
    reason = "Initial question prioritized from selected topics and confirmed context."
    target = None
    if history:
        last = history[-1]
        score = last["evaluation"]["score"]
        difficulty = _adjust_difficulty(last["question"]["difficulty"], score)
        same = last["question"]["topic"]
        already_reinforced = len(history) >= 2 and history[-2]["question"]["topic"] == same
        if score is not None and score < 45 and not already_reinforced:
            target = same
            reason = "Foundational clarification after limited or conflicting concept coverage."
        elif score is not None and score >= 80 and not already_reinforced:
            target = same
            reason = "Deeper follow-up after strong observed concept coverage."
        else:
            reason = "Rotate topics for coverage; bounded follow-up and difficulty."
        if not any(q["topic"] == target for q in available):
            target = None
    counts = Counter(turn["question"]["topic"] for turn in history)
    kinds = Counter(turn["question"]["kind"] for turn in history)
    selected = min(
        available,
        key=lambda q: (
            0 if target and q["topic"] == target else 1,
            abs(LEVELS.index(q["difficulty"]) - LEVELS.index(difficulty)),
            counts[q["topic"]],
            kinds[q["kind"]],
            -q["priority"],
            q["id"],
        ),
    )
    return {
        **selected,
        "selection_reason": reason,
        "target_difficulty": difficulty,
        "generation": metadata(),
    }


def phrase_pattern(value):
    return r"(?<![\w])" + re.escape(value).replace(r"\ ", r"\s+") + r"(?![\w])"


def positive_match(answer, alternative):
    for match in re.finditer(phrase_pattern(alternative), answer, re.IGNORECASE):
        before = re.split(r"[.!?;\n]", answer[max(0, match.start() - 42) : match.start()])[-1]
        if not re.search(
            r"\b(?:not|never|without|cannot|can't|isn't|aren't|no|unlike)\b(?:\W+\w+){0,4}\W*$",
            before,
            re.IGNORECASE,
        ):
            return match.group()
    return None


def concept_matches(answer, concepts):
    hits = []
    for criterion in concepts:
        for alternative in criterion.split("|"):
            quote = positive_match(answer, alternative)
            if quote:
                hits.append({"concept": criterion.split("|")[0], "excerpt": quote})
                break
    return hits


STAR = {
    "Situation": r"\b(situation|context|during|when|while|in my|at college|project)\b",
    "Task": r"\b(task|goal|responsible|needed|assigned|objective)\b",
    "Action": r"\b(I (?:implemented|did|developed|worked|tested|asked|created|organized|decided|learned|built|communicated|helped|resolved|checked|wrote|changed|explained)|action|my approach)\b",
    "Result": r"\b(result|outcome|learned|improved|completed|achieved|reduced|delivered|feedback)\b",
}


def evaluate(question, answer, skipped=False, code="", language=None):
    kind = question["kind"]
    text = answer.strip()
    concepts = question["concepts"]
    hits = concept_matches(text, concepts)
    mistakes = [m for m in question["misconceptions"] if positive_match(text, m)]
    missing = [
        c.split("|")[0] for c in concepts if c.split("|")[0] not in {h["concept"] for h in hits}
    ]
    score = None
    dimensions = {}
    limitations = [
        "Textual rubric observations are indicative; they cannot verify complete technical correctness or authentic experience."
    ]
    method = "Deterministic assessment"
    review = False
    if skipped or not (text or code.strip()):
        limitations.append("Skipped or empty answer; no score.")
    elif sanitize(text) == "[excluded]":
        limitations.append("Suspicious instructions excluded from automated evaluation.")
        review = True
        hits, mistakes, missing = [], [], [c.split("|")[0] for c in concepts]
    elif kind == "technical":
        coverage = round(100 * len(hits) / len(concepts), 1) if concepts else 0
        if mistakes:
            coverage = min(coverage, 35)
        if len(re.findall(r"\w+", text)) < 5 and hits:
            limitations.append("Very short response; mention alone is insufficient for a score.")
            review = True
        else:
            score = coverage
        dimensions = {"Observed concept coverage": coverage, "Known misconceptions": len(mistakes)}
        if not hits and not mistakes:
            if not re.search(
                r"\b(?:i (?:do not|don.t) know|no idea|not sure)\b", text, re.IGNORECASE
            ):
                score = None
            review = True
            limitations.append(
                "No matching concepts found; alternative correct explanations may need manual review."
            )
        elif mistakes:
            limitations.append("A listed misconception was stated; review the explanation.")
    elif kind == "coding":
        hits = concept_matches(text + "\n" + code, concepts)
        missing = [
            c.split("|")[0] for c in concepts if c.split("|")[0] not in {h["concept"] for h in hits}
        ]
        dimensions = {"Observed approach signals": len(hits)}
        limitations.append(
            "Code review only. Execution, correctness tests and complexity verification are unavailable."
        )
        review = True
    else:
        hits = [
            {"concept": section, "excerpt": match.group()}
            for section, pattern in STAR.items()
            if (match := re.search(pattern, text, re.IGNORECASE))
        ]
        missing = [section for section in STAR if section not in {h["concept"] for h in hits}]
        dimensions = {"STAR structure coverage": round(100 * len(hits) / 4, 1)}
        limitations.append(
            "STAR cues are approximate. Claims, individual contribution and outcomes require manual review."
        )
        review = True
    return {
        "rubric": RUBRIC_VERSION,
        "method": method,
        "score": score,
        "dimensions": dimensions,
        "hits": hits,
        "missing": missing,
        "misconceptions": mistakes,
        "manual_review": review,
        "limitations": limitations,
        "reference_outline": [c.split("|")[0] for c in concepts] or list(STAR),
        "recommendations": [
            "Review " + item + " and explain it in your own words." for item in missing
        ]
        + ["Correct the misconception: " + item for item in mistakes],
        "execution": metadata(),
    }


async def assisted_question(uid, question, enabled):
    if not enabled:
        return question
    # No candidate context is passed to external AI. Offer generic safe phrasing choices.
    safe_question = (
        question["text"]
        if question["kind"] in ("technical", "coding", "behavioral", "hr")
        else "QUESTION"
    )
    variants = [
        "In your own words: " + safe_question,
        "Explain your reasoning: " + safe_question,
    ]
    choices = [{"id": f"Q{i}", "wording": text} for i, text in enumerate(variants)]
    result, execution = await request_ai(
        uid,
        "interview_question",
        "Choose the clearest wording from the two supplied choices. Return exactly one item. "
        "Use field='question', index=0 or 1, value='Q0' or 'Q1' matching the index. "
        "Do not copy or rewrite the wording. Return the short choice ID.",
        choices,
        lambda output: next(
            (
                {"index": x.index}
                for x in output.items
                if x.field in ("question", "choice")
                and 0 <= x.index < len(choices)
                and (
                    x.value.casefold() == choices[x.index]["id"].casefold()
                    or x.value == variants[x.index]
                )
            ),
            None,
        ),
    )
    question["generation"] = execution
    if result:
        question["text"] = variants[result["index"]].replace(safe_question, question["text"], 1)
    return question


async def assisted_evaluation(uid, question, answer, local, enabled):
    if not enabled:
        return local
    safe = sanitize(answer)
    if (
        not safe
        or safe == "[excluded]"
        or "[private]" in safe
        or safe != answer[:2000]
        or question["kind"] != "technical"
    ):
        local["execution"] = {
            **metadata(True),
            "reason": "Answer unsuitable for external text review",
        }
        return local
    supported = {hit["concept"]: hit["excerpt"] for hit in local["hits"]}
    criteria = [c.split("|")[0] for c in question["concepts"]]

    def accept(output):
        observations = []
        for item in output.items:
            if item.field != "concept" or item.index >= len(criteria):
                continue
            concept = criteria[item.index]
            if (
                concept in supported
                and item.value in safe
                and supported[concept].casefold() in item.value.casefold()
            ):
                observations.append({"concept": concept, "excerpt": item.value})
        return observations or None

    result, execution = await request_ai(
        uid,
        "interview_evaluate",
        "Identify only expected concepts explicitly explained in the answer. Return items field='concept', zero-based concept index and exact short quote from the answer. Do not score or infer.",
        {"criteria": criteria, "answer": safe},
        accept,
    )
    local["execution"] = execution
    if result:
        local["method"] = "Hybrid assessment"
        local["provider_observations"] = result
    return local


def summarize(history):
    scores = [
        turn["evaluation"]["score"] for turn in history if turn["evaluation"]["score"] is not None
    ]
    topics = {}
    for turn in history:
        name = turn["question"]["topic"]
        evaluation = turn["evaluation"]
        item = topics.setdefault(
            name, {"attempts": 0, "scores": [], "missing": [], "misconceptions": []}
        )
        item["attempts"] += 1
        if evaluation["score"] is not None:
            item["scores"].append(evaluation["score"])
        item["missing"] = list(dict.fromkeys(item["missing"] + evaluation["missing"]))
        item["misconceptions"] = list(
            dict.fromkeys(item["misconceptions"] + evaluation["misconceptions"])
        )
    for item in topics.values():
        item["average"] = (
            round(sum(item["scores"]) / len(item["scores"]), 1) if item["scores"] else None
        )
    weaknesses = [
        name
        for name, item in topics.items()
        if item["missing"]
        or item["misconceptions"]
        or (item["average"] is not None and item["average"] < 60)
    ]
    return {
        "rubric": RUBRIC_VERSION,
        "average": round(sum(scores) / len(scores), 1) if scores else None,
        "scored_answers": len(scores),
        "answers": len(history),
        "topics": topics,
        "strengths": [
            name
            for name, item in topics.items()
            if item["average"] is not None and item["average"] >= 80
        ],
        "weaknesses": weaknesses,
        "difficulty": dict(Counter(t["question"]["difficulty"] for t in history)),
        "recommendations": [
            {"topic": name, "concepts": topics[name]["missing"], "done": False}
            for name in weaknesses
        ],
        "limitations": [
            "Average uses scored technical concept coverage only. Behavioral, coding and project review are separately reported."
        ],
    }
