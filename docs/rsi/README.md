[← MueKwa](../README.md) · [All guides](../README.md)

# The RSI loop — how MueKwa improves itself

Status: adopted 2026-12-29. Applies to every engineering loop working from this repository.

MueKwa already has one loop: it follows the upstream project named in [UPSTREAM.md](../../UPSTREAM.md).
`upstream/watch.py` opens an issue when upstream fixes a bug and `upstream/sync.py` pulls a new upstream release into
the `vendor` branch. That loop answers "what did upstream change".

This document adds the second loop, Recursive Self-Improvement (RSI): "where is MueKwa itself still weak". It is a
process, not a feature: every iteration measures, changes one thing, and keeps the change only if a measurement moved.

Two things to be honest about, because they shape the loop:

- **MueKwa is a downstream fork, not a clean-room rewrite.** Code and behaviour come from the upstream project named in
  [UPSTREAM.md](../../UPSTREAM.md) under Apache-2.0, renamed by `upstream/rebrand.py`, with `LICENSE` and `NOTICE`
  kept. Do not describe MueKwa as an "independent" or "clean-room" reimplementation; say "a fork of its upstream
  project that tracks upstream releases".
- **The upstream loop and the RSI loop share every gate.** One work unit per run is either an upstream sync / watched
  bug, or one RSI candidate. Not both.

## The loop

| Step | What it means here | Evidence it must leave |
|---|---|---|
| 1 Observe | read `git log`, open issues (including the ones `watch.py` opened), open PRs, CI results on `main`, `docs/benchmarks.md`, `qa/`, `docs/rsi/RSI_STATE.md` | state checked from git and the API, not from an old report |
| 2 Evaluate | run the commands recorded in `RSI_BENCHMARKS.md` on the commit under test | the numbers, with the commit they belong to |
| 3 Identify | find weaknesses, bottlenecks, gaps, flakes, stale docs, missing coverage | each item points at its evidence |
| 4 Prioritize | rank in `RSI_BACKLOG.md` by impact, feasibility, cost, risk | the ranked row |
| 5 Hypothesize | write the `E-xxx` row in `RSI_EXPERIMENTS.md` with the metric that should move | the row, before any code |
| 6 Implement | smallest change that tests the hypothesis, on a branch or worktree | diff; protocol fixture first if an event changes (`AGENTS.md`) |
| 7 Validate | the CI jobs that must pass (`overlay`, `core`, `bridge`, `bridge-jiuwen`, `actionlint` — see `CONTRIBUTING.md`), `scripts/test.sh` where it can run; live tests only when the person asks | the commands and what they printed |
| 8 Compare | the same measurement on `main` before and on the branch after | before/after numbers |
| 9 Select | keep only if every gate passes and a metric improved — or a named defect is gone with a test that failed before | merge, or revert and a recorded rejection |
| 10 Learn | update `RSI_STATE.md`, `RSI_EXPERIMENTS.md`, `RSI_CHANGELOG.md`, `RSI_MEMORY.md` and, when a metric moved, `RSI_BENCHMARKS.md` in the same PR | files in the same diff |
| 11 Repeat | the next run starts from the new state | — |

## What a candidate is accepted for

Accept a candidate only when all of these hold:

- the mandatory CI jobs pass on the branch;
- at least one metric defined in `RSI_BENCHMARKS.md` improved, or a named defect was removed with a test that failed
  before the change and passes after it;
- safety behaviour did not get weaker: `gate.py` (asks first), `arbiter.py` (pause, resume, stop), `hands_off.py`
  (pause when the person touches the mouse or keyboard) and `scope.py` (Private mode) keep their behaviour and their
  tests (`AGENTS.md`);
- no key, secret or screen content appears in logs, events, tests or fixtures (`redact.py`);
- the improvement is reproducible from the recorded commands and commit;
- rollback is the revert of the merge.

**Never change the evaluation criteria to make a candidate pass.** Tests, CI workflows, `protocol/fixtures.jsonl` and
the safety modules' tests are protected. A change that makes the agent ask less often needs a proposal first
(`CONTRIBUTING.md`, rule 2).

## Safety and bounds

- `AGENTS.md` applies: do not run an unreviewed branch on a person's desktop or with their keys; live tests, real input
  and model calls run only when the person asks for them.
- Merging, releases and repository settings stay with the maintainers. A loop run — agent or human — opens the pull
  request and leaves it for a maintainer.
- Budget: one unit per run, a fixed iteration cap, stop when the cap is spent or no candidate can show a measurable
  gain and say so.
- A number not measured is not given (`docs/benchmarks.md`); never cherry-pick a run; every number stays bound to the
  commit, machine and model it was measured on.

## Persistent files (`docs/rsi/`)

| File | Holds | Update when |
|---|---|---|
| `RSI_STATE.md` | current state and iteration status | every iteration that changes something |
| `RSI_BACKLOG.md` | ranked opportunities, one row each, with the metric it would move | when a candidate is found, ranked or closed |
| `RSI_EXPERIMENTS.md` | hypotheses and before/after results | before the code and after measuring |
| `RSI_BENCHMARKS.md` | metric definitions, baseline and history, with the commands | when a baseline or a result is measured |
| `RSI_MEMORY.md` | validated lessons | when an iteration teaches one |
| `RSI_CHANGELOG.md` | accepted and rejected iterations | every iteration |

## Iteration report

Each iteration reports: iteration number, problem (with evidence), hypothesis, change (files, commit, PR), baseline
metric, candidate metric, regression and safety checks, accepted or rejected, lesson, next iteration.

## Decision

Recorded in this file rather than an ADR directory, because the repository has no ADR set yet:

- MueKwa adopts the RSI loop (this document) for its own engineering, next to the upstream loop in `UPSTREAM.md`.
- A unit of work is one of the two, never both; both go through the same CI gates and review.
- Acceptance needs a measured gain or a named defect with a failing test, under the protected criteria above.
- The maintainers keep merge, release and repository settings; state files travel in the same PR as the change.
