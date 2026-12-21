import asyncio
import io
import threading
import zipfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import FastAPI

from app.ai.interview_intelligence.workspace import evaluate
from app.ai.resume_intelligence import ResumeParseError, parse_resume
from app.main import Admission
from app.services import ai_gateway as gateway
from app.services import resume_processing as parser
from app.services.copilot_conversation import accept_conversation


@pytest.mark.parametrize("language", ["Python", "Java", "JavaScript"])
def test_practice_only(language):
    question = {"kind": "coding", "concepts": ["loop"], "misconceptions": []}
    result = evaluate(question, "Explain a loop", code="loop", language=language)
    assert result["manual_review"] and result["score"] is None
    assert "Code review only" in result["limitations"][-1]


async def test_no_hosted_document_ingress(monkeypatch):
    app = Admission(FastAPI(), hosted=True)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://test"
    ) as c:
        assert (await c.post("/api/v1/resumes")).status_code == 503
    monkeypatch.setattr(parser, "get_settings", lambda: SimpleNamespace(app_env="production"))
    with pytest.raises(ResumeParseError, match="isolation"):
        await parser.read_document(b"", "test.pdf", 100)


def test_compressed_docx():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"a" * 500000)
    with pytest.raises(ResumeParseError):
        parse_resume(data.getvalue(), "test.docx")


async def test_parser_interruption_reaps_and_filters(monkeypatch):
    monkeypatch.setenv("PRIVATE_MARKER", "private")
    child = SimpleNamespace(
        returncode=None,
        kill=Mock(),
        wait=AsyncMock(),
        communicate=AsyncMock(side_effect=TimeoutError),
    )
    factory = AsyncMock(return_value=child)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", factory)
    with pytest.raises(TimeoutError):
        await parser.read_document(b"fixture", "private.pdf", 100)
    assert "PRIVATE_MARKER" not in factory.call_args.kwargs["env"]
    assert "private.pdf" not in factory.call_args.args
    child.kill.assert_called_once()
    child.wait.assert_awaited_once()
    child.returncode = 1
    child.communicate = AsyncMock(return_value=(b"", None))
    with pytest.raises(ResumeParseError):
        await parser.read_document(b"fixture", "test.pdf", 100)


async def test_cancelled_provider_retains_capacity():
    started = threading.Event()
    release = threading.Event()
    budget = gateway.ProviderBudget()
    settings = SimpleNamespace(ai_global_concurrency=1)

    def work():
        started.set()
        release.wait(5)

    task = asyncio.create_task(asyncio.to_thread(budget.call, settings, work))
    try:
        assert await asyncio.to_thread(started.wait, 3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(gateway.BudgetExceeded):
            budget.call(settings, work)
    finally:
        release.set()
    for _ in range(100):
        if not budget.active:
            break
        await asyncio.sleep(0.01)
    assert budget.active == 0 and len(budget.starts) == 1


def test_rejected_prose_never_logged(caplog):
    invalid = gateway.Choice(field="guidance", index=0, value="private marker")
    with caplog.at_level("INFO"):
        assert accept_conversation([invalid], []) is None
    assert "unsupported_guidance" in caplog.text and "private marker" not in caplog.text
