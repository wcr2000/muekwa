[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI backlog

Ranked improvement opportunities. Re-rank on every iteration. Each row names the metric it would move (defined in
`RSI_BENCHMARKS.md`) and one line of evidence. Scores are 1-5: impact, feasibility, cost (higher is cheaper),
risk (higher is safer).

| ID | Opportunity | Metric it moves | Evidence | Impact | Feas | Cost | Risk | State |
|---|---|---|---|---|---|---|---|---|
| B01 | Find out why the `overlay-macos` job was cancelled on `main` head `753604f` and get it green (rerun, or fix what it tripped on) | `main_head_jobs_green` | the check list on `753604f`: every job `success` except `overlay-macos` `cancelled` | 4 | 4 | 3 | 4 | closed — superseded by RSI-001: on `ace123d` `overlay-macos` was `skipped` (path filter) and the red jobs were `core`, `core-windows`, `bridge-tests (3)` |
| B09 | Flaky Chrome headless test in `bridge-tests (3)`: `tests/test_release_observer.py::test_browser_reports_form_activity[document.querySelector('#name').click()-True]` timed out (`assert 0 > 0` at line 35) on `main` `ace123d` run 52557988129, while the same suite passed on PR #6 head `b5dc328` | `main_head_jobs_green` | job log `12_bridge-tests (3).txt` of run 52557988129: `1 failed, 7457 passed`; green on `b5dc328` | 3 | 3 | 3 | 4 | closed — RSI-002 (PR #13): 60 s start limit, early exit code plus stderr tail, three no-Chrome tests of the wait helper; `bridge-tests (0)`–`(3)` green on the branch |
| B10 | Decide whether a `docs/`-only PR should run `scripts/tests` (or at least `test_upstream.py`): PR #3 skipped every job and still turned `main` red on `core` and `core-windows` | `main_head_jobs_green` | RSI-001: 4 lines in `docs/rsi/` failed `test_the_old_name_is_nowhere_else` only after the merge | 3 | 4 | 3 | 4 | decided and implemented — RSI-003 (PR #14): a docs change runs one cheap job, `docs-tests`; open for the maintainer because it touches `.github/workflows/tests.yml` |
| B02 | Verify upstream bug 803 (open issue #1: Windows ASN1 bad tag before the first task) on a Windows machine — reproduce, confirm the upstream fix when it lands, or document the workaround | `open_upstream_issues` | issue #1 opened by `upstream/watch.py`; still open | 5 | 3 | 2 | 3 | proposed |
| B03 | First release readiness: write down the release checklist the workflows expect (`release-check.yml`, `release-installed.yml`, `build.yml`) and what the first tag is | `releases_published` (0 → 1 when a maintainer ships it) | no release exists; README download buttons wait for one | 4 | 4 | 3 | 4 | proposed |
| B04 | Fill the empty cells in `docs/benchmarks.md` that say "not run yet" (Windows click bench, spoken round, replay bench on Windows and Linux) | `benchmark_rows_filled` | six tests listed, several cells say "not run yet" | 3 | 2 | 2 | 4 | proposed |
| B05 | One command for Evaluate: a `scripts/rsi_metrics.py` that prints the `RSI_BENCHMARKS.md` block so the numbers cannot drift | `manual_steps_per_evaluate` | every run re-derives the same numbers by hand | 3 | 5 | 4 | 4 | proposed |
| B06 | Spec-to-test check: every test named in `docs/benchmarks.md` and every event type in `protocol/fixtures.jsonl` has a test that runs in CI (or a reason it cannot) | `contract_entries_with_a_ci_test` | `protocol/fixtures.jsonl` is the contract (`AGENTS.md`), `qa/` holds most harnesses | 3 | 4 | 3 | 4 | proposed |
| B07 | CI time baseline: record the median wall time per workflow job and flag a regression over 20% | `ci_median_seconds` | main head `753604f` passed with 40+ checks; nothing records how long they take | 3 | 4 | 3 | 4 | proposed |
| B08 | Loop cost: count the tool iterations each loop run uses and cut the ones that repeatedly hit the cap | `median_iterations_per_unit` | rustflow's loop hit its cap routinely (same agent, same discipline) | 3 | 3 | 2 | 4 | proposed |
