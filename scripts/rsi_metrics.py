"""Prints the RSI_BENCHMARKS.md metric block for the commit under test: one command for the Evaluate step.

The metric definitions are the rows of the baseline table in docs/rsi/RSI_BENCHMARKS.md. This script computes the
same numbers from `git ls-files` and the GitHub API, so a loop run no longer re-types 11 shell commands and 4 API
reads by hand. Lines are counted in Python because `git ls-files '*.py' | xargs wc -l | tail -1` is host-dependent:
when xargs splits the list into two batches, `tail -1` keeps the last batch's total (36325 instead of 209968 on a
Windows host) while the definition means every tracked line.

    python3 scripts/rsi_metrics.py             # tracked-tree numbers and the GitHub ones
    python3 scripts/rsi_metrics.py --offline   # tracked-tree numbers only, no network
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "wcr2000/muekwa"
VITEST_CASE = re.compile(r"^\s*(it|test)(\.each\(.*\))?\(")
METRICS = ("ts_loc", "rs_loc", "py_loc", "vitest_files", "vitest_cases", "pytest_files", "pytest_cases",
           "rust_test_fns", "tracked_files", "docs_md", "protocol_fixture_lines", "benchmark_rows_filled")
GITHUB_METRICS = ("open_issues", "open_prs", "releases_published", "main_head_jobs_green")
GREEN = ("success", "skipped")


def git(root: Path, *arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=root, capture_output=True, check=True, text=True).stdout.strip()


def tracked(root: Path, *pathspecs: str) -> list[str]:
    """Files `git ls-files` lists for the pathspecs, with the same wildcard behaviour as the recorded commands."""
    listed = subprocess.run(["git", "ls-files", "-z", *pathspecs], cwd=root, capture_output=True, check=True).stdout
    return [path for path in listed.decode("utf-8", "surrogateescape").split("\0") if path]


def line_count(root: Path, files: list[str]) -> int:
    """Newlines in the files: what `wc -l` counts (a last line without a newline is not counted)."""
    total = 0
    for name in files:
        total += (root / name).read_bytes().count(b"\n")
    return total


def matching_lines(root: Path, files: list[str], needle: str | re.Pattern[str]) -> int:
    """Lines that contain the text (or match the pattern): what `grep -c` counts, summed over the files."""
    total = 0
    for name in files:
        for line in (root / name).read_bytes().decode("utf-8", "replace").splitlines():
            found = needle.search(line) if isinstance(needle, re.Pattern) else needle in line
            if found:
                total += 1
    return total


def benchmark_rows(root: Path) -> tuple[int, int]:
    """Rows of the platform table in docs/benchmarks.md, and the cells that still say "not run yet"."""
    rows, not_run = 0, 0
    inside = False
    for line in (root / "docs" / "benchmarks.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| Test |"):
            inside = True
            continue
        if not inside:
            continue
        if not line.startswith("|"):
            break
        fields = [field.strip() for field in line.strip("|").split("|")]
        if not any(fields) or all(set(field) <= set("-: ") for field in fields):
            continue
        rows += 1
        not_run += sum(1 for field in fields if field == "not run yet")
    return rows, not_run


def local_metrics(root: Path) -> dict[str, object]:
    vitest = tracked(root, "tests/*.test.ts")
    pytest_files = tracked(root, "bridge/tests/*.py")
    rust = tracked(root, "src-tauri/**/*.rs", "src-tauri/*.rs")
    rows, not_run = benchmark_rows(root)
    return {
        "ts_loc": line_count(root, tracked(root, "*.ts")),
        "rs_loc": line_count(root, tracked(root, "*.rs")),
        "py_loc": line_count(root, tracked(root, "*.py")),
        "vitest_files": len(vitest),
        "vitest_cases": matching_lines(root, vitest, VITEST_CASE),
        "pytest_files": len(pytest_files),
        "pytest_cases": matching_lines(root, pytest_files, "def test_"),
        "rust_test_fns": matching_lines(root, rust, "#[test]"),
        "tracked_files": len(tracked(root)),
        "docs_md": len(tracked(root, "docs/*.md", "docs/**/*.md")),
        "protocol_fixture_lines": line_count(root, ["protocol/fixtures.jsonl"]),
        "benchmark_rows_filled": f'{rows} rows, {not_run} "not run yet" cells',
    }


def _github_call():
    """The repository's own GitHub helper (upstream/github_api.py): it finds the token the way upstream/sync.py does."""
    helper = ROOT / "upstream" / "github_api.py"
    spec = importlib.util.spec_from_file_location("github_api", helper)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {helper}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return lambda path: module.call("GET", path)


