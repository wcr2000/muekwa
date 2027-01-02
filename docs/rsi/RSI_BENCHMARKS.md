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
| `median_iterations_per_unit` | 76 | tool iterations of one completed loop run (one run = one unit); the target of B08 |
| `contract_entries_with_a_ci_test` | not recorded | contract entries (event types in `protocol/fixtures.jsonl`, test rows in `docs/benchmarks.md`) with a CI-run test or a recorded reason; the target of B06 |
| `orientation_iterations_per_working_run` | 23 | median tool iterations a working loop run spends on the inputs that are the same every run (`queue_ledger + state_docs + repo_orient + github_read`); the target of B11 |
| `iterations_before_first_edit` | 27 | median tool iterations a working loop run makes before its first edit or write call; the target of B11 |

Note on `py_loc` (RSI-004): the command recorded at the baseline, `git ls-files '*.py' | xargs wc -l | tail -1`,
keeps only the last xargs batch on a host where the file list splits into two, so `753604f` recorded 37283 and
`e7cd10d` reads 36325 where the tracked `*.py` files hold 209968 lines. The definition (every tracked line) is
unchanged; `scripts/rsi_metrics.py` counts it that way and the reproduce block below sums every file.
`manual_steps_per_evaluate` is 1 since RSI-004 (the baseline 9 counted the shell blocks by hand).
`ci_median_seconds` is recorded since RSI-006: the table is [CI_JOB_TIMES.md](CI_JOB_TIMES.md) — 22 jobs of `tests`
on `main`, medians 3–470 s over the 9 baseline runs of the window, newest run `52767066157` (`5edb0cb`) flags
`bridge-tests (3)` at 277 s against 181 s median (+53%).
`contract_entries_with_a_ci_test` is printed since RSI-008: `python3 scripts/contract_coverage.py` prints
`34 of 37` at `87439af` — 31 event types covered by `bridge/tests/test_protocol.py` and `tests/protocol.test.ts`,
3 benchmarks covered (`Spoken tasks` by `bridge/tests/test_spoken_benchmark.py`, `Comparison demo` by
`node qa/demo/selftest.mjs` in `tests.yml`, `Replay bench` by `bridge/tests/test_replay_bench.py`), and 3 with a
recorded reason no CI job can run them (the click benchmark, the local-model checks, the live tasks).
`median_iterations_per_unit` is recorded since RSI-009: `python3 scripts/loop_cost.py` reads the completed
`muekwa-loop` runs from the local Hermes session store and prints `76` over 11 runs (median tool calls per run;
one run is one unit of work per `docs/rsi/README.md`, so the baseline row's "per merged unit" is the same run —
the baseline row used to read "loop runs per merged unit", which no command could measure; the recorded value is
tool iterations of a completed run). The table is [LOOP_COST.md](LOOP_COST.md): max 93, 0 runs at the 100 cap,
3 short runs under 20 iterations, median run 22.1 minutes and 35 195 output tokens.
`scripts/loop_brief.py` (RSI-011) prints those orientation inputs in one call; it is recorded in
[LOOP_BRIEF.md](LOOP_BRIEF.md) with the baseline it replaces (re-read on `f85ec0c`, 2027-01-01: 15 completed runs,
12 working, median 77 iterations, orientation median 23 (min 9, max 34), before first edit median 26.5 (min 2,
max 33)). The after-change value is taken with `python3 scripts/loop_steps.py` over the runs started after the
merge; a `loop_brief.py` call is counted in `queue_ledger`.
`orientation_iterations_per_working_run` and `iterations_before_first_edit` are recorded since RSI-010:
`python3 scripts/loop_steps.py` classifies every tool call of each completed `muekwa-loop` run into one step and
prints `23 (min 17, max 34)` and `27 (min 11, max 33)` over the 9 working runs (>= 20 iterations) of 12
completed runs on 2027-01-01; the table is [LOOP_STEPS.md](LOOP_STEPS.md). Nine of the thirteen steps are in
every working run; `edit` 22.2%, `code_read` 14.1% and `verify` 12.3% are the task, orientation is 23 of a
median 81 iterations.
`scripts/ci_wait.py` (RSI-012) waits for a commit's check-runs in one call; it is recorded in
[CI_WAIT.md](CI_WAIT.md) with the baseline it replaces (`ci_wait` median 4 calls, max 10 over 9 working runs on
`f85ec0c`; a fresh read on `59b3ffe`, 2027-01-01: 16 completed runs, 13 working, `ci_wait` in 10 of 13, median 2,
max 10, 42 iterations). The after-change value is taken with `python3 scripts/loop_steps.py` over the runs
started after the merge; a `ci_wait.py` call is counted in `ci_wait` (the `CI_WAIT` rule).
`scripts/loop_checks.py` (RSI-013) runs the changed `scripts/tests` files, `test_upstream.py` and optionally
`check_pr_text.py` in one call; it is recorded in [LOOP_CHECKS.md](LOOP_CHECKS.md) with the baseline it replaces
(a fresh read on `1dd75f4`, 2027-01-02: 17 completed runs, 14 working, median 76.5 iterations, `verify` in 13 of
14 working runs, median 10.5, max 14, 134 iterations — 13.1% of the working iterations; the read on `f85ec0c`
was `verify` in 9 of 9 working runs, median 10, 89 iterations). The after-change value is taken with
`python3 scripts/loop_steps.py` over the runs started after the merge; a `loop_checks.py` call is counted in
`verify` (the `LOOP_CHECKS` rule).
`scripts/loop_steps.py` prints a `loop_commands_used:` line since RSI-015: how many working runs in the report
(or the `--since` / `--until` window) called `loop_brief.py`, `ci_wait.py` and `loop_checks.py`, with the call
count; `--json` carries `summary.loop_command_adoption` and a `commands` map per run. Steady-state after-merge
read on 2027-01-02 17:30 (20 completed runs, 17 working): window `2027-01-01 19:46` (4 working runs) orientation
median 23 = baseline, before first edit 24.5, `ci_wait` 1, `verify` 13.5; window `2027-01-02 00:02` (3 runs)
orientation 29, before first edit 28, `ci_wait` 1 (4 → 1 met), `verify` 14; adoption on the 4-run window
`loop_brief.py` 3 of 4, `ci_wait.py` 4 of 4, `loop_checks.py` 3 of 4 — and every run in the windows is an
implementation run or the upstream sync extension, so the steady-state values wait for plain runs (B17).

