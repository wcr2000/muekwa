[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI state

Last updated: 2026-12-31 | Protocol: [docs/rsi/README.md](README.md)

## Iteration status

| | |
|---|---|
| Current iteration | RSI-007 — B02: verify upstream bug 803 on Windows and fix it in the bridge — `windows_certificates()` trusts the bundled `certifi` roots when a Windows certificate-store read raises `OSError` winerror -2146881269 (`CRYPT_E_ASN1_BADTAG`), in the four entry points that build HTTPS clients |
| Last accepted change | RSI-007 (PR #18): `bridge/muekwa_bridge/windows_certificates.py`, hooks in `__main__.py`, `doctor.py`, `voice_check.py`, `chatgpt_account.py`, `bridge/tests/test_windows_certificates.py` (named defect removed: a failing Windows certificate-store read no longer aborts Check setup or the first task step) |
| Open pull request | #18 (RSI-007) and #14 (RSI-003, touches `.github/workflows/tests.yml`, open for the maintainer) |
| Next iteration | B06 in [RSI_BACKLOG.md](RSI_BACKLOG.md) (spec-to-test check for `docs/benchmarks.md` and `protocol/fixtures.jsonl`); B10 is carried by PR #14 which only the maintainer can merge |
| Budget | one unit per run, one iteration cap per run |

## System snapshot (commit `753604f`, 2026-12-29)

- Upstream: `v0.3.4` (named in [UPSTREAM.md](../../UPSTREAM.md)), pulled into `vendor` and renamed
- Release: none published yet (`releases_published` = 0)
- Open: 1 issue (#1, opened by `watch.py` for upstream bug 803 — Windows ASN1 bad tag before the first task), 0 PRs
- Now (2026-12-31, `066f7a7`): 6 open `upstream` issues (#1, #7–#11), 1 release published (`v0.3.6`, 2026-12-29) and a
  draft `v0.3.5`, open PR #14 (maintainer-only) and #18 (RSI-007); #15 merged at `a176182`, #16 at `5edb0cb`, #17 at
  `066f7a7`; check-runs on `5edb0cb` 21 of 22 green (`overlay-macos` cancelled — run `52767066157` reads `failure` for
  that one reason)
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
