[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2027-01-01 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-010 — B11: `scripts/loop_steps.py` names the steps of a working `muekwa-loop` run (13 steps over the 12 completed runs) and records `orientation_iterations_per_working_run` 23 and `iterations_before_first_edit` 27 |
| Last accepted change | RSI-010 (PR #21): `scripts/loop_steps.py`, `scripts/tests/test_loop_steps.py`, `docs/rsi/LOOP_STEPS.md`, state files; 9 of 13 steps repeat in every working run, orientation 23 of a median 81 iterations |
| Open pull request | #21 (RSI-010) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | B12 in [RSI_BACKLOG.md](RSI_BACKLOG.md) (one brief command for the orientation steps: queue vs ledger, the state row, open PRs and check state); then B13 (one CI wait command); B04 needs real desktops; B10 is carried by PR #14 which only the maintainer can merge |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2027-01-01, `b9f332d`): 6 open `upstream` issues (#1, #7–#11, all but #1 labelled `upstream-fixed`), 1 release
  published (`v0.3.6`, 2026-12-29) and a draft `v0.3.5`, open PR #14 (maintainer-only) and #21 (RSI-010); #15 merged
  at `a176182`, #16 at `5edb0cb`, #17 at `066f7a7`, #18 at `87439af`, #19 at `82f321a`, #20 at `b9f332d`; the upstream delta queue has
  5 keys, all recorded in the triage ledger (`fixed-label` for #7–#11), nothing unprocessed
- Loop steps (RSI-010): over 12 completed runs (9 working, 3 short) a working run takes a median 81 tool
  iterations; 9 of 13 steps are in every working run; orientation is median 23 (17–34) and the first edit comes
  after median 27 calls (11–33) — see [LOOP_STEPS.md](LOOP_STEPS.md)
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
- Loop cost and loop steps (local session store): [LOOP_COST.md](LOOP_COST.md), [LOOP_STEPS.md](LOOP_STEPS.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
