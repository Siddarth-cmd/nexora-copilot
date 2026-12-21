"""In-memory resume processing and persistence orchestration."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers import LLMService, create_llm_service
from app.ai.resume_intelligence import ResumeParseError
from app.ai.resume_intelligence import extract_student_profile as extract_fields
from app.ai.resume_intelligence.qualification import (
    legacy_candidate_supported,
    qualification_observations,
)
from app.ai.resume_intelligence.schemas import ParsedResume
from app.core.config import Settings, get_settings
from app.db.repositories.profile import ProfileRepository
from app.db.repositories.student_data import (
    ConsentRepository,
    ProfileFactRepository,
    ResumeRepository,
    TaskRepository,
)
from app.db.session import set_rls_identity
from app.services.career import lock_facts
from app.services.reconciliation import compare, key


def extract_student_profile(text, llm_service=None):
    return extract_fields(text, llm_service=LLMService(provider=None))


async def read_document(content: bytes, filename: str, limit: int) -> ParsedResume:
    if get_settings().app_env in {"staging", "production"}:
        raise ResumeParseError("Parser isolation unavailable", code="parser_unavailable")
    # No filenames or document bytes in arguments, logs or temporary files.
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.services.parse_worker",
        filename.rsplit(".", 1)[-1].lower(),
        str(limit),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "SYSTEMROOT",
                "WINDIR",
                "PATH",
                "TMP",
                "TEMP",
                "LANG",
                "PYTHONPATH",
                "VIRTUAL_ENV",
                "USERPROFILE",
                "TESSDATA_PREFIX",
            }
        },
    )
    try:
        output, _ = await process.communicate(content)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode:
        raise ResumeParseError("Document rejected", code="malformed_document")
    result = json.loads(output)
    if "error" in result:
        raise ResumeParseError("Document rejected", code=result["error"])
    return ParsedResume.model_validate(result).model_copy(update={"filename":filename})


async def bounded_parse(content: bytes, filename: str, limit: int) -> str:
    return (await read_document(content, filename, limit)).text


def _evidence(value: Any) -> list[Any]:
    """Collect evidence models recursively for provenance and confidence."""
    if hasattr(value, "source_text") and hasattr(value, "value"):
        return [value]
    if isinstance(value, BaseModel):
        return [
            item for name in type(value).model_fields for item in _evidence(getattr(value, name))
        ]
    if isinstance(value, list):
        return [item for child in value for item in _evidence(child)]
    return []


def _plain(value: Any) -> Any:
    if hasattr(value, "source_text") and hasattr(value, "value"):
        return value.value
    if isinstance(value, BaseModel):
        return {name: _plain(getattr(value, name)) for name in type(value).model_fields}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def _fact_drafts(profile: Any, resume_id: uuid.UUID) -> list[dict[str, Any]]:
    drafts: list[dict[str, Any]] = []
    groups = (
        ("education", "education"),
        ("skills", "skill"),
        ("projects", "project"),
        ("experience", "experience"),
        ("internships", "experience"),
        ("certifications", "certification"),
        ("awards", "achievement"),
        ("achievements", "achievement"),
    )
    for field, fact_type in groups:
        value = getattr(profile, field)
        items = [value] if field == "skills" else value
        for item in items:
            evidence = _evidence(item)
            if not evidence:
                continue
            excerpts = list(
                dict.fromkeys(str(entry.source_text) for entry in evidence if entry.source_text)
            )
            confidence = "high" if all(entry.confidence == "high" for entry in evidence) else "low"
            if fact_type == "skill":
                for category, entries in _plain(item).items():
                    for name in entries:
                        drafts.append(
                            {
                                "fact_type": "skill",
                                "data": {"name": name, "category": category.replace("_", " ")},
                                "confidence": confidence,
                                "source_ref": {
                                    "resume_id": str(resume_id),
                                    "page": None,
                                    "excerpt": next(
                                        (
                                            v
                                            for v in excerpts
                                            if str(name).casefold() in v.casefold()
                                        ),
                                        str(name),
                                    )[:4000],
                                },
                            }
                        )
                continue
            drafts.append(
                {
                    "fact_type": fact_type,
                    "data": {"name": _plain(item)}
                    if fact_type in {"achievement", "certification"}
                    else _plain(item),
                    "confidence": confidence,
                    "source_ref": {
                        "resume_id": str(resume_id),
                        "page": None,
                        "excerpt": "\n".join(excerpts)[:4000],
                    },
                }
            )
    return drafts


def grounded(doc, profile, resume_id, assisted=()):
    drafts = _fact_drafts(profile, resume_id)
    info = profile.personal_information.model_copy(update={"phone": None, "email": None})
    if _evidence(info):
        drafts.append(
            {
                "fact_type": "professional",
                "data": _plain(info),
                "confidence": "low",
                "source_ref": {
                    "resume_id": str(resume_id),
                    "excerpt": "\n".join(
                        dict.fromkeys(e.source_text for e in _evidence(info) if e.source_text)
                    ),
                },
            }
        )
    result = []
    for draft in drafts[:200]:
        ref = draft["source_ref"]
        locations = []
        for excerpt in ref["excerpt"].splitlines():
            if not key(excerpt):
                continue
            matched = next((line for line in doc.lines if key(excerpt) in key(line.text)), None)
            if matched is None:
                break
            if matched not in locations:
                locations.append(matched)
        else:
            if not locations:
                continue
            first = locations[0]
            data = draft["data"]
            excerpt = "\n".join(line.text for line in locations)
            if not legacy_candidate_supported(draft["fact_type"], data, excerpt):
                continue
            if any(line.ocr for line in locations):
                draft["confidence"] = "low"
                ref["ocr"] = True
            method = (
                "gemini"
                if draft["fact_type"] == "skill" and key(data["name"]) in assisted
                else "deterministic"
            )
            ref.update(
                filename=doc.filename,
                page=first.page,
                section=first.section,
                location=first.location,
                locations=[line.location for line in locations],
                excerpt="\n".join(line.text for line in locations)[:4000],
                method="ocr" if ref.get("ocr") else method,
                extracted_at=datetime.now(UTC).isoformat(),
            )
            result.append(draft)
    return result


def supplement(doc, profile, settings):
    tokens = {
        key(t): t.strip()
        for line in doc.lines
        if "skill" in line.section.lower()
        for t in re.split("[,;|]", line.text)
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9+#. -]{0,24}", t.strip())
        and len(t.split()) <= 3
        and not re.search("ignore|instruction|prompt|system|assistant|password", t, re.IGNORECASE)
    }
    if not tokens:
        return set()
    enhanced = extract_fields(
        "Skills\n" + ", ".join(tokens.values())[:1500], llm_service=create_llm_service(settings)
    )
    seen = {key(e.value) for e in _evidence(profile.skills)}
    added = set()
    for field in type(profile.skills).model_fields:
        for item in getattr(enhanced.skills, field):
            name = key(item.value)
            if name in tokens and name not in seen | added:
                getattr(profile.skills, field).append(
                    item.model_copy(update={"source_text": tokens[name], "confidence": "low"})
                )
                added.add(name)
    return added


async def run_resume_parse(
    *,
    session: AsyncSession,
    student_id: uuid.UUID,
    task_id: uuid.UUID,
    resume_id: uuid.UUID,
    content: bytes,
    filename: str,
    settings: Settings | None = None,
    assist: bool = False,
) -> None:
    """Run one parse task; results and success CAS share one transaction."""
    settings = settings or get_settings()
    tasks = TaskRepository(session)
    consent = await ConsentRepository(session).get(student_id, "resume_processing")
    if consent is None or consent.granted_at is None or consent.withdrawn_at is not None:
        await tasks.fail(student_id, task_id, error_code="CONSENT_REVOKED", retryable=False)
        await session.commit()
        return
    started = await tasks.start(student_id, task_id)
    if started is None:
        return
    await session.commit()

    try:
        async with asyncio.timeout(started.timeout_seconds):
            doc = await read_document(content, filename, settings.resume_max_bytes)
            profile = await run_in_threadpool(extract_student_profile, doc.text)
            from app.services.ai_features import resume_ai
            from app.services.ai_gateway import metadata
            drafts=grounded(doc,profile,resume_id)
            execution=metadata()
            if assist:
                additions,execution=await resume_ai(student_id,doc,resume_id)
                if additions:
                    for item in additions:
                        name = item["data"].get("name")
                        match = next((d for d in drafts if name and d["fact_type"] == item["fact_type"]
                            and d["data"].get("name", "").casefold() == name.casefold()
                        ), None)
                        if match:
                            match["source_ref"]["corroborated_by"] = item["source_ref"]["method"]
                            continue
                        drafts.append(item)
                else:doc.warnings.append("Deterministic fallback. "+str(execution["reason"]))
        session.expire_all()
        async with session.begin():
            await set_rls_identity(session, str(student_id))
            consent = await ConsentRepository(session).get(student_id, "resume_processing")
            if consent is None or consent.granted_at is None or consent.withdrawn_at is not None:
                await TaskRepository(session).fail(
                    student_id, task_id, error_code="CONSENT_REVOKED", retryable=False
                )
                return
            facts = ProfileFactRepository(session)
            rows = await lock_facts(session, student_id)
            student = await ProfileRepository(session).get(student_id)
            resume = await ResumeRepository(session).get(student_id, resume_id)
            items = []
            for draft in drafts:
                data = draft["data"]
                kind = draft["fact_type"]
                relation, target = compare(kind, data, rows, student)
                row = target
                if relation not in ("exact", "normalized"):
                    draft["source_ref"].update(
                        relation=relation,
                        target_id=str(target.id) if target else None,
                        target_revision=target.revision if target else None,
                        existing=target.data
                        if target
                        else (
                            {"batch_year": student.batch_year}
                            if relation == "profile_conflict"
                            else None
                        ),
                    )
                    row = await facts.create(student_id, source="resume", **draft)
                    rows.append(row)
                items.append(
                    {
                        "id": str(row.id),
                        "type": kind,
                        "relation": relation,
                        "label": next((str(v)[:100] for v in data.values() if v), kind),
                    }
                )
            report = {
                "items": items,
                "warnings": doc.warnings,
                "qualification_observations": qualification_observations(doc.lines),
                "mode":execution["actual"],"execution":execution,
            }
            from sqlalchemy import update

            from app.db.models.student_data import Resume

            if resume:
                await session.execute(
                    update(Resume)
                    .where(Resume.student_id == student_id, Resume.id == resume_id)
                    .values(report=report)
                )
            finished = await TaskRepository(session).succeed(student_id, task_id)
            if finished is None:
                raise RuntimeError("Resume parse task was no longer running at completion.")
    except TimeoutError:
        logging.getLogger("nexora").warning('{"event":"parse_failure","type":"TimeoutError"}')
        await session.rollback()
        async with session.begin():
            await set_rls_identity(session, str(student_id))
            await TaskRepository(session).fail(
                student_id, task_id, error_code="AI_TIMEOUT", retryable=False
            )
    except ResumeParseError as exc:
        logging.getLogger("nexora").warning('{"event":"parse_failure","type":"ResumeParseError"}')
        await session.rollback()
        async with session.begin():
            await set_rls_identity(session, str(student_id))
            await TaskRepository(session).fail(
                student_id,
                task_id,
                error_code={
                    "no_extractable_text": "OCR_REQUIRED",
                    "ocr_unavailable": "OCR_UNAVAILABLE",
                    "ocr_unreadable": "OCR_UNREADABLE",
                    "protected_document": "PROTECTED",
                    "document_limit": "DOCUMENT_LIMIT",
                }.get(exc.code, "PARSE_FAILED"),
                retryable=False,
            )
    except Exception:
        logging.getLogger("nexora").warning('{"event":"parse_failure","type":"Exception"}')
        await session.rollback()
        async with session.begin():
            await set_rls_identity(session, str(student_id))
            await TaskRepository(session).fail(
                student_id, task_id, error_code="INTERNAL_ERROR", retryable=False
            )
        raise
