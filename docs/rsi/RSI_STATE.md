[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2027-01-01 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-011 — B12: `scripts/loop_brief.py` prints the orientation inputs in one call (repo, queue vs ledger, the `RSI_STATE.md` rows, the open PRs and the check state on each PR head and on `main` head); baseline `orientation_iterations_per_working_run` 23 (min 9, max 34) and `iterations_before_first_edit` 26.5 (min 2, max 33) over 15 completed runs (12 working) on `f85ec0c` |
| Last accepted change | RSI-011 (PR #24): `scripts/loop_brief.py`, `scripts/tests/test_loop_brief.py`, `docs/rsi/LOOP_BRIEF.md`, the `BRIEF` rule in `scripts/loop_steps.py` (a brief call counts in `queue_ledger`), state files; one call replaces the orientation reads (median 23 of a median 77 iterations) |
| Open pull request | #24 (RSI-011), #22 (sync upstream v0.4.0 — touches safety modules, `.github/workflows/**` and `protocol/fixtures.jsonl`, maintainer only) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | B13 in [RSI_BACKLOG.md](RSI_BACKLOG.md) (one CI wait command `scripts/ci_wait.py <sha>`: `ci_wait` median 4, max 10 → 1); then measure RSI-011 on the completed runs started after PR #24 merges (`python3 scripts/loop_steps.py`); B04 needs real desktops; B10 is carried by PR #14 which only the maintainer can merge |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2027-01-01, `f85ec0c`): 7 open `upstream` issues (#1, #7–#11, #23; #7–#11 labelled `upstream-fixed`), 1 release
  published (`v0.3.6`, 2026-12-29) and a draft `v0.3.5`, open PR #14 and #22 (both maintainer-only) and #24
  (RSI-011); #15 merged at `a176182`, #16 at `5edb0cb`, #17 at `066f7a7`, #18 at `87439af`, #19 at `82f321a`, #20
  at `b9f332d`, #21 at `f85ec0c`; the upstream delta queue has 7 keys, all recorded in the triage ledger
  (`fixed-label` for #7–#11, `sync-pr` #22 for v0.4.0, `issue` #23 for upstream 1158), nothing unprocessed; `main`
  head `f85ec0c` has 22 of 22 check-runs green
- Loop steps (RSI-010): over 12 completed runs (9 working, 3 short) a working run takes a median 81 tool
  iterations; 9 of 13 steps are in every working run; orientation is median 23 (17–34) and the first edit comes
  after median 27 calls (11–33) — see [LOOP_STEPS.md](LOOP_STEPS.md). Re-read on the same store after three more
  runs (RSI-011: 15 completed, 12 working): median 77 iterations, orientation median 23 (9–34), before first edit
  median 26.5 (2–33) — the numbers did not move on their own; the brief is [LOOP_BRIEF.md](LOOP_BRIEF.md)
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
- Loop cost, loop steps and the brief (local session store): [LOOP_COST.md](LOOP_COST.md), [LOOP_STEPS.md](LOOP_STEPS.md), [LOOP_BRIEF.md](LOOP_BRIEF.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
