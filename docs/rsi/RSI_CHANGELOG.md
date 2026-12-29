[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI changelog

Accepted and rejected iterations. One section per iteration; a rejected experiment keeps its numbers.

## RSI-000 — 2026-12-29 — adopt the RSI loop (process, docs only)

- Added `docs/rsi/README.md` (the loop, its gates, acceptance and bounds), `RSI_STATE.md`, `RSI_BACKLOG.md`,
  `RSI_EXPERIMENTS.md`, `RSI_BENCHMARKS.md`, `RSI_MEMORY.md`, `RSI_CHANGELOG.md`; linked from `docs/README.md`.
- Metrics: baseline recorded at `753604f`; no system metric claimed to improve.
- Decision: accepted (docs-only; `scripts/ci_jobs.py` skips every job for `docs/`).
- Rejected experiments: none yet.
- Next: RSI-001 — B01, the cancelled `overlay-macos` job on `753604f` (see `RSI_EXPERIMENTS.md`).
