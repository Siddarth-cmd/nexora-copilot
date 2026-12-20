from uuid import uuid4

import pytest

from app.ai.job_intelligence.jooble import JoobleIndiaProvider
from app.ai.job_intelligence.providers import JobProviderError
from app.ai.job_intelligence.requirements import update_requirement_ledger
from app.ai.job_matching.career_match import calculate
from app.ai.resume_tailoring.studio import build, supported, supported_bullet, validate
from benchmark_studio import inputs


def test_requirement_removal_and_reactivation_remain_resolvable():
    uid = uuid4()
    original = {"description": "Python is required.", "required": ["Python"]}
    first = update_requirement_ledger(original, uid, "manual")
    second = update_requirement_ledger({**original, "required": []}, uid, "manual", first)
    third = update_requirement_ledger(original, uid, "manual", second)
    prior, removed, restored = third["requirement_history"]
    assert prior["excerpt"] == "Python is required." and prior == first["requirement_history"][0]
    assert prior["id"] == removed["id"] == restored["id"]
    assert [item["revision"] for item in [prior, removed, restored]] == [1, 2, 3]
    assert removed["status"] == "archived" and removed["removed_at"]
    assert restored["status"] == "active" and restored["removed_at"] is None
    assert second["requirement_evidence"] == []
    assert update_requirement_ledger(original, uid, "manual", third) == third


def test_cross_record_bullet_preserves_independent_attribution():
    profile, facts, job = inputs(1)
    for index, fact in enumerate(f for f in facts if f["type"] == "project"):
        fact["data"]["description"] = f"Tested the model for project {index}."
    draft = build(profile, facts, job, "resume")
    lookup = {row["key"]: row for row in draft["blocks"]}
    first, second = [row["key"] for row in lookup.values() if row["key"].endswith(".description")][
        :2
    ]
    key = "highlights.bullet-custom-" + str(uuid4())
    bullet = supported_bullet(key, [first, second], lookup)
    refs = bullet["ref"]["cross_record"]
    assert refs[0]["id"] != refs[1]["id"]
    assert all(ref["heading"] in bullet["text"] for ref in refs)
    assert not supported(
        bullet, "These projects achieved 400% growth using each other's technology."
    )
    draft["blocks"].append(bullet)
    fresh = build(profile, facts, job, "resume")
    assert not validate(draft, fresh)["errors"]
    fresh["blocks"] = [row for row in fresh["blocks"] if row["key"] != second]
    assert validate(draft, fresh)["errors"]
    lookup[first] = {**lookup[first], "original": "Did not deploy the service."}
    with pytest.raises(ValueError, match="positively"):
        supported_bullet(key, [first, second], lookup)


def test_jooble_only_returns_attributed_links_and_public_display_fields():
    def fetch(key, query, limit):
        assert (key, query, limit) == ("controlled_key", "intern", 25)
        valid = {
            "title": "Intern",
            "company": "Fixture",
            "location": "Pune",
            "type": "Part time",
            "link": "https://in.jooble.org/jdp/123",
            "snippet": "do not retain",
        }
        return {"jobs": [valid, {**valid, "link": "https://untrusted.test/post"}]}

    provider = JoobleIndiaProvider(fetch)
    with pytest.raises(JobProviderError, match="authorized"):
        provider.search("intern", limit=30)
    rows = provider.search("intern", limit=30, key="controlled_key")
    assert len(rows) == 1 and rows[0]["source"] == "Jooble India" and rows[0]["location"] == "Pune"
    assert "snippet" not in rows[0] and "controlled_key" not in str(rows)
    with pytest.raises(JobProviderError, match="limit"):
        provider.search("intern", limit=30, key="controlled_key")


def test_required_work_mode_uses_explicit_availability_not_preferences():
    job = {"required_mode": "On-site"}
    profile = {"facts": [], "details": {}, "preferences": {"work_modes": ["Remote"]}}
    assert calculate(profile, job, 1)["eligibility"] == "Uncertain"
    profile["preferences"]["available_work_modes"] = ["Remote"]
    assert calculate(profile, job, 1)["eligibility"] == "Ineligible"
    profile["preferences"]["available_work_modes"].append("On-site")
    assert calculate(profile, job, 1)["eligibility"] == "Eligible"
