"""Run with python - inside the synthetic Compose API container."""

import asyncio
import io
import os
from pathlib import Path

import pymupdf
from docx import Document

from app.services.resume_processing import read_document


async def main():
    assert os.environ["APP_ENV"] == "test"
    files = set(Path("/tmp").rglob("*"))
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50, 100), "Experience building Python applications", fontsize=20)
    doc = Document()
    doc.add_paragraph("Experience building Python applications")
    stream = io.BytesIO()
    doc.save(stream)
    for suffix, data in [
        ("docx", stream.getvalue()),
        ("pdf", pdf.tobytes()),
        ("png", page.get_pixmap(dpi=150).tobytes("png")),
    ]:
        result = await read_document(data, "synthetic." + suffix, 5242880)
        assert "Python" in result.text
        print(suffix, "extraction passed")
    assert not set(Path("/tmp").rglob("*")) - files
    print("No leftover temporary files")


if __name__ == "__main__":
    asyncio.run(main())
