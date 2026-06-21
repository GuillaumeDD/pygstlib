# Story 008 — Release v0.1.0 (GitHub + PyPI)

- **Status:** Done (released 2026-06-21)
- **Decisions:** publish to PyPI via **Trusted Publishing (OIDC) from
  GitHub Actions**; public repo **GuillaumeDD/pygstlib**; SemVer with
  tag-driven releases (`vX.Y.Z` tag push → build → publish → GitHub
  Release); first release `v0.1.0`.
- **Facts verified (2026-06-11):** `pygstlib` is free on PyPI and
  TestPyPI; `gh` CLI authenticated as GuillaumeDD with `repo` +
  `workflow` scopes.
- **Codebase findings (2026-06-21):** four gaps that would break the
  first GitHub run or weaken the artifact — folded into the steps below:
  - **F1 (blocker):** `ci.yml` `test` job runs `uv pip install` with no
    virtualenv created after `setup-uv` → fails with *"No virtual
    environment found"*. CI has never run on GitHub, so this is latent.
  - **F2:** metadata emits PEP 639 `License-Expression: MIT` (needs
    setuptools ≥ 77) but `build-system.requires = ["setuptools>=61"]`.
  - **F3:** no `MANIFEST.in`/sdist config; `tests/` already ships in the
    sdist, `benchmarks/data/` (1.5 MB) does not — neither is locked down.
  - **F4:** cosmetic gaps — README says "see the LICENSE file" but it is
    `LICENSE.txt`; no per-version Python classifiers, no `Source` URL,
    no explicit `license-files`.

The whole release is **one commit** for the readiness changes (Steps 0–2),
then repo creation, the manual PyPI step, and the tag.

## Step 0 — Pre-flight CI fix (blocker F1)

`.github/workflows/ci.yml`, `test` job: create an environment before
installing. A `uv.lock` is committed, so prefer `uv sync`:

```yaml
      - name: Install
        run: uv sync --extra dev
      - name: Test
        run: uv run pytest -q --cov=pygstlib --cov-report=term
```

(`uv sync` creates `.venv` and `uv run` uses it.) Acceptable alternatives:
add a `uv venv` step before `uv pip install -e '.[dev]'`, or use
`uv pip install --system -e '.[dev]'`. Leave the `lint` job unchanged
(`uvx ruff check .` needs no venv). Validate locally per Step 3.4 before
pushing.

## Step 1 — Release-readiness commit

`pyproject.toml`:
- `build-system.requires`: `setuptools>=61` → `setuptools>=77` (F2 —
  match the SPDX `License-Expression` requirement).
- `[project.urls]`: Homepage → `https://github.com/GuillaumeDD/pygstlib`,
  add `Source`, `Changelog`, `Issues` (closes review finding P3):

  ```toml
  [project.urls]
  Homepage = "https://github.com/GuillaumeDD/pygstlib"
  Source = "https://github.com/GuillaumeDD/pygstlib"
  Changelog = "https://github.com/GuillaumeDD/pygstlib/blob/main/CHANGELOG.md"
  Issues = "https://github.com/GuillaumeDD/pygstlib/issues"
  ```
- `classifiers`: add `Development Status :: 4 - Beta` and the per-version
  `Programming Language :: Python :: 3.9` … `3.13`. Do **not** add a
  `License ::` classifier — it conflicts with the SPDX expression under
  setuptools ≥ 77.
- Add explicit license-files (F4):

  ```toml
  [tool.setuptools]
  license-files = ["LICENSE.txt"]
  ```

`MANIFEST.in` (new, F3) — keep `tests/`, keep heavy benchmark data out:

```
include LICENSE.txt CHANGELOG.md README.md
graft tests
prune benchmarks/data
global-exclude __pycache__ *.py[cod]
```

`CHANGELOG.md`: fold `[Unreleased]` into a single `[0.1.0] - 2026-06-21`,
merging it with the existing 2026-06-10 `[0.1.0]` block (nothing was ever
published, so one consolidated first entry), leaving an empty
`[Unreleased]`.

`README.md`:
- Add an end-user "Installation" line (`uv add pygstlib` /
  `pip install pygstlib`), keeping the editable install for development.
- Fix "see the LICENSE file" → `LICENSE.txt` (F4).

