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

## RSI-001 — 2026-12-30 — the RSI docs stop writing the old upstream project name in prose (docs only)

- Problem: `core` and `core-windows` were red on `main` `ace123d` (run 52557988129). Both failed only on
  `scripts/tests/test_upstream.py::test_the_old_name_is_nowhere_else`: the RSI docs merged in PR #3 wrote the old
  upstream project name in prose, and that test sweeps every tracked file except the `KEEP` link forms and the files
  that name upstream on purpose (`README.md`, `NOTICE`, `UPSTREAM.md`, `CITATION.cff`, `scripts/adapted-code.json`,
  `scripts/tests/test_upstream.py`, `upstream/`). Reproduced on `b0a1a57` before the change: 1 failure, 4 lines in
  `docs/rsi/README.md` and `docs/rsi/RSI_STATE.md`.
- Change: those four lines now point at `UPSTREAM.md` instead of writing the name. The honest wording ("a downstream
  fork, not a clean-room rewrite") is kept. `RSI_STATE.md`, `RSI_BACKLOG.md` (B01 closed, B09 added),
  `RSI_EXPERIMENTS.md` (E-001), `RSI_MEMORY.md` and this file travel in the same PR.
- Metric: the named defect is removed. `python3 -m unittest discover -s scripts/tests -p test_upstream.py`: 1 failure
  before, 7 tests OK after. `main_head_jobs_green` on `ace123d` was 17 success / 4 failure / 1 cancelled of 22 check
  runs; the merge commit's check-runs on `main` are the confirmation (`bridge-tests (3)` also failed once on a Chrome
  headless test, recorded as B09).
- Decision: accepted (docs-only; `scripts/ci_jobs.py` skips every job for a `docs/` diff, a push to `main` runs them).
- Next: B09 — the flaky `tests/test_release_observer.py::test_browser_reports_form_activity` Chrome headless test, then B03.

## RSI-002 — 2026-12-30 — the flaky headless Chrome test waits like the app does and says why it failed (PR #13)

- Problem: on `main` `ace123d` (run 52557988129, job `bridge-tests (3)`)
  `tests/test_release_observer.py::test_browser_reports_form_activity[document.querySelector('#name').click()-True]`
  failed with `assert 0 > 0` at line 35: no heartbeat in the fixed 10 s the test waited for the browser it had just
  launched. Parameters 2-4 of the same test passed seconds later in the same shard, and the file is green on
  `5b76c93`; the first launch is the cold one (empty profile, Chrome started for the first time on that runner), and
  10 s is tighter than the 60 s `START_LIMIT` the installed QA gives the same browser (`qa/release/installed.py`).
  Chrome's stderr went to `DEVNULL`, so a browser that died looked the same as a slow one.
- Change: `bridge/tests/test_release_observer.py` — `CHROME_START_LIMIT = 60`, `wait_for_page` (fails at once,
  naming the exit code and the stderr tail, when the browser exits; names the limit and the tail on timeout), Chrome's
  stderr written to `tmp_path/chrome.log`, `stop_browser` kills a browser that ignores `terminate()`. The three
  assertions and the four parameters are unchanged. Three new no-Chrome tests of `wait_for_page`.
- Metric: the named defect is removed; no metric in `RSI_BENCHMARKS.md` moved. Local check in `bridge`:
  `python3 -m pytest -q tests/test_release_observer.py` on Windows 11 with Chrome headless → `7 passed`; without
  Chrome → `4 skipped`. Branch head `fad8d2f`: `bridge-tests (0)`–`(3)`, `bridge`, `bridge-jiuwen`,
  `bridge-windows`, `bridge-linux-stream` and `pr-text` all `success`; `bridge-macos` waits for a macOS runner.
- Decision: accepted; PR #13.
- Next: B10 — decide whether a `docs/`-only PR should run `scripts/tests` — then B03.

## RSI-004 — 2026-12-30 — one command for the Evaluate metrics, and `py_loc` counted like its definition says (PR #15)

- Problem: filling the `RSI_BENCHMARKS.md` block took 11 local shell commands, `git rev-parse` and 4 GitHub API reads
  (16 hand steps per run, so the numbers could drift), and one of the commands was wrong: `git ls-files '*.py' | xargs
  wc -l | tail -1` printed 36325 on this Windows host because xargs split 715 files into 2 batches and `tail -1` kept
  the last one, while the tracked `*.py` files hold 209968 lines. The recorded baseline `py_loc` 37283 is the same
  artifact. `benchmark_rows_filled` was "read by hand until a script exists".
- Change: `scripts/rsi_metrics.py` prints the block for the current commit: the 11 local metrics from `git ls-files`
  (lines counted in Python as newlines, like `wc -l`; matching lines like `grep -c`), `benchmark_rows_filled` from the
  first table of `docs/benchmarks.md`, and `open_issues`, `open_prs`, `releases_published`, `main_head_jobs_green` from
  the GitHub API through the repository's `upstream/github_api.py` (token from the environment, never committed;
  `--offline` skips the network, a failed call prints its reason instead of a number).
  `scripts/tests/test_rsi_metrics.py` (9 tests, no network) runs every metric on a small tracked tree, tests a file
  without a final newline against `wc -l`, feeds `github_metrics` fake answers (pull requests skipped, a draft not
  published, a running job named by status, a second page), and fails when the baseline table names a metric the
  script does not print. `RSI_BENCHMARKS.md` now leads with the one command, keeps the per-metric commands in the
  portable `xargs cat | wc -l` form, and notes the `py_loc` fix.
