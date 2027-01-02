"""Which steps a `muekwa-loop` run repeats, and how many of its tool iterations each step takes.

RSI-010 (B11). The loop's working runs sat at 65-93 tool iterations against the 100-iteration cap (RSI-009,
docs/rsi/LOOP_COST.md) and nothing said where those iterations went, so no change could be aimed at cutting
them. Hermes keeps every message of a run in its session store (`state.db`, table `messages`); this script
reads the tool calls of each completed `muekwa-loop` run, read-only, puts each call into one step category and
prints:

    python3 scripts/loop_steps.py                    # one row per step, one row per run, the summary lines
    python3 scripts/loop_steps.py --json             # the runs, the step counts and the summary as JSON
    python3 scripts/loop_steps.py --db PATH --job NAME --min-iterations 20
    python3 scripts/loop_steps.py --since "2027-01-01 19:46"   # only the runs started at or after that local time

`--since` and `--until` take a local date-time (`YYYY-MM-DD[ HH:MM[:SS]]`; a date alone is 00:00) and keep only
the runs whose `started_at` is at or after `--since` and strictly before `--until`. They exist for the after-change
value (RSI-014): the runs that count for a change are the ones started after the merge commit, whose committer
time is `git log -1 --format=%cd --date=format:'%Y-%m-%d %H:%M' <merge sha>`.

The two numbers the next change is measured against:

- `orientation_iterations_per_working_run`: the median number of tool calls a working run spends reading the
  inputs that are the same every run — the upstream delta queue and ledger, the RSI state docs, git
  orientation (`fetch`/`log`/`status`/`branch`) and GitHub reads (`queue_ledger + state_docs + repo_orient +
  github_read`).
- `iterations_before_first_edit`: the median number of tool calls a working run makes before its first edit or
  write call.

A working run is a completed run with at least `--min-iterations` (default 20) tool calls; a short run (the
runs that looked at the queue and opened nothing) is counted but not in the medians. Messages are filtered to
`active = 1`, because a compacted session keeps a second (inactive) copy of every earlier message. No network,
no model, no screen; the session id is never printed.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sqlite3
import statistics
import sys
from datetime import datetime
from pathlib import Path

from loop_cost import DEFAULT_JOB, SHORT_RUN_ITERATIONS, default_db

#: Every step a tool call can be put into, in the order they are listed when two steps tie on iterations.
STEPS = (
    "queue_ledger",
    "state_docs",
    "repo_orient",
    "github_read",
    "github_write",
    "code_read",
    "edit",
    "verify",
    "pr_text",
    "commit_push",
    "ci_wait",
    "merge",
    "other",
)

#: The steps that read inputs which are the same on every run: the setup a single brief command could replace.
ORIENTATION = ("queue_ledger", "state_docs", "repo_orient", "github_read")

STEP_MEANINGS = {
    "queue_ledger": "read the upstream delta queue, triage ledger or delta state",
    "state_docs": "read the RSI state docs, AGENTS/CONTRIBUTING/UPSTREAM, the benchmark table or the release checklist",
    "repo_orient": "git fetch / log / status / branch / diff / rev-parse / worktree",
    "github_read": "GitHub API read: open PRs and issues, check runs, runs, job lists",
    "github_write": "GitHub API write: open an issue or post a label or comment",
    "code_read": "read source, tests, workflows or CI logs; search the tree",
    "edit": "patch / write_file / skill_manage (code, tests, docs)",
    "verify": "run the test suites or a check script (unittest, pytest, vitest, cargo, rsi_metrics, check_pr_text, ...)",
    "pr_text": "write the PR body, run check_pr_text.py or POST the pull request",
    "commit_push": "git add / commit / push",
    "ci_wait": "sleep or poll for CI to finish",
    "merge": "PUT .../merge, or delete the merged branch",
    "other": "anything else (a local analysis script, a worktree remove, ...)",
}

QUEUE_FILE = re.compile(r"queue\.jsonl|triage\.jsonl|delta_state\.json")
SLEEP = re.compile(r"\bsleep\s+\d|time\.sleep\(")
#: A call of the one-shot orientation brief (RSI-011) reads the queue, the state row and GitHub: it takes the
#: place of those calls, so it is counted in `queue_ledger` (the first of the four orientation steps). Not
#: test_loop_brief.py: running that file is a `verify` call.
BRIEF = re.compile(r"(?<!test_)loop_brief\.py")
#: A call of the one-shot CI wait (RSI-012) replaces the `sleep <n>` + check-runs poll sequence, so it is counted
#: in `ci_wait`. Not test_ci_wait.py: running that file is a `verify` call.
CI_WAIT = re.compile(r"(?<!test_)ci_wait\.py")
#: A call of the one-shot verify command (RSI-013) replaces several unittest / check_pr_text calls, so it is
#: counted in `verify`. Not test_loop_checks.py: running that file is a `verify` call too, and the lookbehind
#: keeps its name from being read as the command.
LOOP_CHECKS = re.compile(r"(?<!test_)loop_checks\.py")
#: The one-shot commands the loop adds to cut a step, each with the rule that names a call of it (RSI-015):
#: `loop_brief.py` (RSI-011), `ci_wait.py` (RSI-012), `loop_checks.py` (RSI-013). A run uses a command when one of
#: its `terminal` / `execute_code` calls names the script; the count says an after-merge number came from runs that
#: called the command or from runs that skipped it.
LOOP_COMMANDS = (
    ("loop_brief.py", BRIEF),
    ("ci_wait.py", CI_WAIT),
    ("loop_checks.py", LOOP_CHECKS),
)
COMMAND_TOOLS = ("terminal", "execute_code")
MERGE_CALL = re.compile(r"-X\s*PUT[^\n]*/merge|/pulls/\d+/merge|push origin --delete")
PR_CREATE = re.compile(r"-X\s*POST[^\n]*/pulls\b|check_pr_text|pr_body")
PR_BODY_PATH = re.compile(r"pr[_-]?body", re.IGNORECASE)
GIT_SHIP = re.compile(r"git\s+(add|commit|push)\b")
VERIFY = re.compile(
    r"unittest|pytest|vitest|cargo\s+(test|clippy|check)|scripts/test\.sh|rsi_metrics\.py|"
    r"contract_coverage\.py|ci_times\.py|loop_cost\.py|loop_steps\.py|npm\s+(test|run)|check_left_out|--check"
)
GITHUB = re.compile(r"api\.github\.com|github\.com/repos")
GITHUB_WRITE = re.compile(r"-X\s*(POST|PATCH|PUT|DELETE)")
STATE_DOC = re.compile(
    r"docs/rsi/|AGENTS\.md|CONTRIBUTING\.md|UPSTREAM\.md|docs/benchmarks\.md|LOOP_COST|LOOP_STEPS|release-checklist"
)
GIT_ORIENT = re.compile(r"git\s+(fetch|log|status|branch|rev-parse|ls-remote|diff|show|checkout|merge|worktree)\b")
INSPECT = re.compile(
    r"\b(sed|grep|rg|ls|find|head|tail|cat|wc|nl|awk|cut|zipfile|zipinfo|unzip)\b|git ls-files|python3? -c|python3? - |Path\("
)

COLUMNS = "id, title, started_at, ended_at, tool_call_count"

#: Local date-time forms `--since` and `--until` accept, most precise first; a date alone means 00:00.
WHEN_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d")


def parse_when(text: str) -> float:
    """A local date-time as a POSIX timestamp. Raises ValueError with the accepted forms."""
    cleaned = text.strip()
    for form in WHEN_FORMATS:
        try:
            return datetime.strptime(cleaned, form).timestamp()
        except ValueError:
            continue
    raise ValueError(f"not a local date-time (YYYY-MM-DD[ HH:MM[:SS]]): {text!r}")


def in_window(runs: list[dict], since: float | None = None, until: float | None = None) -> list[dict]:
    """The runs whose `started_at` is at or after `since` and strictly before `until`."""
    kept: list[dict] = []
    for run in runs:
        if since is not None and run["started_at"] < since:
            continue
        if until is not None and run["started_at"] >= until:
            continue
        kept.append(run)
    return kept


def window_text(since: float | None = None, until: float | None = None) -> str:
    """The `window:` line of the report, or an empty string when no bound was given."""
    bounds: list[str] = []
    if since is not None:
        bounds.append(f"started_at >= {_when(since)}")
    if until is not None:
        bounds.append(f"started_at < {_when(until)}")
    return "" if not bounds else "window: " + ", ".join(bounds)


def connect_read_only(path: Path) -> sqlite3.Connection:
    """Open the store so that nothing in this script can write to it."""
    if not path.exists():
        raise FileNotFoundError(f"Hermes session store not found: {path}")
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def load_runs(db: Path, job: str = DEFAULT_JOB) -> tuple[list[dict], int]:
    """Completed runs of `job` (oldest first) with their session id, and the count of unfinished rows."""
    prefix = f"{job} · "
    query = (
        f"SELECT {COLUMNS} FROM sessions "
        "WHERE source = 'cron' AND (title = ? OR substr(title, 1, ?) = ?) "
        "ORDER BY started_at"
    )
    with contextlib.closing(connect_read_only(db)) as connection:
        rows = connection.execute(query, (job, len(prefix), prefix)).fetchall()
    runs: list[dict] = []
    unfinished = 0
    for session_id, title, started, ended, iterations in rows:
        if ended is None or started is None:
            unfinished += 1
            continue
        runs.append({
            "session_id": session_id,
            "title": title,
            "started_at": float(started),
            "ended_at": float(ended),
            "recorded_iterations": int(iterations or 0),
        })
    runs.sort(key=lambda run: run["started_at"])
    return runs, unfinished


def parse_tool_calls(raw: str | None) -> list[tuple[str, object]]:
    """The (tool name, arguments) pairs of one assistant message's `tool_calls` JSON."""
    if not raw:
        return []
    try:
        calls = json.loads(raw)
    except (TypeError, ValueError):
        return []
    pairs: list[tuple[str, object]] = []
    if not isinstance(calls, list):
        return pairs
    for call in calls:
        if not isinstance(call, dict):
            continue
        function = call.get("function") if isinstance(call.get("function"), dict) else call
        name = function.get("name")
        if name:
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    pass
            pairs.append((str(name), arguments))
    return pairs


