# Story 003 — API polish before first release

- **Status:** Todo
- **Findings:** D3 (low), D4 (low), D5 (low)

## Context

Pre-release is the only cheap moment for breaking API changes. Current
inconsistencies: `size()` duplicates `__len__`; `nb()` is a
Scala/French-ism; no `__repr__` on public classes; `__version__` is
maintained by hand in two places.

## Decisions

- `size()` is removed; use `len(tree)`.
- `CommonSubsequences.nb()` becomes `count()`; `nb` stays as a thin
  alias for gstlib familiarity.
- `n_suffixes()` stays a method (minimal churn; it is a computed
  count, and changing it would invalidate benchmarks and the executed
  notebook).

## Acceptance criteria

- [ ] `size()` removed, `count()` added with `nb` alias.
- [ ] Informative `__repr__` on `GeneralizedSuffixTree`, `SuffixTree`
      and `CommonSubsequences`.
- [ ] `__version__` read from package metadata (single source:
      `pyproject.toml`).
- [ ] Tests and docs updated accordingly.
