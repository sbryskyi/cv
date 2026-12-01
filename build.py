"""Build the CV from cv.yaml into a PDF and a static web page.

Usage:
    python build.py pdf  [--out dist/SergiiBryskyi_CV.pdf]
    python build.py site [--out site]
    python build.py all

The phone number is read from the CV_PHONE environment variable (or a local,
git-ignored .env file). Public builds (CI, Pages, releases) run without it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import os
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).parent
CV_FILE = ROOT / "cv.yaml"
PDF_NAME = "SergiiBryskyi_CV.pdf"


# --------------------------------------------------------------------------- data

def load_cv(path: Path = CV_FILE) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_phone() -> str | None:
    phone = os.environ.get("CV_PHONE")
    env_file = ROOT / ".env"
    if not phone and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "CV_PHONE":
                phone = value.strip().strip('"').strip("'")
    return phone or None


def parse_month(value: str) -> dt.date | None:
    """'2021-09' -> date(2021, 9, 1); 'present' -> None."""
    value = str(value)
    if value.lower() == "present":
        return None
    return dt.datetime.strptime(value, "%Y-%m").date()


def format_period(start: str, end: str) -> str:
    fmt = lambda d: d.strftime("%b %Y") if d else "Present"
    return f"{fmt(parse_month(start))} – {fmt(parse_month(end))}"


def contact_items(cv: dict, phone: str | None) -> list[tuple[str, str | None]]:
    """(display text, link or None), in display order."""
    h = cv["header"]
    items = [(h["email"], f"mailto:{h['email']}")]
    if phone:
        items.append((phone, None))
    items.append((h["linkedin"].removeprefix("https://www."), h["linkedin"]))
    items.append((h["location"], None))
    return items


# --------------------------------------------------------------------------- PDF

ACCENT, INK, MUTED, RULE = (HexColor(c) for c in ("#1F5C8B", "#1E2328", "#5B6570", "#C9D3DC"))
F, FB = "Helvetica", "Helvetica-Bold"
W = A4[0] - 36 * mm

S = {
    "name": ParagraphStyle("name", fontName=FB, fontSize=24, leading=28, textColor=INK),
    "title": ParagraphStyle("title", fontName=F, fontSize=11.5, leading=15, textColor=ACCENT),
    "contact": ParagraphStyle("contact", fontName=F, fontSize=9, leading=12, textColor=MUTED),
    "h": ParagraphStyle("h", fontName=FB, fontSize=10.5, leading=13, textColor=ACCENT,
                        spaceBefore=7, spaceAfter=2),
    "body": ParagraphStyle("body", fontName=F, fontSize=9.4, leading=13, textColor=INK),
    "role": ParagraphStyle("role", fontName=FB, fontSize=10, leading=13, textColor=INK),
    "meta": ParagraphStyle("meta", fontName=F, fontSize=9, leading=12, textColor=MUTED, alignment=2),
    "company": ParagraphStyle("company", fontName=F, fontSize=9.4, leading=12.5, textColor=MUTED),
    "label": ParagraphStyle("label", fontName=FB, fontSize=9.2, leading=12.5, textColor=INK),
    "cell": ParagraphStyle("cell", fontName=F, fontSize=9.2, leading=12.5, textColor=INK),
}
S["bullet"] = ParagraphStyle("bullet", parent=S["body"], leftIndent=11, bulletIndent=2, spaceBefore=1.2)

NO_PAD = [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
          ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
          ("VALIGN", (0, 0), (-1, -1), "BOTTOM")]


def _p(text: str, style: str) -> Paragraph:
    return Paragraph(escape(text), S[style])


def _section(title: str) -> list:
    return [_p(title.upper(), "h"),
            HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=1, spaceAfter=5)]


def _kv_table(items: list[dict]) -> Table:
    t = Table([[_p(i["label"], "label"), _p(i["text"], "cell")] for i in items],
              colWidths=[W * 0.25, W * 0.75])
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def _job(job: dict) -> KeepTogether:
    head = Table([[_p(job["title"], "role"), _p(format_period(job["start"], job["end"]), "meta")],
                  [_p(job["company"], "company"), _p(job["location"], "meta")]],
                 colWidths=[W * 0.70, W * 0.30])
    head.setStyle(TableStyle(NO_PAD))
    items = [head, Spacer(1, 1.5)]
    items += [Paragraph(escape(b), S["bullet"], bulletText="•") for b in job["bullets"]]
    items.append(Spacer(1, 5))
    return KeepTogether(items)


def build_pdf(cv: dict, out: Path, phone: str | None = None) -> Path:
    h = cv["header"]
    contact = " &nbsp;|&nbsp; ".join(
        f'<a href="{escape(link)}" color="#5B6570">{escape(text)}</a>' if link else escape(text)
        for text, link in contact_items(cv, phone))

    story = [_p(h["name"], "name"), _p(h["title"], "title"), Spacer(1, 3),
             Paragraph(contact, S["contact"]), Spacer(1, 4)]
    story += _section("Profile") + [_p(cv["profile"], "body")]
    story += _section("Core skills") + [_kv_table(cv["skills"])]
    story += _section("Experience") + [_job(j) for j in cv["experience"]]
    for sec in cv["sections"]:
        story += _section(sec["title"]) + [_kv_table(sec["items"])]

    def on_page(c, doc):
        c.saveState()
        c.setFillColor(ACCENT)
        c.rect(0, A4[1] - 5, A4[0], 5, stroke=0, fill=1)
        c.setFont(F, 8)
        c.setFillColor(MUTED)
        if h.get("source"):
            c.drawString(18 * mm, 8 * mm, f"Built and tested by CI: {h['source'].removeprefix('https://')}")
            c.linkURL(h["source"], (18 * mm, 7 * mm, 90 * mm, 11 * mm))
        if doc.page > 1:
            c.drawRightString(A4[0] - 18 * mm, 8 * mm, f"{h['name']} · page {doc.page}")
        c.restoreState()

    out.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=14 * mm, bottomMargin=13 * mm,
                          title=f"{h['name']} - CV", author=h["name"], creator="build.py",
                          invariant=1)  # invariant: deterministic output for reproducible builds
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(frames=[frame], onPage=on_page)])
    doc.build(story)
    return out


# --------------------------------------------------------------------------- HTML

CSS = """
:root{--bg:#f6f7f9;--paper:#fff;--ink:#1e2328;--muted:#5b6570;--accent:#1f5c8b;--rule:#d5dde5}
@media (prefers-color-scheme:dark){:root{--bg:#111417;--paper:#181c20;--ink:#e6e9ec;--muted:#9aa5b1;
--accent:#6fa8d6;--rule:#2b3138}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",
Roboto,Helvetica,Arial,sans-serif;-webkit-text-size-adjust:100%}
main{max-width:820px;margin:0 auto;padding:40px 16px 64px}
.paper{background:var(--paper);border-top:5px solid var(--accent);border-radius:4px;padding:40px 44px;
box-shadow:0 1px 3px rgba(0,0,0,.08)}
h1{font-size:2.3rem;line-height:1.1;margin:0}
.title{color:var(--accent);font-size:1.1rem;margin:.3rem 0 .5rem}
.contact{color:var(--muted);font-size:.9rem;display:flex;flex-wrap:wrap;gap:.25rem .9rem}
.contact a,.foot a{color:inherit}
h2{color:var(--accent);font-size:.95rem;letter-spacing:.06em;text-transform:uppercase;margin:2rem 0 .6rem;
padding-bottom:.3rem;border-bottom:1px solid var(--rule)}
dl{display:grid;grid-template-columns:12rem 1fr;gap:.35rem 1rem;margin:0}
dt{font-weight:600}dd{margin:0}
.job{margin-bottom:1.2rem}
.job header{display:flex;justify-content:space-between;flex-wrap:wrap;gap:0 1rem}
.job h3{font-size:1rem;margin:0}.when,.org{color:var(--muted);font-size:.92rem}
.job ul{margin:.35rem 0 0;padding-left:1.2rem}.job li{margin:.15rem 0}
.actions{display:flex;justify-content:flex-end;margin-bottom:12px}
.btn{background:var(--accent);color:#fff;text-decoration:none;padding:.5rem 1rem;border-radius:4px;
font-size:.9rem}
.foot{color:var(--muted);font-size:.85rem;text-align:center;margin-top:20px}
@media (max-width:640px){.paper{padding:24px 18px}h1{font-size:1.8rem}dl{grid-template-columns:1fr}
dt{margin-top:.5rem}}
@media print{body{background:#fff}.actions,.foot{display:none}.paper{box-shadow:none;padding:0}}
"""


def build_site(cv: dict, out_dir: Path, pdf: Path | None = None) -> Path:
    e = html.escape
    h = cv["header"]
    contact = "".join(f'<a href="{e(link)}">{e(text)}</a>' if link else f"<span>{e(text)}</span>"
                      for text, link in contact_items(cv, phone=None))  # never publish the phone
    kv = lambda items: "<dl>" + "".join(
        f"<dt>{e(i['label'])}</dt><dd>{e(i['text'])}</dd>" for i in items) + "</dl>"
    jobs = "".join(
        f'<article class="job"><header><h3>{e(j["title"])}</h3>'
        f'<span class="when">{e(format_period(j["start"], j["end"]))}</span></header>'
        f'<div class="org">{e(j["company"])}, {e(j["location"])}</div>'
        f'<ul>{"".join(f"<li>{e(b)}</li>" for b in j["bullets"])}</ul></article>'
        for j in cv["experience"])
    extra = "".join(f"<h2>{e(s['title'])}</h2>{kv(s['items'])}" for s in cv["sections"])
    source = (f' · Built and tested by CI: <a href="{e(h["source"])}">source</a>'
              if h.get("source") else "")

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(h['name'])} - CV</title>
<meta name="description" content="{e(h['name'])}: {e(h['title'])}">
<style>{CSS}</style></head>
<body><main>
<div class="actions"><a class="btn" href="{PDF_NAME}" download>Download PDF</a></div>
<div class="paper">
<h1>{e(h['name'])}</h1><div class="title">{e(h['title'])}</div><div class="contact">{contact}</div>
<h2>Profile</h2><p>{e(cv['profile'])}</p>
<h2>Core skills</h2>{kv(cv['skills'])}
<h2>Experience</h2>{jobs}
{extra}
</div>
<p class="foot">Generated from cv.yaml{source}</p>
</main></body></html>
"""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    if pdf:
        shutil.copy(pdf, out_dir / PDF_NAME)
    return out_dir / "index.html"


# --------------------------------------------------------------------------- CLI

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", choices=["pdf", "site", "all"])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--public", action="store_true", help="ignore CV_PHONE (for published builds)")
    args = ap.parse_args()

    cv = load_cv()
    phone = None if args.public else load_phone()
    if args.target in ("pdf", "all"):
        pdf = build_pdf(cv, args.out if args.target == "pdf" and args.out else ROOT / "dist" / PDF_NAME, phone)
        print(f"PDF:  {pdf}" + ("  (with phone)" if phone else "  (public, no phone)"))
    if args.target in ("site", "all"):
        public_pdf = build_pdf(cv, ROOT / "dist" / "public" / PDF_NAME, phone=None)
        index = build_site(cv, args.out if args.target == "site" and args.out else ROOT / "site", public_pdf)
        print(f"Site: {index}")


if __name__ == "__main__":
    main()
