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
- **One command, not eleven: `python3 scripts/rsi_metrics.py`.** It prints the `RSI_BENCHMARKS.md` block for the
  current commit — tracked-tree numbers from `git ls-files`, the GitHub rows when a token is there (`--offline` skips
  them). Its test fails when the baseline table names a metric the script does not print, so the two cannot drift.
- **`git ls-files '*.py' | xargs wc -l | tail -1` is host-dependent.** When xargs splits the list into more than one
  batch, `tail -1` keeps only the last batch: `py_loc` read 37283 at `753604f` and 36325 at `e7cd10d` for 209968
  tracked lines. `xargs cat | wc -l` sums every file, and counting in Python matches it.
- **A release workflow that reads `releases/latest` cannot pass on the first release.** `build.yml`'s `update-linux`,
  `update-macos` and `update-windows` download the previous package from `releases/latest/download/...`, and
  `release-check.yml`'s `versions` job runs `gh release view` with no tag, so before the first published release they
  get a 404 (`curl` exit 22) and `release not found`. A red `update-*` job also makes the Build installers run's
  conclusion `failure`, which is what `release-installed.yml` waits for, so it is skipped too. `docs/release-checklist.md`
  holds the list; `scripts/tests/test_release_checklist.py` parses the three workflow files, so a new secret, variable
  or environment cannot go unlisted.
- **A workflow run reads `failure` when one job is `cancelled`, even with every other job `success`.** Run
  `52767066157` (`5edb0cb`) on `main`: 21 of 22 jobs `success`, `overlay-macos` `cancelled` at 901 s, run conclusion
  `failure`. Read the job list before calling `main` red; `overlay-macos` and `bridge-macos` end `cancelled` at
  901–927 s in 6 of the 10 most recent runs (their `timeout-minutes` is 10, so the 15-minute mark is something else,
  not established yet).
- **A percentage-only slowdown rule flags noise.** `bridge` 3 s → 5 s is +67% and not a regression; a flag needs a
  seconds floor as well (`scripts/ci_times.py`: over 20% **and** at least 30 s above the median). The same run's
  real flag was `bridge-tests (3)` 181 s → 277 s (+53%).
- **A fake API test must anchor its query string.** `"page=1" in path` is also true for `per_page=100&page=1`, so
  the paging test answered page 1 twice and the second page never loaded; match `path.endswith("&page=1")` or parse
  the query.
- **Windows certificate stores can fail CPython's default TLS setup; fall back per purpose.** One certificate in a
  Windows store that Windows cannot decode raises `OSError` winerror -2146881269 (`CRYPT_E_ASN1_BADTAG`) from
  `ssl.enum_certificates` inside `SSLContext.load_default_certs`, and every client built afterwards fails — even for a
  local model. CPython 3.11–3.14 reads the stores through `ssl.SSLContext._load_windows_store_certs(storename, purpose)`,
  so wrapping that method for the lifetime of an entry point and loading the `certifi` roots only on that winerror and
  only for `Purpose.SERVER_AUTH` keeps verification on and lets other errors raise; restore the loader in a `finally`.
  Simulate it in tests, including on Linux CI, by patching `ssl.sys` to `platform="win32"` and `ssl.enum_certificates`
  to raise.
- **A contract file is only tested while the test loops over it — check the loop, not the file name.** Both event
  readers (`bridge/tests/test_protocol.py`, `tests/protocol.test.ts`) cover all 31 fixture types because each
  parametrizes over the whole fixture list; a reader that only mentions `fixtures.jsonl` can cover one type and
  leave the rest untested. `scripts/contract_coverage.py` looks for the looping idiom itself
  (`parametrize("fixture", EVENTS`, `it.each(events)`) and runs `ci_jobs.jobs_for()` on the reader, so deleting
  the loop or moving the file out of a CI job fails. Match a `tests.yml` command by its exact `- run:` line, not
  as a substring: `node qa/demo/selftest.mjs --other` would still contain the shorter command.
- **A `with sqlite3.connect(...)` block does not close the connection.** It commits or rolls back on exit and
  keeps the file handle open; on Windows the next delete or temp-dir cleanup fails with WinError 32 against the
  database file. Open the store read-only (`file:...?mode=ro`, `uri=True`) and close it with `contextlib.closing`
  so a measurement script cannot write and does not hold the lock.
- **Hermes keeps one `sessions` row per cron run; the cost of a run is in that row.** `source = 'cron'`, the title
  is `<job> · <finish time>` once the run ends (a run in progress has no title yet), and `tool_call_count`,
  `api_call_count`, `output_tokens`, `started_at`/`ended_at` give iterations, calls, tokens and minutes without
  parsing transcripts. Read it from `$LOCALAPPDATA%/hermes/state.db` (or `--db`); never print the session id.
- **A compacted run keeps every earlier message twice in `messages`.** Read `messages` with `active = 1` (and
  `role = 'assistant'`, `tool_calls IS NOT NULL`) or one run counts double (76 → 192 tool calls on the
  Dec 31 06:14 run). Tool names come from `tool_calls` JSON: `item['function']['name']` / `['arguments']`.
- **Classify a tool call by its path, not by the text it carries.** A `patch`/`write_file` arg holds the whole
  new file content, so a regex over all arguments matched the word `pull_request` inside prose and counted two
  edits as PR text; the path (`pr_body`, `docs/rsi/`, …) is the only reliable signal for edits and writes.
