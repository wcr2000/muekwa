[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2026-12-30 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-004 — B05: `scripts/rsi_metrics.py` prints the `RSI_BENCHMARKS.md` block for the current commit in one command, and counts `py_loc` as every tracked line instead of the last xargs batch |
| Last accepted change | RSI-004 (PR #15): `scripts/rsi_metrics.py` + `scripts/tests/test_rsi_metrics.py`; `manual_steps_per_evaluate` 16 → 1 |
| Open pull request | #15 (RSI-004) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | top-ranked item in [RSI_BACKLOG.md](RSI_BACKLOG.md) (B03, then B07) |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2026-12-30, `e7cd10d`): 6 open `upstream` issues (#1, #7–#11), 1 release published (`v0.3.6`, 2026-12-29) and a
  draft `v0.3.5`, open PRs #14 and #15, check-runs on `e7cd10d` 20 of 22 green (`bridge-macos`, `overlay-macos`
  cancelled)
- CI on `753604f`: `overlay`, `core`, `bridge`, `bridge-jiuwen`, `demo-replay`, `driver-patches` (both OS),
  `linux-remote-start` pass; `overlay-macos` cancelled
- Benchmarks: 6 tests listed in [docs/benchmarks.md](../benchmarks.md); cells that say "not run yet" remain empty
- Code: `ts_loc` 39671, `rs_loc` 28494, `py_loc` 37283; tests vitest 1900, rust 852, pytest 7593

## Open questions for the maintainers

- How `v0.3.6` (2026-12-29) was signed and published, and the checklist the three release workflows expect
  (`release-check.yml`, `release-installed.yml`, `build.yml`) — B03.
- Whether the `overlay-macos` cancellation on `753604f` was a timeout or a re-run that replaced it.

## Where things live

- Metric definitions and reproduce commands: [RSI_BENCHMARKS.md](RSI_BENCHMARKS.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
