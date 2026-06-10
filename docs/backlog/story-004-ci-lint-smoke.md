# Story 004 — CI, lint and benchmark smoke test

- **Status:** Todo
- **Findings:** P1 (medium), P2 (low), Q3 (low), Q4 (low)

## Context

No CI exists (the GitHub remote does not exist yet, but the workflow
can be committed now); Python 3.9 support is claimed in the metadata
but has never been executed; benchmarks have no test coverage at all;
no lint tooling is configured.

## Acceptance criteria

- [ ] GitHub Actions workflow running pytest on Python 3.9–3.13 (uv
      based) plus a ruff lint job.
- [ ] Python 3.9 compatibility verified locally at least once.
- [ ] `ruff check` configured in `pyproject.toml` and passing.
- [ ] A fast smoke test exercises `benchmarks/linearity.py` (smallest
      input file) as part of the regular test run.
- [ ] Coverage measured in CI (`pytest-cov`).
