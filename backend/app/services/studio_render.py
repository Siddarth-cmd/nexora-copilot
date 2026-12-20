"""In-memory A4 renderers consume the same ordered plain-text paragraphs."""

import re
from html import escape
from io import BytesIO

import pymupdf
from docx import Document
from docx.shared import Mm, Pt, RGBColor

styles = {
    "Classic": ("serif", "Georgia", "202735"),
    "Modern Professional": ("sans-serif", "Calibri", "115C69"),
    "Student and Technical": ("sans-serif", "Arial", "24498B"),
}


def paragraphs(content):
    last = ""
    for b in content["blocks"]:
        if not b["visible"]:
            continue
        if b["section"] and b["section"] != last:
            last = b["section"]
            yield "h2", last.upper() if content["template"] != "Modern Professional" else last
        key = b["key"]
        tag = (
            "h1"
            if key == "name"
            else "small"
            if key == "contact"
            else "strong"
            if b["section"] in {"Projects", "Experience"} and "." not in key
            else "p"
        )
        value = b["text"]
        if ".bullet" in key:
            value = "\u2022 " + value
        yield tag, value


def render(content, fmt):
    font, office, color = styles[content["template"]]
    size = content["size"]
    output = BytesIO()
    if fmt == "docx":
        doc = Document()
        sec = doc.sections[0]
        sec.page_width = Mm(210)
        sec.page_height = Mm(297)
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Mm(20)
        for tag, value in paragraphs(content):
            p = doc.add_paragraph(style={"h1": "Title", "h2": "Heading 1"}.get(tag, "Normal"))
            p.paragraph_format.keep_with_next = tag in {"h1", "h2", "strong"}
            p.paragraph_format.keep_together = len(value) <= 1200
            p.paragraph_format.widow_control = True
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.16
            run = p.add_run(value)
            run.font.name = office
            run.font.size = Pt({"h1": 22, "h2": size + 2, "small": 10}.get(tag, size))
            run.bold = tag in {"h1", "h2", "strong"}
            run.font.color.rgb = RGBColor.from_string(color if tag in {"h1", "h2"} else "202735")
        doc.save(output)
        return output.getvalue()
    css = f"""body{{font-family:{font};font-size:{size}pt;color:#202735;line-height:1.35;margin:0}}
    h1,h2{{color:#{color};page-break-after:avoid}} h1{{font-size:22pt;margin:0 0 6pt}}
    h2{{font-size:{size + 2}pt;margin:14pt 0 5pt;border-bottom:0.6pt solid #{color}}}
    p{{margin:0 0 6pt}} .strong{{font-weight:bold;page-break-after:avoid}} .small{{font-size:10pt}}"""
    html = []
    for tag, value in paragraphs(content):
        if re.search(r"\S{64}", value):
            raise ValueError("Shorten long unbroken text before PDF export.")
        markup = tag if tag in ("h1", "h2") else "p"
        html.append(f'<{markup} class="{tag}">{escape(value)}</{markup}>')
    story = pymupdf.Story(html="".join(html), user_css=css)
    writer = pymupdf.DocumentWriter(output)
    page = pymupdf.paper_rect("a4")
    area = page + (56, 56, -56, -56)
    for _ in range(30):
        device = writer.begin_page(page)
        more, _ = story.place(area)
        story.draw(device)
        writer.end_page()
        if not more:
            break
    else:
        raise ValueError("Document exceeds page limit")
    writer.close()
    return output.getvalue()
