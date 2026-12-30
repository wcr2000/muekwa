[← MueKwa](../README.md) · [RSI loop](README.md)

# RSI memory — validated lessons

Reusable rules proven by this repository's own files or by a real failure. Add only what was verified.

- **A change that makes the agent ask less often needs a proposal first.** `gate.py (asks first)`, `arbiter.py
  (pause, resume, stop)`, `hands_off.py (pause when the person touches the mouse or keyboard)` and `scope.py
  (Private mode)` keep their behaviour and their tests (`AGENTS.md`, `CONTRIBUTING.md` rule 2).
- **Tests never touch the real screen, the network or a model.** Use the scripted agent and the fakes in
  `bridge/tests/`; a test that needs the real thing is marked `live` and runs only from `scripts/test-live.sh`.
  Live tests, real input and model calls run only when the person asks for them (`AGENTS.md`).
- **Protocol first.** A new or changed event goes into `protocol/fixtures.jsonl` before the code that emits or reads it.
- **Keys stay out of text.** No key in a log, event, error, test or fixture; use `bridge/muekwa_bridge/redact.py`.
- **Name what leaves the computer.** A new network destination, permission or file on disk goes in the pull request
  and `docs/privacy.md`.
- **Never hand-rename upstream code.** Add the rule to `upstream/rebrand.py`; never delete `LICENSE`, `NOTICE` or the
  upstream copyright lines; keep our work in new files where possible; merge a sync PR with **Create a merge commit**
  — a squash loses the history that ties the tree to upstream (`UPSTREAM.md`).
- **A docs-only change runs no CI jobs and a draft PR runs none.** `NO_JOB_READS` in `scripts/ci_jobs.py` starts with
  `docs/`; mark the PR ready when the checks are wanted (`CONTRIBUTING.md`).
- **PR text is machine-checked.** `scripts/check_pr_text.py` wants a title starting `[Fix]`, `[Feat]`, `[Docs]`,
  `[CI]` or `[Chore]`, every heading of `.github/pull_request_template.md` filled in, and a non-empty `AI tools used:`
  line.
- **A number not measured is not given.** `docs/benchmarks.md`: every number is bound to the commit, machine and
  model; raw results are not kept in the repository; a cell with three runs or fewer is a direction, not a
  measurement.
- **Merging, releases and repository settings stay with the maintainers.** A loop run opens the pull request and
  leaves it.
- **Docs must not write the old upstream project name in prose.** `scripts/tests/test_upstream.py::test_the_old_name_is_nowhere_else`
  sweeps every tracked file; only the `KEEP` links (`.../issues|pull|actions/runs|discussions/<n>`, `commit/<sha>`), the
  files in `NAMES_UPSTREAM` (`README.md`, `NOTICE`, `UPSTREAM.md`, `CITATION.cff`, `scripts/adapted-code.json`, the test
  itself) and `upstream/` may hold the name. Point at `UPSTREAM.md` instead.
- **A test that launches a browser gets the app's own start limit and keeps the browser's stderr.** The 10 s wait for
  a cold headless Chrome in `bridge/tests/test_release_observer.py` flaked once on `bridge-tests (3)`
  (`assert 0 > 0` on the first of four parameters) and said nothing about why. Use the 60 s `START_LIMIT` that
  `qa/release/installed.py` gives the same browser, check `browser.poll()` inside the wait so an early exit fails at
  once with its exit code, and write stderr to `tmp_path` so the failure can show its tail.
- **A `docs/`-only PR runs no CI job, but a push to `main` runs all of them.** A docs change merged from a skipped PR
  can still turn `main` red: PR #3 (RSI docs) left `core` and `core-windows` failing on `ace123d`. Before merging docs,
  run the tests that read the repository (`python3 -m unittest discover -s scripts/tests -p test_upstream.py`).
- **A docs-only change runs one job, not none.** `scripts/ci_jobs.py` maps every path under `docs/` to `docs-tests`
  (`.github/workflows/tests.yml`), which runs `python3 -m unittest discover -s scripts/tests` — the suite that sweeps
  every tracked file (`test_upstream.py`, `test_third_party_licenses.py`). Before that, a docs-only PR ran nothing and a
  docs change could turn `main` red; keep the mapping when a new job starts reading docs, and do not map the other
  `NO_JOB_READS` folders — no test reads them.
