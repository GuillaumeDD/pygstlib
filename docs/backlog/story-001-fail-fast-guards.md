# Story 001 — Fail-fast guards on mutation and type misuse

- **Status:** Done
- **Findings:** A1 (high), A2 (medium), D1 (medium)

## Context

Three verified misbehaviors where the library trusts its caller too
much and fails late, silently, or with an unhelpful error:

1. iterating `suffixes()` / `bulk_multiple_common_subsequence()` across
   an `add()` silently yields results from the mutated tree;
2. a `CommonSubsequences` used after `clear()` raises a bare
   `IndexError`;
3. inserting sequences of different types (`str` then `list`) is
   accepted and explodes later inside `_concat`.

## Acceptance criteria

- [x] The tree maintains a modification counter bumped by every
      effective `add()` and by `clear()`.
- [x] `suffixes()` and `bulk_multiple_common_subsequence()` raise
      `RuntimeError` when the tree is modified during iteration.
- [x] `CommonSubsequences.subsequences()` (and thus iteration) raises
      `RuntimeError` when the tree was modified after the result was
      created.
- [x] `add()` raises `TypeError` when the sequence type differs from
      the type of previously inserted sequences.
- [x] Existing tests still pass.
