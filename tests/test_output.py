"""Checks on the rendered PDF and web page."""
import os
from pathlib import Path

import pdfplumber
import pypdfium2
import pytest
import requests
from conftest import FAKE_PHONE, ROOT, squash
from PIL import Image, ImageChops

import build

EXPECTED_PAGES = 2
BASELINE_DIR = ROOT / "tests" / "baseline"
DIFF_DIR = ROOT / "tests" / "output"
# Share of pixels allowed to differ before the visual test fails.
MAX_DIFF_RATIO = 0.001


# ------------------------------------------------------------------ PDF basics

def test_pdf_page_count(public_pdf):
    with pdfplumber.open(public_pdf) as pdf:
        assert len(pdf.pages) == EXPECTED_PAGES


def test_pdf_metadata(public_pdf, cv):
    with pdfplumber.open(public_pdf) as pdf:
        assert pdf.metadata.get("Author") == cv["header"]["name"]


def test_build_is_reproducible(cv, public_pdf, tmp_path):
    again = build.build_pdf(cv, tmp_path / "again.pdf", phone=None)
    assert again.read_bytes() == public_pdf.read_bytes(), "same input should give byte-identical PDF"


# ------------------------------------------------------------------ text extraction (ATS view)

def test_every_piece_of_content_is_extractable(cv, pdf_text):
    """What an applicant-tracking system parses must match the source, word for word."""
    flat = squash(pdf_text)
    texts = [cv["header"]["name"], cv["header"]["email"], cv["profile"]]
    texts += [s["text"] for s in cv["skills"]]
    texts += [j["company"] for j in cv["experience"]]
    texts += [b for j in cv["experience"] for b in j["bullets"]]
    texts += [i["text"] for sec in cv["sections"] for i in sec["items"]]
    missing = [t[:60] for t in texts if squash(t) not in flat]
    assert not missing, f"not found in extracted PDF text: {missing}"


def test_dates_are_rendered(cv, pdf_text):
    for job in cv["experience"]:
        assert squash(build.format_period(job["start"], job["end"])) in squash(pdf_text)


# ------------------------------------------------------------------ privacy

def test_public_pdf_has_no_phone(pdf_text):
    assert squash(FAKE_PHONE) not in squash(pdf_text)


def test_phone_is_injected_when_given(phone_pdf):
    with pdfplumber.open(phone_pdf) as pdf:
        assert FAKE_PHONE in pdf.pages[0].extract_text()


def test_site_never_contains_phone(cv, tmp_path, monkeypatch):
    monkeypatch.setenv("CV_PHONE", FAKE_PHONE)
    index = build.build_site(cv, tmp_path)
    assert FAKE_PHONE not in index.read_text(encoding="utf-8")


# ------------------------------------------------------------------ web page

def test_site_contains_all_bullets(cv, site):
    page = site.read_text(encoding="utf-8")
    import html
    for job in cv["experience"]:
        for b in job["bullets"]:
            assert html.escape(b) in page, f"missing on site: {b[:60]}"


def test_site_ships_pdf(site):
    assert (site.parent / build.PDF_NAME).exists()


# ------------------------------------------------------------------ links

def links(cv):
    urls = [cv["header"]["linkedin"]]
    if cv["header"].get("source"):
        urls.append(cv["header"]["source"])
    return urls


def test_pdf_has_clickable_links(public_pdf, cv):
    with pdfplumber.open(public_pdf) as pdf:
        uris = {h.get("uri") for page in pdf.pages for h in page.hyperlinks}
    assert f"mailto:{cv['header']['email']}" in uris
    for url in links(cv):
        assert url in uris, f"{url} is not clickable in the PDF"


@pytest.mark.network
@pytest.mark.parametrize("url", links(build.load_cv()))
def test_links_resolve(url):
    r = requests.get(url, timeout=15, allow_redirects=True, headers={"User-Agent": "cv-link-check"})
    # LinkedIn blocks automated clients (999, or 403/429 from data-centre IPs such as CI runners), so for it
    # we can only verify that the server answered; a missing profile would still be a 404.
    bot_blocked = "linkedin.com" in url and r.status_code in (403, 429, 999)
    assert r.status_code < 400 or bot_blocked, f"{url}: HTTP {r.status_code}"


# ------------------------------------------------------------------ visual regression

def render_pages(pdf_path: Path) -> list[Image.Image]:
    doc = pypdfium2.PdfDocument(str(pdf_path))
    return [page.render(scale=1).to_pil().convert("RGB") for page in doc]


def test_visual_regression(public_pdf):
    """Compare each page with an approved baseline. Refresh with: UPDATE_BASELINE=1 pytest"""
    pages = render_pages(public_pdf)
    if os.environ.get("UPDATE_BASELINE"):
        BASELINE_DIR.mkdir(parents=True, exist_ok=True)
        for old in BASELINE_DIR.glob("page-*.png"):
            old.unlink()
        for n, img in enumerate(pages, 1):
            img.save(BASELINE_DIR / f"page-{n}.png")
        pytest.skip("baseline updated")

    baselines = sorted(BASELINE_DIR.glob("page-*.png"))
    assert baselines, "no baseline yet: run UPDATE_BASELINE=1 pytest"
    assert len(baselines) == len(pages), f"page count changed: baseline {len(baselines)}, now {len(pages)}"

    failures = []
    for n, (img, base_path) in enumerate(zip(pages, baselines), 1):
        base = Image.open(base_path).convert("RGB")
        if base.size != img.size:
            failures.append(f"page {n}: size {img.size} != baseline {base.size}")
            continue
        diff = ImageChops.difference(img, base).convert("L").point(lambda v: 255 if v > 32 else 0)
        ratio = sum(diff.histogram()[255:]) / (img.width * img.height)
        if ratio > MAX_DIFF_RATIO:
            DIFF_DIR.mkdir(parents=True, exist_ok=True)
            img.save(DIFF_DIR / f"page-{n}-actual.png")
            diff.save(DIFF_DIR / f"page-{n}-diff.png")
            failures.append(f"page {n}: {ratio:.3%} of pixels differ (see tests/output/)")
    assert not failures, "; ".join(failures)
