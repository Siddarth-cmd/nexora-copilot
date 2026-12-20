import uuid
from types import SimpleNamespace

import pymupdf
import pytest

from app.ai.job_intelligence.opportunities import extract
from app.ai.job_matching.career_match import calculate
from app.ai.resume_intelligence.parser import ResumeParseError, parse_resume, tessdata_directory
from app.services.ai_features import resume_values
from app.services.ai_gateway import Suggestions
from app.services.resume_processing import extract_student_profile, grounded


@pytest.mark.parametrize(
    ("line", "target"),
    [
        ("I have no Kubernetes experience.", "Kubernetes"),
        ("I am currently learning Terraform.", "Terraform"),
        ("I worked with Docker but not Kubernetes.", "Kubernetes"),
        ("I plan to obtain AWS certification.", "AWS certification"),
        ("Not AWS certified", "AWS certified"),
        ("No professional Java experience.", "Java"),
    ],
)
def test_no_positive_candidate(line, target):
    for section, field in [("skills", "skill"), ("certifications", "certification")]:
        text = section.title() + "\n" + line
        doc = SimpleNamespace(
            filename="sample.pdf",
            lines=[
                SimpleNamespace(text=line, section=section, ocr=False, page=1, location="Page 1")
            ],
        )
        profile = extract_student_profile(text)
        assert all(target not in str(row["data"]) for row in grounded(doc, profile, uuid.uuid4()))
        assert not resume_values(
            doc.lines,
            Suggestions(items=[{"index": 0, "field": field, "value": target}]),
            doc,
            uuid.uuid4(),
        )


def test_positive_docker_and_negative_kubernetes():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Skills\nI worked with Docker but not Kubernetes.")
        doc = parse_resume(pdf.tobytes(), "sample.pdf")
    candidates = grounded(doc, extract_student_profile(doc.text), uuid.uuid4())
    assert [c["data"]["name"] for c in candidates] == ["Docker"]
    assert "not Kubernetes" in candidates[0]["source_ref"]["excerpt"]


def scanned_document(mixed=True):
    with pymupdf.open() as source, pymupdf.open() as result:
        page = source.new_page()
        page.insert_text((72, 72), "Skills\nPython, SQL", fontsize=21)
        image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
        if mixed:
            result.new_page().insert_text((72, 72), "Synthetic Student")
        scan = result.new_page()
        scan.insert_image(scan.rect, pixmap=image)
        return result.tobytes(deflate=True), image.tobytes("png")


def test_missing_ocr_dependency(monkeypatch):
    monkeypatch.setenv("TESSDATA_PREFIX", "missing-tessdata-directory")
    pdf, _ = scanned_document(mixed=False)
    with pytest.raises(ResumeParseError) as err:
        parse_resume(pdf, "scan.pdf")
    assert err.value.code == "ocr_unavailable"


@pytest.mark.parametrize("name", ["mixed.pdf", "scan.png"])
def test_local_ocr(name):
    if not tessdata_directory():
        pytest.skip("English OCR data unavailable")
    pdf, image = scanned_document()
    doc = parse_resume(pdf if name.endswith(".pdf") else image, name)
    facts = grounded(doc, extract_student_profile(doc.text), uuid.uuid4())
    assert [f["data"]["name"] for f in facts if f["fact_type"] == "skill"] == ["Python", "SQL"]
    scanned = [f for f in facts if f["fact_type"] == "skill"]
    assert all(f["source_ref"]["ocr"] and f["confidence"] == "low" for f in scanned)
    assert all(f["source_ref"]["page"] == (2 if name.endswith(".pdf") else 1) for f in scanned)


def test_job_normalization_preserves_preferred_requirements():
    parsed = extract(
        "Python is required. Rust is required.\nAWS is preferred.\nPreferred skills: SQL\nJoining date: 2027-01-07"
    )
    assert parsed == {
        "required": ["Python", "Rust"],
        "preferred": ["AWS", "SQL"],
        "availability": "2027-01-07",
    }


def test_reviewed_maximum_and_missing_authorization():
    student = {
        "details": {},
        "facts": [{"status": "confirmed", "type": "experience", "data": {"duration": "3 years"}}],
    }
    job = {"max_years": 2, "authorization": "India", "availability": "2027-01-07"}
    result = calculate(student, job, 1)
    statuses = {check["criterion"]: check["status"] for check in result["checks"]}
    assert result["eligibility"] == "Ineligible"
    assert statuses["Work authorization"] == statuses["Joining date"] == "unknown"


def test_shared_topics_do_not_raise_score_or_establish_proficiency():
    project = {
        "id": "atlas",
        "revision": 2,
        "type": "project",
        "source": "student",
        "status": "confirmed",
        "data": {"name": "Atlas", "responsibilities": ["Tested the maps."]},
    }
    archived = {**project, "id": "old", "status": "archived"}
    profile = {"details": {}, "facts": [project, archived]}
    job = {"description": "Testing map accessibility", "required": ["Python"]}
    result = calculate(profile, job, 1)
    assert result["score"] == 0
    assert result["related"] == [
        {
            "topic": "Testing",
            "field": "Contribution",
            "excerpt": "Tested the maps.",
            "id": "atlas",
            "revision": 2,
            "type": "project",
        }
    ]


def test_reported_availability_relocation_and_authorization():
    profile = {
        "details": {},
        "facts": [],
        "preferences": {
            "authorization_countries": ["India"],
            "available_from": "2027-02-01",
            "relocation": "No",
        },
    }
    result = calculate(
        profile, {"authorization": "India", "availability": "2027-01-07", "relocation": "Mumbai"}, 1
    )
    assert result["eligibility"] == "Ineligible"
    assert [check["status"] for check in result["checks"]] == ["pass", "fail", "fail"]
