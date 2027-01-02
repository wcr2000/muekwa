[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md) · [Loop cost](LOOP_COST.md)

# Loop steps — where the iterations of a `muekwa-loop` run go

RSI-010 (B11). RSI-009 recorded how many tool iterations a loop run spends
([LOOP_COST.md](LOOP_COST.md): median 76 over 11 runs, working runs at 65–93 against the 100-iteration cap)
but not what those iterations are. This page names the steps: `scripts/loop_steps.py` reads the tool calls of
each completed `muekwa-loop` run from the local Hermes session store (read-only), puts every call into one
step, and prints the breakdown, the steps that appear in every working run, and the two numbers the next
change is measured against.

## What is measured

- **One run = one unit of work** (`docs/rsi/README.md`), the same run [LOOP_COST.md](LOOP_COST.md) counts.
- **Source**: the Hermes session store (`state.db`, table `messages`), read-only (`?mode=ro`). A completed
  run's session is titled `<job> · <Mon DD HH:MM>` (`source = 'cron'`); an unfinished run is excluded and
  only counted. Only `active = 1` messages are read: a compacted session keeps a second (inactive) copy of
  every earlier message, and counting both doubled one run from 76 to 192 calls. **The session id is never
  printed** and is left out of `--json`.
- **Working run**: a completed run with at least 20 tool calls (`--min-iterations`). A short run — the runs
  that looked at the queue and opened nothing (6, 12, 16 iterations) — is in the run table and counted, not
  in the medians.
- **Orientation** (`orientation_iterations_per_working_run`): the tool calls of one working run in the four
  steps that read inputs which are the same on every run — `queue_ledger + state_docs + repo_orient +
  github_read`.
- **Before first edit** (`iterations_before_first_edit`): the tool calls of one working run before its first
  `edit` call (`patch`, `write_file` or `skill_manage`). A run that never edits is counted in
  `runs_with_an_edit` and left out of that median.
- **Local only**: the numbers are bound to the host that runs the loop and to the model named in the rows;
  nothing is fetched from GitHub or a model.

## Step rules (applied in this order)

| Tool call | Step |
|---|---|
| `patch` / `write_file` whose path holds `pr_body` (or `pr-body`) | `pr_text` |
| any other `patch` / `write_file` / `skill_manage` | `edit` |
| `search_files` | `code_read` |
| `read_file` on `queue.jsonl`, `triage.jsonl` or `delta_state.json` | `queue_ledger` |
| `read_file` on `docs/rsi/`, `AGENTS.md`, `CONTRIBUTING.md`, `UPSTREAM.md`, `docs/benchmarks.md`, `LOOP_COST`, `LOOP_STEPS` or `release-checklist` | `state_docs` |
| any other `read_file` | `code_read` |
| `terminal` / `execute_code` with `-X PUT .../merge`, `/pulls/<n>/merge` or `git push origin --delete` | `merge` |
| ... with `-X POST .../pulls`, `check_pr_text` or `pr_body` | `pr_text` |
| ... with `git add`, `git commit` or `git push` | `commit_push` |
| ... with `loop_brief.py` (not `test_loop_brief.py`, which is a `verify` run) | `queue_ledger`: the brief takes the place of the queue, state-row, git and GitHub reads |
| ... with `ci_wait.py` (not `test_ci_wait.py`) | `ci_wait`: the wait takes the place of the `sleep` + check-runs poll sequence |
| ... with `loop_checks.py` (not `test_loop_checks.py`, which is a `verify` run) | `verify`: the command runs the changed tests and `check_pr_text.py` in one call |
| ... with a test or check command (`unittest`, `pytest`, `vitest`, `cargo test/clippy/check`, `scripts/test.sh`, `rsi_metrics.py`, `contract_coverage.py`, `ci_times.py`, `loop_cost.py`, `loop_steps.py`, `npm test/run`, `check_left_out`, `--check`) and no GitHub URL | `verify` |
| ... with `sleep <n>` or `time.sleep(` | `ci_wait` |
| ... naming the queue files | `queue_ledger` |
| ... with `api.github.com` or `github.com/repos`: `-X POST/PATCH/PUT/DELETE` | `github_write` |
| ... with `api.github.com` or `github.com/repos` otherwise | `github_read` |
| ... naming a state document | `state_docs` |
| ... with `git fetch/log/status/branch/rev-parse/ls-remote/diff/show/checkout/merge/worktree` | `repo_orient` |
| ... with `sed`, `grep`, `rg`, `ls`, `find`, `head`, `tail`, `cat`, `wc`, `nl`, `awk`, `cut`, `zipfile`/`unzip`, `git ls-files`, `python3 -c` or `Path(` | `code_read` |
| anything else | `other` |

