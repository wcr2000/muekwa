"""One CI wait command for a `muekwa-loop` run: poll the check-runs of a commit until they settle.

RSI-012 (B13). RSI-010 found that a working loop run waits for CI with `sleep <n>` plus a `curl .../check-runs`
per poll: `ci_wait` is in 9 of 9 working runs, median 4 calls, max 10 (docs/rsi/LOOP_STEPS.md), and each poll
is its own tool call. This script waits inside one call and prints one summary:

    python3 scripts/ci_wait.py 59b3ffe              # short sha resolved with git; branch names work too
    python3 scripts/ci_wait.py 59b3ffe --timeout 300 --interval 20
    python3 scripts/ci_wait.py 59b3ffe --json       # one JSON object
    python3 scripts/ci_wait.py 59b3ffe --no-resolve --root PATH

Exit codes: 0 every check completed and green (`success` or `skipped`); 1 every check completed and at least one
is not green (the names and conclusions are printed); 3 the timeout passed with checks still running (or none
started yet); 2 the GitHub check-runs could not be read.

Read-only: nothing is written anywhere. The token is found the way `upstream/github_api.py` finds it and is never
printed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

from loop_brief import GREEN, REPOSITORY

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TIMEOUT = 540.0
DEFAULT_INTERVAL = 30.0
MAX_PAGES = 20
PAGE_SIZE = 100
EXIT_GREEN = 0
EXIT_RED = 1
EXIT_ERROR = 2
EXIT_TIMEOUT = 3


# --------------------------------------------------------------------------- check-runs

def fetch_check_runs(get, slug: str, ref: str) -> list[dict]:
    """Every check-run on `ref`, across pages of 100."""
    base = f"/repos/{slug}/commits/{ref}/check-runs"
    runs: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        answer = get(f"{base}?per_page={PAGE_SIZE}&page={page}")
        batch = answer.get("check_runs", []) if isinstance(answer, dict) else []
        runs.extend(batch if isinstance(batch, list) else [])
        total = answer.get("total_count", len(runs)) if isinstance(answer, dict) else len(runs)
        try:
            total = int(total)
        except (TypeError, ValueError):
            total = len(runs)
        if len(runs) >= total or not batch or len(batch) < PAGE_SIZE:
            break
    return runs


def summarize(runs: list[dict]) -> dict[str, Any]:
    """Counts, the names not green, the names still running, the state and whether it is settled.

    `success` and `skipped` are green; a check whose `status` is not `completed` is running; a completed check
    with any other conclusion is not green. Settled means every check completed and at least one exists.
    """
    green = [run for run in runs if run.get("conclusion") in GREEN]
    running = [run for run in runs if run.get("status") != "completed"]
    failed = [run for run in runs if run.get("status") == "completed" and run.get("conclusion") not in GREEN]
    if not runs:
        state = "none"
    elif failed:
        state = "red"
    elif running:
        state = "running"
    else:
        state = "green"
    return {
        "total": len(runs),
        "green": len(green),
        "running": len(running),
        "not_green": [{"name": run.get("name", "?"), "conclusion": run.get("conclusion") or "?"}
                      for run in failed],
        "running_names": [run.get("name", "?") for run in running],
        "state": state,
        "settled": state in ("green", "red"),
    }


def resolve_ref(root: Path, ref: str) -> str:
    """The full commit sha for a short sha or ref; `ref` unchanged when git cannot resolve it."""
    if len(ref) == 40 and all(char in "0123456789abcdef" for char in ref.lower()):
        return ref
    try:
        result = subprocess.run(["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
                                cwd=root, capture_output=True, text=True)
    except OSError:
        return ref
    sha = (result.stdout or "").strip()
    return sha if result.returncode == 0 and len(sha) == 40 else ref


def wait_for_checks(get, slug: str, ref: str, timeout: float = DEFAULT_TIMEOUT,
                    interval: float = DEFAULT_INTERVAL,
                    sleep: Callable[[float], None] = time.sleep,
                    now: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    """Poll the check-runs of `ref` until they settle or `timeout` seconds have passed."""
    started = now()
    polls = 0
    while True:
        polls += 1
        checks = summarize(fetch_check_runs(get, slug, ref))
        elapsed = max(0.0, now() - started)
        if checks["settled"]:
            timed_out = False
            break
        if elapsed >= timeout:
            timed_out = True
            break
        sleep(min(interval, timeout - elapsed))
    return {
        "repo": slug,
        "ref": ref,
        "polls": polls,
        "elapsed_seconds": round(elapsed, 1),
        "settled": checks["settled"],
        "timed_out": timed_out,
        "state": checks["state"],
        "checks": checks,
    }


# --------------------------------------------------------------------------- output

def _short(ref: str) -> str:
    return ref[:7] if len(ref) == 40 else ref


def format_result(result: dict[str, Any]) -> str:
    """The wait as plain lines: the commit, the check summary, how long and how many polls it took."""
    checks = result["checks"]
    parts = [f"{checks['green']} of {checks['total']} green"]
    if checks["running"]:
        parts.append(f"{checks['running']} running ({', '.join(checks['running_names'][:6])})")
    if checks["not_green"]:
        parts.append("not green: " + ", ".join(f"{item['name']}={item['conclusion']}"
                                               for item in checks["not_green"]))
    lines = [f"ci wait — {result['repo']} {_short(result['ref'])}",
             f"  checks: {', '.join(parts)} [{checks['state']}]"]
    if result["timed_out"]:
        verdict = f"still {checks['state']} at the timeout"
    elif checks["state"] == "green":
        verdict = "settled, green"
    else:
        verdict = "settled, not green"
    lines.append(f"  waited {result['elapsed_seconds']:.0f} s, {result['polls']} poll(s): {verdict}")
    return "\n".join(lines)


def _github_call():
    """The repository's own GitHub helper (upstream/github_api.py), as a GET(path) function."""
    helper = ROOT / "upstream" / "github_api.py"
    spec = importlib.util.spec_from_file_location("github_api", helper)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {helper}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return lambda path: module.call("GET", path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wait for the check-runs of a commit to settle.")
    parser.add_argument("ref", help="commit sha (short or full) or branch name")
    parser.add_argument("--root", default=str(ROOT),
                        help="repository root used to resolve a short sha (default: this checkout)")
    parser.add_argument("--no-resolve", action="store_true", help="use the ref as given")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                        help=f"seconds to wait (default: {DEFAULT_TIMEOUT:.0f})")
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL,
                        help=f"seconds between polls (default: {DEFAULT_INTERVAL:.0f})")
    parser.add_argument("--json", action="store_true", help="print one JSON object instead of lines")
    args = parser.parse_args(argv)

    ref = args.ref if args.no_resolve else resolve_ref(Path(args.root).resolve(), args.ref)
    try:
        get = _github_call()
    except Exception as error:  # no check-runs read: say why, never print a verdict
        print(f"GitHub not read: {type(error).__name__}: {error}", file=sys.stderr)
        return EXIT_ERROR
    try:
        result = wait_for_checks(get, REPOSITORY, ref, timeout=args.timeout, interval=args.interval)
    except Exception as error:
        print(f"GitHub check-runs not read for {_short(ref)}: {type(error).__name__}: {error}", file=sys.stderr)
        return EXIT_ERROR
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=False))
    else:
        print(format_result(result))
    if result["timed_out"]:
        return EXIT_TIMEOUT
    return EXIT_GREEN if result["state"] == "green" else EXIT_RED


if __name__ == "__main__":
    raise SystemExit(main())
