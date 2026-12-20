"""Validate external suggestions against indexed, owner-selected inputs."""

import re
from datetime import UTC, datetime

from app.ai.resume_intelligence.qualification import supports_qualification
from app.ai.resume_tailoring.studio import alternatives, supported
from app.services.ai_gateway import metadata, request_ai, sanitize


def lines_for(text):
    lines = []
    for part in re.split(r"\n+|(?<=[.!?])\s+", text):
        line = sanitize(part.strip())
        if line and not line.startswith("[") and len(line) <= 650:
            lines.append(line)
        if sum(map(len, lines)) > 12500 or len(lines) >= 120:
            break
    return lines


def exact(line, value):
    return bool(
        value.strip()
        and value in line
        and "[" not in value
        and re.search(r"(?<![\w+#])" + re.escape(value) + r"(?![\w+#])", line)
    )


def job_values(lines, output):
    result = {}
    citations = []
    for x in output.items:
        if x.index >= len(lines) or x.field not in {
            "required",
            "preferred",
            "title",
            "company",
            "degree",
            "branch",
            "years",
            "year",
            "employment",
            "mode",
            "location",
            "residence",
            "salary",
            "deadline",
            "qualifications",
            "preferred_qualifications",
            "authorization",
            "availability",
        }:
            continue
        line = lines[x.index]
        v = x.value.strip()
        if len(v) > 200 or not exact(line, v):
            continue
        mandatory = bool(
            re.search(
                r"\b(must|requires?|required|mandatory|minimum|at least)\b", line, re.IGNORECASE
            )
        )
        preferred = bool(
            re.search(
                r"\b(preferred|optional|bonus|nice to have|desirable|plus)\b", line, re.IGNORECASE
            )
        )
        uncertain = bool(
            re.search(r"\b(no|not|without|unless|except|or|may)\b", line, re.IGNORECASE)
        ) or (mandatory and preferred)
        if (
            x.field
            in {"required", "degree", "branch", "years", "year", "residence", "qualifications"}
            and not mandatory
        ):
            uncertain = True
        if x.field in {"preferred", "preferred_qualifications"} and not preferred:
            uncertain = True
        if x.field in {"authorization", "availability"}:
            uncertain = True
        if x.field in {"years", "year"} and not v.isdigit():
            uncertain = True
        if x.field == "deadline" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            uncertain = True
        citations.append({"field": x.field, "value": v, "excerpt": line, "uncertain": uncertain})
        if uncertain:
            continue
        if x.field in ("required", "preferred"):
            group = result.setdefault(x.field, [])
            if v not in group:
                group.append(v)
        else:
            result.setdefault(x.field, v)
    return {"fields": result, "citations": citations} if citations else None


async def job_ai(uid, text):
    lines = lines_for(text)
    return await request_ai(
        uid,
        "job",
        "Extract explicit facts only. Return items with zero-based sentence index, field and verbatim value. Fields title company required preferred qualifications preferred_qualifications degree branch year years employment mode location residence salary deadline authorization availability. One skill per item. Include every explicitly preferred skill as preferred, even if it is not required. No inferred requirements.",
        lines,
        lambda o: job_values(lines, o),
    )


def resume_values(lines, output, doc, rid):
    drafts = []
    for x in output.items:
        if x.index >= len(lines):
            continue
        line = lines[x.index]
        value = x.value.strip()
        if (
            not exact(line.text, value)
            or len(value) > 160
            or not supports_qualification(x.field, value, line.text)
        ):
            continue
        section = line.section.casefold()
        kind = x.field
        if kind == "skill" and (
            re.search(r"[,;|]", value)
            or value.casefold().strip(":")
            in {"skills", "technical skills", "core skills", "tools", "technologies"}
        ):
            continue
        if kind == "project":
            value = re.sub(r"^project\s*:\s*", "", value, flags=re.IGNORECASE).strip()
            if not value or value not in line.text:
                continue
        if kind == "skill" and "skill" in section:
            data = {"name": value, "category": "other"}
        elif (
            kind in {"achievement", "certification"}
            and (kind in section or kind == "achievement" and section == "awards")
            or kind == "project"
            and "project" in section
        ):
            data = {"name": value}
        elif kind == "education" and "education" in section:
            data = {"institution": value}
        elif kind == "professional" and section in {"summary", "profile"}:
            data = {"summary": value}
        elif kind == "experience" and section in {"experience", "internships"} and " | " in value:
            company, position = value.split(" | ", 1)
            if not company or not position:
                continue
            data = {"company": company, "position": position}
        else:
            continue
        drafts.append(
            {
                "fact_type": kind,
                "data": data,
                "confidence": "low",
                "source_ref": {
                    "resume_id": str(rid),
                    "filename": doc.filename,
                    "section": line.section,
                    "page": line.page,
                    "location": line.location,
                    "locations": [line.location],
                    "excerpt": line.text[:2000],
                    "method": "external_ai",
                    "ocr": getattr(line, "ocr", False),
                    "extracted_at": datetime.now(UTC).isoformat(),
                },
            }
        )
    return drafts


