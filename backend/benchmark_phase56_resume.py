"""Run the original resume corpus plus independently labelled scan and qualification cases."""

import json
import sys
import uuid
from pathlib import Path
from statistics import median
from time import perf_counter

import pymupdf

from app.ai.resume_intelligence.parser import ResumeParseError, parse_resume
from app.services.resume_processing import extract_student_profile, grounded
from benchmark_resume import measure

EXTRA = [
    ("negative", "text", "Python\nNo Kubernetes experience", ["Python"]),
    ("compound", "text", "I worked with Docker but not Kubernetes.", ["Docker"]),
    ("learning", "text", "SQL\nI am currently learning Terraform.", ["SQL"]),
    ("planned", "text", "Python\nCertifications\nI plan to obtain AWS certification.", ["Python"]),
    ("incomplete", "text", "SQL\nCertifications\nAWS certification in progress", ["SQL"]),
    ("ambiguous", "text", "Beginner exposure to Java\nGit", ["Git"]),
    ("coursework", "text", "Python\nCoursework: Operating systems", ["Python"]),
    ("participation", "text", "Git\nAchievements\nI participated in a hackathon.", ["Git"]),
    ("scope", "text", "I have no Java or SQL experience.\nDocker", ["Docker"]),
    ("scan", "scan", "Python, SQL", ["Python", "SQL"]),
    ("mixed", "mixed", "Java, Docker", ["Java", "Docker"]),
    ("rotated", "rotated", "Python, Git", ["Python", "Git"]),
    ("image", "png", "Python, SQL", ["Python", "SQL"]),
    ("low-resolution", "low", "Java, SQL", ["Java", "SQL"]),
    ("not-certified", "scan", "Python\nCertifications\nNot AWS certified", ["Python"]),
    ("unicode", "text", "C++\nProjects\nProject: Café", ["C++"]),
]


def make(kind, text):
    with pymupdf.open() as source, pymupdf.open() as output:
        page = source.new_page()
        page.insert_text((65, 85), "Skills\n" + text, fontsize=18)
        if kind == "text":
            return source.tobytes(deflate=True)
        image = page.get_pixmap(
            matrix=pymupdf.Matrix(0.65 if kind == "low" else 2, 0.65 if kind == "low" else 2)
        )
        if kind == "png":
            return image.tobytes("png")
        if kind == "mixed":
            output.new_page().insert_text((65, 85), "Synthetic Student")
        scan = output.new_page()
        scan.insert_image(scan.rect, pixmap=image, rotate=90 if kind == "rotated" else 0)
        return output.tobytes(deflate=True)


def run(root):
    root.mkdir(parents=True, exist_ok=True)
    original = measure(root)
    rows = []
    for name, kind, text, expected in EXTRA:
        filename = "extra-" + name + (".png" if kind == "png" else ".pdf")
        data = make(kind, text)
        (root / filename).write_bytes(data)
        start = perf_counter()
        ocr_pages = []
        refs = []
        actual = []
        error = None
        try:
            doc = parse_resume(data, filename)
            ocr_pages = sorted({line.page for line in doc.lines if line.ocr})
            for fact in grounded(doc, extract_student_profile(doc.text), uuid.uuid4()):
                if fact["fact_type"] in {"skill", "certification", "achievement"}:
                    actual.append(fact["data"]["name"])
                    refs.append(fact["source_ref"]["location"])
        except ResumeParseError as exc:
            error = exc.code
        rows.append(
            {
                "file": filename,
                "kind": kind,
                "expected": expected,
                "actual": actual,
                "missing": sorted(set(expected) - set(actual)),
                "extra": sorted(set(actual) - set(expected)),
                "source_locations": refs,
                "ocr_pages": ocr_pages,
                "ms": round((perf_counter() - start) * 1000, 3),
                "error": error,
            }
        )
    tp = sum(row["correct"] for row in original) + sum(
        len(row["expected"]) - len(row["missing"]) for row in rows
    )
    selected = sum(len(row["actual"]) for row in [*original, *rows])
    expected = sum(row["correct"] + len(row["missed"]) for row in original) + sum(
        len(row["expected"]) for row in rows
    )
    result = {
        "documents": len(rows) + len(original),
        "precision": tp / selected,
        "recall": tp / expected,
        "median_ms": median(row["ms"] for row in [*original, *rows]),
        "original": original,
        "extra": rows,
    }
    (root / "phase56.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    return result


if __name__ == "__main__":
    print({k: v for k, v in run(Path(sys.argv[1])).items() if k not in {"original", "extra"}})
