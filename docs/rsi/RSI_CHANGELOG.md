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

## RSI-002 — 2026-12-30 — the flaky headless Chrome test waits like the app does and says why it failed (PR #13)

- Problem: on `main` `ace123d` (run 52557988129, job `bridge-tests (3)`)
  `tests/test_release_observer.py::test_browser_reports_form_activity[document.querySelector('#name').click()-True]`
  failed with `assert 0 > 0` at line 35: no heartbeat in the fixed 10 s the test waited for the browser it had just
  launched. Parameters 2-4 of the same test passed seconds later in the same shard, and the file is green on
  `5b76c93`; the first launch is the cold one (empty profile, Chrome started for the first time on that runner), and
  10 s is tighter than the 60 s `START_LIMIT` the installed QA gives the same browser (`qa/release/installed.py`).
  Chrome's stderr went to `DEVNULL`, so a browser that died looked the same as a slow one.
- Change: `bridge/tests/test_release_observer.py` — `CHROME_START_LIMIT = 60`, `wait_for_page` (fails at once,
  naming the exit code and the stderr tail, when the browser exits; names the limit and the tail on timeout), Chrome's
  stderr written to `tmp_path/chrome.log`, `stop_browser` kills a browser that ignores `terminate()`. The three
  assertions and the four parameters are unchanged. Three new no-Chrome tests of `wait_for_page`.
- Metric: the named defect is removed; no metric in `RSI_BENCHMARKS.md` moved. Local check in `bridge`:
  `python3 -m pytest -q tests/test_release_observer.py` on Windows 11 with Chrome headless → `7 passed`; without
  Chrome → `4 skipped`. Branch head `fad8d2f`: `bridge-tests (0)`–`(3)`, `bridge`, `bridge-jiuwen`,
  `bridge-windows`, `bridge-linux-stream` and `pr-text` all `success`; `bridge-macos` waits for a macOS runner.
- Decision: accepted; PR #13.
- Next: B10 — decide whether a `docs/`-only PR should run `scripts/tests` — then B03.

## RSI-004 — 2026-12-30 — one command for the Evaluate metrics, and `py_loc` counted like its definition says (PR #15)

- Problem: filling the `RSI_BENCHMARKS.md` block took 11 local shell commands, `git rev-parse` and 4 GitHub API reads
  (16 hand steps per run, so the numbers could drift), and one of the commands was wrong: `git ls-files '*.py' | xargs
  wc -l | tail -1` printed 36325 on this Windows host because xargs split 715 files into 2 batches and `tail -1` kept
  the last one, while the tracked `*.py` files hold 209968 lines. The recorded baseline `py_loc` 37283 is the same
  artifact. `benchmark_rows_filled` was "read by hand until a script exists".
- Change: `scripts/rsi_metrics.py` prints the block for the current commit: the 11 local metrics from `git ls-files`
  (lines counted in Python as newlines, like `wc -l`; matching lines like `grep -c`), `benchmark_rows_filled` from the
  first table of `docs/benchmarks.md`, and `open_issues`, `open_prs`, `releases_published`, `main_head_jobs_green` from
  the GitHub API through the repository's `upstream/github_api.py` (token from the environment, never committed;
  `--offline` skips the network, a failed call prints its reason instead of a number).
  `scripts/tests/test_rsi_metrics.py` (9 tests, no network) runs every metric on a small tracked tree, tests a file
  without a final newline against `wc -l`, feeds `github_metrics` fake answers (pull requests skipped, a draft not
  published, a running job named by status, a second page), and fails when the baseline table names a metric the
  script does not print. `RSI_BENCHMARKS.md` now leads with the one command, keeps the per-metric commands in the
  portable `xargs cat | wc -l` form, and notes the `py_loc` fix.
- Metric: `manual_steps_per_evaluate` 16 hand steps → 1 command (`python3 scripts/rsi_metrics.py`); the named defect
  (the recorded `py_loc` command) is removed. On `e7cd10d` the script printed ts_loc 39724, rs_loc 28576, py_loc 209968,
  vitest 86 files / 1904 cases, pytest 384 / 7602, rust_test_fns 855, tracked_files 1299, docs_md 30,
  protocol_fixture_lines 121, benchmark_rows_filled 6 rows (3 "not run yet" cells), open_issues 6, open_prs 1,
  releases_published 1 (and 1 draft), main_head_jobs_green 20 of 22 (`bridge-macos`, `overlay-macos` cancelled) — every
  local number equals the hand command except `py_loc`, which was the defect. `python3 -m unittest
  scripts/tests/test_rsi_metrics.py` → 9 tests OK; `python3 -m unittest discover -s scripts/tests` → 225 tests OK
  (skipped=45) in 49 s on Windows 11, Python 3.14.
- Decision: accepted; PR #15 (built on `main`; RSI-003 / PR #14 is still open for the maintainer, so the two branches
  carry rows in the same `docs/rsi/` tables and one of them will need a small rebase).
- Lesson: a reproduce command that pipes through `xargs` can quietly measure one batch, not the tree; count in Python
  and let a test tie the table to the script.
- Next: B03 — the first-release checklist the release workflows expect (`v0.3.6` is published); then B07.

## RSI-005 — 2026-12-30 — the release checklist the three release workflows expect (PR #16)

- Problem: `v0.3.6` was published on 2026-12-29T10:51:42Z and `releases_published` is 1, but no file said what a
  release needs — the two environments (`release`, `release-check`), the five secrets and one variable the jobs
  read, the steps — nor why that release's Build installers run was red: run 52494018670 had 14 of 17 jobs
  `success` and `update-linux`, `update-macos`, `update-windows` `failure` at `curl .../releases/latest/download/...`
  (the `update-linux` log: `curl: (22) The requested URL returned error: 404`), `release-check` run 52494023612
  failed in `versions` with `release not found` (exit 1), and `release-installed` run 52502193461 was `skipped`
  because the build run's conclusion was `failure`. All three came from one fact: no release had been published
  yet at 09:45Z. `docs/building.md` "Before publishing a draft release" names no environment, secret or tag.
- Change: `docs/release-checklist.md` (which workflow starts when, the settings each job reads, the steps from tag
  to published release, the `v0.3.6` record and the stale `v0.3.5` draft and `release/v0.3.5` branch),
  `docs/README.md` links it, and `scripts/tests/test_release_checklist.py` (6 tests, no network) reads the three
  workflow files and fails when the checklist omits a `secrets.*`, `vars.*`, `environment:` or workflow name,
  when the first-release record loses a fact, or when the guides index stops linking the page.
- Metric: no benchmark metric moved; a named defect was removed (the release requirements were in no file). The
  new test fails on `origin/main` `a176182` (worktree without the page: `FAILED (failures=2, errors=4)`) and passes
  on the branch (`Ran 6 tests in 0.002s`, OK); `python3 -m unittest discover -s scripts/tests` → 231 tests OK
  (skipped=45) in 48 s, 225 before; `discover -p test_upstream.py` → 7 tests OK.
- Decision: accepted; PR #16 (the file is under `scripts/`, so `core` and `core-windows` run; the other jobs are
  skipped by path and `pr-text` passes).
- Lesson: a release workflow that reads `releases/latest` cannot pass on the first release, and a red `update-*`
  job makes the build run's conclusion `failure`, which skips `release-installed` too; tie a checklist to the
  workflow files with a test that parses them.
- Next: B07 (`ci_median_seconds`).