def paged(get, path: str) -> list[dict]:
    """Every page of a list endpoint (100 a page; the endpoints used here have far fewer than 2000 entries)."""
    items: list[dict] = []
    separator = "&" if "?" in path else "?"
    for page in range(1, 21):
        batch = get(f"{path}{separator}per_page=100&page={page}")
        items.extend(batch)
        if len(batch) < 100:
            return items
    raise RuntimeError(f"{path}: more than 2000 entries, the count is not complete")


def github_metrics(get, slug: str = REPOSITORY, ref: str = "main") -> dict[str, object]:
    """The GitHub-side rows: open issues (pull requests are not issues here), open pull requests, releases published
    (a draft is not published), and the check-runs on `ref` (success and skipped are green)."""
    base = f"/repos/{slug}"
    issues = [item for item in paged(get, f"{base}/issues?state=open") if "pull_request" not in item]
    pulls = paged(get, f"{base}/pulls?state=open")
    releases = paged(get, f"{base}/releases")
    published = sum(1 for release in releases if not release.get("draft"))
    drafts = len(releases) - published
    runs: list[dict] = []
    page = 1
    while True:
        checks = get(f"{base}/commits/{ref}/check-runs?per_page=100&page={page}")
        batch = checks.get("check_runs", [])
        runs.extend(batch)
        if len(runs) >= checks.get("total_count", len(runs)) or not batch:
            break
        page += 1
    green = sum(1 for run in runs if run.get("conclusion") in GREEN)
    others = [f"{run['name']}={run.get('conclusion') or run.get('status')}" for run in runs
              if run.get("conclusion") not in GREEN]
    jobs = f"{green} of {len(runs)}" + (f" (not green: {', '.join(others)})" if others else "")
    return {
        "open_issues": len(issues),
        "open_prs": len(pulls),
        "releases_published": f"{published} (and {drafts} draft)" if drafts else published,
        "main_head_jobs_green": jobs,
    }


def format_block(commit: str, branch: str, changed: int, local: dict[str, object],
                 github: dict[str, object] | None, note: str = "") -> str:
    lines = [f"commit {commit} on {branch}" + (", clean" if changed == 0 else f", {changed} changed paths"),
             "", "| Metric | Value |", "|---|---|"]
    for name, value in local.items():
        lines.append(f"| `{name}` | {value} |")
    for name, value in (github or {}).items():
        lines.append(f"| `{name}` | {value} |")
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the RSI_BENCHMARKS.md metric block for this commit.")
    parser.add_argument("--offline", action="store_true", help="count the tracked tree only; no GitHub API call")
    parser.add_argument("--repo", default=REPOSITORY, help=f"GitHub repository (default: {REPOSITORY})")
    parser.add_argument("--ref", default="main", help="commit for main_head_jobs_green (default: main)")
    args = parser.parse_args(argv)

    root = ROOT
    changed = len([line for line in git(root, "status", "--porcelain").splitlines() if line])
    github, note = None, ""
    if not args.offline:
        try:
            github = github_metrics(_github_call(), args.repo, args.ref)
        except Exception as error:  # a number not measured is not given: the local numbers still print
            note = f"GitHub metrics not measured: {type(error).__name__}: {error}"
    print(format_block(git(root, "rev-parse", "--short", "HEAD"), git(root, "rev-parse", "--abbrev-ref", "HEAD"),
                       changed, local_metrics(root), github, note))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
