[← MueKwa](../README.md) · [RSI loop](README.md) · [RSI benchmarks](RSI_BENCHMARKS.md) · [Loop steps](LOOP_STEPS.md) · [Loop brief](LOOP_BRIEF.md)

# CI wait — one command that waits for a commit's checks to settle

RSI-012 (B13). [LOOP_STEPS.md](LOOP_STEPS.md) recorded that every working `muekwa-loop` run waits for CI with
one tool call per poll — a `sleep <n>` and a `curl .../check-runs`, or a `GET` of the check-runs — so `ci_wait`
is in 9 of 9 working runs, median 4 calls, max 10. This page describes `scripts/ci_wait.py`, which polls
inside one call and prints one summary:

```
python3 scripts/ci_wait.py <sha-or-branch>            # waits up to 540 s, polling every 30 s
python3 scripts/ci_wait.py 59b3ffe --timeout 300 --interval 20
python3 scripts/ci_wait.py 59b3ffe --json             # one JSON object
python3 scripts/ci_wait.py 59b3ffe --no-resolve --root PATH
```

- the **ref**: a short or full commit sha (a short sha is resolved with `git rev-parse --verify <ref>^{commit}`
  in `--root`; a branch name that git resolves is resolved too, and anything git cannot resolve is passed to the
  API as given);
- the **check-runs** of that commit, from `/repos/wcr2000/muekwa/commits/<ref>/check-runs`, every page of 100;
- the **summary**: how many are green, how many are running with their names, the names and conclusions that
  finished not green, the state in brackets, and the time and poll count it took.

## Rules it applies

| Input | Rule |
|---|---|
| a check-run | green when `conclusion` is `success` or `skipped`; running when `status` is not `completed`; not green when completed with any other conclusion |
| state | `red` if any not green, else `running` if any running, else `green`; `none` when the commit has no check-runs yet |
| settled | `green` or `red` — every check-run of the commit has completed and at least one exists; `running` and `none` keep polling until the timeout |
| exit code | `0` settled and green; `1` settled and not green (the names and conclusions are printed); `3` the timeout passed with checks still running or none started; `2` the check-runs could not be read (the reason goes to stderr, never a verdict) |
| `--timeout` | seconds to wait, default 540 — under the 600 s foreground limit of one terminal call; a `core` job that takes longer is a second call |
| `--interval` | seconds between polls, default 30; the last pause is cut to the time left before the timeout |
| `--json` | one object: `repo`, `ref`, `polls`, `elapsed_seconds`, `settled`, `timed_out`, `state`, `checks` |

Read-only: nothing is written anywhere. The token is found the way `upstream/github_api.py` finds it and is
never printed.

## Baseline it replaces — 2027-01-01

| Metric | Baseline | What the command covers |
|---|---|---|
| `ci_wait` calls per working run | median 4 (min 0, max 10) over 9 working runs of 12 completed on `f85ec0c` — 41 iterations, 9 of 9 working runs, 5.7% of iterations | every poll of the check-runs in one call |
| same, fresh read on `59b3ffe` | median 2, max 10 over 13 working runs of 16 completed (median 81 iterations); `ci_wait` 10 of 13 working runs, 42 iterations | the same |

The metric is measured on the **completed runs started after the merge**: `python3 scripts/loop_steps.py`
over the sessions in the local store. Target from the backlog: `ci_wait` median 4 → 1, max 10 → 1 per run that
waits. `scripts/loop_steps.py` counts a `ci_wait.py` call in `ci_wait` (the `CI_WAIT` rule, RSI-012), because a
wait call takes the place of those poll calls; running `test_ci_wait.py` is still `verify`.

After-change reading (RSI-015, 2027-01-02 17:30 — steady state): `python3 scripts/loop_steps.py --since
"2027-01-02 00:02"` (the committer time of the merge `1dd75f4`) keeps **3 working runs**, started 04:03, 08:21
and 12:37: `ci_wait` 1, 1, 1 → median **1** (target 4 → 1 met), `verify` 16, 13, 14 → median 14, iterations 74,
80, 110 → median 80; orientation 17, 29, 38 → median 29. Adoption (`loop_commands_used:`): `ci_wait.py` in
**3 of 3** working runs (6 calls) — the wait command is in every run; `loop_checks.py` in 2 of 3 (15 calls);
`loop_brief.py` in 2 of 3 (6 calls). The wider window `--since "2027-01-01 19:46"` (4 runs) gives `ci_wait`
median 1 with `ci_wait.py` in 4 of 4 (11 calls). Caveat: none of the three runs is a plain steady-state run —
04:03 wrote `loop_checks.py`, 08:21 wrote the `--since` window, 12:37 extended the upstream sync PR #22;
[LOOP_STEPS.md](LOOP_STEPS.md) holds the whole table.

## Reproduce

```sh
python3 scripts/ci_wait.py 59b3ffe            # settled state of one commit, up to 540 s
python3 scripts/ci_wait.py main --timeout 0   # one look, no wait: exit 0 green, 1 red, 3 still running
python3 scripts/ci_wait.py 59b3ffe --json
```

`scripts/tests/test_ci_wait.py` runs the script on a fake GitHub API and a fake clock (no network, no real
sleep): every check-run state, the poll sequence and its stop at the timeout, the exit codes, the short-sha
resolve, the two pages of a long check list, the JSON shape, the GitHub failure path, and this page.

## History

| Iteration | Commit | Metric moved | Before | After |
|---|---|---|---|---|
| RSI-012 | branch `feat/ci-wait` | named defect removed: each poll of the check-runs was its own tool call (`ci_wait` median 4, max 10 on `f85ec0c`; median 2, max 10 on `59b3ffe`) | 9 of 9 working runs waited with `sleep` + check-runs reads, 41 iterations over 12 runs | `scripts/ci_wait.py` polls inside one call and prints the settled state; the after-change value is measured with `python3 scripts/loop_steps.py` on the runs started after the merge |
