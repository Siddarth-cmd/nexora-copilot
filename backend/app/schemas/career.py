"""Bounded records for manual entry, correction and career projection."""

import re
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

Label = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=160, pattern=r"^[^<>\x00]+$"),
]
Description = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^<>\x00]+$"
    ),
]
Items = Annotated[list[Label], Field(max_length=40)]
Link = Annotated[HttpUrl, Field(max_length=1024)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def safe_links(self):
        for value in self.__dict__.values():
            if isinstance(value, HttpUrl) and (value.username or value.password):
                raise ValueError("Remove credentials from the URL")
        return self


class Details(Strict):
    phone: str | None = Field(None, pattern=r"^\+?[0-9 ()-]{6,24}$")
    city: Label | None = None
    country: Label | None = None
    headline: Label | None = None
    summary: Description | None = None
    github: Link | None = None
    linkedin: Link | None = None
    portfolio: Link | None = None
    institution: Label | None = None
    degree: Label | None = None
    semester: int | None = Field(None, ge=1, le=24, strict=True)
    coursework: Items = []
    academic_achievements: Items = []


class Preferences(Strict):
    roles: Items = []
    authorization_countries: Items = []
    available_from: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("available_from")
    @classmethod
    def valid_availability(cls, value):
        if value:
            date.fromisoformat(value)
        return value

    industries: Items = []
    employment_types: Items = []
    work_modes: list[Literal["Remote", "Hybrid", "On-site"]] = Field(
        default_factory=list, max_length=3
    )
    internship: Label | None = None
    full_time: Label | None = None
    relocation: Literal["Yes", "No", "Flexible"] | None = None
    available_work_modes: list[Literal["Remote", "Hybrid", "On-site"]] = Field(
        default_factory=list, max_length=3
    )
    compensation: int | None = Field(None, ge=0, le=999999999, strict=True)
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    period: Literal["Hour", "Month", "Year"] | None = None
    goals: Description | None = None
    improvement: Items = []

    @model_validator(mode="after")
    def pay(self):
        if self.compensation is not None and not (self.currency and self.period):
            raise ValueError("Include currency and period with compensation")
        return self


class Skill(Strict):
    name: Label
    category: Label | None = None
    proficiency: Literal["Beginner", "Intermediate", "Advanced"] | None = None
    projects: list[UUID] = Field(default_factory=list, max_length=20)
    evidence: Label | None = None


class Dates(Strict):
    @field_validator("start", "end", mode="before")
    @classmethod
    def iso_date(cls, value):
        if value is not None and not (
            isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        ):
            raise ValueError("Enter a date in YYYY-MM-DD format")
        return value

    start: date | None = None
    end: date | None = None
    evidence: Label | None = None

    @model_validator(mode="after")
    def dates(self):
        if self.start and self.end and self.end < self.start:
            raise ValueError("End date cannot precede start date")
        return self


class Project(Dates):
    duration: Label | None = None
    name: Label
    description: Description | None = None
    technologies: Items = []
    responsibilities: Items = []
    achievements: Items = []
    repository: Link | None = None
    demo: Link | None = None
    status: Label | None = None


class Experience(Dates):
    company: Label
    position: Label
    kind: Label | None = None
    location: Label | None = None
    duration: Label | None = None
    ongoing: bool = Field(False, strict=True)
    responsibilities: Items = []
    technologies: Items = []
    achievements: Items = []

    @model_validator(mode="after")
    def current(self):
        if self.ongoing and self.end:
            raise ValueError("Ongoing experience cannot have an end date")
        return self


class Certification(Dates):
    name: Label
    issuer: Label | None = None
    credential: Link | None = None
    identifier: Label | None = None


class Achievement(Strict):
    name: Label
    kind: Label | None = None
    description: Description | None = None
    evidence: Label | None = None


class Professional(Strict):
    name: Label | None = None
    summary: Description | None = None
    github: Link | None = None
    linkedin: Link | None = None
    portfolio: Link | None = None
    location: Label | None = None


class Education(Strict):
    coursework: Items = []
    institution: Label | None = None
    degree: Label | None = None
    branch: Label | None = None
    graduation_year: int | None = Field(None, ge=1900, le=2100)
    cgpa: float | None = Field(None, ge=0, le=100)
    percentage: float | None = Field(None, ge=0, le=100)


RECORDS = {
    "professional": Professional,
    "skill": Skill,
    "project": Project,
    "experience": Experience,
    "certification": Certification,
    "achievement": Achievement,
    "education": Education,
}


class Completeness(BaseModel):
    percentage: int
    completed: list[str]
    incomplete: list[str]
    recommendations: list[str]
    explanation: str = "Five sections worth 20% each. Only student-confirmed active records count. This measures profile coverage, not employability."