A `patch` / `write_file` is put in `pr_text` by its **path** alone, never by its content: the first run of
this script matched the word `pull_request` inside the prose it wrote to `scripts/rsi_metrics.py` and
counted two edits as PR text.

## Recorded baseline — 2027-01-01, 12 completed runs on this host (9 working)

Every completed `muekwa-loop` run from 2026-12-30 02:57 local to 2027-01-01 02:42 local; model
`deepseek-v4.1-flash` throughout. The table `python3 scripts/loop_steps.py` printed:

| Step | Iterations | Working runs | Median per run | Share | What it is |
|---|---|---|---|---|---|
| edit | 160 | 9 of 9 | 20 | 22.2% | patch / write_file / skill_manage (code, tests, docs) |
| code_read | 102 | 9 of 9 | 11 | 14.1% | read source, tests, workflows or CI logs; search the tree |
| state_docs | 92 | 9 of 9 | 9 | 12.7% | read the RSI state docs, AGENTS/CONTRIBUTING/UPSTREAM, the benchmark table or the release checklist |
| verify | 89 | 9 of 9 | 10 | 12.3% | run the test suites or a check script (unittest, pytest, vitest, cargo, rsi_metrics, check_pr_text, ...) |
| github_read | 79 | 8 of 9 | 7 | 10.9% | GitHub API read: open PRs and issues, check runs, runs, job lists |
| commit_push | 41 | 9 of 9 | 5 | 5.7% | git add / commit / push |
| ci_wait | 41 | 9 of 9 | 4 | 5.7% | sleep or poll for CI to finish |
| repo_orient | 38 | 9 of 9 | 4 | 5.3% | git fetch / log / status / branch / diff / rev-parse / worktree |
| pr_text | 38 | 9 of 9 | 4 | 5.3% | write the PR body, run check_pr_text.py or POST the pull request |
| queue_ledger | 15 | 9 of 9 | 2 | 2.1% | read the upstream delta queue, triage ledger or delta state |
| merge | 15 | 8 of 9 | 2 | 2.1% | PUT .../merge, or delete the merged branch |
| other | 7 | 2 of 9 | 0 | 1.0% | anything else (a local analysis script, a worktree remove, ...) |
| github_write | 5 | 3 of 9 | 0 | 0.7% | GitHub API write: open an issue or post a label or comment |

| Started (local) | Run | Iterations | Orientation | Before first edit | edit | verify | ci_wait |
|---|---|---|---|---|---|---|---|
| 2026-12-30 02:57 | muekwa-loop · Dec 30 03:28 | 65 | 23 | 32 | 10 | 2 | 7 |
| 2026-12-30 07:28 | muekwa-loop · Dec 30 08:01 | 87 | 30 | 33 | 10 | 7 | 10 |
| 2026-12-30 12:01 | muekwa-loop · Dec 30 12:26 | 69 | 22 | 27 | 8 | 12 | 4 |
| 2026-12-30 16:26 | muekwa-loop · Dec 30 16:46 | 86 | 31 | 26 | 21 | 9 | 3 |
| 2026-12-30 20:46 | muekwa-loop · Dec 30 21:19 | 77 | 34 | 31 | 13 | 6 | 5 |
| 2026-12-31 01:19 | muekwa-loop · Dec 31 01:40 | 93 | 24 | 23 | 29 | 18 | 2 |
| 2026-12-31 05:40 | muekwa-loop · Dec 31 06:14 | 76 | 17 | 11 | 24 | 10 | 6 |
| 2026-12-31 10:14 | muekwa-loop · Dec 31 10:15 | 12 | 10 | — | 0 | 0 | 0 |
| 2026-12-31 14:16 | muekwa-loop · Dec 31 14:17 | 6 | 6 | — | 0 | 0 | 0 |
| 2026-12-31 18:17 | muekwa-loop · Dec 31 18:19 | 16 | 14 | — | 0 | 0 | 1 |
| 2026-12-31 22:19 | muekwa-loop · Dec 31 22:42 | 88 | 20 | 20 | 25 | 11 | 2 |
| 2027-01-01 02:42 | muekwa-loop · Jan 01 02:59 | 81 | 23 | 30 | 20 | 14 | 2 |

