"""Independently labelled lifecycle and calendar cases."""

from datetime import UTC, datetime

import pytest
from icalendar import Calendar

from app.api.v1.application_workflow import event_ics, fold_ics
from app.schemas.application_workflow import Event
from app.services.application_workflow import template, transition_allowed


@pytest.mark.parametrize(
    "previous,following,allowed",
    [
        ("Interested", "Preparing", True),
        ("Interested", "Applied", False),
        ("Interested", "Approved", False),
        ("Interested", "Interview", False),
        ("Interested", "Withdrawn", True),
        ("Preparing", "Interested", True),
        ("Preparing", "Ready for review", True),
        ("Preparing", "Approved", False),
        ("Preparing", "Applied", False),
        ("Ready for review", "Preparing", True),
        ("Ready for review", "Approved", False),
        ("Ready for review", "Applied", False),
        ("Approved", "Applied", False),
        ("Approved", "Preparing", True),
        ("Applied", "Assessment", True),
        ("Applied", "Interview", True),
        ("Applied", "Offer", True),
        ("Applied", "Rejected", True),
        ("Applied", "Withdrawn", True),
        ("Applied", "Preparing", False),
        ("Assessment", "Interview", True),
        ("Assessment", "Rejected", True),
        ("Assessment", "Interested", False),
        ("Interview", "Assessment", True),
        ("Interview", "Offer", True),
        ("Interview", "Rejected", True),
        ("Offer", "Offer accepted", True),
        ("Offer", "Offer declined", True),
        ("Offer", "Preparing", False),
        ("Offer accepted", "Closed", True),
        ("Offer declined", "Closed", True),
        ("Rejected", "Interview", False),
        ("Withdrawn", "Applied", False),
        ("Closed", "Interested", False),
        ("Closed", "Closed", True),
    ],
    ids=lambda value: str(value),
)
def test_transition_cases(previous, following, allowed):
    assert transition_allowed(previous, following) is allowed


def test_event_timezone_and_calendar_roundtrip():
    event = Event(
        title="Technical; round, café",
        kind="Technical interview",
        start="2027-01-04T10:00:00+05:30",
        timezone="Asia/Kolkata",
        duration=45,
        notes="one\ntwo",
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Nexora//EN",
        *event_ics({**event.model_dump(mode="json"), "id": "synthetic"}),
        "END:VCALENDAR",
    ]
    parsed = Calendar.from_ical("\r\n".join(map(fold_ics, lines)) + "\r\n")
    item = parsed.walk("VEVENT")[0]
    assert item.decoded("DTSTART") == datetime(2027, 1, 4, 4, 30, tzinfo=UTC)
    assert item.decoded("DTEND") == datetime(2027, 1, 4, 5, 15, tzinfo=UTC)
    assert str(item["SUMMARY"]) == event.title
    assert str(item["DESCRIPTION"]) == event.notes


@pytest.mark.parametrize(
    "changes",
    [
        {"start": "2027-01-04T10:00:00"},
        {"start": "2027-01-04T10:00:00Z"},
        {"timezone": "Unknown/Place"},
        {"meeting_url": "javascript:alert(1)"},
        {"meeting_url": "https://username:password@example.test"},
        {"all_day": True},
    ],
)
def test_invalid_events(changes):
    args = {
        "title": "Round",
        "kind": "Technical interview",
        "start": "2027-01-04T10:00:00+05:30",
        "timezone": "Asia/Kolkata",
    }
    with pytest.raises(ValueError):
        Event(**{**args, **changes})


def test_template_context_never_claims_a_recruiter_or_interview_took_place():
    for kind in (
        "status inquiry",
        "recruiter introduction",
        "post-interview thank-you",
        "requested documents",
        "offer clarification",
        "interview confirmation",
        "custom",
    ):
        draft = template(kind, "Synthetic Ltd", "Engineer")
        assert "Engineer at Synthetic Ltd" in draft
        assert "Dear hiring team" not in draft
        assert "as promised" not in draft
