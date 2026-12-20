from uuid import uuid4

import pytest

from app.ai.job_intelligence.requirements import job_requirements, sign_review, verify_review
from app.ai.job_matching.career_match import calculate
from app.ai.resume_intelligence.parser import _join_ocr_fragments
from app.ai.resume_tailoring.studio import Draft, build, revise, validate
from benchmark_studio import inputs


def test_requirements_persist_attribution_and_revision():
    uid = uuid4()
    data = {
        "description": "Degree: BTech\nSQL is preferred.",
        "degree": "BTech",
        "preferred": ["SQL"],
    }
    original = job_requirements(data, uid, "manual")
    assert original == job_requirements(data, uid, "manual", original)
    changed = job_requirements({**data, "degree": "MTech"}, uid, "manual", original)
    before = next(row for row in original if row["category"] == "degree")
    after = next(row for row in changed if row["category"] == "degree")
    assert before["excerpt"] == "Degree: BTech"
    assert after["id"] == before["id"] and after["revision"] == 2
    assert after["source_type"] == "student_entry" and after["excerpt"] is None
    assert (
        next(row for row in changed if row["category"] == "preferred")["classification"]
        == "preferred"
    )


def test_required_experience_uses_relevant_union_only():
    def fact(n, kind, start, end, skill):
        return {
            "id": str(n),
            "revision": 2,
            "type": "experience",
            "status": "confirmed",
            "source": "student",
            "data": {
                "kind": kind,
                "start": start,
                "end": end,
                "position": "Engineer",
                "technologies": [skill],
            },
        }

    profile = {
        "details": {},
        "facts": [
            fact(1, "employment", "2020-01-01", "2022-01-01", "Python"),
            fact(2, "employment", "2021-01-01", "2023-01-01", "Python"),
            fact(3, "internship", "2010-01-01", "2019-01-01", "Python"),
            fact(4, "employment", "2010-01-01", "2019-01-01", "SQL"),
        ],
    }
    job = {"experience_kind": "Professional employment", "experience_focus": "Python", "years": 4}
    result = calculate(profile, job, 1)
    evidence = result["checks"][0]["evidence"]
    assert result["eligibility"] == "Uncertain"
    assert evidence["years"] == pytest.approx(3, abs=0.01)
    assert {x["id"] for x in evidence["references"]} == {"1", "2"}
    assert calculate(profile, {**job, "years": 2}, 1)["eligibility"] == "Eligible"


def test_supported_bullet_addition_uses_server_confirmed_evidence():
    base = build(*inputs(1), "resume")
    source = next(item for item in base["blocks"] if item["key"].endswith(".description"))
    key = source["key"].split(".")[0] + ".bullet-custom-" + str(uuid4())
    changes = [{k: b[k] for k in ("key", "text", "visible", "decision")} for b in base["blocks"]]
    changes.append({"key": key, "text": source["original"].rstrip(".") + "."})
    request = Draft(
        version=1,
        template=base["template"],
        size=base["size"],
        changes=changes,
        additions=[{"key": key, "evidence": [source["key"]]}],
    )
    saved = revise(base, request, base)
    assert validate(saved, base)["errors"] == []
    assert next(b for b in saved["blocks"] if b["key"] == key)["ref"]["supports"] == [source["key"]]
    request.changes[-1].text = "Led 400 staff"
    with pytest.raises(ValueError, match="not supported"):
        revise(base, request, base)


def test_assisted_review_receipt_is_bound_to_owner_and_text():
    owner = uuid4()
    opportunity = uuid4()
    description = "Candidates should bring practical Python knowledge."
    citations = [
        {"field": "preferred", "value": "Python", "excerpt": description, "uncertain": False}
    ]
    receipt = sign_review(owner, description, citations)
    assert verify_review(receipt, owner, description) == citations
    assert verify_review(receipt, uuid4(), description) == []
    assert verify_review(receipt, owner, description + " updated") == []
    assert verify_review(receipt[:-1], owner, description) == []
    job = {"description": description, "preferred": ["Python"]}
    result = job_requirements(job, opportunity, "manual", citations=citations)
    assert result[0]["method"] == "assisted_review"
    assert result == job_requirements(job, opportunity, "manual", result, preserve_ai=True)
    changed = job_requirements(
        {**job, "preferred": ["SQL"]}, opportunity, "manual", result, preserve_ai=True
    )
    assert changed[0]["source_type"] == "student_entry" and changed[0]["excerpt"] is None


def test_ocr_joins_adjacent_line_fragments_without_crossing_a_column_gutter():
    rows = [
        (20, 10, 110, 26, "Description: Built"),
        (122, 10, 211, 26, "a campus map."),
        (280, 10, 340, 26, "Education"),
        (20, 36, 80, 52, "Projects"),
    ]
    assert [row[-1] for row in _join_ocr_fragments(rows)] == [
        "Description: Built a campus map.",
        "Education",
        "Projects",
    ]