The summary lines `python3 scripts/loop_steps.py` printed:

```
Runs: 12 completed `muekwa-loop` runs; 9 working (>= 20 iterations), 3 short; one run = one unit of work (`docs/rsi/README.md`).
median_iterations_per_working_run: 81 (min 65, max 93)
steps_repeated_in_every_working_run: 9 of 13: queue_ledger, state_docs, repo_orient, code_read, edit, verify, pr_text, commit_push, ci_wait
orientation_iterations_per_working_run: 23 (min 17, max 34; queue_ledger + state_docs + repo_orient + github_read)
iterations_before_first_edit: 27 (min 11, max 33; 9 of 9 working runs edit something)
```

## How to read it

- **Nine of the thirteen steps are in every working run**: `queue_ledger`, `state_docs`, `repo_orient`,
  `code_read`, `edit`, `verify`, `pr_text`, `commit_push`, `ci_wait`. `github_read` is in 8 of 9 and `merge`
  in 8 of 9 (one run opened nothing new); `github_write` only appears when an upstream issue is opened.
- **About a third of a working run is the same setup before anything is written.** Orientation takes 17–34
  calls per working run (median 23) of a median 81, and the first edit comes after 11–33 calls (median 27).
  The largest reliable block inside it is `state_docs` (median 9, max 20): the five state files
  `RSI_BENCHMARKS.md`, `RSI_BACKLOG.md`, `RSI_STATE.md`, `RSI_MEMORY.md` and `RSI_CHANGELOG.md` are read in
  all 9 working runs and `RSI_EXPERIMENTS.md` in 8 of 9 — the same files at the start of every run, often
  more than once in one run (counted by the file path in the `state_docs` calls over the 9 runs:
  `RSI_EXPERIMENTS.md` 15, `RSI_BENCHMARKS.md` 15, `RSI_BACKLOG.md` 14, `RSI_STATE.md` 13, `RSI_MEMORY.md` 12,
  `RSI_CHANGELOG.md` 12).
- **What the run is for**: `edit` 22.2%, `code_read` 14.1% and `verify` 12.3% of all working iterations — the
  task itself. `verify` is a median 10 calls because a run runs the check script, fixes, and runs it again.
- **`ci_wait` is 9 of 9 working runs** (median 4, max 10): each poll of the check runs is its own tool call.
- **The next cut, named from the table** (rows added to `RSI_BACKLOG.md`, no code yet):
  - **B12 — one brief command**: a `scripts/loop_brief.py` that prints in one call the queue keys not yet in
    the ledger, the current `RSI_STATE.md` row, the open PRs and the check state on the PR head and on `main`
    head. It replaces `queue_ledger` (2) + `state_docs` (9) + `repo_orient` (4) and most of `github_read` (7)
    — target `orientation_iterations_per_working_run` 23 → 8 or less and `iterations_before_first_edit`
    27 → 12 or less.
  - **B13 — one CI wait command**: a `scripts/ci_wait.py <sha>` that polls the check runs and exits when they
    settle — target `ci_wait` median 4 (max 10) → 1.
