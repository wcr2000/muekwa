[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md) · [Loop steps](LOOP_STEPS.md)

# Loop brief — one command for the orientation steps

RSI-011 (B12). [LOOP_STEPS.md](LOOP_STEPS.md) recorded that a working `muekwa-loop` run spends a median 23 of
its 81 tool iterations on the inputs that are the same every run (`queue_ledger` 2 + `state_docs` 9 +
`repo_orient` 4 + `github_read` 7) and makes its first edit after median 27 calls. This page describes
`scripts/loop_brief.py`, which prints those inputs in one tool call:

- the **repo** line: branch, head, changed paths, `origin/main`, ahead/behind, the last three commits on
  `origin/main`, and whether `git fetch origin --prune` ran;
- the **upstream queue**: every key in `queue.jsonl` that is not settled in `triage.jsonl`, with its kind,
  title and URL, the deferred keys, and the number of `issue` verdicts in the last seven days against the
  cap of two;
- the **rsi state** rows of the `Iteration status` table in `docs/rsi/RSI_STATE.md` (`Current iteration`,
  `Last accepted change`, `Open pull request`, `Next iteration`);
- the **open pull requests**: number, title, head ref, draft or ready, `mergeable_state` (from the PR
  itself), and the check-runs on the PR head;
- the **main head** check-runs.

## Rules it applies

| Input | Rule |
|---|---|
| queue key `k` | settled when `triage.jsonl` has a line for `k` with a verdict other than `deferred`; listed as deferred when the verdict is `deferred`; otherwise listed as unprocessed |
| the same key twice in `queue.jsonl` | counted once (first line wins) |
| weekly issue cap | ledger lines with `verdict: "issue"` and a `date` 0–6 days before today; `issue_cap_reached` at 2 |
| a blank or non-JSON line, a missing file | skipped and named in a `queue:` note, never an error |
| check-runs | `success` and `skipped` are green; a check whose `status` is not `completed` is counted as running; a completed check with any other conclusion is listed as not green and makes the state `red` |
| check-runs state | `red` if any not green, else `running` if any running, else `green`; `none` when the commit has none |
| `--offline` | no fetch and no GitHub call; the local half still prints and `github: not read (--offline)` says so |
| `--no-fetch` | GitHub is read but `git fetch origin --prune` is skipped |
| a GitHub helper failure | the local half still prints, with `GitHub not read: <error>` on the last line |

Read-only: nothing is written to the queue, the ledger, the state files or GitHub. The token is found the
way `upstream/github_api.py` finds it and is never printed.

## Baseline it replaces — 2027-01-01, `f85ec0c`

| Metric | Baseline (12 completed runs, 9 working) | What the brief covers |
|---|---|---|
| `orientation_iterations_per_working_run` | median 23 (min 17, max 34) | queue/ledger (`queue_ledger`), the `RSI_STATE.md` row (`state_docs` in part), git orientation (`repo_orient`, with the fetch), open PRs and check state (`github_read`) |
| `iterations_before_first_edit` | median 27 (min 11, max 33) | the same calls, which come before the first edit |

The metric is measured on the **completed runs started after the merge**: `python3 scripts/loop_steps.py`
over the sessions in the local store. Target from the backlog: `orientation_iterations_per_working_run`
23 → 8 or less and `iterations_before_first_edit` 27 → 12 or less.

After-change reading (RSI-015, 2027-01-02 17:30 — steady state): `python3 scripts/loop_steps.py --since
"2027-01-01 19:46"` (the committer time of the merge `59b3ffe`) keeps **4 working runs**, started 2027-01-01
23:47 and 2027-01-02 04:03, 08:21 and 12:37: orientation 14, 17, 29, 38 → median **23** (baseline 23 — the
target 8 or less is not met), before first edit 21, 5, 28, 32 → median **24.5** (baseline 26.5), iterations
65, 74, 80, 110 → median **77**. The brief is adopted — `loop_commands_used: loop_brief.py in 3 of 4 working
runs (9 calls)` — and it did cut `state_docs` (9 → 4) and `github_read` (7 → 3), but `repo_orient` rose (4 → 8)
and `queue_ledger` (2 → 4.5, the brief call counts there) so orientation did not move. **None of the 4 runs is
a plain steady-state run**: 23:47 wrote `ci_wait.py`, 04:03 wrote `loop_checks.py`, 08:21 wrote the `--since`
window, 12:37 extended the upstream sync PR #22 (110 iterations, 17 GitHub reads). The 3-run window
`--since "2027-01-02 00:02"` reads orientation 29, before first edit 28; a steady-state median waits for 3
plain runs after `9be3022` (B17); [LOOP_STEPS.md](LOOP_STEPS.md) holds the window rules and the table.

A fresh read of the same store on `2027-01-01` (after three more runs: 77, 51 and 44 iterations) gives
15 completed runs, 12 working (median 77 iterations), `orientation_iterations_per_working_run` still median
23 (min 9, max 34) and `iterations_before_first_edit` median 26.5 (min 2, max 33) — the numbers did not
move on their own. `scripts/loop_steps.py` counts a `loop_brief.py` call in `queue_ledger` (the `BRIEF` rule,
RSI-011), because the brief takes the place of those orientation calls and the sum would otherwise leave it
out; running `test_loop_brief.py` is still `verify`. The brief does not read `RSI_EXPERIMENTS.md`,
`RSI_BACKLOG.md`, `RSI_MEMORY.md`, `RSI_CHANGELOG.md` or `RSI_BENCHMARKS.md` — a run still reads the file of
the state it is about to edit.

## Reproduce

```sh
python3 scripts/loop_brief.py              # fetch origin, then every section
python3 scripts/loop_brief.py --offline    # no network
python3 scripts/loop_brief.py --json       # one JSON object: repo, queue, rsi_state, github
python3 scripts/loop_brief.py --root PATH --cache-dir PATH --no-fetch --today YYYY-MM-DD
```

The queue and ledger default to the Hermes cache folder on this host
(`%LOCALAPPDATA%/hermes/cache/muekwa-upstream` on Windows, `~/.hermes/cache/muekwa-upstream` elsewhere), or
`$MUEKWA_UPSTREAM_CACHE`. `scripts/tests/test_loop_brief.py` runs the script on a throwaway state file and
cache folder and on a fake GitHub API (no network, no real queue): every queue rule, the 7-day issue window
and the cap, the state-row parse, the check-run states, the two pages of a long check list, the PR detail
read, the offline and GitHub-failure paths, the JSON shape, and this page.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-011 | branch `feat/loop-brief` | named defect removed: nothing printed the queue-vs-ledger diff, the state row, the open PRs and the check state in one call (`orientation_iterations_per_working_run` and `iterations_before_first_edit` are measured on the runs after the merge) | orientation median 23 (17–34) of a median 81 iterations, before first edit median 27 (11–33) on `f85ec0c`; reading them took `queue_ledger` 2 + `state_docs` 9 + `repo_orient` 4 + `github_read` 7 calls | `scripts/loop_brief.py` prints repo, queue (0 unprocessed of 7 keys, issue verdicts 1 of 2), the four state rows, 2 open PRs with `mergeable_state` and their check-runs, and main head `22 of 22 green` in one call (~5 s) |