- Metric: `manual_steps_per_evaluate` 16 hand steps → 1 command (`python3 scripts/rsi_metrics.py`); the named defect
  (the recorded `py_loc` command) is removed. On `e7cd10d` the script printed ts_loc 39724, rs_loc 28576, py_loc 209968,
  vitest 86 files / 1904 cases, pytest 384 / 7602, rust_test_fns 855, tracked_files 1299, docs_md 30,
  protocol_fixture_lines 121, benchmark_rows_filled 6 rows (3 "not run yet" cells), open_issues 6, open_prs 1,
  releases_published 1 (and 1 draft), main_head_jobs_green 20 of 22 (`bridge-macos`, `overlay-macos` cancelled) — every
  local number equals the hand command except `py_loc`, which was the defect. `python3 -m unittest
  scripts/tests/test_rsi_metrics.py` → 9 tests OK; `python3 -m unittest discover -s scripts/tests` → 225 tests OK
  (skipped=45) in 49 s on Windows 11, Python 3.14.
- Decision: accepted; PR #15 (built on `main`; RSI-003 / PR #14 is still open for the maintainer, so the two branches
  carry rows in the same `docs/rsi/` tables and one of them will need a small rebase).
- Lesson: a reproduce command that pipes through `xargs` can quietly measure one batch, not the tree; count in Python
  and let a test tie the table to the script.
- Next: B03 — the first-release checklist the release workflows expect (`v0.3.6` is published); then B07.

## RSI-005 — 2026-12-30 — the release checklist the three release workflows expect (PR #16)

- Problem: `v0.3.6` was published on 2026-12-29T10:51:42Z and `releases_published` is 1, but no file said what a
  release needs — the two environments (`release`, `release-check`), the five secrets and one variable the jobs
  read, the steps — nor why that release's Build installers run was red: run 52494018670 had 14 of 17 jobs
  `success` and `update-linux`, `update-macos`, `update-windows` `failure` at `curl .../releases/latest/download/...`
  (the `update-linux` log: `curl: (22) The requested URL returned error: 404`), `release-check` run 52494023612
  failed in `versions` with `release not found` (exit 1), and `release-installed` run 52502193461 was `skipped`
  because the build run's conclusion was `failure`. All three came from one fact: no release had been published
  yet at 09:45Z. `docs/building.md` "Before publishing a draft release" names no environment, secret or tag.
- Change: `docs/release-checklist.md` (which workflow starts when, the settings each job reads, the steps from tag
  to published release, the `v0.3.6` record and the stale `v0.3.5` draft and `release/v0.3.5` branch),
  `docs/README.md` links it, and `scripts/tests/test_release_checklist.py` (6 tests, no network) reads the three
  workflow files and fails when the checklist omits a `secrets.*`, `vars.*`, `environment:` or workflow name,
  when the first-release record loses a fact, or when the guides index stops linking the page.
- Metric: no benchmark metric moved; a named defect was removed (the release requirements were in no file). The
  new test fails on `origin/main` `a176182` (worktree without the page: `FAILED (failures=2, errors=4)`) and passes
  on the branch (`Ran 6 tests in 0.002s`, OK); `python3 -m unittest discover -s scripts/tests` → 231 tests OK
  (skipped=45) in 48 s, 225 before; `discover -p test_upstream.py` → 7 tests OK.
- Decision: accepted; PR #16 (the file is under `scripts/`, so `core` and `core-windows` run; the other jobs are
  skipped by path and `pr-text` passes).
- Lesson: a release workflow that reads `releases/latest` cannot pass on the first release, and a red `update-*`
  job makes the build run's conclusion `failure`, which skips `release-installed` too; tie a checklist to the
  workflow files with a test that parses them.
- Next: B07 (`ci_median_seconds`).

## RSI-006 — 2026-12-31 — record per-job CI times and flag a run over 20% slower (PR #17)

- Problem: `ci_median_seconds` in `RSI_BENCHMARKS.md` read "not recorded" and no file or command said how long a job
  of the `tests` workflow takes, so a job getting 50% slower could only be noticed by reading two run pages by hand
  (B07). The run list also showed what the badge hides: the newest `tests` run on `main` (`52767066157`, `5edb0cb`)
  reads `failure` with 21 of 22 jobs `success` and only `overlay-macos` `cancelled` (901 s); `overlay-macos` and
  `bridge-macos` end `cancelled` at 901–927 s in 6 of the 10 most recent completed runs.
