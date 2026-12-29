[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI changelog

Accepted and rejected iterations. One section per iteration; a rejected experiment keeps its numbers.

## RSI-000 — 2026-12-29 — adopt the RSI loop (process, docs only)

- Added `docs/rsi/README.md` (the loop, its gates, acceptance and bounds), `RSI_STATE.md`, `RSI_BACKLOG.md`,
  `RSI_EXPERIMENTS.md`, `RSI_BENCHMARKS.md`, `RSI_MEMORY.md`, `RSI_CHANGELOG.md`; linked from `docs/README.md`.
- Metrics: baseline recorded at `753604f`; no system metric claimed to improve.
- Decision: accepted (docs-only; `scripts/ci_jobs.py` skips every job for `docs/`).
- Rejected experiments: none yet.
- Next: RSI-001 — B01, the cancelled `overlay-macos` job on `753604f` (see `RSI_EXPERIMENTS.md`).

## RSI-001 — 2026-12-30 — the RSI docs stop writing the old upstream project name in prose (docs only)

- Problem: `core` and `core-windows` were red on `main` `ace123d` (run 52557988129). Both failed only on
  `scripts/tests/test_upstream.py::test_the_old_name_is_nowhere_else`: the RSI docs merged in PR #3 wrote the old
  upstream project name in prose, and that test sweeps every tracked file except the `KEEP` link forms and the files
  that name upstream on purpose (`README.md`, `NOTICE`, `UPSTREAM.md`, `CITATION.cff`, `scripts/adapted-code.json`,
  `scripts/tests/test_upstream.py`, `upstream/`). Reproduced on `b0a1a57` before the change: 1 failure, 4 lines in
  `docs/rsi/README.md` and `docs/rsi/RSI_STATE.md`.
- Change: those four lines now point at `UPSTREAM.md` instead of writing the name. The honest wording ("a downstream
  fork, not a clean-room rewrite") is kept. `RSI_STATE.md`, `RSI_BACKLOG.md` (B01 closed, B09 added),
  `RSI_EXPERIMENTS.md` (E-001), `RSI_MEMORY.md` and this file travel in the same PR.
- Metric: the named defect is removed. `python3 -m unittest discover -s scripts/tests -p test_upstream.py`: 1 failure
  before, 7 tests OK after. `main_head_jobs_green` on `ace123d` was 17 success / 4 failure / 1 cancelled of 22 check
  runs; the merge commit's check-runs on `main` are the confirmation (`bridge-tests (3)` also failed once on a Chrome
  headless test, recorded as B09).
- Decision: accepted (docs-only; `scripts/ci_jobs.py` skips every job for a `docs/` diff, a push to `main` runs them).
- Next: B09 — the flaky `tests/test_release_observer.py::test_browser_reports_form_activity` Chrome headless test, then B03.
