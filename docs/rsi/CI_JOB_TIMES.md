[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md)

# CI job times — the `ci_median_seconds` baseline

RSI-006 (B07). `ci_median_seconds` is the wall time of each job of the `tests` workflow on `main`. This page holds
the recorded baseline and the rule that flags a slowdown; `scripts/ci_times.py` prints the same table for the
current runs, so the numbers below are one command away from being re-measured.

## What is measured

- **Wall time of a job** = `completed_at - started_at` as the GitHub API reports it, in seconds (the job's own
  run time, not the time a run waited in the queue).
- **Window**: the 10 newest completed `tests` workflow runs on `main` (`push` runs; a run that was cancelled
  overall is still a run). The newest run is "now"; the **older 9 runs** give each job its **median**. The newest
  run is never part of its own baseline.
- **Not timed**: `skipped`, `cancelled`, `neutral` and `stale` jobs (they did not run), and jobs without both
  timestamps. A job that ran and failed is timed like any other.
- **Flag**: the newest run is **over 20%** slower than the job's median **and** at least **30 s** slower.
  Both are needed: the `bridge` aggregator job going from 3 s to 5 s is +67% and is not a regression, while
  `bridge-tests (3)` going from 181 s to 277 s (+53%, +96 s) is.
- A job only the newest run has is listed as `new` (no median, no flag); a job the newest run did not time keeps
  its median and reads `not timed`.

## Recorded baseline — 2026-12-31, window of 10 runs on `main`

The window (newest first; every one of these ran `tests.yml` in full because they are pushes to `main`):

| Run | Commit | Created (UTC) | Conclusion | Jobs not `success` |
|---|---|---|---|---|
| 52767066157 | `5edb0cb` | 2026-12-30T14:11:08Z | failure | `overlay-macos` cancelled (901 s) |
| 52723956374 | `a176182` | 2026-12-30T09:44:59Z | success | — |
| 52649706397 | `e7cd10d` | 2026-12-30T00:53:15Z | failure | `overlay-macos`, `bridge-macos` cancelled (901 s, 927 s) |
| 52602733927 | `5b76c93` | 2026-12-29T20:03:18Z | failure | `overlay-macos`, `bridge-macos` cancelled (901 s) |
| 52602117598 | `b0a1a57` | 2026-12-29T19:59:54Z | failure | `core` and `core-windows` failed; `overlay-macos` cancelled (901 s) |
| 52557988129 | `ace123d` | 2026-12-29T15:57:11Z | failure | `core`, `core-windows`, `bridge-tests (3)`, `bridge` failed; `bridge-macos` cancelled (901 s) |
| 52493993782 | `baac4f3` | 2026-12-29T09:45:01Z | failure | `overlay-macos`, `bridge-macos` cancelled (901 s) |
| 52470483882 | `4eba6a2` | 2026-12-29T07:10:36Z | failure | `qa-demo` failed |
| 52455245891 | `2c9a2f1` | 2026-12-29T05:17:19Z | success | — |
| 52452754683 | `3d67b47` | 2026-12-29T04:58:13Z | success | — |

The table `python3 scripts/ci_times.py` printed on those runs (newest run `52767066157` against the median of
the older 9):

| Job | Median s | Runs | Latest s | Change | Flag |
|---|---|---|---|---|---|
| actionlint | 5 | 9 | 4 | -20% |  |
| bridge | 3 | 9 | 5 | +67% |  |
| bridge-jiuwen / bridge-jiuwen | 379 | 9 | 445 | +17% |  |
| bridge-linux-stream | 84 | 9 | 87 | +4% |  |
| bridge-macos | 79 | 5 | 77 | -3% |  |
| bridge-tests (0) | 288 | 9 | 221 | -23% |  |
| bridge-tests (1) | 240 | 9 | 238 | -0.8% |  |
| bridge-tests (2) | 307 | 9 | 261 | -15% |  |
| bridge-tests (3) | 181 | 9 | 277 | +53% | flag |
| bridge-windows | 85 | 9 | 95 | +12% |  |
| changes | 6 | 9 | 5 | -17% |  |
| core | 264 | 9 | 281 | +6% |  |
| core-windows | 275 | 9 | 217 | -21% |  |
| demo-replay | 317 | 9 | 295 | -7% |  |
| driver-patches (ubuntu-latest) | 23 | 9 | 28 | +22% |  |
| driver-patches (windows-latest) | 451 | 9 | 478 | +6% |  |
| linux-remote-start | 470 | 9 | 468 | -0.4% |  |
| overlay | 107 | 9 | 81 | -24% |  |
| overlay-macos | 382 | 5 | — | not timed |  |
| overlay-windows | 155 | 9 | 144 | -7% |  |
| qa-demo | 345 | 9 | 333 | -3% |  |
| ui-linux-smoke | 190 | 9 | 187 | -2% |  |

Window: 10 completed `tests` runs on main; newest 52767066157 (5edb0cb, failure); baseline = median of the older 9.
Rule: flagged when the newest run is over 20% and at least 30 s above the median.
Flagged: bridge-tests (3) 277 s vs 181 s median (+53%).

## How to read it

- **The slowest jobs are the long poles**: `linux-remote-start` 470 s, `driver-patches (windows-latest)` 451 s,
  `bridge-jiuwen / bridge-jiuwen` 379 s, `qa-demo` 345 s, `demo-replay` 317 s, `bridge-tests (2)` 307 s. These
  are the jobs to watch for a regression; the median column is the reference, not a target.
- **`bridge-tests (3)` is flagged on the newest run** (+53%, 181 s → 277 s). Four shards share the work, so one
  shard's time partly follows how many test files landed in it; the flag says "look", not "broken" — it was
  `success` on that run.
- **The macOS jobs are only in 5 of the 9 baseline runs.** `overlay-macos` and `bridge-macos` end `cancelled`
  after 901–927 s in 6 of the 10 runs (the `tests.yml` job timeout is 10 min, so the 15 min mark is something
  else — not established here). A cancelled job is not timed, so their medians (382 s, 79 s) come from the runs
  where they completed.
- **A run reads `failure` when only a macOS job was cancelled.** The newest run (`52767066157`, `5edb0cb`)
  has 21 of 22 jobs `success` and reads `failure`; the only other job state is `overlay-macos` `cancelled`. Same
  for `52649706397`, `52602733927` and `52493993782`. Read the job list, not just the run badge, before calling
  `main` red.

## Reproduce

```sh
python3 scripts/ci_times.py                 # window of 10 completed tests runs on main, table on stdout
python3 scripts/ci_times.py --runs 5        # a smaller window (newest run + 4 baseline runs)
python3 scripts/ci_times.py --json          # the window and the rows as JSON
```

The token is found the way `scripts/rsi_metrics.py` finds it (`upstream/github_api.py`); the run takes ~17 s
(one API read per run for its jobs). `scripts/tests/test_ci_times.py` checks the median, the exclusions, the
two-part flag and the table on fake API answers (no network), and checks that this page still names the command,
the 20% rule and every job row in the table above.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-006 | branch `feat/ci-job-times` | `ci_median_seconds` | not recorded; no script, no doc, nothing flagged a slow job | this page + `scripts/ci_times.py`: 22 jobs timed, medians 3–470 s over 9 baseline runs, newest run `52767066157` flags `bridge-tests (3)` (+53%) |