async def resume_ai(uid, doc, rid):
    lines = []
    for line in doc.lines:
        if line.section == "header" or sanitize(line.text) != line.text:
            continue
        lines.append(line)
        if sum(len(x.text) for x in lines) > 9500 or len(lines) >= 95:
            break
    results, meta = await request_ai(
        uid,
        "resume",
        "Extract explicit positive claims from the indexed lines. Copy each supplied index exactly and return field and verbatim value. Use one skill per item. Skip section headings and qualifications that are denied or in progress. Fields: skill, certification, achievement, project (title), education (institution), professional (summary), experience (company | position). Respect section boundaries. Never infer.",
        [
            {"index": index, "section": line.section, "text": line.text}
            for index, line in enumerate(lines)
        ],
        lambda o: resume_values(lines, o, doc, rid),
    )

    for draft in results or []:
        draft["source_ref"]["method"] = meta["provider"].lower()
    return results, meta


def eligible(block, letter):
    k = block["key"]
    return (
        k == "summary"
        or k.endswith(".description")
        or ".bullet" in k
        or (letter and k not in {"signature", "name", "contact", "greeting"})
    )


def filtered_rewrites(blocks, output):
    result = {}
    for suggestion in output.items:
        if suggestion.index >= len(blocks):
            continue
        block = blocks[suggestion.index]
        text = suggestion.value.strip()
        if text != block["text"] and supported(block, text):
            result[block["key"]] = text
    return result


def selected_rewrite(block, choices, output):
    if len(output.items) != 1:
        return {}
    item = output.items[0]
    if item.field == "choice" and 0 <= item.index < len(choices) and item.value == f"C{item.index}":
        value = choices[item.index]
        return {block["key"]: value} if supported(block, value) and value != block["text"] else {}
    return filtered_rewrites([block], output) if item.field == "wording" else {}


async def rewrite(uid, content, only=None):
    blocks = [
        b
        for b in content["blocks"]
        if b["visible"]
        and eligible(b, content["kind"] == "letter")
        and (only is None or b["key"] == only)
    ][:24]
    if not blocks:
        meta = metadata(True)
        meta["reason"] = "No supported narrative in scope"
        return {}, meta
    data = {
        "kind": content["kind"],
        "tone": content["tone"],
        "length": content["length"],
        "requirements": [sanitize(x) for x in content["requirements"][:15]],
        "context": content.get("context", []),
        "entries": [sanitize(b["text"] if only else b["original"])[:550] for b in blocks],
    }
    if only:
        block = blocks[0]
        choices = [
            text
            for text in [*alternatives(block), block["original"]]
            if text != block["text"] and len(text) <= 550 and sanitize(text) == text
        ]
        choices = list(dict.fromkeys(choices))[:8]
        data["supported_choices"] = [
            {"index": i, "id": f"C{i}", "wording": wording} for i, wording in enumerate(choices)
        ]
    values, meta = await request_ai(
        uid,
        "regenerate" if only else "document",
        (
            "Select the clearest wording from supported_choices. Return one item with field choice, index equal to the selected option integer index, and value equal to the exact short option ID, such as C0. Do not copy the wording. Return an empty items array if there is no option."
            if only
            else "Rewrite each entry independently for the role. Return items with zero-based entry index, field wording, value. Use concise action verbs. Preserve every number, employer, technology, relationship and negation. Allowed substitutions include Utilized to Used, Created to Built, Developed to Built, Collaborated with to Worked with. Remove initial I for resume bullets. For letters use professional framing, e.g. My skills include X. to My skill set includes X. only if proven. Never add qualifications or metrics. For the letter application opening use I am applying for followed by the exact role and company. For a closing thank-you use exactly Thank you for your time and consideration. Keep unchanged if unsure."
        ),
        data,
        (lambda o: selected_rewrite(blocks[0], choices, o))
        if only
        else (lambda o: filtered_rewrites(blocks, o)),
    )
    return values or {}, meta
