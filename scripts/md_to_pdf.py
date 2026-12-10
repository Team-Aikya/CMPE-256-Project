"""Turn a Markdown file into a clean PDF.   python scripts/md_to_pdf.py in.md out.pdf [--title T] [--footer F]
Supports: # / ## / ### headings, paragraphs, bullet and numbered lists, tables, fenced code, block quotes, images
(`![caption](relative/path.png)`), **bold**, *italic*, `code` and [links](url). Needs reportlab (pip install reportlab).
Used for docs/paper/AquaWatch_Paper.pdf and docs/presentation_script.pdf.
"""
from __future__ import annotations

import argparse
import os
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (HRFlowable, Image, KeepTogether, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

INK, MUTED, ACC = colors.HexColor("#1b2a3a"), colors.HexColor("#5b6b7b"), colors.HexColor("#1f6f8b")
H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=INK, spaceAfter=6)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=ACC, spaceBefore=14, spaceAfter=4)
H3 = ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=INK, spaceBefore=9, spaceAfter=3)
BODY = ParagraphStyle("b", fontName="Helvetica", fontSize=10.3, leading=14.6, textColor=INK, spaceAfter=6)
QUOTE = ParagraphStyle("q", parent=BODY, leftIndent=12, textColor=MUTED, fontName="Helvetica-Oblique")
CUE = ParagraphStyle("cue", parent=BODY, fontName="Helvetica-Oblique", fontSize=9.2, leading=12.5, textColor=MUTED, spaceAfter=3)
LI = ParagraphStyle("li", parent=BODY, leftIndent=16, bulletIndent=3, spaceAfter=2.5)
CAP = ParagraphStyle("cap", parent=BODY, fontSize=8.8, leading=12, textColor=MUTED, spaceAfter=9, alignment=1)
CELL = ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11.2, textColor=INK)
CELLH = ParagraphStyle("cellh", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=8, leading=10.2, textColor=INK, backColor=colors.HexColor("#f2f5f8"),
                      borderPadding=5, spaceAfter=8, leftIndent=4)


def inline(t: str) -> str:
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"`([^`]+)`", r'<font name="Courier" size="9">\1</font>', t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<link href="\2" color="#1f6f8b">\1</link>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", t)  # relative links: keep the text only
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<i>\1</i>", t)
    return t


def build(src: str, out: str, title: str, footer: str) -> None:
    base = os.path.dirname(os.path.abspath(src))
    lines = open(src, encoding="utf-8").read().split("\n")
    width = letter[0] - 1.8 * inch
    story: list = []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            story.append(Preformatted("\n".join(buf), CODE))
        elif s.startswith("# "):
            story.append(Paragraph(inline(s[2:]), H1))
        elif s.startswith("## "):
            story.append(Paragraph(inline(s[3:]), H2))
            story.append(HRFlowable(width="100%", thickness=0.5, color=ACC, spaceAfter=4))
        elif s.startswith("### "):
            story.append(Paragraph(inline(s[4:]), H3))
        elif s in ("---", "***"):
            story.append(Spacer(1, 4))
        elif re.match(r"!\[([^\]]*)\]\(([^)]+)\)", s):
            cap, path = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", s).groups()
            p = os.path.join(base, path)
            if os.path.isfile(p):
                from reportlab.lib.utils import ImageReader
                iw, ih = ImageReader(p).getSize()
                w = min(width, 6.4 * inch)
                story.append(KeepTogether([Image(p, width=w, height=w * ih / iw), Paragraph(inline(cap), CAP)]))
            else:
                story.append(Paragraph(f"[missing figure: {inline(path)}]", CUE))
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            n = max(len(r) for r in rows)
            rows = [r + [""] * (n - len(r)) for r in rows]
            lens = [max(len(re.sub(r"[`*]", "", r[c])) for r in rows) for c in range(n)]
            wts = [min(max(l, 6), 60) for l in lens]
            cw = [width * w / sum(wts) for w in wts]
            data = [[Paragraph(inline(c), CELLH if r == 0 else CELL) for c in row] for r, row in enumerate(rows)]
            t = Table(data, colWidths=cw, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), ACC),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef4f7")]),
                                   ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d6df")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            story += [t, Spacer(1, 8)]
            continue
        elif re.match(r"^(\s*)([-*]|\d+\.) ", ln):
            m = re.match(r"^(\s*)([-*]|\d+\.) (.*)", ln)
            ind = len(m.group(1)) // 2
            style = ParagraphStyle("li2", parent=LI, leftIndent=16 + 14 * ind, bulletIndent=3 + 14 * ind)
            bullet = "•" if m.group(2) in "-*" else m.group(2)
            text = m.group(3)
            while i + 1 < len(lines) and lines[i + 1].startswith("  ") and not re.match(r"^\s*([-*]|\d+\.) ", lines[i + 1]) and lines[i + 1].strip():
                i += 1
                text += " " + lines[i].strip()
            story.append(Paragraph(inline(text), style, bulletText=bullet))
        elif s.startswith(">"):
            story.append(Paragraph(inline(s.lstrip("> ")), QUOTE))
        elif s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            story.append(Paragraph(inline(s), CUE))
        else:
            buf = [s]
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(#|\||>|```|!\[|\s*([-*]|\d+\.) |---)", lines[i + 1]):
                i += 1
                buf.append(lines[i].strip())
            story.append(Paragraph(inline(" ".join(buf)), BODY))
        i += 1

    def page(c, d):
        c.saveState()
        c.setFont("Helvetica", 8.5)
        c.setFillColor(MUTED)
        c.drawString(0.9 * inch, 0.55 * inch, footer)
        c.drawRightString(letter[0] - 0.9 * inch, 0.55 * inch, f"Page {d.page}")
        c.restoreState()

    SimpleDocTemplate(out, pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch, topMargin=0.8 * inch,
                      bottomMargin=0.9 * inch, title=title, author="Team Aikya").build(story, onFirstPage=page, onLaterPages=page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--title", default="AquaWatch")
    ap.add_argument("--footer", default="AquaWatch - Team Aikya")
    a = ap.parse_args()
    build(a.src, a.out, a.title, a.footer)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