- **This is a baseline, not a target.** After a change claims to cut iterations, the same command on the runs
  after the change is the before/after.

## Reproduce

```sh
python3 scripts/loop_steps.py                       # step table, run table and the summary lines
python3 scripts/loop_steps.py --json                # runs (no session id), step counts and summary as JSON
python3 scripts/loop_steps.py --db PATH --job NAME --min-iterations 20
python3 scripts/loop_steps.py --since "2027-01-01 19:46"          # only the runs started at or after that local time
python3 scripts/loop_steps.py --since "2027-01-01 19:46" --until "2027-01-02 04:19"
python3 scripts/loop_steps.py --since "2027-01-02 00:02" | tail -1   # the loop_commands_used: line (adoption, RSI-015)
```

`scripts/loop_steps.py` needs no token and no network: it opens `$HERMES_STATE_DB` (or the per-user Hermes
`state.db`: `%LOCALAPPDATA%/hermes/state.db` on Windows, `~/.hermes/state.db` on macOS/Linux) read-only, so it
cannot change the store. `scripts/tests/test_loop_steps.py` checks every classification rule on a temporary
SQLite store shaped like the Hermes tables (no network, no real session data), the inactive-duplicate filter,
working vs short runs, the medians, the first-edit index, the JSON shape, the window options, the read-only open,
and that this page still names the command, the steps and every recorded row.

## After-merge windows — the after-change value

The runs that count for a change are the completed runs **started after the merge commit** (RSI-014). `--since`
keeps only the runs whose `started_at` is at or after the local time given (`YYYY-MM-DD[ HH:MM[:SS]]`; a date
alone is 00:00); `--until` keeps the runs strictly before it; both may be given together. The report prints a
`window:` line first, `--json` carries `since` and `until`, an unreadable time exits 2 and a window with no run
exits 1 with the window named. The merge's committer time and the `after_merge` value of that merge:

```sh
git log -1 --format=%cd --date=format:'%Y-%m-%d %H:%M' 59b3ffe     # 2027-01-01 19:46
python3 scripts/loop_steps.py --since "2027-01-01 19:46"          # the after_merge value of 59b3ffe
```

First after-merge reading, 2027-01-02 (18 completed runs, 15 working; older runs before the windows are still in
the all-run totals):

| Change merged | Merge commit | Committer time (local) | Window `--since` | Working runs in the window | Reading |
|---|---|---|---|---|---|
| RSI-011 loop brief | `59b3ffe` | 2027-01-01 19:46:32 | `2027-01-01 19:46` | 2 (23:47, 04:03) | orientation 14 and 17 → median 15.5 (baseline 23); before first edit 21 and 5 → median 13 (baseline 26.5); iterations 65 and 74 → median 69.5 |
| RSI-012 CI wait | `1dd75f4` | 2027-01-02 00:02:40 | `2027-01-02 00:02` | 1 (04:03) | `ci_wait` 1 call (baseline median 4, max 10); `verify` 16 |
| RSI-013 verify command | `4ca7a45` | 2027-01-02 04:19:52 | `2027-01-02 04:19` | 0 completed | not measurable yet — the command exits 1 and names the empty window |

Steady-state reading, 2027-01-02 17:30 (20 completed runs, 17 working; the window of `1dd75f4` now holds 3
working runs, `59b3ffe` 4, `4ca7a45` 2, `9be3022` 1):

| Window `--since` | Working runs | Runs (started) | Iterations | Orientation | Before first edit | `ci_wait` | `verify` | `loop_brief.py` used | `ci_wait.py` used | `loop_checks.py` used |
|---|---|---|---|---|---|---|---|---|---|---|
| `2027-01-01 19:46` | 4 | 23:47, 04:03, 08:21, 12:37 | 77 (65–110) | 23 (14–38) | 24.5 (5–32) | 1 | 13.5 | 3 of 4 (9 calls) | 4 of 4 (11 calls) | 3 of 4 (16 calls) |
| `2027-01-02 00:02` | 3 | 04:03, 08:21, 12:37 | 80 (74–110) | 29 (17–38) | 28 (5–32) | 1 | 14 | 2 of 3 (6 calls) | 3 of 3 (6 calls) | 2 of 3 (15 calls) |
| `2027-01-02 04:19` | 2 | 08:21, 12:37 | 95 (80–110) | 33.5 (29–38) | 30 (28–32) | 1 | 13.5 | 2 of 2 (6 calls) | 2 of 2 (5 calls) | 1 of 2 (7 calls) |
| `2027-01-02 08:37` | 1 | 12:37 | 110 | 38 | 32 | 1 | 14 | 1 of 1 (2 calls) | 1 of 1 (1 call) | 0 of 1 (0 calls) |

