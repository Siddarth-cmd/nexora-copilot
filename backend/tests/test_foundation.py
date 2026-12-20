import io
import zipfile

import pymupdf
import pytest
from pydantic import ValidationError

from app.ai.resume_intelligence import ResumeParseError, parse_resume
from app.core.config import Settings
from app.services.resume_processing import bounded_parse


@pytest.mark.parametrize("changes", [
    {"app_env": "production", "supabase_url": "http://localhost"},
    {"cors_origins": "*"}, {"resume_parse_max_concurrency": 0},
    {"database_url": "invalid"}, {"app_env": "unknown"},
])
def test_invalid_settings(changes):
    with pytest.raises(ValidationError):
        Settings(**changes)


def test_docx_expansion_limit():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"a" * 9_000_000)
    with pytest.raises(ResumeParseError) as error:
        parse_resume(stream.getvalue(), "sample.docx")
    assert str(error.value.__cause__) == "Unsafe archive"


async def test_pdf_budget():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Synthetic sample")
        assert "Synthetic sample" in await bounded_parse(doc.tobytes(), "sample.pdf", 500000)
        for _ in range(40):
            doc.new_page()
        with pytest.raises(ResumeParseError):
            parse_resume(doc.tobytes(), "sample.pdf")


def test_production_job_provider_fails_closed(monkeypatch):
    from app.ai.job_intelligence.providers import (
        JobProviderConfigurationError,
        create_job_provider_from_env,
    )

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("JOBS_PROVIDER", raising=False)
    with pytest.raises(JobProviderConfigurationError):
        create_job_provider_from_env()
