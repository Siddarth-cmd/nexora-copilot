"""Independent synthetic challenges for the Phase 5.7 closure patch."""

import json
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pymupdf
from docx import Document

from app.ai.job_matching.career_match import calculate
from app.ai.resume_intelligence.parser import parse_resume
from app.services.resume_processing import extract_student_profile, grounded
from benchmark_jobs import run as match
from benchmark_jobs import student
from benchmark_phase56_resume import make

FIXTURES = [
    (
        "dense",
        "text",
        [
            "Technical Skills",
            "Python, SQL, Git",
            "Projects",
            "Project: Atlas",
            "Technologies: Python, SQL",
        ],
        ["skill:Python", "skill:SQL", "skill:Git", "project:Atlas|Python,SQL"],
    ),
    (
        "columns",
        "columns",
        ["Skills", "Python, SQL", "Projects", "Project: Harbor", "Technologies: Docker"],
        ["skill:Python", "skill:SQL", "project:Harbor|Docker"],
    ),
    (
        "two-projects",
        "text",
        [
            "Projects",
            "Project: Atlas",
            "Technologies: Python",
            "Project: Beacon",
            "Technologies: Java",
        ],
        ["project:Atlas|Python", "project:Beacon|Java"],
    ),
    (
        "two-schools",
        "text",
        [
            "Education",
            "Institution: Lake College",
            "Graduation Year: 2027",
            "Institution: River College",
            "Graduation Year: 2024",
        ],
        ["education:Lake College|2027", "education:River College|2024"],
    ),
    (
        "employment-internship",
        "text",
        [
            "Experience",
            "Company: River Labs",
            "Role: Engineer",
            "Internships",
            "Company: Lake Labs",
            "Role: Intern",
        ],
        ["experience:River Labs|Engineer", "experience:Lake Labs|Intern"],
    ),
    (
        "planned",
        "text",
        ["Skills", "SQL", "Certifications", "Plan to earn AWS credential", "Design Basics"],
        ["skill:SQL", "certification:Design Basics"],
    ),
    (
        "incomplete",
        "docx",
        ["Skills", "Python", "Certifications", "Cloud Practitioner in progress", "Design Basics"],
        ["skill:Python", "certification:Design Basics"],
    ),
    (
        "beginner",
        "text",
        ["Skills", "Currently learning Terraform", "Beginner level Kubernetes", "Git"],
        ["skill:Git"],
    ),
    (
        "negation",
        "text",
        ["Skills", "No Kubernetes experience", "I worked with Docker but not Kubernetes."],
        ["skill:Docker"],
    ),
    (
        "ambiguous",
        "docx",
        ["Experience", "No professional Java experience", "Skills", "Python"],
        ["skill:Python"],
    ),
    ("low", "low", ["Java, SQL"], ["skill:Java", "skill:SQL"]),
    ("rotated", "rotated", ["Python, Git"], ["skill:Python", "skill:Git"]),
    ("mixed", "mixed", ["Java, Docker"], ["skill:Java", "skill:Docker"]),
    (
        "unicode",
        "docx",
        ["Projects", "Project: Café", "Technologies: Python", "Skills", "C++"],
        ["project:Café|Python", "skill:C++"],
    ),
    (
        "multiple-pages",
        "pages",
        ["Skills", "Python", "Certifications", "Design Basics"],
        ["skill:Python", "certification:Design Basics"],
    ),
]


def fixture(path, layout, lines):
    if layout in {"low", "rotated", "mixed"}:
        path.write_bytes(make(layout, "\n".join(lines)))
    elif layout == "docx":
        document = Document()
        table = document.add_table(rows=len(lines), cols=1)
        for index, line in enumerate(lines):
            table.cell(index, 0).text = line
        document.save(path)
    else:
        with pymupdf.open() as document:
            page = document.new_page()
            for index, line in enumerate(lines):
                if layout == "pages" and index == 2:
                    page = document.new_page()
                split = index >= 2 and layout in {"pages", "columns"}
                x = 332 if split and layout == "columns" else 55
                page.insert_text((x, 70 + 22 * (index - 2 if split else index)), line)
            document.save(path, deflate=True)


def projected(fact):
    kind = fact["fact_type"]
    data = fact["data"]
    extra = {
        "project": ",".join(data.get("technologies") or []),
        "education": data.get("graduation_year"),
        "experience": data.get("position"),
    }
    names = {"education": data.get("institution"), "experience": data.get("company")}
    name = names.get(kind, data.get("name"))
    return f"{kind}:{name}" + (f"|{extra[kind]}" if kind in extra else "")


def resume_benchmark(root):
    root.mkdir(parents=True, exist_ok=True)
    results = []
    for name, layout, lines, expected in FIXTURES:
        path = root / (name + (".docx" if layout == "docx" else ".pdf"))
        fixture(path, layout, lines)
        t = perf_counter()
        doc = parse_resume(path.read_bytes(), path.name)
        rows = grounded(doc, extract_student_profile(doc.text), uuid4())
        rows = [row for row in rows if row["fact_type"] != "professional"]
        observed = [projected(row) for row in rows]
        expected_set = Counter(expected)
        observed_set = Counter(observed)
        located = sum(
            row["source_ref"]["location"] in {line.location for line in doc.lines} for row in rows
        )
        results.append(
            {
                "name": name,
                "layout": layout,
                "expected": expected,
                "actual": observed,
                "true_positives": sum((expected_set & observed_set).values()),
                "extra": list((observed_set - expected_set).elements()),
                "missed": list((expected_set - observed_set).elements()),
                "located": located,
                "ms": round((perf_counter() - t) * 1000, 3),
            }
        )
    tp = sum(row["true_positives"] for row in results)
    return {
        "documents": len(results),
        "precision": tp / sum(len(row["actual"]) for row in results),
        "recall": tp / sum(len(row["expected"]) for row in results),
        "results": results,
    }