- **Read the run count with the number — and what each run was.** The three runs in the `1dd75f4` window
  are all implementation runs, not steady-state loop runs: 04:03 wrote `loop_checks.py` (RSI-013), 08:21
  wrote the `--since` window (RSI-014), and 12:37 extended the upstream sync PR #22 to v0.4.1 (110 iterations,
  17 GitHub reads, 38 orientation calls — a conflict resolution, not an RSI docs unit). The `59b3ffe` window
  adds 23:47, which wrote `ci_wait.py` (RSI-012). So no run in any window yet is a plain steady-state run,
  and 3–4 runs of mixed kinds are not a median worth quoting on their own.
- **What the numbers say**: `ci_wait` 4 → 1 holds in every window (every run calls `ci_wait.py`); the brief
  cut `state_docs` (9 → 4) and `github_read` (7 → 3) but orientation did not fall (23 → 29) because
  `repo_orient` rose (4 → 8, branch and worktree bookkeeping in the implementation runs); `verify` did not
  fall either (10.5 → 14) — both runs that called `loop_checks.py` were implementing or testing it.
  A steady-state median needs at least 3 plain runs after `9be3022` (B16 / B17 in `RSI_BACKLOG.md`).
- **The adoption line**: `loop_commands_used: loop_brief.py in 3 of 4 working runs (9 calls), ci_wait.py in
  4 of 4 working runs (11 calls), loop_checks.py in 3 of 4 working runs (16 calls)` (the `59b3ffe` window) is
  printed by `scripts/loop_steps.py` (RSI-015) and carried in `--json` as `summary.loop_command_adoption`
  (per-run `commands`). It counts a working run whose `terminal` / `execute_code` arguments name the script —
  running its test file or editing the script does not count (the `BRIEF` / `CI_WAIT` / `LOOP_CHECKS`
  lookbehinds).
- **Why a window by `started_at`**: the world the run saw is fixed when it starts — a merge that lands while a
  run is in flight cannot have changed that run.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-010 | branch `feat/loop-steps` | `orientation_iterations_per_working_run` and `iterations_before_first_edit` (recorded) | not recorded; no script, no doc; nothing said which steps a working run repeats | this page + `scripts/loop_steps.py`: 12 completed runs, 9 working (median 81 iterations), 9 of 13 steps in every working run, orientation median 23 (17–34), before first edit median 27 (11–33), `state_docs` median 9 |
| RSI-014 | branch `feat/loop-steps-since` | named defect removed: the after-change value could not be produced by the tool (no window on `started_at`) | the step table covered every completed run of the job, before and after a merge mixed together | `scripts/loop_steps.py --since/--until`; first after-merge windows recorded above (2 / 1 / 0 runs) |
| RSI-015 | branch `feat/loop-steps-adoption` | named defect removed: nothing said whether a run in the window called `loop_brief.py`, `ci_wait.py` or `loop_checks.py`, so a step count could not tell an adopted command from a skipped one | the report had steps, orientation, first edit and the window but no per-command count; windows held 2 / 1 / 0 working runs | `loop_commands_used:` line + `summary.loop_command_adoption` + per-run `commands`; steady-state windows (4 / 3 / 2 / 1 runs) recorded above with their adoption: `ci_wait` 4 → 1 in every window, orientation 23 → 29 (unchanged in the 4-run window), `verify` 10.5 → 14 |
