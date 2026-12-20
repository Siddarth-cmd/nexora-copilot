import pytest

from app.ai.job_intelligence.opportunities import Opening, extract, normalize_public
from app.ai.job_matching.career_match import calculate
from benchmark_jobs import profiles, run


def test_labels():
    metrics = run()["metrics"]
    assert metrics["correct"] == metrics["stable"] == metrics["invalidation"] == 40
    assert metrics["precision"] == metrics["recall"] == 1
    assert not metrics["invalid"] and not metrics["false_eligible"]


@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "http://example.org", "https://user@example.org", "file:///tmp"]
)
def test_link(url):
    with pytest.raises(ValueError):
        Opening(title="a", company="b", description="c", url=url)


def test_review():
    assert extract("Required skills: JS, Rust\nMinimum CGPA: 7/10") == {
        "required": ["JS", "Rust"],
        "cgpa": 7,
        "scale": 10,
    }


def test_untrusted():
    with pytest.raises(ValueError):
        normalize_public({"url": "https://example.org", "title": "a"})


def test_changes():
    result = calculate(profiles[0], {"required": ["Python"], "degree": "BA"}, 1)
    assert result["eligibility"] == "Ineligible" and result["score"] == 100
    assert calculate(profiles[9], {"required": ["Python"]}, 1)["score"] == 0
