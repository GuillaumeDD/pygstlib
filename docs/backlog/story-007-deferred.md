# Story 007 — Deferred items

- **Status:** Deferred
- **Findings:** D2 (medium), P4 (low), A5 (low)

Items intentionally postponed, with their triggers:

- **D2 — `add()` refactor.** Extract the insertion state (active node,
  last extension, pending suffix link) into an `_InsertState` object so
  the extension rules become unit-testable. Trigger: next substantial
  change to the insertion algorithm; not worth the regression risk on
  its own while the randomized suite is the main safety net.
- **P4 — documentation site.** MkDocs + mkdocstrings (Google-style
  docstrings are already in place) published on GitHub Pages. Trigger:
  GitHub remote exists — **unblocked 2026-06-21** (repo published at
  github.com/GuillaumeDD/pygstlib in story 008).
- **A5 — release stale preprocessing arrays in `clear()`.** Minor
  memory retention; fold into the next change touching `clear()`.
