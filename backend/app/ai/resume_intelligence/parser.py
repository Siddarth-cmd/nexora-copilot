"""PDF and DOCX text extraction with conservative section identification."""

from __future__ import annotations

import io
import os
import re
import unicodedata
import zipfile
from collections import OrderedDict
from pathlib import Path

from .schemas import ParsedResume, SourceLine

# The shared upload contract's 5 MB limit is decimal: 5,000,000 bytes.
DEFAULT_MAX_FILE_BYTES = 5_000_000

_HEADING_ALIASES = {
    "summary": ("summary", "professional summary", "profile", "objective", "career objective"),
    "education": ("education", "academic background", "academic qualifications"),
    "skills": ("skills", "technical skills", "core skills", "technical proficiencies"),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
    ),
    "projects": ("projects", "academic projects", "personal projects"),
    "internships": ("internships", "internship experience"),
    "certifications": ("certifications", "certificates", "licenses and certifications"),
    "achievements": (
        "achievements",
        "awards",
        "honors",
        "accomplishments",
        "hackathons",
        "leadership",
        "competitions",
    ),
    "publications": ("publications", "research", "papers"),
    "volunteering": ("volunteering", "volunteer experience", "community involvement"),
    "additional_information": ("additional information", "interests", "languages"),
}
_ALIAS_TO_SECTION = {
    re.sub(r"\s+", " ", alias.casefold()): section
    for section, aliases in _HEADING_ALIASES.items()
    for alias in aliases
}


