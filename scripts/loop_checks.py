"""One verify command for a `scripts/` change: the changed tests, `test_upstream.py` and the PR text in one call.

RSI-013 (B14). RSI-010 found that `verify` is one of the steps a working loop run repeats, and the fresh read
of the local session store on `1dd75f4` (2027-01-02, 17 completed runs, 14 working) puts it in 13 of 14 working
runs, 134 iterations, median 10.5 calls per working run: a run runs one changed test file per tool call, then
`test_upstream.py`, then the whole `scripts/tests` discovery, then `check_pr_text.py`, and after a fix runs them
again. This script runs those checks inside one call and prints one line per check:

    python3 scripts/loop_checks.py                  # changed scripts/tests files + their scripts' tests + test_upstream.py
    python3 scripts/loop_checks.py --pr-event F     # also run scripts/check_pr_text.py on a pull request event file
    python3 scripts/loop_checks.py --all            # the whole scripts/tests discovery as one check
    python3 scripts/loop_checks.py --only test_ci_wait.py,test_loop_steps.py
    python3 scripts/loop_checks.py --list           # print what would run, run nothing
    python3 scripts/loop_checks.py --json           # one JSON object

Which test files: every changed (or untracked) `scripts/tests/test_*.py` in the diff against `--base`
(default `origin/main`), plus `scripts/tests/test_<name>.py` for every changed `scripts/<name>.py` when that
file exists, plus `scripts/tests/test_upstream.py` (the cheap whole-repo name rule). `--all` and `--only`
override that list. Each check is one `python3 -m unittest <file>` run in `--root` with `--timeout` seconds
(default 240) per check.

Exit codes: 0 every check passed; 1 at least one check failed (its last lines are printed under its row);
2 the changed files could not be listed (not a git checkout) or an `--only` file does not exist.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
TESTS_FOLDER = "scripts/tests"
UPSTREAM_TEST = "scripts/tests/test_upstream.py"
PR_TEXT_SCRIPT = "scripts/check_pr_text.py"
DEFAULT_BASE = "origin/main"
DEFAULT_TIMEOUT = 240.0
TAIL_LINES = 12
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_NOTHING = 2

RAN = re.compile(r"^Ran (\d+) tests? in ([\d.]+)s$", re.MULTILINE)
SKIPPED = re.compile(r"skipped=(\d+)")
FAILURES = re.compile(r"failures=(\d+)")
ERRORS = re.compile(r"errors=(\d+)")
TEMPLATE_OK = "The title and the description follow the template."


# --------------------------------------------------------------------------- selecting the checks

def git_lines(root: Path, arguments: list[str]) -> list[str] | None:
    """The non-empty stdout lines of one git command, or None when git fails or is missing."""
    try:
        result = subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]


def changed_paths(root: Path, base: str = DEFAULT_BASE) -> list[str] | None:
    """Paths changed against `base` (committed, staged or unstaged) plus untracked files, repo-relative.

    None when git cannot say: the folder is not a checkout, or neither `base` nor `HEAD` resolves.
    """
    diff = git_lines(root, ["diff", "--name-only", base])
    if diff is None:
        diff = git_lines(root, ["diff", "--name-only", "HEAD"])
    if diff is None:
        return None
    untracked = git_lines(root, ["ls-files", "--others", "--exclude-standard"]) or []
    return sorted(set(diff) | set(untracked))


def test_for_script(path: str) -> str | None:
    """`scripts/loop_checks.py` → `scripts/tests/test_loop_checks.py`; None for a test or non-script path."""
    if not path.startswith("scripts/") or not path.endswith(".py"):
        return None
    if path.startswith(TESTS_FOLDER + "/"):
        return None
    stem = PurePosixPath(path).name[:-3].replace("-", "_")
    return f"{TESTS_FOLDER}/test_{stem}.py"


def select_tests(changed: list[str], exists: Callable[[str], bool] | None = None) -> list[str]:
    """The test files a `scripts/` change touches: changed test files, a changed script's test, test_upstream."""
    exists = exists or (lambda path: True)
    picked: list[str] = []
    for path in changed:
        name = PurePosixPath(path).name
        if path.startswith(TESTS_FOLDER + "/") and path.endswith(".py") and name.startswith("test_"):
            picked.append(path)
            continue
        wanted = test_for_script(path)
        if wanted and exists(wanted):
            picked.append(wanted)
    picked.append(UPSTREAM_TEST)
    return sorted(set(picked))


def build_checks(root: Path, tests: list[str] | None = None, pr_event: str | None = None,
                 all_tests: bool = False, only: list[str] | None = None) -> list[dict[str, Any]]:
    """The checks to run: one dict per check with its printed `name` and its `argv`."""
    checks: list[dict[str, Any]] = []
    if only:
        for entry in only:
            path = entry if "/" in entry else f"{TESTS_FOLDER}/{entry}"
            checks.append({"name": PurePosixPath(path).name, "argv": [sys.executable, "-m", "unittest", path]})
    elif all_tests:
        checks.append({"name": f"{TESTS_FOLDER} (discover)",
                       "argv": [sys.executable, "-m", "unittest", "discover", "-s", TESTS_FOLDER]})
    else:
        for path in tests or []:
            checks.append({"name": PurePosixPath(path).name, "argv": [sys.executable, "-m", "unittest", path]})
    if pr_event:
        checks.append({"name": "pr-text", "argv": [sys.executable, PR_TEXT_SCRIPT, pr_event]})
    return checks


# --------------------------------------------------------------------------- running one check

def output_tail(output: str, lines: int = TAIL_LINES) -> list[str]:
    """The last non-empty lines of a check's output, for a failed check."""
    kept = [line.rstrip() for line in output.splitlines() if line.strip()]
    return kept[-lines:]


