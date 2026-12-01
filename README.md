# CV

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

My CV, treated like any other piece of software: one source file, a build, a test suite and a pipeline.
Every push is built and tested; `main` is published to GitHub Pages, and tagged versions (`v*`) become
releases with the public PDF attached. A release appears once its tests pass, a few minutes after the push.

```
cv.yaml ──► build.py ──► PDF + web page
                │
             pytest ──► GitHub Actions ──► Pages / Releases
```

## What gets tested

| Area | Checks |
|---|---|
| **Content** | required fields, valid and reverse-chronological dates without overlaps, only the latest job is "present", no duplicate bullets, sentence and length rules, whitespace glitches, spelling (codespell) |
| **PDF** | exact page count, metadata, byte-for-byte reproducible build, clickable links |
| **ATS view** | every word in `cv.yaml` can be extracted from the PDF as text, the way applicant-tracking systems read it |
| **Visual regression** | each page is rendered and compared with an approved baseline; diffs are uploaded from CI when it fails |
| **Privacy** | the phone number never appears in the source, the public PDF or the web page |
| **Links** | every URL resolves (network test) |

## Usage

Everything runs through [uv](https://docs.astral.sh/uv/); dependencies are locked in `uv.lock`.

```bash
uv sync                                  # create .venv from uv.lock
uv run pytest                            # full suite; add -m "not network" to skip link checks
uv run build.py pdf                      # dist/SergiiBryskyi_CV.pdf
uv run build.py site                     # site/index.html + public PDF
UPDATE_BASELINE=1 uv run pytest -k visual   # approve an intentional layout change
uvx pre-commit install                   # optional: run lint + offline tests on every commit
```

### Phone number

The phone number is not in this repository. Local builds read it from `CV_PHONE` or a git-ignored `.env`
file (see `.env.example`). CI, Pages and releases always build the public version without it.

## Editing

Change `cv.yaml`, run `uv run pytest`. If the layout changed on purpose, approve the new baseline (see above)
and commit the new images in `tests/baseline/`.