`CLAUDE.md`, `docs/backlog/story-007-deferred.md`,
`docs/backlog/README.md`: drop/update the "no remote yet" notes and mark
the homepage-URL item (P3) done. Flip this story's status and the README
table row in this same commit (per the project's one-commit-per-story
rule).

## Step 2 — Release workflow

New `.github/workflows/release.yml` (existing `ci.yml` untouched):

- Trigger: `push: tags: ['v*']`.
- Job `build`: checkout, `astral-sh/setup-uv`, **guard** that the tag
  matches `project.version`, `uv build`, upload `dist/` artifact:

  ```yaml
      - name: Tag matches version
        run: |
          V=$(uv version --short)
          test "v$V" = "${GITHUB_REF_NAME}" || { echo "tag ${GITHUB_REF_NAME} != v$V"; exit 1; }
  ```
  (`uv version --short` reads `project.version`; avoids depending on the
  runner's Python having `tomllib`, i.e. 3.11+.)
- Job `publish` (needs build): GitHub environment `pypi`, permissions
  `id-token: write`, `pypa/gh-action-pypi-publish@release/v1` with
  `skip-existing: true` (no token — trusted publishing).
- Job `github-release` (needs publish): `gh release create` with notes
  extracted from the `[0.1.0]` section of `CHANGELOG.md` (awk between
  `## [` headers).

## Step 3 — Local pre-flight verification

1. `uv build`; inspect artifacts:
   - `python -m zipfile -l dist/*.whl` → wheel contains `pygstlib/` +
     `py.typed` (+ metadata incl. `LICENSE.txt`) and nothing else.
   - `tar tzf dist/*.tar.gz` → sdist contains `tests/`, `LICENSE.txt`,
     `CHANGELOG.md`, and **not** `benchmarks/data/` (F3).
2. Smoke-install the wheel in a throwaway venv (`uv venv /tmp/pgl-check`):
   import `pygstlib`, build a small tree, run `find` and
   `bulk_multiple_common_subsequence`; assert
   `pygstlib.__version__ == "0.1.0"`.
3. `uv run pytest -q` and `uvx ruff check .` one last time.
4. Dry-run the CI fix: from a clean `.venv`, `uv sync --extra dev` then
   `uv run pytest -q --cov=pygstlib` succeeds (validates Step 0).

## Step 4 — Create repo and push

- `gh repo create GuillaumeDD/pygstlib --public --source . --push`
  with a short description.
- Watch the CI run (`gh run watch`) — first real execution of `ci.yml`
  (3.9–3.13 matrix + lint). With Step 0 applied it should be green;
  fix anything that only breaks on CI.

## Step 5 — PyPI trusted publisher (manual, project owner)

On pypi.org: Account → Publishing → "Add a pending publisher" with:
project `pygstlib`, owner `GuillaumeDD`, repository `pygstlib`,
workflow `release.yml`, environment `pypi`. This step cannot be done
by the agent.

## Step 6 — Tag and release

- `git tag -a v0.1.0 -m "pygstlib 0.1.0"` then
  `git push origin v0.1.0`.
- Watch the release workflow; confirm the PyPI page renders the README,
  shows the MIT license, and the GitHub Release carries the changelog
  notes.

## Step 7 — Post-release

- Clean venv: `uv pip install pygstlib==0.1.0`, run the README quick
  example.
- Story 007: docs-site trigger ("remote exists") is now satisfied —
  note it as unblocked.

## Acceptance criteria

- [x] CI green on GitHub for main (all 5 Python versions + lint) on the
      first run — the Step 0 venv fix holds.
- [x] Release workflow green for tag v0.1.0 (build → publish →
      GitHub Release), tag-vs-version guard passes.
- [x] Wheel ships only `pygstlib/` + `py.typed`; sdist ships `tests/` and
      `LICENSE.txt` but **not** `benchmarks/data/`.
- [x] `uv pip install pygstlib==0.1.0` works in a clean venv.
- [x] https://pypi.org/project/pygstlib/ renders the README and shows the
      MIT license; the GitHub Release shows the 0.1.0 changelog.

## Follow-ups (not blockers)

- Bump workflow actions off the Node 20 deprecation warning
  (`actions/checkout@v5`, `astral-sh/setup-uv@v6`,
  `actions/upload-artifact`/`download-artifact@v5`).
- Story 007 P4 (docs site) is now unblocked — the GitHub remote exists.