- **The orientation inputs are the same every run; print them once.** `scripts/loop_brief.py` (RSI-011) prints the
  repo state, the queue keys not settled in the ledger, the `Iteration status` rows, every open PR with its
  `mergeable_state` and check-runs, and the `main` head checks in one call; when the store was re-read after
  three more runs the medians had not moved (orientation 23, before first edit 26.5), so the cut has to come from
  a command, not from a run being careful.
- **A metric's own helper call belongs in the step it replaces, or the metric lies by leaving it out.** A
  `loop_brief.py` call reads the queue, the state row and GitHub; `scripts/loop_steps.py` has a `BRIEF` rule that
  counts it in `queue_ledger` (the first orientation step) and still leaves `test_loop_brief.py` in `verify` —
  the lookbehind `(?<!test_)` is what keeps a unittest run of the file out of the orientation total.
- **A JSON-lines reader that finds a missing or bad file names it, never raises.** The brief notes
  `queue.jsonl not found` / `1 unreadable line(s)` and still prints the rest, the way `rsi_metrics.py` prints
  `GitHub metrics not measured: ...` instead of a number.
- **A working loop run is about a third orientation.** Over 12 completed runs (9 working, median 81 iterations):
  orientation (queue/ledger + state docs + git orientation + GitHub reads) median 23, first edit after median 27
  calls, five `docs/rsi/` state files read in every working run (`LOOP_STEPS.md`). Cut candidates: B12 one brief
  command, B13 one CI wait command.
- **A wait loop is a tool-call loop: put the poll inside one command.** `scripts/ci_wait.py` (RSI-012) polls the
  check-runs of a commit every 30 s up to 540 s in one call and exits 0 settled green / 1 not green (names printed) /
  3 still running at the timeout / 2 unreadable; `--timeout 0` is one look. `scripts/loop_steps.py` counts a
  `ci_wait.py` call in `ci_wait` (the `CI_WAIT` rule) while `test_ci_wait.py` stays `verify`.
- **A paged GitHub read ends on a short page, not only on `total_count`.** A `total_count` larger than the pages
  really hold sent the first `ci_wait.py` loop through all 20 pages re-reading the same answer; stop when
  `len(batch) < per_page`.
- **A shell wait for CI is `sleep` + a check-runs read per poll.** Keep the default `--timeout` under the 600 s
  terminal foreground limit (540 s) so one call never times out at the tool layer.
- **A verify round is the same list of commands: run the changed tests in one call.** `scripts/loop_checks.py`
  (RSI-013) lists the changed `scripts/tests/test_*.py` (`git diff --name-only <base>` plus untracked
  `git ls-files --others --exclude-standard` — a new file is untracked and the diff does not show it), the
  `scripts/tests/test_<name>.py` of each changed `scripts/<name>.py`, and `test_upstream.py`, runs each as one
  `python3 -m unittest <file>`, and prints `checks: N of M passed`; `--pr-event FILE` adds `check_pr_text.py`,
  `--all` the whole discovery. A failed check prints its last lines under its row, so no second call is needed
  to read the failure. `scripts/loop_steps.py` counts a `loop_checks.py` call in `verify` (the `LOOP_CHECKS` rule).
- **A `unittest` check passes only when the output carries `Ran N tests`.** A zero exit with a usage message or a
  skipped import must read as a failed check (`loop_checks.py`), the same way `ci_wait.py` refuses to print a
  verdict when the check-runs could not be read.
- **An after-change number is a window on `started_at`, printed with its run count.** `python3 scripts/loop_steps.py
  --since "<merge committer time>"` (RSI-014; the time is `git log -1 --format=%cd --date=format:'%Y-%m-%d %H:%M' <merge sha>`)
  keeps the completed runs started at or after the merge; `--until` is exclusive. Always write the `n` beside the
  number (first read: 2 / 1 / 0 runs after `59b3ffe` / `1dd75f4` / `4ca7a45`) and do not read a median out of 1 or 2 runs.
- **Post-merge runs are mostly implementation runs.** The 23:47 run wrote `ci_wait.py` and the 04:03 run wrote
  `loop_checks.py`, so their `ci_wait` / `verify` counts include testing the new script; a steady-state value needs
  the runs that implement some other change, and the count of runs that actually call `loop_brief.py` /
  `ci_wait.py` / `loop_checks.py` is the first thing to check (only the 23:47 run called the brief; the 04:03 run
  never did and spent 17 orientation calls).
- **An after-merge window is only as good as what its runs were.** Every run in the RSI-014/RSI-015 windows was an
  implementation run or the upstream sync extension (23:47 wrote `ci_wait.py`, 04:03 `loop_checks.py`, 08:21 the
  `--since` window, 12:37 extended PR #22 to v0.4.1 at 110 iterations), so a window of 3–4 working runs still says
  nothing about a steady state. List what each run in the window was before quoting a median, and read
  `loop_commands_used:` (RSI-015: how many runs called `loop_brief.py` / `ci_wait.py` / `loop_checks.py`).
- **Read the step rows, not only the orientation total.** The brief cut `state_docs` 9 → 4 and `github_read` 7 → 3
  but `repo_orient` rose 4 → 8 and a `loop_brief.py` call counts in `queue_ledger` (2 → 4.5), so orientation stayed
  23 on the 4-run window and read 29 on the 3-run one; a total that did not move can hide two steps going opposite ways.