def load_calls(connection: sqlite3.Connection, session_id: str) -> list[tuple[str, object]]:
    """Every tool call of a session, in order; only active messages (a compacted run keeps inactive copies)."""
    rows = connection.execute(
        "SELECT tool_calls FROM messages "
        "WHERE session_id = ? AND role = 'assistant' AND tool_calls IS NOT NULL AND active = 1 "
        "ORDER BY timestamp, id",
        (session_id,),
    ).fetchall()
    calls: list[tuple[str, object]] = []
    for (raw,) in rows:
        calls.extend(parse_tool_calls(raw))
    return calls


def _arguments_dict(args: object) -> dict:
    if isinstance(args, dict):
        return args
    if isinstance(args, str):
        try:
            loaded = json.loads(args)
        except ValueError:
            return {}
        return loaded if isinstance(loaded, dict) else {}
    return {}


def args_text(args: object) -> str:
    """The text of a call's arguments, for the rules that read a shell command or a python snippet."""
    if isinstance(args, str):
        try:
            loaded = json.loads(args)
        except ValueError:
            return args
        return " ".join(str(value) for value in loaded.values()) if isinstance(loaded, dict) else args
    if isinstance(args, dict):
        return " ".join(str(value) for value in args.values())
    return "" if args is None else str(args)


