"""Build the beginner guide using ReportLab (document tooling only)."""
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Preformatted

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "pdf"
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="GuideBody", fontName="Helvetica", fontSize=11,
                         leading=16, spaceAfter=12, textColor=colors.HexColor("#263548")))
styles.add(ParagraphStyle(name="GuideTitle", fontName="Helvetica-Bold", fontSize=25,
                         leading=31, spaceAfter=20, textColor=colors.HexColor("#143d50")))
styles.add(ParagraphStyle(name="GuideCode", fontName="Courier", fontSize=9.5,
                         leading=13, textColor=colors.HexColor("#182b3c"), backColor=colors.HexColor("#eef3f5"),
                         borderPadding=10, spaceBefore=6, spaceAfter=18))


def footer(canvas, doc):
    width, height = A4
    canvas.setStrokeColor(colors.HexColor("#c6d6dc"))
    canvas.line(48, height - 43, width - 48, height - 43)
    canvas.setFillColor(colors.HexColor("#51717e"))
    canvas.setFont("Helvetica", 9)
    canvas.drawString(48, height - 32, "LLM GATEWAY / BEGINNER'S COMPANION")
    canvas.drawString(48, 30, "Read slowly. Predict a result. Try it. Explain it.")
    canvas.drawRightString(width - 48, 30, str(doc.page))


def build():
    name = sys.argv[1] if len(sys.argv) > 1 else "llm-gateway-beginner-guide"
    text = (OUT / f"{name}.md").read_text(encoding="utf-8")
    story = []
    sections = text.split("\n## ")[1:]
    for index, section in enumerate(sections):
        if index:
            story.append(PageBreak())
        heading, body = section.split("\n", 1)
        story.append(Paragraph(escape(heading), styles["GuideTitle"]))
        inside_code = False
        code = []
        paragraph = []
        def flush():
            if paragraph:
                story.append(Paragraph(escape(" ".join(paragraph)), styles["GuideBody"]))
                paragraph.clear()
        for line in body.splitlines():
            if line.startswith("```"):
                flush()
                if inside_code:
                    story.append(Preformatted("\n".join(code), styles["GuideCode"]))
                    code = []
                inside_code = not inside_code
            elif inside_code:
                code.append(line)
            elif not line.strip():
                flush()
            elif line.startswith("- ") or (line[:1].isdigit() and ". " in line[:4]):
                flush()
                story.append(Paragraph(escape(line), styles["GuideBody"]))
            else:
                paragraph.append(line)
        flush()
    doc = SimpleDocTemplate(str(OUT / f"{name}.pdf"), pagesize=A4,
                            rightMargin=48, leftMargin=48, topMargin=65, bottomMargin=54,
                            title=text.splitlines()[0].lstrip("# "),
                            author="LLM Gateway Learning Project")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(OUT / f"{name}.pdf")


if __name__ == "__main__":
    build()
