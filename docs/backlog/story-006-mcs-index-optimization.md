# Story 006 — Linear-time MCS index build

- **Status:** Todo
- **Findings:** A3 (medium)
- **Depends on:** 001 (version guard makes lazy materialization safe)

## Context

`multiple_common_subsequence()` walks the parent chain
(`_path_parts`) for every qualifying node, making the index build
O(n·depth) — measured ≈ n^1.8 on `"a"*n` inputs. Path lengths can be
computed in one preorder pass (parents precede children in depth-first
order), and the actual labels can be materialized lazily when a
subsequence is requested, which is also a memory win.

Note: *materializing* all subsequences remains output-size bound by
nature; this story only makes the index build linear.

## Acceptance criteria

- [ ] Index build does a single O(n) pass (no per-node parent walk);
      `CommonSubsequences` stores `(length, node)` and materializes
      labels lazily, guarded by the story-001 version check.
- [ ] Observable behavior unchanged: same subsequences, same order
      (longest first), same `count`/`longest`/`occurrences`.
- [ ] Measured superlinearity on `"a"*n` significantly reduced for the
      index build.
