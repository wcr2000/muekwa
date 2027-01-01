"""One brief for a `muekwa-loop` run: the inputs every run reads again, printed by one command.

RSI-011 (B12). RSI-010 found that a working loop run spends a median 23 of its 81 tool iterations on the
same inputs every run (queue and ledger, the `docs/rsi/` state docs, git orientation, GitHub reads) and
makes its first edit after median 27 calls (docs/rsi/LOOP_STEPS.md). This script prints those inputs in
one tool call:

    python3 scripts/loop_brief.py              # fetch origin, then local repo, queue, state row, PRs, checks
    python3 scripts/loop_brief.py --offline    # no network: no fetch, no GitHub calls
    python3 scripts/loop_brief.py --json       # the same as one JSON object
    python3 scripts/loop_brief.py --no-fetch --root PATH --cache-dir PATH

What it prints:

- repo: current branch, head, changed paths, origin/main, ahead/behind and the last three commits on
  origin/main;
- upstream queue: every key in `queue.jsonl` that is not settled in `triage.jsonl` (a key with a verdict
  other than `deferred` is settled; a key with `deferred` is listed as deferred), and the number of
  `issue` verdicts in the last seven days against the cap of two;
- rsi state: the rows of the `Iteration status` table in `docs/rsi/RSI_STATE.md`;
- open pull requests: number, title, head ref, draft or ready, mergeable state, and the check-runs on the
  PR head;
- main head: the check-runs on `main` (success and skipped are green; a check still running is counted
  apart from one that finished not green).

Read-only: nothing is written to the queue, the ledger, the state files or GitHub. The GitHub
checks come from `/repos/<slug>/commits/<ref>/check-runs`; the token is found the way
`upstream/github_api.py` finds it and is never printed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "wcr2000/muekwa"
ISSUE_CAP_PER_WEEK = 2
WEEK_DAYS = 7
STATE_FILE = ("docs", "rsi", "RSI_STATE.md")
STATE_HEADING = "Iteration status"
STATE_ROWS = ("Current iteration", "Last accepted change", "Open pull request", "Next iteration")
GREEN = ("success", "skipped")
COMMIT_LINES = 3


def default_cache_dir() -> Path:
    """The upstream delta cache on this host: $MUEKWA_UPSTREAM_CACHE, then the Hermes cache folder."""
    from_env = os.environ.get("MUEKWA_UPSTREAM_CACHE")
    if from_env:
        return Path(from_env)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "hermes" / "cache" / "muekwa-upstream"
    return Path.home() / ".hermes" / "cache" / "muekwa-upstream"


# --------------------------------------------------------------------------- queue and ledger

def read_jsonl(path: Path) -> tuple[list[dict], str]:
    """Rows of a JSON-lines file and a note when it is missing or has a line that is not JSON."""
    if not path.is_file():
        return [], f"{path.name} not found"
    rows: list[dict] = []
    bad = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows, (f"{bad} unreadable line(s) in {path.name}" if bad else "")


def queue_keys(queue: list[dict], ledger: list[dict], today: date) -> dict[str, Any]:
    """Queue keys not settled in the ledger, deferred keys, and the `issue` verdicts of the last seven days."""
    verdicts: dict[str, str] = {}
    recent_issues: list[str] = []
    for row in ledger:
        key = str(row.get("key", ""))
        verdict = str(row.get("verdict", ""))
        if not key:
            continue
        verdicts[key] = verdict or verdicts.get(key, "")
        if verdict == "issue":
            try:
                when = date.fromisoformat(str(row.get("date", ""))[:10])
            except ValueError:
                continue
            if 0 <= (today - when).days < WEEK_DAYS:
                recent_issues.append(key)
    pending: list[dict] = []
    deferred: list[dict] = []
    seen: set[str] = set()
    for row in queue:
        key = str(row.get("key", ""))
        if not key or key in seen:
            continue
        seen.add(key)
        verdict = verdicts.get(key)
        entry = {"key": key, "kind": row.get("kind", ""), "title": row.get("title", ""),
                 "url": row.get("url") or row.get("our_url") or ""}
        if verdict == "deferred":
            deferred.append(entry)
        elif verdict is None or verdict == "":
            pending.append(entry)
    return {
        "queue_keys": len(seen),
        "unprocessed": pending,
        "deferred": deferred,
        "settled": len(seen) - len(pending) - len(deferred),
        "issue_verdicts_last_7_days": len(recent_issues),
        "issue_cap_per_week": ISSUE_CAP_PER_WEEK,
        "issue_cap_reached": len(recent_issues) >= ISSUE_CAP_PER_WEEK,
    }


# --------------------------------------------------------------------------- rsi state

def rsi_state(text: str) -> dict[str, str]:
    """The two-column rows of the `Iteration status` table in docs/rsi/RSI_STATE.md."""
    rows: dict[str, str] = {}
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == STATE_HEADING
            continue
        if not inside or not line.startswith("|"):
            continue
        fields = [field.strip() for field in line.strip().strip("|").split("|")]
        if len(fields) < 2 or not fields[0] or set(fields[0]) <= set("-: "):
            continue
        rows[fields[0]] = fields[1]
    return rows


# --------------------------------------------------------------------------- checks and PRs

def _checks(get, slug: str, ref: str) -> dict[str, Any]:
    """Check-runs on `ref`: total, green, running and the ones that finished not green."""
    base = f"/repos/{slug}/commits/{ref}/check-runs"
    runs: list[dict] = []
    for page in range(1, 21):
        answer = get(f"{base}?per_page=100&page={page}")
        batch = answer.get("check_runs", []) if isinstance(answer, dict) else []
        runs.extend(batch)
        if len(runs) >= int(answer.get("total_count", len(runs)) if isinstance(answer, dict) else len(runs)):
            break
        if not batch:
            break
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
        "ref": ref[:7] if len(ref) == 40 else ref,
        "total": len(runs),
        "green": len(green),
        "running": len(running),
        "not_green": [{"name": run.get("name", "?"),
                       "state": run.get("conclusion") or run.get("status") or "?"} for run in failed],
        "running_names": [run.get("name", "?") for run in running],
        "state": state,
    }


def open_prs(get, slug: str) -> list[dict]:
    """Every open pull request with its mergeable state (from the PR itself) and the checks on its head."""
    base = f"/repos/{slug}/pulls"
    listed: list[dict] = []
    for page in range(1, 21):
        batch = get(f"{base}?state=open&per_page=100&page={page}")
        if not isinstance(batch, list):
            break
        listed.extend(batch)
        if len(batch) < 100:
            break
    pulls: list[dict] = []
    for item in listed:
        number = item.get("number")
        detail = get(f"{base}/{number}") if number is not None else {}
        if not isinstance(detail, dict):
            detail = {}
        head = item.get("head", {}) or {}
        sha = head.get("sha") or detail.get("head", {}).get("sha") or ""
        checks = _checks(get, slug, sha) if sha else {"ref": "", "total": 0, "green": 0, "running": 0,
                                                      "not_green": [], "running_names": [], "state": "none"}
        pulls.append({
            "number": number,
            "title": item.get("title", ""),
            "head_ref": head.get("ref", ""),
            "draft": bool(item.get("draft")),
            "mergeable": detail.get("mergeable"),
            "mergeable_state": detail.get("mergeable_state"),
            "updated_at": item.get("updated_at", ""),
            "head": sha,
            "checks": checks,
        })
    return pulls


# --------------------------------------------------------------------------- local repo

def git(root: Path, *arguments: str) -> tuple[int, str]:
    result = subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True)
    return result.returncode, (result.stdout or "").strip()


def repo_state(root: Path, fetch: bool = True) -> dict[str, Any]:
    """Current branch, head, changed paths, origin/main, ahead/behind and the last commits on origin/main."""
    state: dict[str, object] = {"fetch": "skipped"}
    if fetch:
        code, output = git(root, "fetch", "origin", "--prune")
        state["fetch"] = "ok" if code == 0 else f"failed: {(output.splitlines() or ['?'])[-1][:120]}"
    state["branch"] = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
    state["head"] = git(root, "rev-parse", "--short", "HEAD")[1]
    changed = [line for line in git(root, "status", "--porcelain")[1].splitlines() if line]
    state["changed_paths"] = len(changed)
    state["origin_main"] = git(root, "rev-parse", "--short", "origin/main")[1]
    counts = git(root, "rev-list", "--left-right", "--count", "origin/main...HEAD")[1].split()
    state["behind"] = int(counts[0]) if len(counts) == 2 else None
    state["ahead"] = int(counts[1]) if len(counts) == 2 else None
    state["origin_main_commits"] = [line for line in
                                    git(root, "log", f"-{COMMIT_LINES}", "--oneline", "origin/main")[1].splitlines()
                                    if line]
    return state


# --------------------------------------------------------------------------- assembly

def build_brief(root: Path, cache_dir: Path, get=None, today: date | None = None,
                fetch: bool = True) -> dict[str, Any]:
    """Everything the brief prints, as one dictionary. `get` is None when the GitHub side is skipped."""
    today = today or date.today()
    brief: dict[str, Any] = {"repo": repo_state(root, fetch)}
    queue, queue_note = read_jsonl(cache_dir / "queue.jsonl")
    ledger, ledger_note = read_jsonl(cache_dir / "triage.jsonl")
    brief["queue"] = queue_keys(queue, ledger, today)
    brief["queue"]["notes"] = [note for note in (queue_note, ledger_note) if note]
    state_path = root.joinpath(*STATE_FILE)
    brief["rsi_state"] = rsi_state(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    if not state_path.is_file():
        brief["rsi_state_note"] = "/".join(STATE_FILE) + " not found"
    if get is None:
        brief["github"] = None
    else:
        brief["github"] = {
            "open_prs": open_prs(get, REPOSITORY),
            "main": _checks(get, REPOSITORY, "main"),
        }
    return brief


def _checks_line(label: str, checks: dict[str, object]) -> str:
    parts = [f"{checks['green']} of {checks['total']} green"]
    if checks["running"]:
        parts.append(f"{checks['running']} running ({', '.join(checks['running_names'][:6])})")
    if checks["not_green"]:
        parts.append("not green: " + ", ".join(f"{item['name']}={item['state']}" for item in checks["not_green"]))
    head = f"{label} {checks['ref']}" if label else str(checks["ref"])
    return f"{head}: " + ", ".join(parts) + f" [{checks['state']}]"


def format_brief(brief: dict[str, Any]) -> str:
    """The brief as plain lines: one heading, then one line per item."""
    repo = brief["repo"]
    queue = brief["queue"]
    lines: list[str] = [f"loop brief — {REPOSITORY}"]
    lines.append(f"repo: branch {repo['branch']} head {repo['head']}, {repo['changed_paths']} changed paths; "
                 f"origin/main {repo['origin_main']} (behind {repo['behind']}, ahead {repo['ahead']}); "
                 f"fetch {repo['fetch']}")
    for commit in repo["origin_main_commits"]:
        lines.append(f"  origin/main: {commit}")
    lines.append("queue: " + (", ".join(queue["notes"]) if queue["notes"] else "queue.jsonl and triage.jsonl read"))
    lines.append(f"queue: {len(queue['unprocessed'])} unprocessed of {queue['queue_keys']} keys, "
                 f"{len(queue['deferred'])} deferred, {queue['settled']} settled; "
                 f"issue verdicts last 7 days {queue['issue_verdicts_last_7_days']} of {queue['issue_cap_per_week']}"
                 + (" (cap reached)" if queue["issue_cap_reached"] else ""))
    for entry in queue["unprocessed"]:
        lines.append(f"  unprocessed: {entry['key']} [{entry['kind']}] {entry['title']} — {entry['url']}".rstrip(" —"))
    for entry in queue["deferred"]:
        lines.append(f"  deferred: {entry['key']} [{entry['kind']}] {entry['title']}")
    for name in STATE_ROWS:
        if name in brief["rsi_state"]:
            lines.append(f"rsi state: {name}: {brief['rsi_state'][name]}")
    if not brief["rsi_state"]:
        lines.append("rsi state: not read" + (f" ({brief['rsi_state_note']})" if brief.get("rsi_state_note") else ""))
    github = brief.get("github")
    if github is None:
        lines.append("github: not read (--offline)")
        return "\n".join(lines)
    pulls = github["open_prs"]
    lines.append(f"open pull requests: {len(pulls)}")
    for pull in pulls:
        status = "draft" if pull["draft"] else "ready"
        merge = pull["mergeable_state"] or ("unknown" if pull["mergeable"] is None else str(pull["mergeable"]))
        lines.append(f"  #{pull['number']} {pull['title']} — {pull['head_ref']} {status}, mergeable_state {merge}")
        lines.append("    " + _checks_line("checks", pull["checks"]))
    lines.append(_checks_line("", github["main"]))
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
    parser = argparse.ArgumentParser(description="Print the muekwa-loop orientation brief in one call.")
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: this checkout)")
    parser.add_argument("--cache-dir", default=None, help="folder of queue.jsonl and triage.jsonl "
                                                         "(default: the Hermes cache folder, or $MUEKWA_UPSTREAM_CACHE)")
    parser.add_argument("--offline", action="store_true", help="no fetch and no GitHub API call")
    parser.add_argument("--no-fetch", action="store_true", help="skip `git fetch origin --prune`")
    parser.add_argument("--json", action="store_true", help="print one JSON object instead of lines")
    parser.add_argument("--today", default=None, help="date for the 7-day issue window (YYYY-MM-DD, default today)")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    cache_dir = Path(args.cache_dir) if args.cache_dir else default_cache_dir()
    today = date.fromisoformat(args.today) if args.today else date.today()
    get, note = None, ""
    if not args.offline:
        try:
            get = _github_call()
        except Exception as error:  # the local half still prints: a number not measured is not given
            note = f"GitHub not read: {type(error).__name__}: {error}"
    brief = build_brief(root, cache_dir, get=get, today=today, fetch=not (args.offline or args.no_fetch))
    if args.json:
        if note:
            brief["github_note"] = note
        print(json.dumps(brief, indent=2, sort_keys=False))
    else:
        print(format_brief(brief))
        if note:
            print(note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
