[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2026-12-31 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-009 — B08: `scripts/loop_cost.py` records what one `muekwa-loop` run costs (tool iterations, API calls, output tokens, minutes) from the local Hermes session store and flags a run at the 100-iteration cap |
| Last accepted change | RSI-009 (PR #20): `scripts/loop_cost.py`, `scripts/tests/test_loop_cost.py`, `docs/rsi/LOOP_COST.md`, state files; `median_iterations_per_unit` 76 over 11 completed runs |
| Open pull request | #20 (RSI-009) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | B11 in [RSI_BACKLOG.md](RSI_BACKLOG.md) (name which steps repeat in a working run before cutting them); B04 needs real desktops; B10 is carried by PR #14 which only the maintainer can merge |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2027-01-01, `82f321a`): 6 open `upstream` issues (#1, #7–#11, all but #1 labelled `upstream-fixed`), 1 release
  published (`v0.3.6`, 2026-12-29) and a draft `v0.3.5`, open PR #14 (maintainer-only) and #20 (RSI-009); #15 merged
  at `a176182`, #16 at `5edb0cb`, #17 at `066f7a7`, #18 at `87439af`, #19 at `82f321a`; the upstream delta queue has
  5 keys, all recorded in the triage ledger (`fixed-label` for #7–#11), nothing unprocessed
- CI on `753604f`: `overlay`, `core`, `bridge`, `bridge-jiuwen`, `demo-replay`, `driver-patches` (both OS),
  `linux-remote-start` pass; `overlay-macos` cancelled
- CI time baseline (RSI-006): medians 3–470 s over 22 jobs of `tests`; slowest `linux-remote-start` 470 s,
  `driver-patches (windows-latest)` 451 s, `bridge-jiuwen` 379 s — see [CI_JOB_TIMES.md](CI_JOB_TIMES.md)
- Benchmarks: 6 tests listed in [docs/benchmarks.md](../benchmarks.md); cells that say "not run yet" remain empty
- Code: `ts_loc` 39724, `rs_loc` 28576, `py_loc` 210835 (at `5edb0cb` with this branch's files); tests vitest 1904,
  rust 855, pytest 7602, scripts/tests 253

## Open questions for the maintainers

- Whether to delete or publish the stale `v0.3.5` draft (and its `release/v0.3.5` branch) — see
  [release-checklist.md](../release-checklist.md).
- Why `overlay-macos` and `bridge-macos` end `cancelled` at 901–927 s (6 of the last 10 `tests` runs on `main`)
  when their `timeout-minutes` is 10 — see [CI_JOB_TIMES.md](CI_JOB_TIMES.md).
- PR #14 (`docs/`-only PR runs `scripts/tests`) touches `.github/workflows/tests.yml` and waits for a maintainer.

## Where things live

- Metric definitions and reproduce commands: [RSI_BENCHMARKS.md](RSI_BENCHMARKS.md)
- CI job times and the 20% flag: [CI_JOB_TIMES.md](CI_JOB_TIMES.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
