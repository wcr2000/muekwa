[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2026-12-30 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-003 — B10: a `docs/`-only pull request runs `docs-tests`, the build scripts' tests in `scripts/tests` that read every tracked file |
| Last accepted change | RSI-002 (PR #13): the flaky `test_browser_reports_form_activity` wait names why it failed and no longer fails on a cold Chrome start |
| Open pull request | #14 (RSI-003): a `docs/`-only pull request runs `docs-tests`; open for the maintainer because it touches `.github/workflows/tests.yml` |
| Next iteration | top-ranked item in [RSI_BACKLOG.md](RSI_BACKLOG.md) (B03, then B05) |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2026-12-30): 5 open `upstream` issues (#1, #7–#11 from the old `watch.py`), 0 open upstream PRs, PR #14 (RSI-003) awaiting the maintainer
- CI on `753604f`: `overlay`, `core`, `bridge`, `bridge-jiuwen`, `demo-replay`, `driver-patches` (both OS),
  `linux-remote-start` pass; `overlay-macos` cancelled
- Benchmarks: 6 tests listed in [docs/benchmarks.md](../benchmarks.md); cells that say "not run yet" remain empty
- Code: `ts_loc` 39671, `rs_loc` 28494, `py_loc` 37283; tests vitest 1900, rust 852, pytest 7593

## Open questions for the maintainers

- When the first release ships, which workflow signs and publishes it (`release-check.yml`, `release-installed.yml`,
  `build.yml`) and what the first tag should be.
- Whether the `overlay-macos` cancellation on `753604f` was a timeout or a re-run that replaced it.

## Where things live

- Metric definitions and reproduce commands: [RSI_BENCHMARKS.md](RSI_BENCHMARKS.md)
- Ranked candidates: [RSI_BACKLOG.md](RSI_BACKLOG.md)
- Experiments: [RSI_EXPERIMENTS.md](RSI_EXPERIMENTS.md)
- Lessons: [RSI_MEMORY.md](RSI_MEMORY.md)
- Accepted and rejected iterations: [RSI_CHANGELOG.md](RSI_CHANGELOG.md)
