"""Checks on cv.yaml itself: structure, dates, wording hygiene, spelling."""
import datetime as dt
import itertools
import re
from collections import Counter

import pytest
from codespell_lib import main as codespell
from conftest import ROOT

import build

MAX_BULLET_CHARS = 340


def all_bullets(cv):
    return [(job["company"], b) for job in cv["experience"] for b in job["bullets"]]


def test_header_has_required_fields(cv):
    for field in ("name", "title", "email", "linkedin", "location"):
        assert cv["header"].get(field), f"header.{field} is missing"


def test_phone_is_not_stored_in_source():
    text = (ROOT / "cv.yaml").read_text(encoding="utf-8")
    assert not re.search(r"\+?\d[\d\s-]{8,}\d", text.split("experience:")[0]), \
        "Looks like a phone number in cv.yaml; inject it via CV_PHONE instead"


@pytest.mark.parametrize("field", ["title", "company", "location", "start", "end", "bullets"])
def test_every_job_has(cv, field):
    for job in cv["experience"]:
        assert job.get(field), f"{job.get('company', '?')}: missing {field}"


def test_dates_are_valid_and_ordered(cv):
    today = dt.date.today()
    for job in cv["experience"]:
        start, end = build.parse_month(job["start"]), build.parse_month(job["end"])
        assert start <= today, f"{job['company']}: start date in the future"
        if end:
            assert start <= end, f"{job['company']}: ends before it starts"


def test_only_latest_job_is_current(cv):
    current = [j["company"] for j in cv["experience"] if str(j["end"]).lower() == "present"]
    assert current == [cv["experience"][0]["company"]], f"'present' should only be on the latest job: {current}"


def test_jobs_are_reverse_chronological_without_overlap(cv):
    jobs = cv["experience"]
    for newer, older in itertools.pairwise(jobs):
        older_end = build.parse_month(older["end"])
        assert build.parse_month(newer["start"]) >= older_end, \
            f"{older['company']} (ends {older['end']}) overlaps {newer['company']} (starts {newer['start']})"


def test_bullets_are_unique(cv):
    dupes = [b for b, n in Counter(b for _, b in all_bullets(cv)).items() if n > 1]
    assert not dupes, f"duplicate bullets: {dupes}"


def test_bullets_are_full_sentences_of_sane_length(cv):
    for company, b in all_bullets(cv):
        assert b[0].isupper(), f"{company}: bullet should start with a capital: {b[:40]}"
        assert b.endswith("."), f"{company}: bullet should end with a full stop: {b[-40:]}"
        assert len(b) <= MAX_BULLET_CHARS, f"{company}: bullet is {len(b)} chars (max {MAX_BULLET_CHARS})"


def test_no_whitespace_glitches(cv):
    texts = [cv["profile"]] + [b for _, b in all_bullets(cv)]
    texts += [s["text"] for s in cv["skills"]]
    texts += [i["text"] for sec in cv["sections"] for i in sec["items"]]
    for t in texts:
        assert "  " not in t, f"double space in: {t[:60]}"
        assert t == t.strip(), f"leading/trailing whitespace in: {t[:60]}"
        assert not re.search(r"\s[,.;:]", t), f"space before punctuation in: {t[:60]}"


def test_spelling():
    files = [str(ROOT / f) for f in ("cv.yaml", "build.py", "README.md")]
    assert codespell("--toml", str(ROOT / "pyproject.toml"), *files) == 0, "codespell found misspellings (see output above)"
