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
- Release v0.1.0 (story 008) is in progress: pyproject metadata now
  points at github.com/GuillaumeDD/pygstlib (P3 done). The GitHub remote
  and the first CI run go live when the repo is created (story 008,
  Step 4); the docs-site item (story 007 P4) unblocks then.