## Reproduce (run from the repository root, on the bound commit)

One command prints the block (RSI-004); `--offline` skips the GitHub rows:

```sh
python3 scripts/rsi_metrics.py
python3 scripts/rsi_metrics.py --offline
python3 scripts/ci_times.py          # ci_median_seconds: per-job medians and the 20% flag, ~17 s, needs the token
python3 scripts/contract_coverage.py # contract_entries_with_a_ci_test: one row per spec entry, exits 1 on a gap
python3 scripts/loop_cost.py         # median_iterations_per_unit: one row per completed muekwa-loop run, local store only
python3 scripts/loop_steps.py        # orientation_iterations_per_working_run and iterations_before_first_edit: step breakdown, local store only
python3 scripts/loop_steps.py --since "2027-01-01 19:46"   # the after_merge value of 59b3ffe: only the runs started at or after that time
python3 scripts/ci_wait.py <sha> --timeout 0   # settled check state of one commit in one call (exit 0 green, 1 red, 3 still running)
python3 scripts/loop_checks.py       # the changed scripts/tests files, test_upstream.py and --pr-event in one call
```

`scripts/tests/test_rsi_metrics.py` runs it on a small tracked tree and on fake GitHub answers (no network) and fails
when the baseline table names a metric the script does not print. The commands the script computes each local row
from, for anyone who wants to check a number by hand (the `cat | wc -l` form sums every file on every host):