- Change: `scripts/ci_times.py` reads the completed `tests` runs of `main` through `upstream/github_api.py` (the
  same token path as `scripts/rsi_metrics.py`), takes the newest run as "now" and the older runs of a 10-run window
  as each job's median, and prints one markdown table (median, runs, latest, change, flag) plus a `Flagged:` line;
  flags need over 20% **and** at least 30 s above the median, skipped and cancelled jobs are not timed, a job only
  the newest run has shows as `new`. `docs/rsi/CI_JOB_TIMES.md` holds the recorded baseline — the 10 runs with
  commits and non-`success` jobs, the 22-job table, how to read it, the reproduce commands.
  `scripts/tests/test_ci_times.py` (22 tests, no network) covers wall time, exclusions, odd and even medians, the
  newest run kept out of its own baseline, the two-part flag, `new`/`not timed`, the report text, workflow
  filtering and job paging, and that the page still names the command, the rule and one clean row per job.
- Metric: `ci_median_seconds` not recorded → recorded (22 jobs, medians 3–470 s over the 9 baseline runs; slowest
  `linux-remote-start` 470 s, `driver-patches (windows-latest)` 451 s, `bridge-jiuwen` 379 s); newest run flags
  `bridge-tests (3)` 277 s vs 181 s median (+53%). Before: the same test file in a worktree of `origin/main`
  `5edb0cb` → `FileNotFoundError: ... scripts\ci_times.py`; after: `Ran 22 tests in 0.002s`, OK, and
  `discover -s scripts/tests` → 253 tests OK (skipped=45) in 47 s (231 before).
- Decision: accepted; PR #17 (files under `scripts/` and `docs/`, so `core` and `core-windows` run plus `pr-text`;
  the other jobs are skipped by path).
- Lesson: a workflow run reads `failure` when a macOS job is cancelled even with every other job `success` — read
  the job list, not the badge; and a percentage-only rule flags a 3 s job at +67%, so the flag needs a seconds
  floor too.