def classify(tool_name: str, args: object) -> str:
    """The step one tool call belongs to. The rule order is the documented order (docs/rsi/LOOP_STEPS.md)."""
    text = args_text(args)
    if tool_name in ("patch", "write_file"):
        path = str(_arguments_dict(args).get("path", ""))
        return "pr_text" if PR_BODY_PATH.search(path) else "edit"
    if tool_name == "skill_manage":
        return "edit"
    if tool_name == "search_files":
        return "code_read"
    if tool_name == "read_file":
        if QUEUE_FILE.search(text):
            return "queue_ledger"
        if STATE_DOC.search(text):
            return "state_docs"
        return "code_read"
    if tool_name in ("terminal", "execute_code"):
        if MERGE_CALL.search(text):
            return "merge"
        if PR_CREATE.search(text):
            return "pr_text"
        if GIT_SHIP.search(text):
            return "commit_push"
        if BRIEF.search(text):
            return "queue_ledger"
        if CI_WAIT.search(text):
            return "ci_wait"
        if LOOP_CHECKS.search(text):
            return "verify"
        if VERIFY.search(text) and not GITHUB.search(text):
            return "verify"
        if SLEEP.search(text):
            return "ci_wait"
        if QUEUE_FILE.search(text):
            return "queue_ledger"
        if GITHUB.search(text):
            return "github_write" if GITHUB_WRITE.search(text) else "github_read"
        if STATE_DOC.search(text):
            return "state_docs"
        if GIT_ORIENT.search(text):
            return "repo_orient"
        if INSPECT.search(text):
            return "code_read"
        return "other"
    return "other"