class ResumeParseError(ValueError):
    """A safe, user-displayable error raised for invalid resume input."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


def parse_resume(
    content: bytes,
    filename: str,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> ParsedResume:
    """Validate a PDF/DOCX upload, extract text, and identify common sections.

    This phase deliberately extracts source text only; it does not infer student
    facts. Profile extraction and field-level evidence are a separate next phase.
    """
    if not filename or not filename.strip():
        raise ResumeParseError("A filename is required.", code="invalid_filename")
    if not content:
        raise ResumeParseError("The uploaded resume is empty.", code="empty_file")
    if len(content) > max_file_bytes:
        raise ResumeParseError(
            f"The resume exceeds the {max_file_bytes:,}-byte size limit.",
            code="file_too_large",
        )

    extension = filename.rsplit(".", 1)[-1].casefold() if "." in filename else ""
    if extension not in {"pdf", "docx", "png", "jpg", "jpeg"}:
        raise ResumeParseError(
            "Unsupported file type. Upload a PDF, DOCX, PNG or JPEG resume.",
            code="unsupported_type",
        )

    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise ResumeParseError("The PDF file is malformed.", code="malformed_document")
        lines, warnings = _extract_pdf(content)
    elif extension in {"png", "jpg", "jpeg"}:
        signature = b"\x89PNG\r\n\x1a\n" if extension == "png" else b"\xff\xd8\xff"
        if not content.startswith(signature):
            raise ResumeParseError("The image is malformed.", code="malformed_document")
        import pymupdf

        with pymupdf.open(stream=content, filetype=extension) as image:
            if image[0].rect.get_area() > 20_000_000:
                raise ResumeParseError(
                    "Image dimensions exceed the OCR limit.", code="document_limit"
                )
            lines, warnings = _extract_pdf(image.convert_to_pdf())
    else:
        if content.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
            raise ResumeParseError("Encrypted or legacy document", code="protected_document")
        if not content.startswith(b"PK"):
            raise ResumeParseError("The DOCX file is malformed.", code="malformed_document")
        lines, warnings = _extract_docx(content)
    section = "header"
    for line in lines:
        section = _canonical_heading(line.text) or section
        line.section = section
    extracted_text = "\n".join(line.text for line in lines)

    if len(extracted_text) > 250_000:
        raise ResumeParseError("Document text too large.", code="malformed_document")
    text = _clean_text(extracted_text)
    normalized = _normalize_text(text)
    if not normalized:
        if any("OCR unavailable" in warning for warning in warnings):
            raise ResumeParseError(
                "English OCR language data is unavailable.", code="ocr_unavailable"
            )
        raise ResumeParseError(
            "No readable text was found. The file may be scanned and require OCR.",
            code="no_extractable_text",
        )

    return ParsedResume(
        lines=lines,
        filename=filename,
        source_format=extension,  # type: ignore[arg-type]
        text=text,
        normalized_text=normalized,
        sections=_identify_sections(normalized),
        warnings=warnings,
    )


def tessdata_directory():
    configured = os.environ.get("TESSDATA_PREFIX")
    paths = (
        [Path(configured)]
        if configured
        else [
            Path(__file__).resolve().parents[5] / "nexora-tessdata",
            Path("C:/Program Files/Tesseract-OCR/tessdata"),
        ]
    )
    return next((str(path) for path in paths if (path / "eng.traineddata").is_file()), None)


def _text_rows(text_dict):
    rows = []
    for block in text_dict["blocks"]:
        for row in block.get("lines", []):
            value = "".join(span["text"] for span in row["spans"]).strip()
            if value:
                rows.append((*row["bbox"], value))
    return rows


def _join_ocr_fragments(rows):
    """Join adjacent words split into separate OCR rows on the same baseline."""
    joined = []
    for x0, y0, x1, y1, text in sorted(rows, key=lambda row: (round(row[1], 1), row[0])):
        if joined:
            left, top, right, bottom, before = joined[-1]
            height = min(y1 - y0, bottom - top)
            if (
                height > 0
                and abs(y0 - top) < height * 0.18
                and abs(y1 - bottom) < height * 0.18
                and 0 <= x0 - right <= height * 0.9
            ):
                joined[-1] = (left, min(top, y0), x1, max(bottom, y1), f"{before} {text}")
                continue
        joined.append((x0, y0, x1, y1, text))
    return joined


def _ocr_rows(page, tessdata, pymupdf):
    dpi = 200
    # Small embedded rasters benefit from interpolation at the rendering step.
    # Only enlarge when a dominant image has low effective source resolution.
    for image in page.get_image_info():
        image_rect = pymupdf.Rect(image["bbox"])
        if image_rect.is_empty or image_rect.get_area() < page.rect.get_area() * 0.6:
            continue
        effective_dpi = (
            min(image["width"] / image_rect.width, image["height"] / image_rect.height) * 72
        )
        if effective_dpi < 110 and page.rect.get_area() * (300 / 72) ** 2 <= 15_000_000:
            dpi = 300
            break
    layer = page.get_textpage_ocr(language="eng", dpi=dpi, full=True, tessdata=tessdata)
    rows = _join_ocr_fragments(_text_rows(page.get_text("dict", textpage=layer)))
    if any(_canonical_heading(row[-1]) for row in rows):
        return rows, page.rect.width, False
    # Rotate only when the first OCR pass was inconclusive. Keep an alternate
    # reading only when it recovers a known resume heading.
    if sum(len(row[-1].split()) for row in rows) < 20:
        for angle in (90, 270, 180):
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2).prerotate(angle), alpha=False)
            data = pixmap.pdfocr_tobytes(language="eng", tessdata=tessdata)
            with pymupdf.open(stream=data, filetype="pdf") as corrected:
                candidate = _join_ocr_fragments(_text_rows(corrected[0].get_text("dict")))
                if any(_canonical_heading(row[-1]) for row in candidate):
                    return candidate, corrected[0].rect.width, True
    return rows, page.rect.width, False


def _extract_pdf(content: bytes) -> tuple[list[SourceLine], list[str]]:
    try:
        try:
            import pymupdf
        except ImportError:
            # Compatibility with older PyMuPDF releases that exposed only fitz.
            import fitz as pymupdf
    except ImportError as exc:
        raise ResumeParseError(
            "PDF parsing dependency is missing. Install the project dependencies.",
            code="dependency_missing",
        ) from exc

    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass:
                raise ResumeParseError("Remove the PDF password.", code="protected_document")
            if document.page_count > 40:
                raise ResumeParseError("Too many pages.", code="document_limit")
            lines = []
            warnings = []
            ocr_pages = 0
            for number, page in enumerate(document, 1):
                # Keep each physical line intact. Split only across a clean vertical gutter.
                rows = _text_rows(
                    page.get_text(
                        "dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
                    )
                )
                width = page.rect.width
                used_ocr = False
                if not rows and page.get_images():
                    tessdata = tessdata_directory()
                    if not tessdata:
                        warnings.append(
                            f"Page {number}: OCR unavailable. Install English language data."
                        )
                    elif ocr_pages >= 6 or page.rect.get_area() * (200 / 72) ** 2 > 15_000_000:
                        warnings.append(f"Page {number}: OCR skipped due to page limits.")
                    else:
                        ocr_pages += 1
                        try:
                            rows, width, rotated = _ocr_rows(page, tessdata, pymupdf)
                            if rotated:
                                warnings.append(f"Page {number}: corrected a rotated scan.")
                            used_ocr = bool(rows)
                            warnings.append(
                                f"Page {number}: OCR attempted. Verify the scanned text."
                            )
                        except RuntimeError:
                            warnings.append(
                                f"Page {number}: OCR unavailable or unable to read scan."
                            )
                elif not rows:
                    warnings.append(f"Page {number} has no text. OCR may be required.")
                split = width * 0.5
                right = [r for r in rows if r[0] >= split]
                left = [r for r in rows if r[0] < split]
                columns = len(right) >= 2 and len(left) >= 2 and all(r[2] < split for r in left)
                if columns:
                    warnings.append(f"Page {number} read by column. Check reading order.")
                rows.sort(key=lambda r: (int(columns and r[0] >= split), r[1], r[0]))
                for i, (*_, value) in enumerate(rows, 1):
                    lines.append(
                        SourceLine(
                            text=_normalize_text(value),
                            location=f"Page {number}, line {i}",
                            page=number,
                            ocr=used_ocr,
                        )
                    )
                for link in page.get_links():
                    uri = link.get("uri", "")
                    if uri.startswith(("https://", "http://")) and len(uri) <= 1024:
                        lines.append(
                            SourceLine(text=uri, location=f"Page {number}, hyperlink", page=number)
                        )
                if len(lines) > 8000 or sum(len(x.text) for x in lines) > 250000:
                    raise ResumeParseError("Text budget exceeded", code="document_limit")
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(
            "The PDF file could not be read.", code="malformed_document"
        ) from exc
    return lines, warnings


def _extract_docx(content: bytes) -> tuple[list[SourceLine], list[str]]:
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:
        raise ResumeParseError(
            "DOCX parsing dependency is missing. Install the project dependencies.",
            code="dependency_missing",
        ) from exc

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 512
                or sum(e.file_size for e in entries) > 24_000_000
                or len(set(archive.namelist())) != len(entries)
                or any(
                    e.flag_bits & 1
                    or e.file_size > 8_000_000
                    or e.file_size > max(1, e.compress_size) * 200
                    for e in entries
                )
            ):
                raise ValueError("Unsafe archive")
        document = Document(io.BytesIO(content))
        lines = []
        seen = set()

        def visit(container, prefix="", depth=0):
            if depth > 6:
                raise ValueError("Nested table limit")
            for idx, block in enumerate(container.iter_inner_content(), 1):
                if isinstance(block, Paragraph):
                    location = f"{prefix}Paragraph {idx}"
                    for part in block.text.splitlines():
                        if part.strip():
                            lines.append(SourceLine(text=_normalize_text(part), location=location))
                    for link in block.hyperlinks:
                        if (
                            link.url.startswith(("https://", "http://"))
                            and link.url not in block.text
                        ):
                            lines.append(
                                SourceLine(text=link.url, location=location + " hyperlink")
                            )
                elif isinstance(block, Table):
                    for r, row in enumerate(block.rows, 1):
                        for c, cell in enumerate(row.cells, 1):
                            if cell._tc in seen:
                                continue
                            seen.add(cell._tc)
                            visit(cell, f"{prefix}Table {idx}, row {r}, cell {c}, ", depth + 1)
                if len(lines) > 8000:
                    raise ValueError("Too many paragraphs")

        visit(document)
    except Exception as exc:
        raise ResumeParseError(
            "The DOCX file could not be read.", code="malformed_document"
        ) from exc
    return lines, []


def _clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[\t\u00a0 ]+", " ", line).strip() for line in text.split("\n")]
    cleaned: list[str] = []
    previous_blank = False
    for line in lines:
        blank = not line
        if blank and previous_blank:
            continue
        cleaned.append(line)
        previous_blank = blank
    return "\n".join(cleaned).strip()


def _normalize_text(text: str) -> str:
    """Normalize spacing while retaining line breaks used to mark headings."""
    lines = [re.sub(r"[\t\u00a0 ]+", " ", line).strip() for line in text.splitlines()]
    normalized: list[str] = []
    previous_blank = False
    for line in lines:
        blank = not line
        if blank and previous_blank:
            continue
        normalized.append(line)
        previous_blank = blank
    return "\n".join(normalized).strip()


def _canonical_heading(line: str) -> str | None:
    candidate = re.sub(r"^[\s•*#\-]+|[\s:]+$", "", line).casefold()
    candidate = re.sub(r"\s+", " ", candidate)
    if len(candidate) > 55 or len(candidate.split()) > 6:
        return None
    return _ALIAS_TO_SECTION.get(candidate)


def _identify_sections(text: str) -> dict[str, str]:
    sections: OrderedDict[str, list[str]] = OrderedDict()
    active_section = "header"
    sections[active_section] = []
    lines = _normalize_text(text).splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        heading = _canonical_heading(line)
        consumed_lines = 1

        # PDF extraction can wrap a multiword heading across adjacent lines.
        # Join only short, adjacent lines and only when the result exactly
        # matches a known alias, so prose is not promoted to a section heading.
        if heading is None and line.strip():
            for end in range(index + 2, min(index + 4, len(lines) + 1)):
                candidate_lines = lines[index:end]
                if any(not part.strip() or len(part.strip()) > 55 for part in candidate_lines):
                    break
                combined_heading = _canonical_heading(" ".join(candidate_lines))
                if combined_heading:
                    heading = combined_heading
                    consumed_lines = len(candidate_lines)
                    break

        if heading:
            active_section = heading
            sections.setdefault(active_section, [])
        else:
            sections[active_section].append(line)
        index += consumed_lines

    return {
        name: "\n".join(lines).strip()
        for name, lines in sections.items()
        if "\n".join(lines).strip()
    }
