[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2027-01-02 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-015 — B16: record the steady-state after-merge values of RSI-011 / RSI-012 / RSI-013 and the adoption of each loop command — `scripts/loop_steps.py` prints `loop_commands_used: loop_brief.py in N of M working runs (K calls), ci_wait.py in ..., loop_checks.py in ...` (`summary.loop_command_adoption` in `--json`) so a window number comes with the count of runs that called the command |
| Last accepted change | RSI-015 (PR #PENDING): the adoption line in `scripts/loop_steps.py`, 7 new tests in `scripts/tests/test_loop_steps.py`, the steady-state windows (4 / 3 / 2 / 1 working runs) in `docs/rsi/LOOP_STEPS.md`, and the after-change readings in `LOOP_BRIEF.md`, `CI_WAIT.md`, `LOOP_CHECKS.md` |
| Open pull request | #PR (RSI-015), #22 (sync upstream v0.4.1 — touches safety modules, `.github/workflows/**` and `protocol/fixtures.jsonl`, maintainer only) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | B17 in [RSI_BACKLOG.md](RSI_BACKLOG.md): do a normal RSI change (a plain steady-state run) and re-read `python3 scripts/loop_steps.py --since "2027-01-02 08:37"` — every run in the windows so far was an implementation run or the upstream sync PR #22 extension; B04 needs real desktops; B10 is carried by PR #14 which only the maintainer can merge |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2027-01-02 17:30, `9be3022`): 6 open `upstream` issues (#1, #23; #7–#11 labelled `upstream-fixed`), 1 release
  published (`v0.3.6`, 2026-12-29) and a draft `v0.3.5`, open PR #14 and #22 (both maintainer-only; #22 is
  `[Chore] Sync upstream v0.4.1`, 41 of 41 checks green, mergeable clean, left open because it touches gate.py,
  fixtures and workflows) and the RSI-015 PR; #27 merged at `9be3022`, #26 at `4ca7a45`, #25 at `1dd75f4`,
  #24 at `59b3ffe`, #15 merged at `a176182`, #16 at `5edb0cb`, #17 at `066f7a7`, #18 at `87439af`,
  #19 at `82f321a`, #20 at `b9f332d`, #21 at `f85ec0c`; the upstream delta queue has 8 keys, all recorded in the
  triage ledger (`fixed-label` for #7–#11, `sync-pr` #22 for v0.4.0 and v0.4.1, `issue` #23 for upstream 1158),
  nothing unprocessed; `main` head `9be3022` has 22 of 22 check-runs green
- Loop steps (RSI-010): over 12 completed runs (9 working, 3 short) a working run takes a median 81 tool
  iterations; 9 of 13 steps are in every working run; orientation is median 23 (17–34) and the first edit comes
  after median 27 calls (11–33) — see [LOOP_STEPS.md](LOOP_STEPS.md). Re-read on the same store after three more
  runs (RSI-011: 15 completed, 12 working): median 77 iterations, orientation median 23 (9–34), before first edit
  median 26.5 (2–33) — the numbers did not move on their own; the brief is [LOOP_BRIEF.md](LOOP_BRIEF.md).
  Fresh read on `59b3ffe` (RSI-012, 2027-01-01: 16 completed, 13 working, median 81 iterations): orientation
  median 23 (9–34), before first edit median 26 (2–33); `ci_wait` in 10 of 13 working runs, median 2, max 10 —
  the wait command is [CI_WAIT.md](CI_WAIT.md). Fresh read on `1dd75f4` (RSI-013, 2027-01-02: 17 completed,
  14 working, median 76.5 iterations): orientation median 22.5 (9–34), before first edit median 25 (2–33);
  `verify` in 13 of 14 working runs, median 10.5, max 14, 134 iterations — the verify command is
  [LOOP_CHECKS.md](LOOP_CHECKS.md). Those runs still span before and after the RSI-011/012/013 merges; the
  after-only windows (RSI-014, `--since "<merge committer time>"`) hold 2 working runs after `59b3ffe`
  (orientation median 15.5, before first edit median 13), 1 after `1dd75f4` (`ci_wait` 1, `verify` 16) and 0
  after `4ca7a45` — n = 2 / 1 / 0, and 2 of the 3 runs implemented the script they measure, so the
  steady-state values wait for 3 working runs per window (B16). Steady-state read on 2027-01-02 17:30
  (RSI-015, 20 completed runs, 17 working): 4 working runs after `59b3ffe` (orientation median 23 =
  baseline, before first edit 24.5, iterations 77), 3 after `1dd75f4` (`ci_wait` 1 in all three, `verify`
  median 14, orientation 29), 2 after `4ca7a45` (`verify` 13.5), 1 after `9be3022`; adoption
  (`loop_commands_used:`) `loop_brief.py` 3 of 4 / `ci_wait.py` 4 of 4 / `loop_checks.py` 3 of 4 on the 4-run
  window — and every run in the windows is an implementation run or the upstream sync PR #22 extension
- CI on `753604f`: `overlay`, `core`, `bridge`, `bridge-jiuwen`, `demo-replay`, `driver-patches` (both OS),
  `linux-remote-start` pass; `overlay-macos` cancelled
- CI time baseline (RSI-006): medians 3–470 s over 22 jobs of `tests`; slowest `linux-remote-start` 470 s,
  `driver-patches (windows-latest)` 451 s, `bridge-jiuwen` 379 s — see [CI_JOB_TIMES.md](CI_JOB_TIMES.md)
- Benchmarks: 6 tests listed in [docs/benchmarks.md](../benchmarks.md); cells that say "not run yet" remain empty
- Code: `ts_loc` 39724, `rs_loc` 28576, `py_loc` 210835 (at `5edb0cb` with this branch's files); tests vitest 1904,
  rust 855, pytest 7602, scripts/tests 318

## Open questions for the maintainers

- Whether to delete or publish the stale `v0.3.5` draft (and its `release/v0.3.5` branch) — see
  [release-checklist.md](../release-checklist.md).
- Why `overlay-macos` and `bridge-macos` end `cancelled` at 901–927 s (6 of the last 10 `tests` runs on `main`)
  when their `timeout-minutes` is 10 — see [CI_JOB_TIMES.md](CI_JOB_TIMES.md).
- PR #14 (`docs/`-only PR runs `scripts/tests`) touches `.github/workflows/tests.yml` and waits for a maintainer.

## Where things live

- Metric definitions and reproduce commands: [RSI_BENCHMARKS.md](RSI_BENCHMARKS.md)
- CI job times and the 20% flag: [CI_JOB_TIMES.md](CI_JOB_TIMES.md)
- Loop cost, loop steps, the brief, CI wait and the verify command (local session store): [LOOP_COST.md](LOOP_COST.md), [LOOP_STEPS.md](LOOP_STEPS.md), [LOOP_BRIEF.md](LOOP_BRIEF.md), [CI_WAIT.md](CI_WAIT.md), [LOOP_CHECKS.md](LOOP_CHECKS.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
