[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI experiments

One row per hypothesis: written before the code, completed after the measurement. A rejected row keeps its numbers.

| ID | Iteration | Candidate | Hypothesis (measurable) | Baseline | Candidate | Decision | Evidence |
|---|---|---|---|---|---|---|---|
| E-000 | RSI-000 | Adopt the RSI loop and record the baseline | n/a — initialization; no system change claimed | baseline in `RSI_BENCHMARKS.md` | unchanged | accepted (process only) | this directory, RSI-000 in `RSI_CHANGELOG.md` |

## Next experiment (to be filled by RSI-001 before any code)

- Candidate: B01 — `overlay-macos` cancelled on `753604f`
- Hypothesis: the cancellation is a queue timeout or a stale run, not a failing check; a rerun (or reading its job
  log) puts `main_head_jobs_green` at every job `success` with no code change
- Expected result: accepted if the job is green on the same commit without a source change, or a named fix with a
  test if it failed for a real reason
- Rollback: none needed for a rerun; revert of the merge for a code fix
