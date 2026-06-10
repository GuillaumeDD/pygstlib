# Story 004 — CI, lint and benchmark smoke test

- **Status:** Done
- **Findings:** P1 (medium), P2 (low), Q3 (low), Q4 (low)

## Context

No CI exists (the GitHub remote does not exist yet, but the workflow
can be committed now); Python 3.9 support is claimed in the metadata
but has never been executed; benchmarks have no test coverage at all;
no lint tooling is configured.

## Acceptance criteria

- [x] GitHub Actions workflow running pytest on Python 3.9–3.13 (uv
      based) plus a ruff lint job.
- [x] Python 3.9 compatibility verified locally at least once.
- [x] `ruff check` configured in `pyproject.toml` and passing.
- [x] A fast smoke test exercises `benchmarks/linearity.py` (smallest
      input file) as part of the regular test run.
- [x] Coverage measured in CI (`pytest-cov`).
