[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI benchmarks and baseline metrics

Baseline bound to commit `753604f` (main, 2026-12-29). Metric definitions are fixed: changing one is a protocol
change (see `docs/rsi/README.md`), not an iteration. Never quote a number that was not produced by the command below
on the recorded commit, and never cherry-pick a run.

## Baseline (commit `753604f`)

| Metric | Value | Meaning |
|---|---|---|
| `ts_loc` | 39671 | lines in tracked `*.ts` files |
| `rs_loc` | 28494 | lines in tracked `*.rs` files |
| `py_loc` | 37283 | lines in tracked `*.py` files |
| `vitest_files` | 86 | tracked `tests/*.test.ts` files |
| `vitest_cases` | 1900 | lines matching `it(` / `test(` in those files |
| `pytest_files` | 383 | tracked `bridge/tests/*.py` files |
| `pytest_cases` | 7593 | lines matching `def test_` in those files |
| `rust_test_fns` | 852 | lines matching `#[test]` in `src-tauri/**/*.rs` |
| `tracked_files` | 1289 | `git ls-files` lines |
| `docs_md` | 23 | tracked `docs/**/*.md` files |
| `protocol_fixture_lines` | 121 | lines in `protocol/fixtures.jsonl` (the contract) |
| `open_issues` | 1 | issues open at the baseline (#1, from `watch.py`) |
| `open_prs` | 0 | pull requests open at the baseline |
| `releases_published` | 0 | GitHub releases at the baseline |
| `main_head_jobs_green` | 40 of 41 | checks `success` on `753604f`; `overlay-macos` was `cancelled` (the rest are skipped release helpers) |
| `benchmark_rows_filled` | 6 tests, several "not run yet" cells | rows in `docs/benchmarks.md` that hold a measured number |
| `manual_steps_per_evaluate` | 9 | shell blocks below; the target of B05 |
| `ci_median_seconds` | not recorded | per workflow job; the target of B07 |
| `median_iterations_per_unit` | not recorded | loop runs per merged unit; the target of B08 |

## Reproduce (run from the repository root, on the bound commit)

```sh
git rev-parse --short HEAD
git ls-files '*.ts' | xargs wc -l | tail -1                                   # ts_loc
git ls-files '*.rs' | xargs wc -l | tail -1                                   # rs_loc
git ls-files '*.py' | xargs wc -l | tail -1                                   # py_loc
git ls-files 'tests/*.test.ts' | wc -l                                        # vitest_files
git ls-files 'tests/*.test.ts' | xargs grep -hcE '^\s*(it|test)(\.each\(.*\))?\(' | awk '{s+=$1} END{print s}'   # vitest_cases
git ls-files 'bridge/tests/*.py' | wc -l                                      # pytest_files
git ls-files 'bridge/tests/*.py' | xargs grep -hc 'def test_' | awk '{s+=$1} END{print s}'                        # pytest_cases
git ls-files 'src-tauri/**/*.rs' 'src-tauri/*.rs' | xargs grep -hc '#\[test\]' 2>/dev/null | awk '{s+=$1} END{print s}'   # rust_test_fns
git ls-files | wc -l                                                          # tracked_files
git ls-files 'docs/*.md' 'docs/**/*.md' | wc -l                                # docs_md
wc -l protocol/fixtures.jsonl                                                 # protocol_fixture_lines
```

GitHub-side metrics need the API with the maintainer's token (never committed):
`GET /repos/wcr2000/muekwa/issues?state=open`, `GET /pulls?state=open`, `GET /releases`, and the check-runs on the
`main` head commit for `main_head_jobs_green`. `benchmark_rows_filled` is read from `docs/benchmarks.md` by hand until
a script exists (B05).

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-001 | the merge commit of RSI-001 on `main` | `main_head_jobs_green` | `ace123d`: 17 success, 4 failure, 1 cancelled of 22 check runs | `python3 -m unittest discover -s scripts/tests -p test_upstream.py`: 1 failure → 7 tests OK; `main` head check-runs read after the merge |
| RSI-002 | the merge commit of RSI-002 on `main` | named defect removed (no metric moved) | `ace123d` run 52557988129 job `bridge-tests (3)`: `1 failed, 7457 passed` — `test_browser_reports_form_activity` got no heartbeat in the fixed 10 s deadline on its first (cold) Chrome launch | `bridge/tests/test_release_observer.py` on Windows 11 with Chrome headless: 7 passed; branch head `fad8d2f`: `bridge-tests (0)`–`(3)` success (the flaky test runs in part 3); cold-start limit now 60 s, the same as `qa/release/installed.py` `START_LIMIT` |
| RSI-003 | branch `ci/docs-only-runs-repo-tests`, PR #14 (not merged by the loop) | named defect removed: a docs-only pull request ran no job | `scripts/ci_jobs.py` on `e7cd10d`: `docs/using.md` → `set()` (all 16 jobs skipped), yet a docs-only merge turned `main` red on `core` | `docs/using.md`, `docs/diagram.svg` → `docs-tests` only; `python3 -m unittest scripts/tests/test_ci_jobs.py` 7 tests OK (42 subtest failures on `e7cd10d`), `python3 -m unittest discover -s scripts/tests` OK (skipped=45) in 47 s on Windows 11, Python 3.14 |

## Behaviour and speed numbers

Desktop numbers (clicks a minute, task success, timing) follow `docs/benchmarks.md`: every number is bound to the
commit, machine and model it ran on, and a number not measured is not given. RSI metrics above are engineering
signals, not user-facing benchmark claims.
