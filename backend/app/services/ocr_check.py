"""Render and recognize a synthetic line to verify local OCR readiness."""

import pymupdf

from app.ai.resume_intelligence.parser import tessdata_directory


def ready():
    tessdata = tessdata_directory()
    if not tessdata:
        return False
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "Nexora OCR ready", fontsize=24)
        try:
            layer = page.get_textpage_ocr(language="eng", dpi=150, full=True, tessdata=tessdata)
        except RuntimeError:
            return False
        return "Nexora OCR ready" in page.get_text(textpage=layer)


if __name__ == "__main__":
    supported = ready()
    print("English OCR ready" if supported else "English OCR unavailable. See OCR_IMPLEMENTATION_GUIDE.md.")
    raise SystemExit(0 if supported else 1)
