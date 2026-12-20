"""Reviewed job contract and a public, credential-free Remotive snapshot."""

import re
import threading
import time
from datetime import UTC, date, datetime
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator

from app.ai.job_intelligence.normalizer import normalize_job
from app.ai.job_intelligence.providers import JobProviderError, RemotiveJobProvider
from app.core.errors import AppError

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Opening(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: Label
    company: Label
    description: str = Field(min_length=1, max_length=50000)
    required: list[Label] = Field(default_factory=list, max_length=80)
    preferred: list[Label] = Field(default_factory=list, max_length=80)
    qualifications: Label | None = None
    preferred_qualifications: Label | None = None
    degree: Label | None = None
    branch: Label | None = None
    year: int | None = Field(None, ge=1950, le=2200)
    cgpa: float | None = Field(None, ge=0, le=100)
    scale: float | None = Field(None, gt=0, le=100)
    backlogs: int | None = Field(None, ge=0, le=100)
    years: float | None = Field(None, ge=0, le=80)
    experience_kind: Literal["Professional employment", "Internship", "Research", "Freelance"] | None = None
    experience_focus: Label | None = None
    max_years: float | None = Field(None, ge=0, le=80)
    authorization: Label | None = None
    availability: date | None = None
    relocation: Label | None = None
    required_mode: Label | None = None
    certificate: Label | None = None
    residence: Label | None = None
    location: Label | None = None
    mode: Label | None = None
    employment: Label | None = None
    salary: Label | None = None
    deadline: date | None = None
    url: HttpUrl | None = None
    reference: Label | None = None
    review_receipt: str | None = Field(None, max_length=25000, exclude=True)

    @field_validator("url")
    @classmethod
    def safe(cls, v):
        if v and (
            v.scheme != "https" or v.username or v.password or not v.host or "." not in v.host
        ):
            raise ValueError("Use a public HTTPS URL without credentials.")
        return v


def requirement_lines(text):
    return [
        part
        for line in text.splitlines()
        for part in ([line] if ":" in line else re.split(r"(?<=[.!?])\s+", line))
    ]


def extract(text):
    result = {}
    labels = {
        "required skills": "required",
        "preferred skills": "preferred",
        "mandatory skills": "required",
        "degree": "degree",
        "branch": "branch",
        "graduation year": "year",
        "maximum backlogs": "backlogs",
        "minimum experience": "years",
        "maximum experience": "max_years",
        "experience category": "experience_kind",
        "experience focus": "experience_focus",
        "work authorization": "authorization",
        "joining date": "availability",
        "required relocation": "relocation",
        "required work mode": "required_mode",
        "minimum cgpa": "cgpa",
        "required qualifications": "qualifications",
        "preferred qualifications": "preferred_qualifications",
        "specialization": "branch",
        "country of residence": "residence",
        "compensation": "salary",
        "salary": "salary",
        "application deadline": "deadline",
        "required certification": "certificate",
        "location": "location",
        "work mode": "mode",
        "employment type": "employment",
    }
    for line in requirement_lines(text):
        key, sep, value = line.partition(":")
        field = labels.get(key.strip().lower())
        if not sep:
            match = re.fullmatch(
                r"([a-zA-Z][\w.+#/-]{0,28}) (?:is|are) (required|preferred)\.?", line.strip(),
                re.IGNORECASE,
            )
            if match and match[1].casefold() not in {"it", "this", "experience", "certification", "degree", "none"}:
                field = match[2].lower()
                sep, value = ":", match[1]
        value = value.strip()
        if not field or not sep or not value or len(value) > 500:
            continue
        if field in ("required", "preferred"):
            result[field] = list(dict.fromkeys([
                *result.get(field, []),
                *(x.strip() for x in re.split("[,;]", value) if 0 < len(x.strip()) <= 200),
            ]))[:80]
        elif field in ("deadline", "availability"):
            try:
                result[field] = date.fromisoformat(value).isoformat()
            except ValueError:
                continue
        elif field in ("year", "backlogs", "years", "max_years", "cgpa"):
            match = re.fullmatch(r"(\d+(?:\.\d+)?)(?:\s*/\s*(\d+)|\s*years?)?", value, re.IGNORECASE)
            if match:
                result[field] = float(match[1])
                if field == "cgpa" and match[2]:
                    result["scale"] = float(match[2])
        else:
            result[field] = value
    return result


def fetch(url, timeout):
    try:
        with httpx.stream("GET", url, timeout=timeout, follow_redirects=False) as response:
            if response.status_code != 200:
                raise JobProviderError("Feed unavailable")
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 12000000:
                    raise JobProviderError("Feed too large")
            return bytes(data)
    except httpx.HTTPError as exc:
        raise JobProviderError("Connection failed") from exc


def normalize_public(raw):
    job = normalize_job(raw, "remotive")
    if (
        not job.source_url
        or job.source_url.host not in {"remotive.com", "www.remotive.com"}
        or not job.source_job_id
    ):
        raise ValueError("Unsupported source")
    data = Opening(
        title=job.title,
        company=job.company,
        description=job.description,
        url=job.source_url,
        mode="Remote",
        employment=job.employment_type,
        location=job.location,
        salary=job.salary_text,
    )
    parsed = extract(data.description)
    for k in ["required", "preferred", "qualifications"]:
        if k in parsed:
            setattr(data, k, parsed[k])
    data = Opening.model_validate(data.model_dump())
    return {
        **data.model_dump(mode="json"),
        "external_id": job.source_job_id,
        "published": job.published_at.isoformat() if job.published_at else None,
        "source": "Remotive",
        "currency": job.salary_currency,
        "period": job.salary_period,
    }


class Feed:
    def __init__(self):
        self.lock = threading.Lock()
        self.provider = RemotiveJobProvider(fetcher=fetch, timeout_seconds=10)
        self.until = 0
        self.rows = {}
        self.checked = None
        self.error = False

    def read(self):
        with self.lock:
            if time.monotonic() >= self.until:
                self.error = True
                self.until = time.monotonic() + 21600
                try:
                    rows = {}
                    now = datetime.now(UTC).isoformat()
                    for raw in self.provider.search("", limit=100):
                        try:
                            item = normalize_public(raw)
                        except (ValueError, TypeError, AttributeError):
                            continue
                        rows[item["external_id"]] = {**item, "retrieved": now}
                    if rows:
                        self.rows = rows
                        self.checked = now
                        self.error = False
                except JobProviderError:
                    self.error = True
            if self.error:
                raise AppError(
                    503, "FEED", "Remotive unavailable. Try later or add a manual opportunity."
                )
            return list(self.rows.values())


feed = Feed()