def analyze_calls(calls: list[tuple[str, object]]) -> dict:
    """Step counts, orientation total, first-edit index and loop-command calls of one run's tool calls."""
    counts = {step: 0 for step in STEPS}
    commands = {command: 0 for command, _ in LOOP_COMMANDS}
    first_edit: int | None = None
    for index, (name, args) in enumerate(calls, start=1):
        step = classify(name, args)
        counts[step] += 1
        if step == "edit" and first_edit is None:
            first_edit = index
        if name in COMMAND_TOOLS:
            text = args_text(args)
            for command, pattern in LOOP_COMMANDS:
                if pattern.search(text):
                    commands[command] += 1
    return {
        "iterations": len(calls),
        "steps": counts,
        "commands": commands,
        "orientation": sum(counts[step] for step in ORIENTATION),
        "before_first_edit": None if first_edit is None else first_edit - 1,
    }


def load_step_runs(db: Path, job: str = DEFAULT_JOB) -> tuple[list[dict], int]:
    """Each completed run with its step counts, oldest first, and the count of unfinished rows."""
    runs, unfinished = load_runs(db, job)
    with contextlib.closing(connect_read_only(db)) as connection:
        for run in runs:
            run.update(analyze_calls(load_calls(connection, run["session_id"])))
    return runs, unfinished


def summarize(runs: list[dict], min_iterations: int = SHORT_RUN_ITERATIONS) -> dict:
    """The step table and the headline numbers over the working runs (at least `min_iterations` calls)."""
    working = [run for run in runs if run["iterations"] >= min_iterations]
    summary: dict = {
        "runs": len(runs),
        "working_runs": len(working),
        "short_runs": len(runs) - len(working),
        "min_iterations": min_iterations,
        "median_iterations_per_working_run": None,
        "note": None,
    }
    if not working:
        summary["note"] = f"no working runs (>= {min_iterations} iterations)"
        return summary
    iterations = [run["iterations"] for run in working]
    summary["median_iterations_per_working_run"] = statistics.median(iterations)
    summary["min_iterations_seen"] = min(iterations)
    summary["max_iterations_seen"] = max(iterations)
    total_working = sum(iterations)
    totals, runs_present, medians = {}, {}, {}
    for step in STEPS:
        values = [run["steps"][step] for run in working]
        totals[step] = sum(values)
        runs_present[step] = sum(1 for value in values if value > 0)
        medians[step] = statistics.median(values)
    summary["step_totals"] = totals
    summary["step_runs"] = runs_present
    summary["step_median_per_working_run"] = medians
    summary["step_share_percent"] = {step: round(100.0 * totals[step] / total_working, 1) for step in STEPS}
    summary["steps_in_every_working_run"] = [
        step for step in STEPS if runs_present[step] == len(working)]
    orientation = [run["orientation"] for run in working]
    summary["orientation_iterations_per_working_run"] = statistics.median(orientation)
    summary["orientation_min"] = min(orientation)
    summary["orientation_max"] = max(orientation)
    before = [run["before_first_edit"] for run in working if run.get("before_first_edit") is not None]
    summary["runs_with_an_edit"] = len(before)
    summary["iterations_before_first_edit"] = statistics.median(before) if before else None
    summary["iterations_before_first_edit_min"] = min(before) if before else None
    summary["iterations_before_first_edit_max"] = max(before) if before else None
    adoption = {}
    for command, _ in LOOP_COMMANDS:
        values = [run.get("commands", {}).get(command, 0) for run in working]
        adoption[command] = {
            "working_runs_using": sum(1 for value in values if value > 0),
            "working_runs": len(working),
            "calls": sum(values),
        }
    summary["loop_command_adoption"] = adoption
    ranked = sorted(STEPS, key=lambda step: (-totals[step], STEPS.index(step)))
    summary["steps_by_iterations"] = ranked
    return summary


