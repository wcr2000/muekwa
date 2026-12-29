[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI experiments

One row per hypothesis: written before the code, completed after the measurement. A rejected row keeps its numbers.

| ID | Iteration | Candidate | Hypothesis (measurable) | Baseline | Candidate | Decision | Evidence |
|---|---|---|---|---|---|---|---|
| E-000 | RSI-000 | Adopt the RSI loop and record the baseline | n/a — initialization; no system change claimed | baseline in `RSI_BENCHMARKS.md` | unchanged | accepted (process only) | this directory, RSI-000 in `RSI_CHANGELOG.md` |
| E-001 | RSI-001 | Reword the RSI docs so they do not write the old upstream project name in prose | `scripts/tests/test_upstream.py::test_the_old_name_is_nowhere_else` fails on main `b0a1a57` with 4 lines in `docs/rsi/README.md` and `docs/rsi/RSI_STATE.md`; `core` and `core-windows` are red on `ace123d` (4 failing checks) | `python3 -m unittest discover -s scripts/tests -p test_upstream.py` on the branch: 7 tests, OK (1 failure before); main head CI on the merge commit is the confirmation | accepted — the named defect is gone and the test that failed before passes | before: main `ace123d` check-runs 17 success / 4 failure / 1 cancelled (`bridge`, `bridge-tests (3)`, `core`, `core-windows`; `bridge-macos` cancelled); after: test passes locally, see `RSI_CHANGELOG.md` RSI-001 |

## Next experiment (to be filled before any code)

- Candidate: B01 stays closed; next is the flaky Chrome test in `bridge-tests (3)` (B09) or B03
- Hypothesis: to be written before the code of the next iteration
- Expected result: —
- Rollback: revert of the merge
