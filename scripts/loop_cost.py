"""What one `muekwa-loop` run cost: tool iterations, API calls, tokens and wall time.

RSI-009 (B08): nothing in the repository recorded how much of its budget the engineering loop spends per run,
so a run that burned the 100-iteration cap left no trace and a change could not be shown to make the loop
cheaper. Hermes keeps one row per run in its session store (`state.db`, table `sessions`); this script reads
the completed `muekwa-loop` rows, read-only, and prints one table plus the summary lines:

    python3 scripts/loop_cost.py                 # every completed muekwa-loop run in the local store
    python3 scripts/loop_cost.py --json          # the rows and the summary as JSON
    python3 scripts/loop_cost.py --db PATH --job NAME --cap 100

One run is one unit of work (docs/rsi/README.md: one unit per run), so the median tool calls of a run is the
`median_iterations_per_unit` value recorded in docs/rsi/RSI_BENCHMARKS.md. A run still in progress has no
title yet and is excluded; a run that never finished (no `ended_at`) is excluded too and only counted.
No network, no model, no screen.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import statistics
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_JOB = "muekwa-loop"
ITERATION_CAP = 100
SHORT_RUN_ITERATIONS = 20

COLUMNS = (
    "title, started_at, ended_at, message_count, tool_call_count, api_call_count, "
    "input_tokens, cache_read_tokens, output_tokens, model"
)


def default_db() -> Path:
    """The Hermes session store on this host: $HERMES_STATE_DB, then the per-user Hermes folders."""
    from_env = os.environ.get("HERMES_STATE_DB")
    if from_env:
        return Path(from_env)
    candidates: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "hermes" / "state.db")
    home = Path.home()
    candidates.append(home / ".hermes" / "state.db")
    candidates.append(home / ".local" / "share" / "hermes" / "state.db")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _connect_read_only(path: Path) -> sqlite3.Connection:
    """Open the store so that nothing in this script can write to it."""
    if not path.exists():
        raise FileNotFoundError(f"Hermes session store not found: {path}")
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def load_runs(db: Path, job: str = DEFAULT_JOB) -> tuple[list[dict], int]:
    """Completed runs of `job`, oldest first, and the number of matching rows that never finished.

    A cron run's session is titled `<job> · <Mon DD HH:MM>` when it finishes (`source = 'cron'`); the row
    of a run still in progress has an empty title and does not match.
    """
    prefix = f"{job} · "
    query = (
        f"SELECT {COLUMNS} FROM sessions "
        "WHERE source = 'cron' AND (title = ? OR substr(title, 1, ?) = ?) "
        "ORDER BY started_at"
    )
    with contextlib.closing(_connect_read_only(db)) as connection:
        rows = connection.execute(query, (job, len(prefix), prefix)).fetchall()
    runs: list[dict] = []
    unfinished = 0
    for title, started, ended, messages, tools, api, tokens_in, cache, tokens_out, model in rows:
        if ended is None or started is None:
            unfinished += 1
            continue
        runs.append({
            "title": title,
            "started_at": float(started),
            "ended_at": float(ended),
            "duration_seconds": round(float(ended) - float(started), 1),
            "messages": int(messages or 0),
            "iterations": int(tools or 0),
            "api_calls": int(api or 0),
            "input_tokens": int(tokens_in or 0),
            "cache_read_tokens": int(cache or 0),
            "output_tokens": int(tokens_out or 0),
            "model": model or "",
        })
    runs.sort(key=lambda run: run["started_at"])
    return runs, unfinished


def summarize(runs: list[dict], cap: int = ITERATION_CAP) -> dict:
    """One summary per run list: the median tool iterations per run and the counts around the cap."""
    if not runs:
        return {"runs": 0, "median_iterations_per_unit": None, "runs_at_or_over_cap": 0}
    iterations = [run["iterations"] for run in runs]
    durations = [run["duration_seconds"] for run in runs]
    api_calls = [run["api_calls"] for run in runs]
    output_tokens = [run["output_tokens"] for run in runs]
    return {
        "runs": len(runs),
        "median_iterations_per_unit": statistics.median(iterations),
        "mean_iterations": round(statistics.mean(iterations), 1),
        "min_iterations": min(iterations),
        "max_iterations": max(iterations),
        "runs_at_or_over_cap": sum(1 for value in iterations if value >= cap),
        "short_runs": sum(1 for value in iterations if value < SHORT_RUN_ITERATIONS),
        "median_duration_seconds": statistics.median(durations),
        "median_api_calls": statistics.median(api_calls),
        "median_output_tokens": statistics.median(output_tokens),
        "total_output_tokens": sum(output_tokens),
    }


def _number(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def _when(stamp: float) -> str:
    return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def format_report(runs: list[dict], summary: dict, cap: int = ITERATION_CAP,
                  unfinished: int = 0, job: str = DEFAULT_JOB) -> str:
    lines = [
        f"| Started (local) | Run | Minutes | Iterations | API calls | Messages | Output tokens | Flag |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        flag = "cap" if run["iterations"] >= cap else ""
        minutes = run["duration_seconds"] / 60.0
        lines.append(
            f"| {_when(run['started_at'])} | {run['title']} | {minutes:.1f} | {run['iterations']} | "
            f"{run['api_calls']} | {run['messages']} | {run['output_tokens']} | {flag} |"
        )
    lines.append("")
    note = f"{summary['runs']} completed `{job}` runs"
    if unfinished:
        note += f" ({unfinished} unfinished excluded)"
    lines.append(f"Runs: {note}; one run = one unit of work (`docs/rsi/README.md`).")
    lines.append(f"median_iterations_per_unit: {_number(summary['median_iterations_per_unit'])} "
                 f"(mean {_number(summary.get('mean_iterations'))}, "
                 f"min {summary.get('min_iterations')}, max {summary.get('max_iterations')})")
    lines.append(f"runs_at_or_over_cap: {summary['runs_at_or_over_cap']} of {summary['runs']} (cap {cap})")
    lines.append(f"short_runs_under_{SHORT_RUN_ITERATIONS}_iterations: {summary.get('short_runs', 0)}")
    lines.append(f"median_duration_seconds: {_number(summary.get('median_duration_seconds'))}")
    lines.append(f"median_api_calls: {_number(summary.get('median_api_calls'))}")
    lines.append(f"median_output_tokens: {_number(summary.get('median_output_tokens'))}")
    lines.append(f"total_output_tokens: {summary.get('total_output_tokens', 0)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tool iterations, API calls and tokens of each completed muekwa-loop run.")
    parser.add_argument("--db", default=None,
                        help="Hermes session store (state.db); default: $HERMES_STATE_DB or the per-user Hermes folder")
    parser.add_argument("--job", default=DEFAULT_JOB, help=f"cron job name (default: {DEFAULT_JOB})")
    parser.add_argument("--cap", type=int, default=ITERATION_CAP,
                        help=f"tool iterations one run is allowed (default: {ITERATION_CAP})")
    parser.add_argument("--json", action="store_true", help="print the rows and the summary as JSON")
    args = parser.parse_args(argv)

    db = Path(args.db) if args.db else default_db()
    try:
        runs, unfinished = load_runs(db, args.job)
    except FileNotFoundError as error:
        print(str(error), file=sys.stderr)
        return 2
    if not runs:
        print(f"no completed `{args.job}` runs in {db}", file=sys.stderr)
        return 1
    summary = summarize(runs, args.cap)
    if args.json:
        print(json.dumps({"job": args.job, "cap": args.cap, "unfinished": unfinished,
                          "summary": summary, "runs": runs}, indent=2))
    else:
        print(format_report(runs, summary, args.cap, unfinished, args.job))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
