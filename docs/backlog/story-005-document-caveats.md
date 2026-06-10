# Story 005 — Document caveats and limitations

- **Status:** Done
- **Findings:** A3 (doc part), A4 (low), plus D1 contract
- **Depends on:** 001, 003, 006

## Context

Behavioral limits that exist by design must be stated rather than
discovered: thread safety, result invalidation on mutation, the single
sequence type rule, and the inherent output-size cost of materializing
all common subsequences on degenerate inputs.

## Acceptance criteria

- [x] README gains a "Caveats" section covering: not thread-safe (lazy
      preprocessing mutates state on queries), results/iterators are
      invalidated by mutation, one sequence type per tree, output-size
      cost of `multiple_common_subsequence` on degenerate inputs.
- [x] Module docstring updated consistently.
- [x] CHANGELOG "Unreleased" section lists every change from stories
      001–006.
