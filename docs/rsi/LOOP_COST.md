[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md)

# Loop cost — the `median_iterations_per_unit` baseline

RSI-009 (B08). `median_iterations_per_unit` is the tool iterations one run of the engineering loop
(`muekwa-loop` cron job) spends on its one unit of work. This page holds the recorded baseline and the rule that
names a costly run; `scripts/loop_cost.py` prints the same table from the local Hermes session store, so the
numbers below are one command away from being re-measured.

## What is measured

- **One run = one unit of work** (`docs/rsi/README.md`: one unit per run, an upstream item or one RSI candidate),
  so the metric is the median of a completed run's tool calls over the recorded runs.
- **Source**: the Hermes session store (`state.db`, table `sessions`), read-only (`?mode=ro`). A finished cron
  run has `source = 'cron'` and a title `<job> · <Mon DD HH:MM>`; a run still in progress has no title yet and
  is not in the table. A run with no `ended_at` (crashed or killed) is excluded and only counted.
- **Iterations**: `tool_call_count` of the session row — one per tool call the model made, which is what the
  loop prompt's 100-iteration cap limits. **Cap**: a run with 100 or more iterations is flagged `cap` in the
  table and counted in `runs_at_or_over_cap` (`--cap` changes it for what-ifs, never for the recorded row).
- **Short run**: under 20 iterations — the runs that looked at the queue and opened nothing. They are counted
  separately because they pull the mean down and are not where the budget goes.
- **Tokens**: `output_tokens` of the run; `cache_read_tokens` is in the JSON but not in the table (it is the
  prompt being re-read on every API call, not output the loop wrote).
- **Local only**: the session store lives on the machine that runs the loop; the numbers are bound to that
  host and the model named in the rows, and nothing is fetched from GitHub or a model.

## Recorded baseline — 2026-01-01, 11 completed runs on this host

Every completed `muekwa-loop` run from the job's first run (2026-12-30 02:57 local, UTC+07:00) to the
2026-12-31 22:19 run; model `deepseek-v4.1-flash` throughout:

| Started (local) | Run | Minutes | Iterations | API calls | Messages | Output tokens | Flag |
|---|---|---|---|---|---|---|---|
| 2026-12-30 02:57 | muekwa-loop · Dec 30 03:28 | 30.2 | 65 | 52 | 118 | 29932 |  |
| 2026-12-30 07:28 | muekwa-loop · Dec 30 08:01 | 32.9 | 87 | 77 | 165 | 39491 |  |
| 2026-12-30 12:01 | muekwa-loop · Dec 30 12:26 | 24.9 | 69 | 56 | 126 | 31049 |  |
| 2026-12-30 16:26 | muekwa-loop · Dec 30 16:46 | 19.6 | 86 | 68 | 155 | 62150 |  |
| 2026-12-30 20:46 | muekwa-loop · Dec 30 21:19 | 32.3 | 77 | 69 | 147 | 35195 |  |
| 2026-12-31 01:19 | muekwa-loop · Dec 31 01:40 | 20.5 | 93 | 74 | 168 | 52664 |  |
| 2026-12-31 05:40 | muekwa-loop · Dec 31 06:14 | 33.3 | 76 | 75 | 127 | 59634 |  |
| 2026-12-31 10:14 | muekwa-loop · Dec 31 10:15 | 1.0 | 12 | 8 | 21 | 3156 |  |
| 2026-12-31 14:16 | muekwa-loop · Dec 31 14:17 | 0.8 | 6 | 5 | 12 | 2487 |  |
| 2026-12-31 18:17 | muekwa-loop · Dec 31 18:19 | 1.6 | 16 | 11 | 28 | 5781 |  |
| 2026-12-31 22:19 | muekwa-loop · Dec 31 22:42 | 22.1 | 88 | 66 | 155 | 46798 |  |

The summary `python3 scripts/loop_cost.py` printed on those runs:

```
Runs: 11 completed `muekwa-loop` runs; one run = one unit of work (`docs/rsi/README.md`).
median_iterations_per_unit: 76 (mean 61.4, min 6, max 93)
runs_at_or_over_cap: 0 of 11 (cap 100)
short_runs_under_20_iterations: 3
median_duration_seconds: 1326.7
median_api_calls: 66
median_output_tokens: 35195
total_output_tokens: 368337
```

## How to read it

- **No run has hit the 100-iteration cap yet.** The highest is 93 (the 2026-12-31 01:19 run) and seven more sit
  between 65 and 88, so the working runs live in the top quarter of the cap. The cap is a ceiling, not a habit;
  a run that approaches it is the one to look at.
- **A working run costs 65–93 iterations, 52–77 API calls and 19.6–33.3 minutes.** Over the 8 runs with 20 or
  more iterations the median is 81.5 iterations, 68.5 API calls, 27.6 minutes and 43 145 output tokens; the
  median of all 11 runs is 76 iterations and 22.1 minutes because the short runs pull it down.
- **3 of 11 runs are short (6, 12, 16 iterations, 0.8–1.6 minutes).** Those are the runs that found nothing
  actionable in the queue and on the backlog, reported it and stopped: 34 iterations and 11 424 output tokens
  between them, 3.1% of the 368 337 total. They are why the mean (61.4) is far below the median (76).
- **Output tokens: median 35 195 per run, 368 337 in total over 11 runs.** `estimated_cost_usd` on every row is
  0 (the loop runs on a plan, not per-token billing), so tokens are the cost measure here.
- **This is a baseline, not a target.** RSI-006's CI table flagged a slow job; this table names no regression
  yet because there is one date range. Once a change claims to make the loop cheaper, the same command on the
  runs after the change is the before/after.

## Reproduce

```sh
python3 scripts/loop_cost.py                 # every completed muekwa-loop run in the local store, table on stdout
python3 scripts/loop_cost.py --json          # the rows and the summary as JSON
python3 scripts/loop_cost.py --db PATH --job NAME --cap 100
```

`scripts/loop_cost.py` needs no token and no network: it opens `$HERMES_STATE_DB` (or the per-user Hermes
`state.db`: `%LOCALAPPDATA%/hermes/state.db` on Windows, `~/.hermes/state.db` on macOS/Linux) read-only, so it
cannot change the store. `scripts/tests/test_loop_cost.py` checks the job-title filter, the unfinished-run
exclusion, the median, the cap rule, the table and the read-only open on a temporary SQLite store (no network,
no real session data), and checks that this page still names the command, the cap and every recorded row.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-009 | branch `feat/loop-cost` | `median_iterations_per_unit` | not recorded; no script, no doc; no run could be shown cheaper or costlier | this page + `scripts/loop_cost.py`: 11 completed runs, median 76 iterations (mean 61.4, max 93), 0 at the cap 100, 3 short runs, median run 22.1 minutes and 35 195 output tokens |
