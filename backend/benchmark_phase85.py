"""Phase 8.5 independent extraction and matching measurements."""

import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

import benchmark_phase57 as p57
from app.ai.job_matching.career_match import calculate, current, fingerprint
from benchmark_jobs import run as jobs
from benchmark_jobs import student
from benchmark_phase56_resume import run as phase56

NEW = [
    (
        "table-two-schools",
        "docx",
        [
            "Education",
            "Institution: Cedar College",
            "Graduation Year: 2025",
            "Institution: Palm Institute",
            "Graduation Year: 2028",
        ],
        ["education:Cedar College|2025", "education:Palm Institute|2028"],
    ),
    (
        "column-separated",
        "columns",
        ["Skills", "Python, Git", "Projects", "Project: River", "Technologies: Java"],
        ["skill:Python", "skill:Git", "project:River|Java"],
    ),
    (
        "unicode-cafe",
        "docx",
        ["Projects", "Project: Café Ledger", "Technologies: SQL", "Skills", "C#"],
        ["project:Café Ledger|SQL", "skill:C#"],
    ),
    ("low-scan", "low", ["Python, Git"], ["skill:Python", "skill:Git"]),
    ("rotated-scan", "rotated", ["Java, SQL"], ["skill:Java", "skill:SQL"]),
    ("mixed-scan", "mixed", ["Python, Docker"], ["skill:Python", "skill:Docker"]),
    (
        "two-page",
        "pages",
        ["Skills", "Git", "Certifications", "Design Basics"],
        ["skill:Git", "certification:Design Basics"],
    ),
    (
        "denied-skills",
        "text",
        ["Skills", "No Java experience", "Python, SQL", "Currently learning Rust"],
        ["skill:Python", "skill:SQL"],
    ),
    (
        "denied-cert",
        "docx",
        ["Certifications", "Not yet AWS Certified", "Design Basics", "Skills", "Docker"],
        ["certification:Design Basics", "skill:Docker"],
    ),
    (
        "duplicate-skilled",
        "text",
        ["Skills", "Python, Python", "Python, SQL"],
        ["skill:Python", "skill:SQL"],
    ),
    (
        "two-experience",
        "text",
        [
            "Experience",
            "Company: Maple Labs",
            "Role: Engineer",
            "Internships",
            "Company: Cedar Labs",
            "Role: Intern",
        ],
        ["experience:Maple Labs|Engineer", "experience:Cedar Labs|Intern"],
    ),
    (
        "two-projects",
        "docx",
        [
            "Projects",
            "Project: Atlas Junior",
            "Technologies: Python",
            "Project: Nova",
            "Technologies: Git",
        ],
        ["project:Atlas Junior|Python", "project:Nova|Git"],
    ),
    (
        "project-description",
        "text",
        [
            "Projects",
            "Project: Rain Gauge",
            "Description: Tracks rainfall",
            "Technologies: Python, SQL",
        ],
        ["project:Rain Gauge|Python,SQL"],
    ),
    (
        "certification-list",
        "docx",
        ["Certifications", "Design Basics", "Cloud Essentials", "Skills", "Java"],
        ["certification:Design Basics", "certification:Cloud Essentials", "skill:Java"],
    ),
    (
        "adjacent-contrast",
        "text",
        ["Skills", "I worked with Python but not Java.", "Git"],
        ["skill:Python", "skill:Git"],
    ),
]
root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
base = phase56(root / "baseline56")
old = p57.resume_benchmark(root / "baseline57")
p57.FIXTURES = NEW
extra = p57.resume_benchmark(root / "new")
rows = old["results"] + extra["results"]
tp = (
    sum(a["correct"] for a in base["original"])
    + sum(len(a["expected"]) - len(a["missing"]) for a in base["extra"])
    + sum(a["true_positives"] for a in rows)
)
actual = sum(len(a["actual"]) for a in base["original"] + base["extra"] + rows)
expected = sum(a["correct"] + len(a["missed"]) for a in base["original"]) + sum(
    len(a["expected"]) for a in base["extra"] + rows
)
latency = [a["ms"] for a in base["original"] + base["extra"] + rows]
result = {
    "documents": base["documents"] + old["documents"] + extra["documents"],
    "precision": tp / actual,
    "recall": tp / expected,
    "median_ms": statistics.median(latency),
    "p95_ms": sorted(latency)[int(0.95 * (len(latency) - 1))],
    "baseline56": base,
    "baseline57": old,
    "new": extra,
}
(root / "extraction.json").write_text(json.dumps(result, indent=2), encoding="utf8")
print(
    "extraction", {k: v for k, v in result.items() if k not in ("baseline56", "baseline57", "new")}
)
basejob = jobs(expanded=True)
basejob["preferred"] = p57.preferred_benchmark()
basejob["targeted"] = p57.targeted_matching()
cases = []


def check(label, prefs, job, expected):
    profile = student("Python")
    profile["preferences"] = prefs
    t = perf_counter()
    actual = calculate(profile, job, 1)
    ms = (perf_counter() - t) * 1000
    cases.append(
        {
            "label": label,
            "expected": expected,
            "actual": actual["eligibility"],
            "ms": ms,
            "passed": actual["eligibility"] == expected,
            "checks": actual["checks"],
            "stale": not current(actual, fingerprint(profile), 2),
        }
    )


for mode in ["Remote", "Hybrid", "On-site"]:
    check("mode " + mode, {"available_work_modes": [mode]}, {"required_mode": mode}, "Eligible")
    check(
        "mode incompatible " + mode,
        {"available_work_modes": ["Remote" if mode != "Remote" else "Hybrid"]},
        {"required_mode": mode},
        "Ineligible",
    )
    check("mode unknown " + mode, {"work_modes": [mode]}, {"required_mode": mode}, "Uncertain")
for country in ["India", "Canada", "Germany"]:
    check(
        "authorization " + country,
        {"authorization_countries": [country]},
        {"authorization": country},
        "Eligible",
    )
    check("authorization unknown " + country, {}, {"authorization": country}, "Uncertain")
    check(
        "authorization differing country " + country,
        {"authorization_countries": ["Australia"]},
        {"authorization": country},
        "Uncertain",
    )
for start in ["2027-01-01", "2027-07-01"]:
    check(
        "availability " + start,
        {"available_from": start},
        {"availability": "2027-06-01"},
        "Eligible" if start < "2027-06-01" else "Ineligible",
    )
check("availability unknown", {}, {"availability": "2027-06-01"}, "Uncertain")
check("relocation yes", {"relocation": "Yes"}, {"relocation": "Required"}, "Eligible")
check("relocation no", {"relocation": "No"}, {"relocation": "Required"}, "Ineligible")
check("relocation flexible", {"relocation": "Flexible"}, {"relocation": "Required"}, "Uncertain")
for wording in ["No", "Not required", "No relocation needed", "Relocation not necessary"]:
    check(
        "non-mandatory relocation " + wording,
        {"relocation": "No"},
        {"degree": "BTech", "relocation": wording},
        "Eligible",
    )
basejob["new"] = cases
basejob["total_cases"] = (
    len(basejob["cases"])
    + len(basejob["preferred"]["cases"])
    + len(basejob["targeted"])
    + len(cases)
)
basejob["new_passed"] = sum(c["passed"] for c in cases)
(root / "matching.json").write_text(json.dumps(basejob, indent=2), encoding="utf8")
print("matching", basejob["total_cases"], basejob["new_passed"], len(cases))