def preferred_benchmark():
    cases = [
        ("Python", "confirmed", ["Python", "Docker"], ["Python"]),
        ("Python", "archived", ["Python"], []),
        ("JavaScript", "confirmed", ["Java", "JavaScript"], ["JavaScript"]),
        ("AWS", "confirmed", ["Amazon Web Services"], ["Amazon Web Services"]),
        ("Docker", "pending_confirmation", ["Docker"], []),
        ("React Native", "confirmed", ["React"], []),
    ]
    results = []
    for skill, status, requested, expected in cases:
        result = calculate(student(skill, status=status), {"preferred": requested}, 1)
        actual = [item["skill"] for item in result["evidence"] if item["group"] == "preferred"]
        results.append(
            {
                "skill": skill,
                "status": status,
                "requested": requested,
                "expected": expected,
                "actual": actual,
            }
        )
    tp = sum(len(set(row["actual"]) & set(row["expected"])) for row in results)
    return {
        "precision": tp / sum(len(row["actual"]) for row in results),
        "recall": tp / sum(len(row["expected"]) for row in results),
        "cases": results,
    }


def targeted_matching():
    def fact(uid, typ, **data):
        return {
            "id": uid,
            "revision": 1,
            "type": typ,
            "source": "student",
            "status": "confirmed",
            "data": data,
        }

    dated = [
        fact(
            "related",
            "experience",
            kind="employment",
            position="Engineer",
            technologies=["Python"],
            start="2020-01-01",
            end="2022-01-01",
        ),
        fact(
            "overlap",
            "experience",
            kind="employment",
            position="Engineer",
            technologies=["Python"],
            start="2021-01-01",
            end="2023-01-01",
        ),
        fact(
            "intern",
            "experience",
            kind="internship",
            position="Intern",
            technologies=["Python"],
            start="2019-01-01",
            end="2020-01-01",
        ),
        fact(
            "irrelevant",
            "experience",
            kind="employment",
            position="Engineer",
            technologies=["SQL"],
            start="2015-01-01",
            end="2018-01-01",
        ),
    ]
    work = {"experience_kind": "Professional employment", "experience_focus": "Python"}
    cases = [
        ("overlap below minimum", dated, {**work, "years": 4}, "Uncertain", ["related", "overlap"]),
        ("overlap meets minimum", dated, {**work, "years": 2}, "Eligible", ["related", "overlap"]),
        (
            "intern relevant only",
            dated,
            {"experience_kind": "Internship", "experience_focus": "Python", "years": 0.5},
            "Eligible",
            ["intern"],
        ),
        (
            "irrelevant technology",
            dated,
            {**work, "experience_focus": "Rust", "years": 1},
            "Uncertain",
            [],
        ),
        ("missing authorization", [], {"authorization": "India"}, "Uncertain", []),
        ("relocation declined", [], {"relocation": "Bengaluru"}, "Ineligible", []),
        ("joining conflict", [], {"availability": "2027-01-01"}, "Ineligible", []),
        (
            "qualifying project",
            [fact("proj", "project", name="Atlas", description="Accessibility testing for maps.")],
            {"description": "Accessibility testing", "degree": "BTech"},
            "Eligible",
            ["proj"],
        ),
        (
            "participation without award",
            [fact("participant", "achievement", name="Participated in a hackathon")],
            {"description": "Hackathon experience", "degree": "BTech"},
            "Eligible",
            ["participant"],
        ),
        (
            "explicit award",
            [fact("award", "achievement", name="Won university hackathon")],
            {"description": "Hackathon experience", "degree": "BTech"},
            "Eligible",
            ["award"],
        ),
    ]
    results = []
    for label, facts, job, expected, expected_ids in cases:
        profile = student("Python")
        profile.update(
            facts=facts, preferences={"relocation": "No", "available_from": "2027-02-01"}
        )
        result = calculate(profile, job, 1)
        ids = sorted(
            {item["id"] for item in result["related"]}
            | {
                item["id"]
                for check in result["checks"]
                for item in check.get("evidence", {}).get("references", [])
            }
        )
        classifications = [item["category"] for item in result["relevance"]["achievements"]]
        expected_classifications = {
            "explicit award": ["Explicit award or placement"],
            "participation without award": ["Participation"],
        }.get(label, [])
        results.append(
            {
                "label": label,
                "expected": expected,
                "actual": result["eligibility"],
                "expected_ids": sorted(expected_ids),
                "actual_ids": ids,
                "expected_classification": expected_classifications,
                "actual_classification": classifications,
                "pass": expected == result["eligibility"]
                and ids == sorted(expected_ids)
                and classifications == expected_classifications,
            }
        )
    return results


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = resume_benchmark(root / "layouts")
    (root / "layouts.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    old = match(expanded=True)
    old["preferred"] = preferred_benchmark()
    old["targeted"] = targeted_matching()
    (root / "matching.json").write_text(json.dumps(old, indent=2), encoding="utf8")
    print(result["documents"], result["precision"], result["recall"], old["metrics"])
