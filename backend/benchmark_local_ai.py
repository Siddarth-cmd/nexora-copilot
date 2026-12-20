"""Measure local phases using a synthetic PDF supplied on the command line."""

import asyncio
import json
import sys
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from app.ai.job_intelligence.opportunities import extract
from app.ai.resume_tailoring.studio import alternatives, validate
from app.services.resume_processing import extract_student_profile, grounded, read_document
from benchmark_studio import build, inputs


async def measure(data):
    rows = []
    for i in range(5):
        start = perf_counter()
        doc = await read_document(data, "sample.pdf", 5_000_000)
        assert grounded(doc, extract_student_profile(doc.text), uuid4())
        parsed = perf_counter()
        assert extract("Required skills: SQL, Python\nPreferred skills: Rust")
        normalized = perf_counter()
        content = build(*inputs(i), "resume")
        built = perf_counter()
        assert not validate(content, content)["errors"]
        checked = perf_counter()
        assert alternatives(next(b for b in content["blocks"] if b["key"] == "summary"))
        end = perf_counter()
        rows.append(
            {
                k: round(v * 1000, 4)
                for k, v in {
                    "parse": parsed - start,
                    "normalize": normalized - parsed,
                    "build": built - normalized,
                    "validate": checked - built,
                    "alternatives": end - checked,
                }.items()
            }
        )
    return rows


if __name__ == "__main__":
    result = asyncio.run(measure(Path(sys.argv[1]).read_bytes()))
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2), encoding="utf8")
