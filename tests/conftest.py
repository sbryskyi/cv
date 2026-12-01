import re
import sys
from pathlib import Path

import pdfplumber
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build

FAKE_PHONE = "+46 70 000 00 00"


def squash(text: str) -> str:
    """Remove all whitespace so wrapped lines compare equal to the source text."""
    return re.sub(r"\s+", "", text)


@pytest.fixture(scope="session")
def cv() -> dict:
    return build.load_cv()


@pytest.fixture(scope="session")
def public_pdf(cv, tmp_path_factory) -> Path:
    return build.build_pdf(cv, tmp_path_factory.mktemp("pdf") / build.PDF_NAME, phone=None)


@pytest.fixture(scope="session")
def phone_pdf(cv, tmp_path_factory) -> Path:
    return build.build_pdf(cv, tmp_path_factory.mktemp("pdf_phone") / build.PDF_NAME, phone=FAKE_PHONE)


@pytest.fixture(scope="session")
def pdf_text(public_pdf) -> str:
    with pdfplumber.open(public_pdf) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


@pytest.fixture(scope="session")
def site(cv, public_pdf, tmp_path_factory) -> Path:
    return build.build_site(cv, tmp_path_factory.mktemp("site"), public_pdf)