def _number(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def _when(stamp: float) -> str:
    return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def format_report(runs: list[dict], summary: dict, unfinished: int = 0,
                  job: str = DEFAULT_JOB, min_iterations: int = SHORT_RUN_ITERATIONS,
                  window: str = "") -> str:
    lines: list[str] = []
    if window:
        lines.extend([window, ""])
    if "step_totals" in summary:
        lines.extend([
            "| Step | Iterations | Working runs | Median per run | Share | What it is |",
            "|---|---|---|---|---|---|",
        ])
        for step in summary["steps_by_iterations"]:
            lines.append(
                f"| {step} | {summary['step_totals'][step]} | {summary['step_runs'][step]} of "
                f"{summary['working_runs']} | {_number(summary['step_median_per_working_run'][step])} | "
                f"{summary['step_share_percent'][step]:.1f}% | {STEP_MEANINGS[step]} |"
            )
        lines.append("")
    lines.append(
        "| Started (local) | Run | Iterations | Orientation | Before first edit | edit | verify | ci_wait |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for run in runs:
        before = run.get("before_first_edit")
        steps = run["steps"]
        lines.append(
            f"| {_when(run['started_at'])} | {run['title']} | {run['iterations']} | {run['orientation']} | "
            f"{'—' if before is None else before} | {steps['edit']} | {steps['verify']} | {steps['ci_wait']} |"
        )
    lines.append("")
    note = f"{summary['runs']} completed `{job}` runs"
    if unfinished:
        note += f" ({unfinished} unfinished excluded)"
    if summary.get("note"):
        lines.append(f"Runs: {note}; {summary['note']}.")
        return "\n".join(lines)
    lines.append(
        f"Runs: {note}; {summary['working_runs']} working (>= {min_iterations} iterations), "
        f"{summary['short_runs']} short; one run = one unit of work (`docs/rsi/README.md`)."
    )
    lines.append(
        f"median_iterations_per_working_run: {_number(summary['median_iterations_per_working_run'])} "
        f"(min {summary['min_iterations_seen']}, max {summary['max_iterations_seen']})"
    )
    every = summary["steps_in_every_working_run"]
    lines.append(
        f"steps_repeated_in_every_working_run: {len(every)} of {len(STEPS)}"
        + (f": {', '.join(every)}" if every else "")
    )
    lines.append(
        f"orientation_iterations_per_working_run: "
        f"{_number(summary['orientation_iterations_per_working_run'])} "
        f"(min {summary['orientation_min']}, max {summary['orientation_max']}; "
        f"{' + '.join(ORIENTATION)})"
    )
    lines.append(
        f"iterations_before_first_edit: {_number(summary['iterations_before_first_edit'])} "
        f"(min {_number(summary['iterations_before_first_edit_min'])}, "
        f"max {_number(summary['iterations_before_first_edit_max'])}; "
        f"{summary['runs_with_an_edit']} of {summary['working_runs']} working runs edit something)"
    )
    adoption = summary.get("loop_command_adoption") or {}
    if adoption:
        lines.append(
            "loop_commands_used: " + ", ".join(
                f"{command} in {row['working_runs_using']} of {row['working_runs']} working runs "
                f"({row['calls']} call{'s' if row['calls'] != 1 else ''})"
                for command, row in adoption.items()
            )
        )
    return "\n".join(lines)


def public_runs(runs: list[dict]) -> list[dict]:
    """The runs without their session id: the id stays out of every printed or saved report."""
    return [{key: value for key, value in run.items() if key != "session_id"} for run in runs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Which steps a muekwa-loop run repeats, and the iterations each step takes.")
    parser.add_argument("--db", default=None,
                        help="Hermes session store (state.db); default: $HERMES_STATE_DB or the per-user Hermes folder")
    parser.add_argument("--job", default=DEFAULT_JOB, help=f"cron job name (default: {DEFAULT_JOB})")
    parser.add_argument("--min-iterations", type=int, default=SHORT_RUN_ITERATIONS,
                        help=f"tool calls a run needs to count as working (default: {SHORT_RUN_ITERATIONS})")
    parser.add_argument("--json", action="store_true", help="print the runs, the step counts and the summary as JSON")
    parser.add_argument("--since", default=None,
                        help="keep only the runs started at or after this local date-time (YYYY-MM-DD[ HH:MM[:SS]])")
    parser.add_argument("--until", default=None,
                        help="keep only the runs started before this local date-time (YYYY-MM-DD[ HH:MM[:SS]])")
    args = parser.parse_args(argv)

    try:
        since = parse_when(args.since) if args.since else None
        until = parse_when(args.until) if args.until else None
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    db = Path(args.db) if args.db else default_db()
    try:
        runs, unfinished = load_step_runs(db, args.job)
    except FileNotFoundError as error:
        print(str(error), file=sys.stderr)
        return 2
    if not runs:
        print(f"no completed `{args.job}` runs in {db}", file=sys.stderr)
        return 1
    all_runs = len(runs)
    runs = in_window(runs, since, until)
    if not runs:
        print(f"no completed `{args.job}` runs started in the window ({window_text(since, until)[8:]}) "
              f"of {all_runs} completed runs", file=sys.stderr)
        return 1
    summary = summarize(runs, args.min_iterations)
    window = window_text(since, until)
    if args.json:
        print(json.dumps({"job": args.job, "min_iterations": args.min_iterations, "unfinished": unfinished,
                          "since": _when(since) if since is not None else None,
                          "until": _when(until) if until is not None else None,
                          "orientation_steps": list(ORIENTATION), "summary": summary,
                          "runs": public_runs(runs)}, indent=2))
    else:
        print(format_report(runs, summary, unfinished, args.job, args.min_iterations, window))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
