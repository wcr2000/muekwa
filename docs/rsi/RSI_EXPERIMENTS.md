[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI experiments

One row per hypothesis: written before the code, completed after the measurement. A rejected row keeps its numbers.

| ID | Iteration | Candidate | Hypothesis (measurable) | Baseline | Candidate | Decision | Evidence |
|---|---|---|---|---|---|---|---|
| E-000 | RSI-000 | Adopt the RSI loop and record the baseline | n/a — initialization; no system change claimed | baseline in `RSI_BENCHMARKS.md` | unchanged | accepted (process only) | this directory, RSI-000 in `RSI_CHANGELOG.md` |
| E-001 | RSI-001 | Reword the RSI docs so they do not write the old upstream project name in prose | `scripts/tests/test_upstream.py::test_the_old_name_is_nowhere_else` fails on main `b0a1a57` with 4 lines in `docs/rsi/README.md` and `docs/rsi/RSI_STATE.md`; `core` and `core-windows` are red on `ace123d` (4 failing checks) | `python3 -m unittest discover -s scripts/tests -p test_upstream.py` on the branch: 7 tests, OK (1 failure before); main head CI on the merge commit is the confirmation | accepted — the named defect is gone and the test that failed before passes | before: main `ace123d` check-runs 17 success / 4 failure / 1 cancelled (`bridge`, `bridge-tests (3)`, `core`, `core-windows`; `bridge-macos` cancelled); after: test passes locally, see `RSI_CHANGELOG.md` RSI-001 |
| E-002 | RSI-002 | B09: let the headless Chrome in `tests/test_release_observer.py::test_browser_reports_form_activity` start within the 60 s the installed QA allows the same browser (`qa/release/installed.py` `START_LIMIT`), fail at once with the exit code when the browser dies, and keep the three assertions unchanged | the first of the four parameters failed on `ace123d` (run 52557988129, job `bridge-tests (3)`): `assert 0 > 0` — no heartbeat in the fixed 10 s deadline — while parameters 2-4 of the same test passed seconds later in the same shard and the same file is green on `5b76c93` | baseline: fixed 10 s deadline, bare `assert page.heartbeat > 0`, Chrome stderr discarded; candidate: `wait_for_page` with `CHROME_START_LIMIT = 60`, an early failure naming the exit code, and the file's stderr tail; `tests/test_release_observer.py` on Windows 11 with Chrome headless: `7 passed` (4 browser parameters + 3 helper tests), and the 3 helper tests fail on `5b76c93` where `wait_for_page` does not exist | accepted — the named defect (a flaky `bridge-tests (3)` on a cold Chrome start) is removed and the test that failed on CI passes; branch `fad8d2f`: `bridge-tests (0)`–`(3)`, `bridge`, `bridge-jiuwen`, `bridge-windows`, `bridge-linux-stream`, `pr-text` all `success` | https://github.com/wcr2000/muekwa/actions/runs/52557988129 (job `bridge-tests (3)` log, `12_bridge-tests (3).txt`); PR #13 |
| E-003 | RSI-003 | B10: a `docs/`-only pull request runs one cheap job (`docs-tests`: `python3 -m unittest discover -s scripts/tests`) instead of no job at all, so a docs change that breaks a test reading every tracked file fails before the merge | a docs-only diff makes `scripts/ci_jobs.py` print `skip=` for every job (`scripts/tests/test_ci_jobs.py::test_a_change_runs_the_jobs_that_read_it` expects `set()` for `docs/using.md`), yet PR #3 was docs-only and turned `main` `ace123d` red on `core` and `core-windows` (`test_upstream.py::test_the_old_name_is_nowhere_else`) | baseline: 0 jobs on a docs-only diff; candidate: 1 job, `docs-tests`, `scripts/tests` (about 50 s on this Windows host; the same suite `core` runs on ubuntu-latest) | pending | — |

## Next experiment (to be filled before any code)

- Candidate: B03 (first-release checklist) or B05 (`scripts/rsi_metrics.py`)
- Hypothesis: to be written before the code of the next iteration
- Expected result: —
- Rollback: revert of the merge