```sh
git rev-parse --short HEAD
git ls-files '*.ts' | xargs cat | wc -l                                      # ts_loc
git ls-files '*.rs' | xargs cat | wc -l                                      # rs_loc
git ls-files '*.py' | xargs cat | wc -l                                      # py_loc
git ls-files 'tests/*.test.ts' | wc -l                                        # vitest_files
git ls-files 'tests/*.test.ts' | xargs grep -hcE '^\s*(it|test)(\.each\(.*\))?\(' | awk '{s+=$1} END{print s}'   # vitest_cases
git ls-files 'bridge/tests/*.py' | wc -l                                      # pytest_files
git ls-files 'bridge/tests/*.py' | xargs grep -hc 'def test_' | awk '{s+=$1} END{print s}'                        # pytest_cases
git ls-files 'src-tauri/**/*.rs' 'src-tauri/*.rs' | xargs grep -hc '#\[test\]' 2>/dev/null | awk '{s+=$1} END{print s}'   # rust_test_fns
git ls-files | wc -l                                                          # tracked_files
git ls-files 'docs/*.md' 'docs/**/*.md' | wc -l                                # docs_md
wc -l protocol/fixtures.jsonl                                                 # protocol_fixture_lines
```

`benchmark_rows_filled` is read from the first table of `docs/benchmarks.md`: its rows, and how many cells still say
"not run yet". The GitHub rows come from the API: `/repos/wcr2000/muekwa/issues?state=open` (a pull request is not
counted as an issue), `/pulls?state=open`, `/releases` (a draft is not published), and the check-runs on the `main`
head commit for `main_head_jobs_green` (success and skipped are green; every other name is printed with its
conclusion). The token is never committed: `upstream/github_api.py` finds it the way `upstream/sync.py` does, and a
failed call prints its reason in place of the GitHub rows instead of a number.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-001 | the merge commit of RSI-001 on `main` | `main_head_jobs_green` | `ace123d`: 17 success, 4 failure, 1 cancelled of 22 check runs | `python3 -m unittest discover -s scripts/tests -p test_upstream.py`: 1 failure → 7 tests OK; `main` head check-runs read after the merge |
| RSI-002 | the merge commit of RSI-002 on `main` | named defect removed (no metric moved) | `ace123d` run 52557988129 job `bridge-tests (3)`: `1 failed, 7457 passed` — `test_browser_reports_form_activity` got no heartbeat in the fixed 10 s deadline on its first (cold) Chrome launch | `bridge/tests/test_release_observer.py` on Windows 11 with Chrome headless: 7 passed; branch head `fad8d2f`: `bridge-tests (0)`–`(3)` success (the flaky test runs in part 3); cold-start limit now 60 s, the same as `qa/release/installed.py` `START_LIMIT` |
| RSI-004 | branch `feat/rsi-metrics`, PR #15 | `manual_steps_per_evaluate` (and the named defect: a recorded command miscounted `py_loc`) | 9 recorded at the baseline; 16 hand steps on `e7cd10d` (11 metric commands, `git rev-parse`, 4 API reads); `py_loc` 36325 from `xargs wc -l \| tail -1` for 209968 tracked lines | 1 command: `python3 scripts/rsi_metrics.py` (0.4 s `--offline`, 3.2 s with GitHub) prints the same numbers with `py_loc` 209968 at `e7cd10d`; `python3 -m unittest scripts/tests/test_rsi_metrics.py` → 9 tests OK; `discover -s scripts/tests` → 225 tests OK (skipped=45) in 49 s |
| RSI-005 | branch `docs/release-checklist`, PR #16 | named defect removed (no benchmark metric moved) | no `docs/release-checklist.md`: the release environments, secrets and steps were in no file, and the red `v0.3.6` Build installers run (three `update-*` failures from `releases/latest`, `versions` `release not found`, `release-installed` skipped) was unexplained | `docs/release-checklist.md` + `scripts/tests/test_release_checklist.py`: 6 tests OK on the branch, `FAILED (failures=2, errors=4)` on `a176182`; `discover -s scripts/tests` → 231 tests OK (skipped=45) in 48 s |
| RSI-006 | branch `feat/ci-job-times`, PR #17 | `ci_median_seconds` | not recorded; no script, no doc, nothing flagged a slow job | `docs/rsi/CI_JOB_TIMES.md` + `scripts/ci_times.py`: 22 jobs timed over the 9 baseline runs of the window (medians 3–470 s), newest run `52767066157` flags `bridge-tests (3)` 277 s vs 181 s median (+53%); `scripts/tests/test_ci_times.py` → 22 tests OK (`FileNotFoundError` on `5edb0cb` before); `discover -s scripts/tests` → 253 tests OK (skipped=45) in 47 s |