- Next: B02 — verify upstream bug 803 (issue #1) on Windows; B10 is carried by PR #14, which waits for a maintainer.

## RSI-007 — 2026-12-31 — start the bridge when Windows cannot read a certificate store (PR #18)

- Problem: upstream issue 803 (our issue #1). On Windows 10, `ssl.create_default_context()` raises `OSError` winerror
  -2146881269 (`CRYPT_E_ASN1_BADTAG`) when Python reads a certificate store holding a certificate Windows cannot decode;
  the reporter saw Check setup say the agent runtime was not in place and every task end with 0 steps and that error.
  Simulated on this Windows host by making `ssl.enum_certificates` raise: `doctor --ping`, `muekwa_bridge.main`,
  `voice_check` and the ChatGPT account client all failed before doing anything. Upstream's fix PR for the same bug was
  closed unmerged on 2026-12-27, so no upstream fix has landed.
- Change: `bridge/muekwa_bridge/windows_certificates.py` (`windows_certificates()`, a context manager that wraps
  `ssl.SSLContext._load_windows_store_certs` for the lifetime of an entry point and loads the `certifi` roots only when
  the read fails with that winerror for `Purpose.SERVER_AUTH`; the loader is restored on exit); the decorator or `with`
  around the four entry points (`__main__.py`, `doctor.py`, `voice_check.py`, `chatgpt_account.py`);
  `Probe.bundled_certificates` in the doctor JSON (present only when the fallback was used);
  `bridge/tests/test_windows_certificates.py` (8 tests). State files travel in the same PR.
- Metric: named defect removed (no benchmark metric moved). `python3 -m pytest bridge/tests/test_windows_certificates.py -q`
  on the branch: `8 passed`; the same file in a worktree of `origin/main` `066f7a7`: `5 failed, 3 passed`. Related suites
  `test_doctor.py`, `test_doctor_codes.py`, `test_voice_check.py`, `test_chatgpt_account.py`: `181 passed, 12 skipped`.
  `python3 -m unittest discover -s scripts/tests`: `Ran 253 tests in 47.658s`, `OK (skipped=45)`.
  `scripts/check_pr_text.py` on the PR text: follows the template. CI on the branch head is the remaining gate.
- Decision: accepted once CI is green — the test that failed before passes, verification (`CERT_REQUIRED`,
  `check_hostname`, the `certifi` roots) stays on, and `gate.py`, `arbiter.py`, `hands_off.py`, `scope.py` are untouched.
- Next: B06 — spec-to-test check for `docs/benchmarks.md` and `protocol/fixtures.jsonl`; B10 is carried by PR #14.

## RSI-008 — 2026-12-31 — check that every contract entry has a CI test or a recorded reason (PR #19)

- Problem: nothing tied the spec to the CI suite. `protocol/fixtures.jsonl` is the contract (AGENTS.md) and
  `docs/benchmarks.md` lists 6 tests, but no file said which of them CI runs; a new fixture event type or a new
  benchmark row could sit with no test that runs and no one would be told. The event fixtures stay covered only
  while `bridge/tests/test_protocol.py` (`parametrize("fixture", EVENTS`) and `tests/protocol.test.ts`
  (`it.each(events)`) keep looping over every fixture line.
- Change: `scripts/contract_coverage.py` — reads every event type from `protocol/fixtures.jsonl` and every row of
  the first table in `docs/benchmarks.md`; requires each event reader to exist, read the fixtures, keep its
  loop-over-all-fixtures idiom and be run by a CI job (`scripts/ci_jobs.py jobs_for`); requires each benchmark row
  to name a CI-run test that mentions its harness, a `- run:` command of `tests.yml`, or a recorded reason no CI
  job can run it; exits 1 when an entry has neither. `scripts/tests/test_contract_coverage.py` (15 tests: fake
  trees for every failure mode plus the repository tree). `scripts/tests/test_rsi_metrics.py` `NOT_COMPUTED` gains
  the metric; state files travel in the same PR.
- Metric: `contract_entries_with_a_ci_test` not recorded → `34 of 37`: 31 event types covered by the two reader
  tests; of the 6 benchmark rows, `Spoken tasks` (`bridge/tests/test_spoken_benchmark.py`), `Comparison demo`
  (`node qa/demo/selftest.mjs` in `tests.yml`) and `Replay bench` (`bridge/tests/test_replay_bench.py`) covered, and
  the click benchmark, the local-model checks and the live tasks carry a recorded reason (desktop, macOS weights,
  cloud model). Before: no script, no test.
- Decision: accepted — `python3 scripts/contract_coverage.py` exits 0 with 34 of 37 on the branch,
  `python3 -m unittest scripts/tests/test_contract_coverage.py` → 15 tests OK, and the same test file in a worktree
  of `origin/main` `87439af` fails with `FileNotFoundError` (no script); no safety module, workflow or fixture
  changed; PR #19 (files under `scripts/` and `docs/`, so `core`, `core-windows` and `pr-text` run).
- Lesson: a contract file only stays tested while the test that loops over it keeps looping — name the looping
  idiom in the check, so deleting the loop is a failure and not just a missing mention.
- Next: B08 — loop cost per unit; B04 needs real desktops and B10 is carried by PR #14.

## RSI-009 — 2027-01-01 — what one loop run costs, recorded from the session store (PR #20)

- Problem: nothing recorded what the engineering loop spends per run. Each `muekwa-loop` run spends tool
  iterations, API calls and tokens against a 100-iteration cap, and the only trace was the local Hermes session
  store (`state.db`, table `sessions`), which the PR and the state files never read — a run that burned the cap
  or a change that made the loop cheaper could not be seen, and `median_iterations_per_unit` read "not recorded".
- Change: `scripts/loop_cost.py` — reads the completed cron runs whose title starts `<job> · ` (a run still in
  progress has no title; a run with no `ended_at` is excluded and counted), read-only on the store
  (`?mode=ro`), and prints one row per run (started local, minutes, iterations, API calls, messages, output
  tokens, `cap` flag at 100 or more) plus the summary lines, with `--db`, `--job`, `--cap`, `--json`.
  `docs/rsi/LOOP_COST.md` holds the recorded table and how to read it; `scripts/tests/test_loop_cost.py` (19
  tests: throwaway SQLite store shaped like the Hermes table, the title filter, unfinished runs, median odd/even, cap at
  and over, short runs, JSON, missing store returns 2, empty store returns 1, the store stays byte-identical and
  a DELETE raises, and the recorded page row by row). State files travel in the same PR.
- Metric: `median_iterations_per_unit` not recorded → `76` over 11 completed runs (mean 61.4, min 6, max 93,
  0 runs at the cap 100, 3 short runs under 20 iterations; median run 22.1 minutes, 66 API calls, 35 195 output
  tokens). Baseline row meaning sharpened from "loop runs per merged unit" to "tool iterations of one completed
  loop run (one run = one unit)" because the old wording named no command that could measure it; noted in
  `RSI_BENCHMARKS.md`.
- Decision: accepted — `python3 scripts/loop_cost.py` prints the table above on this host,
  `python3 -m unittest scripts/tests/test_loop_cost.py` → 19 tests OK, and the same test file in a worktree of
  `origin/main` `82f321a` fails with `FileNotFoundError` (no script); no safety module, workflow or fixture
  changed; PR #20 (files under `scripts/` and `docs/`, so `core`, `core-windows` and `pr-text` run).
- Lesson: a session store opened for reading must be closed explicitly on Windows — `with sqlite3.connect(...)`
  commits or rolls back but never closes, so the connection holds the file lock and the next delete or rmtree
  fails with WinError 32; wrap the connection in `contextlib.closing`.
- Next: B11 — name which steps repeat in a working run (65–93 iterations against the 100 cap) before cutting any;
  B04 needs real desktops and B10 is carried by PR #14.

## RSI-010 — 2027-01-01 — the steps a working loop run repeats, named from the session store (PR #21)

- Problem: RSI-009 recorded that a working loop run sits at 65–93 tool iterations (median 81 over the 12
  completed runs) against the 100-iteration cap, but not what those iterations are. Nothing named the steps that
  repeat in every run, so no change could be aimed at cutting one and none could be shown to have cut it.
- Change: `scripts/loop_steps.py` classifies every tool call of each completed `muekwa-loop` run into one of 13
  steps (`queue_ledger`, `state_docs`, `repo_orient`, `github_read`, `github_write`, `code_read`, `edit`,
  `verify`, `pr_text`, `commit_push`, `ci_wait`, `merge`, `other`) and prints the step table (iterations,
  working runs, median per run, share), one row per run and the summary lines `orientation_iterations_per_working_run`
  and `iterations_before_first_edit`; `--db`, `--job`, `--min-iterations`, `--json`; read-only on the session
  store (`?mode=ro`, closed with `contextlib.closing`), inactive copies of compacted messages filtered out
  (`active = 1`), session id never printed and left out of `--json`. `docs/rsi/LOOP_STEPS.md` holds the step
  rules in their order and the recorded baseline; `scripts/tests/test_loop_steps.py` (31 tests: every
  classification rule, a `write_file` whose content mentions `pull_request`, the duplicate filter, completed vs
  unfinished runs, working vs short runs, medians, the first-edit index, JSON without the session id, missing
  store returns 2, empty store returns 1, the store stays byte-identical and a DELETE raises, the recorded page
  row by row). `scripts/tests/test_rsi_metrics.py`: the two new benchmark rows are added to `NOT_COMPUTED` (they
  come from the local session store, like `median_iterations_per_unit`); the assertion itself is unchanged.
  State files travel in the same PR.
- Metric: `orientation_iterations_per_working_run` not recorded → `23` (min 17, max 34) and
  `iterations_before_first_edit` not recorded → `27` (min 11, max 33), over the 9 working runs (at least 20
  iterations) of the 12 completed runs. Nine of the 13 steps are in every working run; `edit` 160 iterations
  (median 20, 22.2%), `code_read` 102 (11, 14.1%), `state_docs` 92 (9, 12.7%), `verify` 89 (10, 12.3%),
  `github_read` 79 (7, 10.9%), `commit_push` 41 (5), `ci_wait` 41 (4, max 10), `repo_orient` 38 (4), `pr_text` 38
  (4), `queue_ledger` 15 (2), `merge` 15 (2), `other` 7, `github_write` 5.
- Decision: accepted — `python3 scripts/loop_steps.py` prints the tables above on this host,
  `python3 -m unittest scripts/tests/test_loop_steps.py` → 31 tests OK, and the same test file in a worktree of
  `origin/main` `b9f332d` fails with `ModuleNotFoundError: No module named 'loop_steps'`; no safety module,
  workflow or fixture changed; PR #21 (files under `scripts/` and `docs/`, so `core`, `core-windows` and
  `pr-text` run).
- Lesson: classify a `patch` / `write_file` by its path, never by its content — the first run of this script
  matched the word `pull_request` inside the prose written to `scripts/rsi_metrics.py` and counted two edits as
  PR text.
- Lesson: a compacted Hermes session keeps a second (`active = 0`) copy of its earlier messages; read
  `messages` with `active = 1` or one run counts twice (76 → 192 calls on the Dec 31 06:14 run).
- Next: B12 — one brief command (`scripts/loop_brief.py`: queue keys not yet in the ledger, the `RSI_STATE.md`
  row, the open PRs and the check state) to cut orientation 23 → 8 or less and before first edit 27 → 12 or
  less; then B13 (`scripts/ci_wait.py`, `ci_wait` median 4 → 1); B04 needs real desktops and B10 is carried by
  PR #14.

## RSI-011 — 2027-01-01 — one brief command for the loop orientation steps (PR #24)

- Problem: a working `muekwa-loop` run read the same inputs at the start of every run — the upstream queue and
  ledger, `RSI_STATE.md`, `git fetch`/`log`, the open PRs and the check-runs — as separate tool calls:
  `orientation_iterations_per_working_run` median 23 (min 9, max 34) of a median 77 iterations, and the first
  edit after median 26.5 calls (min 2, max 33) over the 15 completed runs (12 working) now in the store on
  `f85ec0c` (`docs/rsi/LOOP_STEPS.md`; the numbers had not moved since RSI-010's 23 and 27 over 12 runs).
- Hypothesis (E-011): one command that prints those inputs drops orientation to 8 or less and before first edit
  to 12 or less on the runs started after it lands.
- Change: `scripts/loop_brief.py` (repo state with `git fetch origin --prune`, queue keys not settled in
  `triage.jsonl` plus deferred keys and the 7-day `issue` count against the cap of 2, the four `Iteration
  status` rows of `RSI_STATE.md`, every open PR with its `mergeable_state` and the check-runs on its head, and
  the `main` head check-runs; `--offline`, `--no-fetch`, `--json`, `--root`, `--cache-dir`, `--today`),
  `scripts/tests/test_loop_brief.py` (31 tests), `docs/rsi/LOOP_BRIEF.md`, and one `BRIEF` rule in
  `scripts/loop_steps.py` so a `loop_brief.py` call is counted in `queue_ledger` while `test_loop_brief.py`
  stays `verify` (`scripts/tests/test_loop_steps.py` gains the matching test).
- Metric: named defect removed; `orientation_iterations_per_working_run` and `iterations_before_first_edit` are
  measured with `python3 scripts/loop_steps.py` over the completed runs started after the merge. Baseline on
  `f85ec0c`: 23 (9–34) and 26.5 (2–33).
- Decision: accepted — `python3 scripts/loop_brief.py --no-fetch` on the branch prints the queue (0 unprocessed
  of 7 keys, issue verdicts 1 of 2), the four state rows, the 2 open PRs with `mergeable_state` and their
  check-runs, and `main: 22 of 22 green` in about 5 s; `python3 -m unittest discover -s scripts/tests` → `Ran
  350 tests in 51.850s`, `OK (skipped=45)`; the same `test_loop_brief.py` in a worktree of `origin/main`
  `f85ec0c` fails with `ModuleNotFoundError: No module named 'loop_brief'`; no safety module, workflow,
  fixture or existing test expectation changed.
- Lesson: the orientation inputs are the same every run — print them from one command; re-reading the store
  showed the medians had not moved on their own.
- Lesson: write the upstream project's name in the RSI docs only in the `KEEP` link forms — a state row that
  named the upstream project in the sync PR's title turned `test_upstream.py::test_the_old_name_is_nowhere_else`
  red on the branch; the row now says "sync upstream v0.4.0".
- Next: B13 — `scripts/ci_wait.py <sha>` (`ci_wait` median 4, max 10 → 1); then the first measurement of
  RSI-011 on the runs after PR #24 merges; B04 needs real desktops and B10 is carried by PR #14.


## RSI-012 — 2027-01-01 — one CI wait command (PR #25)

- Problem: every wait for CI was one tool call per poll (`sleep <n>` plus a check-runs read): `docs/rsi/LOOP_STEPS.md`
  on `f85ec0c` records `ci_wait` in 9 of 9 working runs, median 4, max 10, 41 of 723 iterations (5.7%); a fresh read
  of the same store on `59b3ffe` (16 completed runs, 13 working) gives `ci_wait` in 10 of 13, median 2, max 10,
  42 iterations.
- Hypothesis (E-012): one command that polls inside its own call brings `ci_wait` to 1 per run that waits.
- Change: `scripts/ci_wait.py` (polls `/repos/wcr2000/muekwa/commits/<ref>/check-runs` every `--interval` 30 s up
  to `--timeout` 540 s; exit 0 settled green, 1 not green with the names and conclusions, 3 still running at the
  timeout, 2 unreadable; `--json`, `--root`, `--no-resolve`; short sha resolved with `git rev-parse --verify
  <ref>^{commit}`), `scripts/tests/test_ci_wait.py` (46 tests), `docs/rsi/CI_WAIT.md`, the `CI_WAIT` rule in
  `scripts/loop_steps.py` (a `ci_wait.py` call counts in `ci_wait`, `test_ci_wait.py` stays `verify`;
  `scripts/tests/test_loop_steps.py` gains the test).
- Metric: named defect removed; `ci_wait` per run that waits is measured with `python3 scripts/loop_steps.py` over
  the completed runs started after the merge.
- Decision: accepted — `python3 scripts/ci_wait.py 59b3ffe --timeout 0` prints `checks: 22 of 22 green [green]`,
  `waited 1 s, 1 poll(s): settled, green`, exit 0; `python3 -m unittest scripts/tests/test_ci_wait.py` →
  `Ran 46 tests in 0.137s`, OK; `discover -s scripts/tests` → `Ran 397 tests in 53.148s`, `OK (skipped=45)`;
  `test_upstream.py` 7 tests OK; the same test file in a worktree of `origin/main` `59b3ffe` fails with
  `ModuleNotFoundError: No module named 'ci_wait'`; no safety module, workflow, fixture or existing test expectation
  changed.
- Lesson: a poll loop is a tool-call loop — put the wait inside one command, the way the brief put the orientation
  reads inside one call; and keep the default timeout under the 600 s terminal limit.
- Lesson: a paged API read must end on a short page as well as on `total_count`; a wrong `total_count` sent the
  first version of the loop through all 20 pages re-reading the same answer (a test caught it).
- Next: B14 — one verify command (`scripts/loop_checks.py`, `verify` median 10 → 4); then the first measurements of
  RSI-011 and RSI-012 on the runs after their merges; B04 needs real desktops and B10 is carried by PR #14.

## RSI-013 — 2027-01-02 — one verify command (PR #26)

- Problem: every test file, `test_upstream.py`, the whole `scripts/tests` discovery and `check_pr_text.py` was its
  own tool call: a fresh read of the local session store on `1dd75f4` (2027-01-02, 17 completed runs, 14 working,
  median 76.5 iterations) puts `verify` in 13 of 14 working runs, 134 iterations, median 10.5 calls per working run
  (max 14, 13.1% of the working iterations); the read on `f85ec0c` (12 completed, 9 working) had `verify` in 9 of
  9, median 10, 89 iterations.
- Hypothesis (E-013): one command that runs the changed tests and `test_upstream.py` in one call brings `verify`
  to 4 or fewer calls per working run.
- Change: `scripts/loop_checks.py` (picks the changed `scripts/tests/test_*.py` from the diff against `origin/main`
  plus untracked files and the `scripts/tests/test_<name>.py` of each changed `scripts/<name>.py`, always adds
  `test_upstream.py`, runs each as one `python3 -m unittest <file>` check; `--all` for the discovery, `--only` to
  name files, `--pr-event FILE` for `check_pr_text.py`, `--list`, `--json`, `--timeout` 240 s per check; one line
  per check, the last 12 lines of a failed check under its row, `checks: N of M passed`; exit 0 all pass, 1 any
  failed, 2 the changed files could not be listed or a named `--only` file is missing),
  `scripts/tests/test_loop_checks.py` (55 tests), `docs/rsi/LOOP_CHECKS.md`, the `LOOP_CHECKS` rule in
  `scripts/loop_steps.py` (a `loop_checks.py` call counts in `verify`; `scripts/tests/test_loop_steps.py` gains
  the test), and the two rule rows added to `docs/rsi/LOOP_STEPS.md`.
- Metric: named defect removed; `verify` per working run is measured with `python3 scripts/loop_steps.py` over
  the completed runs started after the merge.
- Decision: accepted — `python3 scripts/loop_checks.py` prints `test_loop_checks.py: ok — 55 tests in 2.4 s`,
  `test_loop_steps.py: ok — 34 tests in 0.3 s`, `test_upstream.py: ok — 7 tests in 0.7 s`,
  `checks: 3 of 3 passed in 3.7 s`, exit 0; a bad `--pr-event` gives `pr-text: FAILED — exit 1` with the six
  template problems and `checks: 1 of 2 passed in 0.9 s`, exit 1; `python3 -m unittest scripts/tests/test_loop_checks.py`
  → `Ran 55 tests in 3.046s`, OK; `discover -s scripts/tests` → `Ran 453 tests in 55.321s`, `OK (skipped=45)`; the
  same test file in a worktree of `origin/main` `1dd75f4` → `ModuleNotFoundError: No module named 'loop_checks'`;
  no safety module, workflow, fixture or existing test expectation changed.
- Lesson: a verify round is a list of the same commands — gather the changed test files and run them in one
  call, and print the failing lines under the failed row so the fix needs no second call.
- Lesson: the changed-file list needs both `git diff --name-only <base>` (committed, staged, unstaged) and
  `git ls-files --others --exclude-standard`: a new script or test file is untracked and invisible to the diff.
- Next: B15 — measure RSI-011, RSI-012 and RSI-013 on the completed runs started after their merges with
  `python3 scripts/loop_steps.py` and record the after values; B04 needs real desktops and B10 is carried by PR #14.

## RSI-014 — 2027-01-02 — the after-change value of a loop change is a window on `started_at`

- Problem: the after-change value of RSI-011 / RSI-012 / RSI-013 (the metric on the completed `muekwa-loop` runs
  started after each merge) could not be produced by the repo's own command — `python3 scripts/loop_steps.py`
  always summarized every completed run of the job, so before and after a merge were mixed together and
  `--since` exited 2 (`unrecognized arguments`). The fresh read of 18 completed runs (15 working) gives all-run
  medians orientation 22, before first edit 24, `ci_wait` 46 iterations and `verify` 150 iterations, which say
  nothing about the three changes.
- Hypothesis (E-014): a `--since` / `--until` local date-time window on `started_at` makes the after-change value
  one command per merge, and the first readings can be recorded with the run count behind them.
- Change: `scripts/loop_steps.py` gains `--since` (inclusive) and `--until` (exclusive) over `started_at`, a
  `window:` line first in the report, `since` / `until` in `--json`, exit 2 on an unreadable time and exit 1 on a
  window with no completed run; `scripts/tests/test_loop_steps.py` gains 12 tests (a `WindowTest` class plus six
  CLI cases on a temporary store); `docs/rsi/LOOP_STEPS.md` gains the window rules and the first after-merge table,
  and `LOOP_BRIEF.md`, `CI_WAIT.md`, `LOOP_CHECKS.md` each record the after-change reading of their change.
- Metric: named defect removed (the after-change value could not be produced by the tool); the metric values
  themselves are recorded, not claimed: 2 working runs after `59b3ffe` 19:46:32 (orientation 14 and 17 → median
  15.5, before first edit 21 and 5 → median 13), 1 after `1dd75f4` 00:02:40 (`ci_wait` 1, `verify` 16), 0 after
  `4ca7a45` 04:19:52.
- Decision: accepted — the window works on the real store (`--since "2027-01-01 19:46"` prints `window: started_at
  >= 2027-01-01 19:46` then 2 runs; `--since "2027-01-02 04:19"` exits 1 naming the empty window of 18 completed
  runs; `--since yesterday` exits 2); `python3 -m unittest scripts/tests/test_loop_steps.py` → `Ran 46 tests`, OK
  on the branch, and the same file on `4ca7a45` fails (`1 failure, 11 errors`: `--since` is unrecognized and
  argparse exits 2); `python3 scripts/loop_checks.py --all` → `465 tests (45 skipped)` in 54.7 s, OK; no safety
  module, workflow, fixture or existing test expectation changed; PR #27.
- Lesson: an after-change number is only honest with its run count — n = 2 / 1 / 0 here, and 2 of the 3 runs in
  those windows implemented the script they measure (`ci_wait.py`, `loop_checks.py`); only the 23:47 run called
  `loop_brief.py` (twice), the 04:03 run never did and spent 17 orientation calls.
- Next: B16 — re-read the three windows once each holds 3 working runs and record the steady-state values plus
  the adoption count of `loop_brief.py` / `ci_wait.py` / `loop_checks.py`; B04 needs real desktops and B10 is
  carried by PR #14.

## RSI-015 — 2027-01-02 — the after-merge value comes with the adoption of the command it measures

- Problem: RSI-014 made the after-only window one command, but the window report said nothing about whether the runs in
  it called `loop_brief.py`, `ci_wait.py` or `loop_checks.py`. A step count alone cannot tell an adopted command from a
  skipped one, and the windows now hold 4 / 3 / 2 / 1 working runs (20 completed, 17 working on 2027-01-02 17:30) so the
  steady-state after-change values of RSI-011 / RSI-012 / RSI-013 are readable — but only next to how many runs used
  each command.
- Hypothesis (E-015): `scripts/loop_steps.py` counts, per working run, the `terminal` / `execute_code` calls that name
  each of the three loop scripts and prints a `loop_commands_used:` line (+ `summary.loop_command_adoption` in `--json`,
  per-run `commands`); the three windows are recorded with their run counts, their adoption and what each run was.
- Change: `scripts/loop_steps.py` (`LOOP_COMMANDS`, `COMMAND_TOOLS`, `commands` in `analyze_calls`,
  `loop_command_adoption` in `summarize`, the `loop_commands_used:` line in `format_report`);
  `scripts/tests/test_loop_steps.py` +7 tests (three analyze cases, two summarize cases, the report line, the recorded
  page, and the JSON fields); `docs/rsi/LOOP_STEPS.md` steady-state table + history row; `LOOP_BRIEF.md`, `CI_WAIT.md`,
  `LOOP_CHECKS.md` after-change readings; `RSI_STATE.md`, `RSI_BACKLOG.md` (B16 closed, B17 added), `RSI_EXPERIMENTS.md`,
  `RSI_MEMORY.md`, `RSI_BENCHMARKS.md`.
- Metric: named defect removed (the window report carried no per-command adoption); the values are recorded, not
  claimed: window `--since "2027-01-01 19:46"` (4 working runs) orientation median 23 (14–38) = baseline 23, before
  first edit 24.5 (5–32), iterations 77, `ci_wait` 1, `verify` 13.5; window `--since "2027-01-02 00:02"` (3 runs)
  orientation 29, before first edit 28, `ci_wait` 1, `verify` 14; window `--since "2027-01-02 04:19"` (2 runs)
  `verify` 13.5; window `--since "2027-01-02 08:37"` (1 run). Adoption on the 4-run window: `loop_brief.py` 3 of 4
  (9 calls), `ci_wait.py` 4 of 4 (11 calls), `loop_checks.py` 3 of 4 (16 calls). Targets: `ci_wait` 4 → 1 met in every
  window; orientation 23 → 8 not met; `verify` 10.5 → 4 not met.
- Decision: accepted — `python3 scripts/loop_steps.py --since "2027-01-02 00:02"` prints `Runs: 3 completed ...;
  loop_commands_used: loop_brief.py in 2 of 3 working runs (6 calls), ci_wait.py in 3 of 3 working runs (6 calls),
  loop_checks.py in 2 of 3 working runs (15 calls)`; `python3 -m unittest scripts/tests/test_loop_steps.py` → `Ran 53
  tests`, OK on the branch; the same file on `9be3022` → `Ran 53 tests ... FAILED (failures=3, errors=6)` (9 of them
  fail on the base commit); no safety module, workflow, fixture or existing
  test expectation changed; PR #PENDING.
- Lesson: a window is only as good as what its runs were. Every run in the four windows is an implementation run or the
  upstream sync extension (23:47 wrote `ci_wait.py`, 04:03 `loop_checks.py`, 08:21 the `--since` window, 12:37
  extended PR #22 to v0.4.1 with 110 iterations and 17 GitHub reads) — so the 4-run orientation median 23 says nothing
  yet about the brief, and the next plain run is the first steady-state sample.
- Lesson: the brief cut the steps it replaces (`state_docs` 9 → 4, `github_read` 7 → 3) but orientation did not fall
  because `repo_orient` rose 4 → 8 and a `loop_brief.py` call counts in `queue_ledger` (2 → 4.5); read the step rows,
  not just the orientation total, before claiming a cut worked.
- Next: B17 — plain steady-state runs after `9be3022`, then re-read the window and name the next cut (`repo_orient`
  is the largest orientation step left); B04 needs real desktops and B10 is carried by PR #14.
