# Story 006 — Linear-time behavior on degenerate inputs

- **Status:** Done
- **Findings:** A3 (medium)
- **Depends on:** 001 (version guard makes lazy materialization safe)

## Context

The review measured ≈ n^1.8 behavior on `"a"*n` inputs and attributed
it to the per-node `_path_parts` walk in
`multiple_common_subsequence()`. Profiling during implementation showed
that hypothesis was incomplete: the dominant cost was in **`add()`**
itself — the `v is root` fallback of `find_node_to_extend` walked
S[j..i] from the root item by item (O(i) per phase, O(n²) on `"a"*n`).
The Scala original has the same behavior (`findPathEndContaining`).

## Changes

1. **Root-walk skip/count** — S[j..i] is guaranteed to be in the tree
   when the root fallback runs, so the naive walk is replaced by the
   skip/count walk (`_walk_down`), restoring amortized linearity.
2. **Index build single pass** — `multiple_common_subsequence()` now
   computes path lengths in one preorder pass instead of walking the
   parent chain per node, and `CommonSubsequences` stores
   `(length, node)` pairs, materializing labels lazily (guarded by the
   story-001 version check). Memory win as well.

## Measurements (`"a"*n` × 2, build + MCS index)

| n | before | after |
|---|---|---|
| 500 | 0.047 s | 0.005 s |
| 1000 | 0.164 s (×3.5) | 0.010 s (×2.0) |
| 2000 | 0.613 s (×3.7) | 0.021 s (×2.0) |
| 4000 | — | 0.041 s (×2.0) |
| 8000 | — | 0.082 s (×2.0) |

Real-text benchmark unchanged (~143 KB/s on the 197 KB file,
r² = 0.999).

## Acceptance criteria

- [x] Index build does a single O(n) pass (no per-node parent walk);
      `CommonSubsequences` stores `(length, node)` and materializes
      labels lazily, guarded by the story-001 version check.
- [x] Observable behavior unchanged: same subsequences, same order
      (longest first), same `count`/`longest`/`occurrences` (126 tests
      pass).
- [x] Measured superlinearity on `"a"*n` eliminated (×2.0 per input
      doubling, was ×3.5–3.9).
