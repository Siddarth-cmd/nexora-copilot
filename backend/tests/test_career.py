from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.career import Details, Experience, Preferences, Project, Skill
from app.schemas.profile import ProfileOut, ProfilePatch
from app.services.career import career, progress, workspace


@pytest.mark.parametrize(
    ("schema", "values"),
    [
        (ProfilePatch, {"batch_year": 2110}),
        (ProfilePatch, {"backlogs": -1}),
        (ProfilePatch, {"grading_scale": 0}),
        (ProfilePatch, {"student_id": "wrong"}),
        (Details, {"semester": 0}),
        (Details, {"portfolio": "javascript:alert(1)"}),
        (Details, {"summary": "<script>alert(1)</script>"}),
        (Details, {"summary": "x" * 2001}),
        (Details, {"github": "invalid"}),
        (Project, {"name": "A", "start": "2025-02-30"}),
        (Project, {"name": "A", "start": "2025-02-01", "end": "2024-01-01"}),
        (Experience, {"company": "A", "position": "B", "ongoing": True, "end": "2024-01-01"}),
        (Skill, {"name": "  "}),
        (Skill, {"name": "X", "verified": True}),
        (Preferences, {"compensation": 1}),
        (Preferences, {"work_modes": ["unknown"]}),
    ],
)
def test_invalid_records(schema, values):
    with pytest.raises(ValidationError):
        schema.model_validate(values)


@pytest.mark.parametrize("expected", [0, 40, 100])
def test_coverage(expected):
    now = datetime.now(UTC)
    profile = ProfileOut(id=uuid4(), created_at=now, updated_at=now)
    if expected:
        profile.full_name = "Test"
        profile.branch = "CS"
        profile.details.summary = "My summary"
    if expected == 100:
        profile.preferences.roles = ["Engineer"]
    counts = {"skill": int(expected == 100), "experience": 0, "project": int(expected == 100)}
    result = progress(profile, counts)
    assert result.percentage == expected
    assert result == progress(profile, counts)
    assert len(result.recommendations) == 5 - expected // 20
    assert career(workspace(profile, [])).facts == []