| RSI-007 | branch `fix/windows-certificate-store-fallback`, PR #18 | named defect removed (no benchmark metric moved) | with a simulated Windows certificate-store read raising `OSError` winerror -2146881269 (`ssl.enum_certificates`), `doctor --ping`, `muekwa_bridge.main`, `voice_check` and the ChatGPT account client all raised before doing anything (upstream issue 803) | `bridge/tests/test_windows_certificates.py` on the branch: `8 passed`; the same file in a worktree of `origin/main` `066f7a7`: `5 failed, 3 passed`; related suites (`test_doctor.py`, `test_doctor_codes.py`, `test_voice_check.py`, `test_chatgpt_account.py`): `181 passed, 12 skipped`; `discover -s scripts/tests` → 253 tests OK (skipped=45) in 47.7 s; the four entry points fall back to the `certifi` roots, keep `CERT_REQUIRED` and `check_hostname`, and restore the loader |
| RSI-008 | branch `feat/contract-coverage`, PR #19 | `contract_entries_with_a_ci_test` (and the named defect: no file tied the contract to the CI suite) | not recorded; no script, no test; 6 benchmark rows with no file saying which CI runs and only the two fixture readers covering the 31 event types | `scripts/contract_coverage.py` + `scripts/tests/test_contract_coverage.py`: 34 of 37 at `87439af` (31 event types, 3 benchmarks covered, 3 with a recorded reason), exit 0; 15 tests OK on the branch, `FileNotFoundError` on `87439af` before |
| RSI-009 | branch `feat/loop-cost`, PR #20 | `median_iterations_per_unit` (and the named defect: nothing recorded what a loop run costs) | not recorded; no script, no doc; no run could be shown cheaper or costlier | `scripts/loop_cost.py` + `scripts/tests/test_loop_cost.py` + `docs/rsi/LOOP_COST.md`: 11 completed runs, median 76 tool iterations (mean 61.4, min 6, max 93), 0 at the cap 100, 3 short runs, median run 22.1 min / 66 API calls / 35 195 output tokens; 19 tests OK on the branch, `FileNotFoundError` on `82f321a` before |
| RSI-011 | branch `feat/loop-brief`, PR #24 | named defect removed (no benchmark metric moved yet; `orientation_iterations_per_working_run` and `iterations_before_first_edit` are measured on the runs after the merge) | orientation median 23 (9–34) and before first edit median 26.5 (2–33) over 15 completed runs (12 working) on `f85ec0c`; nothing printed queue-vs-ledger, the state rows, the open PRs and the check state in one call | `scripts/loop_brief.py` + `docs/rsi/LOOP_BRIEF.md` + `scripts/tests/test_loop_brief.py` (31 tests): one call prints repo, queue (0 unprocessed of 7 keys, issue verdicts 1 of 2), the four state rows, 2 open PRs with `mergeable_state` and their check-runs, and main `22 of 22 green` in ~5 s; the same tests on `f85ec0c` fail with `ModuleNotFoundError` |
| RSI-012 | branch `feat/ci-wait`, PR #25 | named defect removed: each poll of the check-runs was its own tool call (`ci_wait` median 4, max 10 over 9 working runs on `f85ec0c`; median 2, max 10 over 13 working on `59b3ffe`; the after-change value is measured on the runs after the merge) | no wait script; 9 of 9 working runs waited with `sleep` + check-runs reads, 41 iterations over 12 runs | `scripts/ci_wait.py` + `docs/rsi/CI_WAIT.md` + `scripts/tests/test_ci_wait.py` (46 tests): one call polls every 30 s up to 540 s and prints `checks: 22 of 22 green [green]`, `settled, green`, exit 0 on `59b3ffe` in 1 s; the same tests on `59b3ffe` fail with `ModuleNotFoundError` |
| RSI-010 | branch `feat/loop-steps` | `orientation_iterations_per_working_run` and `iterations_before_first_edit` (recorded; the named defect: nothing named which steps a working run repeats) | not recorded; no script, no doc; 65–93 iterations per working run with no breakdown | `scripts/loop_steps.py` + `scripts/tests/test_loop_steps.py` + `docs/rsi/LOOP_STEPS.md`: 12 completed runs, 9 working (median 81 iterations), 9 of 13 steps in every working run, orientation median 23 (min 17, max 34), before first edit median 27 (min 11, max 33), `state_docs` median 9; 31 tests OK on the branch, `ModuleNotFoundError` on the base commit before |
| RSI-013 | branch `feat/loop-checks`, PR #26 | named defect removed: each test file, `test_upstream.py`, the discovery and `check_pr_text.py` was its own tool call (`verify` in 13 of 14 working runs, median 10.5, max 14, 134 iterations on `1dd75f4`; the after-change value is measured on the runs after the merge) | no verify script; 13 of 14 working runs verify one file per call | `scripts/loop_checks.py` + `docs/rsi/LOOP_CHECKS.md` + `scripts/tests/test_loop_checks.py` (55 tests): one call runs the changed tests and `test_upstream.py` — `test_loop_checks.py: ok — 55 tests in 2.4 s`, `test_loop_steps.py: ok — 34 tests in 0.3 s`, `test_upstream.py: ok — 7 tests in 0.7 s`, `checks: 3 of 3 passed in 3.7 s`, exit 0; the same tests on `1dd75f4` fail with `ModuleNotFoundError` |
| RSI-014 | branch `feat/loop-steps-since`, PR #27 | named defect removed: the after-change value could not be produced by the tool (no window on `started_at`) | `python3 scripts/loop_steps.py` summarized every completed run of the job; no after-merge reading recorded; `--since` exited 2 (`unrecognized arguments`) | `scripts/loop_steps.py --since/--until` + 12 new tests + `docs/rsi/LOOP_STEPS.md` after-merge section; first windows: 2 working runs after `59b3ffe` (orientation median 15.5, before first edit median 13), 1 after `1dd75f4` (`ci_wait` 1), 0 after `4ca7a45` |
| RSI-015 | branch `feat/loop-steps-adoption`, PR #PENDING | named defect removed (the window report carried no per-command adoption); values recorded, not claimed | `scripts/loop_steps.py` printed steps, orientation, first edit and the window but no per-command count; windows held 2 / 1 / 0 working runs | `loop_commands_used:` line + `summary.loop_command_adoption` + per-run `commands` + 7 tests: steady-state windows 4 / 3 / 2 / 1 working runs — orientation median 23 on the 4-run window (baseline 23), 29 on the 3-run one, `ci_wait` 1 in every window (4 → 1 met), `verify` 13.5 / 14; adoption `loop_brief.py` 3 of 4, `ci_wait.py` 4 of 4, `loop_checks.py` 3 of 4; every run in the windows was an implementation run or the sync extension |

## Behaviour and speed numbers

Desktop numbers (clicks a minute, task success, timing) follow `docs/benchmarks.md`: every number is bound to the
commit, machine and model it ran on, and a number not measured is not given. RSI metrics above are engineering
signals, not user-facing benchmark claims.
