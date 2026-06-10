# Story 002 — Regression and property tests

- **Status:** Done
- **Findings:** Q1 (medium), Q2 (medium)
- **Depends on:** 001, 003

## Context

The failure modes fixed by story 001 need pinning tests, and the
insertion/invalidation logic (queries interleaved with `add()`) is only
covered by one small example-based test.

## Acceptance criteria

- [x] Tests assert the `RuntimeError` on mutation-during-iteration for
      both generators and for `CommonSubsequences`.
- [x] A test asserts the `TypeError` on mixed-type insertion.
- [x] A randomized property test asserts that a tree built
      incrementally — with queries interleaved between insertions to
      force preprocessing and invalidation — is equivalent to a tree
      built in one go (same suffixes, same find results, same multiple
      common subsequences).
