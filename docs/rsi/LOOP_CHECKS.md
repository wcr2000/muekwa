[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md) · [Loop steps](LOOP_STEPS.md) · [Loop brief](LOOP_BRIEF.md) · [CI wait](CI_WAIT.md)

# Loop checks — one verify command for a `scripts/` change

RSI-013 (B14). [LOOP_STEPS.md](LOOP_STEPS.md) recorded that `verify` is one of the steps a working
`muekwa-loop` run repeats: a run runs one changed test file per tool call, then `test_upstream.py`, then the
whole `scripts/tests` discovery, then `check_pr_text.py`, and after a fix runs them again. This page describes
`scripts/loop_checks.py`, which runs the changed tests and the PR text check inside one call:

```sh
python3 scripts/loop_checks.py                       # changed scripts/tests files + their scripts' tests + test_upstream.py
python3 scripts/loop_checks.py --pr-event event.json  # also run scripts/check_pr_text.py on a pull request event file
python3 scripts/loop_checks.py --all                 # the whole scripts/tests discovery as one check
python3 scripts/loop_checks.py --only test_ci_wait.py,test_loop_steps.py
python3 scripts/loop_checks.py --list                # print the checks and exit
python3 scripts/loop_checks.py --json                # one JSON object
```

## What it runs

| Input | Rule |
|---|---|
| changed files | `git diff --name-only <base>` (committed, staged and unstaged; default base `origin/main`, falls back to `HEAD`) plus `git ls-files --others --exclude-standard` (untracked) |
| a changed `scripts/tests/test_*.py` | that file, as one check `python3 -m unittest <file>` |
| a changed `scripts/<name>.py` | `scripts/tests/test_<name>.py` when the file exists (`-` becomes `_`) |
| anything else (docs, tests, workflows) | no test of its own |
| `scripts/tests/test_upstream.py` | always added: it is the cheap whole-repo name rule (under a second) |
| `--all` | `python3 -m unittest discover -s scripts/tests` as one check instead of the list |
| `--only a.py,b.py` | those test files instead of the changed ones (bare names are read under `scripts/tests/`) |
| `--pr-event FILE` | adds one last check `python3 scripts/check_pr_text.py <FILE>` on a pull request event JSON (`title`, `body`) |
| `--timeout` | seconds one check may take, default 240; a timed-out check is a failed check |
| `--list` | prints the `argv` of each check and exits 0 without running anything |

## Rules it applies

| Output | Rule |
|---|---|
| a `unittest` check | passed when the exit code is 0 **and** the output carries `Ran N tests in Xs`; the row prints `N tests` (with `(K skipped)` and the failure/error counts when present) and the time |
| a failed check | the last 12 non-empty lines of its output are printed indented under its row, so the failure is readable without a second call |
| `pr-text` | passed when `check_pr_text.py` exits 0 (`template followed`); a bad title or an empty section fails with its own lines |
| summary line | `checks: N of M passed in X s` |
| exit code | `0` every check passed; `1` at least one check failed; `2` the changed files could not be listed (not a git checkout) or an `--only` file does not exist (the reason goes to stderr) |
| `--json` | one object: `root`, `checks` (each `name`, `argv`, `passed`, `exit_code`, `tests`, `skipped`, `failures`, `errors`, `seconds`, `timed_out`, `detail`, `tail`), `passed`, `total`, `seconds` |

Read-only and offline: it runs the test files in the checkout, starts no network call and writes nothing.

## Baseline it replaces — 2027-01-02

| Metric | Baseline | What the command covers |
|---|---|---|
| `verify` calls per working run | median 10.5 (max 14) over 14 working runs of 17 completed on `1dd75f4`; `verify` in 13 of 14 working runs, 134 iterations (13.1% of the working iterations); median 10 among the runs that verify | the changed test files, `test_upstream.py`, the full discovery and `check_pr_text.py` in one call per round |
| the earlier read on `f85ec0c` | 12 completed runs, 9 working: `verify` in 9 of 9, median 10, 89 iterations (12.3%) | the same |

The metric is measured on the **completed runs started after the merge**: `python3 scripts/loop_steps.py` over
the sessions in the local store. Target from the backlog: `verify` median 10.5 → 4 or fewer calls per working
run. `scripts/loop_steps.py` has a `LOOP_CHECKS` rule that counts a `loop_checks.py` call in `verify` (the step
it replaces); running `test_loop_checks.py` is still `verify` too.

After-change reading (RSI-015, 2027-01-02 17:30 — steady state): `python3 scripts/loop_steps.py --since
"2027-01-02 04:19"` (the committer time of the merge `4ca7a45`) holds **2 working runs**, started 08:21 and
12:37: `verify` 13 and 14 → median **13.5** (baseline 10.5 — the target 4 or fewer is not met yet), iterations
80 and 110, orientation 29 and 38. Adoption (`loop_commands_used:`): `loop_checks.py` in **1 of 2** working
runs (7 calls) — the 08:21 run wrote the `--since` window (RSI-014) and the 12:37 run was the upstream sync
PR #22 extension, so neither is a plain steady-state verify round; `loop_brief.py` 2 of 2 (6 calls),
`ci_wait.py` 2 of 2 (5 calls). The window needs a third working run, and the reading needs runs that do a
normal RSI change rather than build a script; [LOOP_STEPS.md](LOOP_STEPS.md) holds the table.

## Reproduce

```sh
python3 scripts/loop_checks.py --list          # what the current diff would run
python3 scripts/loop_checks.py                 # run them
python3 scripts/loop_checks.py --only test_loop_checks.py,test_loop_steps.py
python3 scripts/loop_checks.py --root PATH --base origin/main
```

`scripts/tests/test_loop_checks.py` runs the script on fake runners (a failing check, a timeout, a missing
Python) and tiny temporary trees (a passing and a failing test file, a `--list`, a `--json`, a missing `--only`
file, a folder that is not a checkout, a real `--pr-event` through `check_pr_text.py`), plus two temporary git
checkouts for the changed-file list, and it reads this page (no network).

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-013 | branch `feat/loop-checks` | named defect removed: each test file, `test_upstream.py`, the discovery and `check_pr_text.py` was its own tool call (`verify` median 10.5, max 14 over 14 working runs on `1dd75f4`; median 10 over 12 runs on `f85ec0c`) | 13 of 14 working runs verify with a median 10.5 calls, 134 iterations | `scripts/loop_checks.py` runs the changed tests and `test_upstream.py` in one call; the after-change value is measured with `python3 scripts/loop_steps.py` on the runs started after the merge |