def summarize(check: dict[str, Any], exit_code: int | None, output: str, seconds: float,
              timed_out: bool = False) -> dict[str, Any]:
    """One check's result: passed, the unittest counts when printed, and the tail kept for a failure."""
    ran = RAN.search(output)
    skipped = SKIPPED.search(output)
    failures = FAILURES.search(output)
    errors = ERRORS.search(output)
    is_pr_text = check["name"] == "pr-text"
    if timed_out:
        passed = False
    elif is_pr_text:
        passed = exit_code == 0
    else:
        passed = exit_code == 0 and ran is not None
    detail = ""
    if is_pr_text and passed:
        detail = "template followed"
    elif ran is not None:
        detail = f"{ran.group(1)} tests"
        if skipped:
            detail += f" ({skipped.group(1)} skipped)"
        if failures or errors:
            detail += f", {failures.group(1) if failures else 0} failures, {errors.group(1) if errors else 0} errors"
        detail += f" in {float(ran.group(2)):.1f} s"
    return {
        "name": check["name"],
        "argv": check["argv"],
        "passed": passed,
        "exit_code": exit_code,
        "tests": int(ran.group(1)) if ran else None,
        "skipped": int(skipped.group(1)) if skipped else None,
        "failures": int(failures.group(1)) if failures else 0,
        "errors": int(errors.group(1)) if errors else 0,
        "seconds": round(seconds, 1),
        "timed_out": timed_out,
        "detail": detail,
        "tail": [] if passed else output_tail(output),
    }


def run_check(check: dict[str, Any], root: Path, timeout: float = DEFAULT_TIMEOUT,
              runner: Callable[..., Any] = subprocess.run) -> dict[str, Any]:
    """Run one check in `root`, never raising: a timeout or a missing command is a failed check."""
    started = time.monotonic()
    try:
        result = runner(check["argv"], cwd=root, capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as error:
        output = (error.output or "") if isinstance(error.output, str) else ""
        return summarize(check, None, f"{output}\ntimed out after {timeout:.0f} s", time.monotonic() - started,
                         timed_out=True)
    except OSError as error:
        return summarize(check, None, f"{type(error).__name__}: {error}", time.monotonic() - started)
    output = (result.stdout or "") + (result.stderr or "")
    return summarize(check, result.returncode, output, time.monotonic() - started)


def run_checks(checks: list[dict[str, Any]], root: Path, timeout: float = DEFAULT_TIMEOUT,
               runner: Callable[..., Any] = subprocess.run) -> dict[str, Any]:
    """Every check in order, with the passed count and the total seconds."""
    started = time.monotonic()
    results = [run_check(check, root, timeout, runner) for check in checks]
    passed = sum(1 for result in results if result["passed"])
    return {
        "root": str(root),
        "checks": results,
        "passed": passed,
        "total": len(results),
        "seconds": round(time.monotonic() - started, 1),
    }


# --------------------------------------------------------------------------- output

def format_report(report: dict[str, Any]) -> str:
    """One line per check, the failing lines under a failed row, and the `checks: N of M passed` summary."""
    lines = [f"loop checks — {report['total']} check(s) in {report['root']}"]
    for result in report["checks"]:
        mark = "ok" if result["passed"] else "FAILED"
        if result["timed_out"]:
            detail = f"timed out after {result['seconds']:.0f} s"
        elif result["detail"]:
            detail = result["detail"]
        else:
            detail = f"exit {result['exit_code']}"
        lines.append(f"  {result['name']}: {mark} — {detail}")
        for tail in result["tail"]:
            lines.append(f"    {tail}")
    lines.append(f"checks: {report['passed']} of {report['total']} passed in {report['seconds']:.1f} s")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the changed scripts/tests files, test_upstream.py and the PR text check in one call.")
    parser.add_argument("--root", default=str(ROOT),
                        help="repository root (default: this checkout)")
    parser.add_argument("--base", default=DEFAULT_BASE,
                        help=f"git ref the changed files are listed against (default: {DEFAULT_BASE})")
    parser.add_argument("--all", action="store_true",
                        help="run the whole scripts/tests discovery as one check")
    parser.add_argument("--only", default=None,
                        help="comma-separated test files to run instead of the changed ones (e.g. test_ci_wait.py)")
    parser.add_argument("--pr-event", default=None,
                        help="pull request event JSON file; also runs scripts/check_pr_text.py on it")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                        help=f"seconds one check may take (default: {DEFAULT_TIMEOUT:.0f})")
    parser.add_argument("--list", action="store_true", help="print the checks that would run and exit")
    parser.add_argument("--json", action="store_true", help="print one JSON object instead of lines")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    only = [entry.strip() for entry in args.only.split(",") if entry.strip()] if args.only else None
    if only:
        missing = [entry for entry in only
                   if not (root / (entry if "/" in entry else f"{TESTS_FOLDER}/{entry}")).is_file()]
        if missing:
            print(f"no such test file in {root}: {', '.join(missing)}", file=sys.stderr)
            return EXIT_NOTHING
    tests: list[str] | None = None
    if not only and not args.all:
        changed = changed_paths(root, args.base)
        if changed is None:
            print(f"changed files not listed: {root} is not a git checkout, or {args.base} and HEAD do not resolve",
                  file=sys.stderr)
            return EXIT_NOTHING
        tests = select_tests(changed, exists=lambda path: (root / path).is_file())
    checks = build_checks(root, tests=tests, pr_event=args.pr_event, all_tests=args.all, only=only)
    if args.list:
        for check in checks:
            print(" ".join(check["argv"]))
        return EXIT_OK
    report = run_checks(checks, root, timeout=args.timeout)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return EXIT_OK if report["passed"] == report["total"] else EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
