"""Median wall time of every `tests` workflow job on main, and a flag when the newest run is over 20% slower.

B07: nothing in the repository recorded how long a CI job takes, so a slowdown could only be noticed by
reading two run pages side by side. This script reads the completed `tests` runs on `main` from the GitHub API,
takes the newest run as "now" and the older runs of the window as the baseline, and prints one table:

    python3 scripts/ci_times.py                  # window of 10 completed runs, flag over 20% and 30 s
    python3 scripts/ci_times.py --runs 5 --json  # a smaller window, machine-readable rows

A job's wall time is `completed_at - started_at` as the API reports it. Skipped and cancelled jobs are not timed
(they did not run); failed jobs that did run are timed like any other. A flag needs the newest run to be more
than `--threshold` percent above the job's median **and** at least `--min-gain` seconds above it, so a 3 s job
that takes 5 s is not called a regression.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "wcr2000/muekwa"
WORKFLOW = "tests"
BRANCH = "main"
WINDOW = 10
THRESHOLD_PERCENT = 20.0
MIN_GAIN_SECONDS = 30.0
NOT_TIMED = ("skipped", "cancelled", "neutral", "stale")


def _load_rsi_metrics():
    """scripts/rsi_metrics.py, for its GitHub helper and its paging loop (no second copy of either)."""
    helper = Path(__file__).resolve().parent / "rsi_metrics.py"
    spec = importlib.util.spec_from_file_location("rsi_metrics", helper)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {helper}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parse(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def job_seconds(job: dict) -> float | None:
    """Wall time of one job in seconds, or None when it did not run or has no timestamps."""
    if job.get("conclusion") in NOT_TIMED:
        return None
    started, completed = job.get("started_at"), job.get("completed_at")
    if not started or not completed:
        return None
    return (_parse(completed) - _parse(started)).total_seconds()


def run_jobs(get, slug: str, run_id: int) -> list[dict]:
    """Every job of one workflow run (the jobs endpoint pages at 100)."""
    base = f"/repos/{slug}/actions/runs/{run_id}/jobs"
    jobs: list[dict] = []
    page = 1
    while True:
        answer = get(f"{base}?per_page=100&page={page}")
        batch = answer.get("jobs", [])
        jobs.extend(batch)
        if len(jobs) >= answer.get("total_count", len(jobs)) or not batch:
            return jobs
        page += 1


def listed_runs(get, slug: str, branch: str, status: str = "completed") -> list[dict]:
    """Every workflow run of `branch` in `status` (the runs endpoint answers with `workflow_runs` inside an object)."""
    path = f"/repos/{slug}/actions/runs?branch={branch}&status={status}"
    runs: list[dict] = []
    page = 1
    while True:
        answer = get(f"{path}&per_page=100&page={page}")
        batch = answer.get("workflow_runs", [])
        runs.extend(batch)
        if len(runs) >= answer.get("total_count", len(runs)) or not batch:
            return runs
        page += 1


def fetch_runs(get, slug: str = REPOSITORY, branch: str = BRANCH, workflow: str = WORKFLOW,
               limit: int = WINDOW) -> list[dict]:
    """Up to `limit` completed runs of `workflow` on `branch`, newest first, each with its jobs."""
    chosen = [run for run in listed_runs(get, slug, branch) if run.get("name") == workflow][:limit]
    return [{"id": run["id"], "head_sha": run.get("head_sha", ""), "conclusion": run.get("conclusion"),
             "created_at": run.get("created_at", ""), "jobs": run_jobs(get, slug, run["id"])} for run in chosen]


def summarize(runs: list[dict], threshold: float = THRESHOLD_PERCENT,
              min_gain: float = MIN_GAIN_SECONDS) -> list[dict]:
    """One row per job name: median of the older runs, the newest run's time, the change and the flag.

    `runs` is newest first. The newest run is not part of its own baseline; a job only the newest run has is
    listed as new (no median, never flagged), and a job the newest run did not time keeps its median and is not
    flagged.
    """
    if not runs:
        return []
    newest, older = runs[0], runs[1:]
    samples: dict[str, list[float]] = {}
    for run in older:
        for job in run.get("jobs", []):
            seconds = job_seconds(job)
            if seconds is not None:
                samples.setdefault(job["name"], []).append(seconds)
    latest: dict[str, float | None] = {job["name"]: job_seconds(job) for job in newest.get("jobs", [])}
    rows: list[dict] = []
    for name in sorted(set(samples) | set(latest)):
        values = samples.get(name, [])
        median = statistics.median(values) if values else None
        now = latest.get(name)
        change = (now - median) / median * 100.0 if now is not None and median else None
        flagged = (now is not None and median is not None and change is not None
                   and (now - median) > median * threshold / 100.0 and (now - median) >= min_gain)
        rows.append({"job": name, "median": median, "runs": len(values), "latest": now,
                     "change_percent": change, "flagged": flagged})
    return rows


def _number(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def format_report(rows: list[dict], runs: list[dict], threshold: float = THRESHOLD_PERCENT,
                  min_gain: float = MIN_GAIN_SECONDS) -> str:
    lines = ["| Job | Median s | Runs | Latest s | Change | Flag |", "|---|---|---|---|---|---|"]
    for row in rows:
        if row["median"] is None:
            change = "new"
        elif row["latest"] is None:
            change = "not timed"
        elif abs(row["change_percent"]) < 1:
            change = f"{row['change_percent']:+.1f}%"
        else:
            change = f"{row['change_percent']:+.0f}%"
        flag = "flag" if row["flagged"] else ""
        lines.append(f"| {row['job']} | {_number(row['median'])} | {row['runs']} | "
                     f"{_number(row['latest'])} | {change} | {flag} |")
    if runs:
        newest = runs[0]
        lines.append("")
        lines.append(f"Window: {len(runs)} completed `tests` runs on main; newest {newest['id']} "
                     f"({newest['head_sha'][:7]}, {newest['conclusion']}); baseline = median of the older "
                     f"{len(runs) - 1}. Rule: flagged when the newest run is over {threshold:g}% and at least "
                     f"{min_gain:g} s above the median.")
    flagged = [row for row in rows if row["flagged"]]
    if flagged:
        listed = "; ".join(f"{row['job']} {_number(row['latest'])} s vs {_number(row['median'])} s median "
                           f"(+{row['change_percent']:.0f}%)" for row in flagged)
        lines.append(f"Flagged: {listed}")
    else:
        lines.append("Flagged: none")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Median wall time per CI job on main, with a 20% regression flag.")
    parser.add_argument("--repo", default=REPOSITORY, help=f"GitHub repository (default: {REPOSITORY})")
    parser.add_argument("--branch", default=BRANCH, help=f"branch to read runs from (default: {BRANCH})")
    parser.add_argument("--workflow", default=WORKFLOW, help=f"workflow name (default: {WORKFLOW})")
    parser.add_argument("--runs", type=int, default=WINDOW, help=f"completed runs in the window (default: {WINDOW})")
    parser.add_argument("--threshold", type=float, default=THRESHOLD_PERCENT,
                        help=f"percent over the median that counts as slower (default: {THRESHOLD_PERCENT:g})")
    parser.add_argument("--min-gain", type=float, default=MIN_GAIN_SECONDS,
                        help=f"seconds over the median a flag also needs (default: {MIN_GAIN_SECONDS:g})")
    parser.add_argument("--json", action="store_true", help="print the rows as JSON instead of the table")
    args = parser.parse_args(argv)
    if args.runs < 2:
        parser.error("--runs must be at least 2 (the newest run plus at least one baseline run)")

    get = _load_rsi_metrics()._github_call()
    runs = fetch_runs(get, args.repo, args.branch, args.workflow, args.runs)
    rows = summarize(runs, args.threshold, args.min_gain)
    if args.json:
        window = [{"id": run["id"], "head_sha": run["head_sha"], "conclusion": run["conclusion"]} for run in runs]
        print(json.dumps({"window": window, "threshold_percent": args.threshold, "min_gain_seconds": args.min_gain,
                          "rows": rows}, indent=2))
    else:
        print(format_report(rows, runs, args.threshold, args.min_gain))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
