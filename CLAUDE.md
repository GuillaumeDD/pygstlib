# pygstlib

Python port of the Scala gstlib. The reference implementation lives at
https://github.com/GuillaumeDD/gstlib — when behavior is in doubt,
check it; but known divergences are intentional (see
docs/backlog/story-006: the Scala root-walk is quadratic on degenerate
inputs, the Python port is not).

## Commands

- Tests: `uv run pytest` (includes doctests via --doctest-modules)
- Lint: `uvx ruff check .`
- Linearity benchmarks: `uv run python benchmarks/linearity.py [--tokens] [--all]`
- Notebook uses the registered `pygstlib` Jupyter kernel (see README);
  re-execute it with nbconvert if its code cells change.

## Invariants (check after touching src/pygstlib/gst.py)

- Run the full suite; tests/test_randomized.py (naive-reference
  cross-checks) is the main safety net — extend it for new behavior.
- After performance-relevant changes, check linearity: benchmarks
  log-log slope ≈ 1, and a degenerate build (`"a" * n`) must scale ~x2
  per input doubling.
- Internal edge labels are 1-based inclusive, END = -1 means open edge,
  terminal symbols compare by identity; the public API is 0-based.
- add()/clear() bump _version; iterators and results fail fast on
  mutation. Don't weaken these guards.
- Python >= 3.9: keep `from __future__ import annotations` everywhere.

## Process

- Improvement work is tracked in docs/backlog/ (one story per file);
  flip the story status and the README table in the same commit as the
  fix; one commit per story.
- Released as v0.1.0 (story 008, 2026-06-21): public repo at
  github.com/GuillaumeDD/pygstlib, on PyPI. CI runs there now; story 007
  P4 (docs site) is unblocked. Release mechanics in `## Releasing` below.

## Releasing

- Tag-driven trusted publishing (`.github/workflows/release.yml`). To cut
  vX.Y.Z: bump `version` in pyproject.toml, fold CHANGELOG `[Unreleased]`
  into `[X.Y.Z] - <date>`, commit, then `git tag -a vX.Y.Z` and push the
  tag. The workflow guards tag == pyproject version (via `uv version
  --short`), builds, publishes, and cuts the GitHub Release from the
  matching CHANGELOG section.
- PyPI trusted publisher is already configured (project `pygstlib`,
  environment `pypi`, workflow `release.yml`) — no token, no manual step
  for subsequent releases.
- Keep an empty `## [Unreleased]` at the top of CHANGELOG (Keep a
  Changelog); the release-notes extraction keys on the version header.
- Gotcha: under `setup-uv`, `uv pip install` fails with no venv — CI uses
  `uv sync --extra dev`. sdist contents are controlled by MANIFEST.in.
