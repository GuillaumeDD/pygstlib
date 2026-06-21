# Backlog

Improvement backlog from the BMAD-style code review of 2026-06-10
(personas: Architect, Dev, QA, PM/PO). One story per file; statuses are
updated as stories land.

| Story | Title | Findings | Status |
|---|---|---|---|
| [001](story-001-fail-fast-guards.md) | Fail-fast guards on mutation and type misuse | A1, A2, D1 | Done |
| [002](story-002-regression-and-property-tests.md) | Regression and property tests | Q1, Q2 | Done |
| [003](story-003-api-polish.md) | API polish before first release | D3, D4, D5 | Done |
| [004](story-004-ci-lint-smoke.md) | CI, lint and benchmark smoke test | P1, P2, Q3, Q4 | Done |
| [005](story-005-document-caveats.md) | Document caveats and limitations | A3, A4 | Done |
| [006](story-006-mcs-index-optimization.md) | Linear-time behavior on degenerate inputs | A3 | Done |
| [007](story-007-deferred.md) | Deferred items | D2, P4 | Deferred |
| [008](story-008-release-v0.1.0.md) | Release v0.1.0 (GitHub + PyPI) | P1, P3 | Todo |

## Finding index (from the review)

- **A1** (high): lazy generators silently yield wrong results when the
  tree is mutated during iteration.
- **A2** (medium): `CommonSubsequences` raises a bare `IndexError` when
  used after `clear()`.
- **A3** (medium): `multiple_common_subsequence()` index build is
  O(n·depth) — superlinear on degenerate inputs such as `"a"*n`.
- **A4** (low): no thread-safety statement (queries mutate lazy state).
- **A5** (low): `clear()` keeps stale preprocessing arrays alive.
- **D1** (medium): mixed sequence types are accepted on `add()` and
  fail far away, inside `_concat`.
- **D2** (medium): `add()` is a ~300-line method with stateful closures.
- **D3** (low): API inconsistencies — `size()` vs `__len__`, `nb()`
  naming.
- **D4** (low): no `__repr__` on the public classes.
- **D5** (low): `__version__` duplicated with `pyproject.toml`.
- **Q1** (medium): confirmed failure modes (A1, A2, D1) have no tests.
- **Q2** (medium): no property test that incremental builds equal fresh
  builds.
- **Q3** (low): benchmarks have no smoke test.
- **Q4** (low): no coverage measurement.
- **P1** (medium): no CI; Python 3.9 support claimed but untested.
- **P2** (low): no lint/format tooling.
- **P3** (low): PyPI metadata gaps (homepage URL, classifiers).
- **P4** (low): no generated documentation site (deferred until remote
  exists).
