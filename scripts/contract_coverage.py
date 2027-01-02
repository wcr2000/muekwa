"""Which contract entries have a test that runs in CI, and which carry a reason no CI job can run one.

A contract entry is an event type in ``protocol/fixtures.jsonl`` (the contract, AGENTS.md) or a test row in
the first table of ``docs/benchmarks.md``. Every entry must name the test CI runs, or the reason it cannot
run in CI; an entry with neither is a problem and the script exits 1. Prints one row per entry and the
metric ``contract_entries_with_a_ci_test: <covered> of <total>``. No network, no desktop, no model.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from ci_jobs import jobs_for

ROOT = Path(__file__).resolve().parents[1]

# Test files CI runs that hold the suite's own test code.
TEST_DIRS = ("bridge/tests/", "tests/", "scripts/tests/", "src-tauri/tests/")

# Files that read protocol/fixtures.jsonl and push every fixture line through the parser, plus the one
# idiom that makes that file cover every event type instead of a hand-picked list. If the idiom leaves,
# the reader still mentions fixtures.jsonl but no longer covers the whole contract.
EVENT_READERS = {
    "bridge/tests/test_protocol.py": 'parametrize("fixture", EVENTS',
    "tests/protocol.test.ts": "it.each(events)",
}

# One entry per row of docs/benchmarks.md's first table. "test" names a CI-run test file and the harness
# file it exercises (its stem must appear in the test); "ci_command" is a command line tests.yml runs
# with the harness it runs; "reason" says why no CI job can run the harness.
BENCHMARKS = {
    "Blue-square click benchmark": {
        "reason": "takes a real desktop and, for --mode area, the 4.5 GB GUI-Actor-2B weights; "
                  "its offline --self-check is not wired into a CI job",
    },
    "Local model desktop checks": {
        "reason": "macOS only: an Apple Silicon Mac with the MLX backend and the GUI-Actor-2B weights",
    },
    "Live tasks (calculator, form)": {
        "reason": "takes the mouse, the front window and a cloud model (OPENROUTER_API_KEY)",
    },
    "Spoken tasks": {
        "test": "bridge/tests/test_spoken_benchmark.py",
        "harness": "qa/live/spoken.py",
    },
    "Comparison demo": {
        "ci_command": "node qa/demo/selftest.mjs",
        "harness": "qa/demo/selftest.mjs",
    },
    "Tasks from user reports": {
        "test": "bridge/tests/test_file_tasks.py",
        "harness": "qa/live/file_tasks.py",
    },
    "Replay bench": {
        "test": "bridge/tests/test_replay_bench.py",
        "harness": "qa/replay/bench.py",
    },
}


def event_types(root: Path) -> list[str]:
    """Every event type in protocol/fixtures.jsonl, in the order the file first names it."""
    types: list[str] = []
    path = root / "protocol" / "fixtures.jsonl"
    if not path.is_file():
        return types
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        fixture = json.loads(line)
        if fixture.get("dir") == "event" and fixture["type"] not in types:
            types.append(fixture["type"])
    return types


def benchmark_rows(root: Path) -> list[tuple[str, str]]:
    """The Test and Where columns of the first table in docs/benchmarks.md, in the order written."""
    path = root / "docs" / "benchmarks.md"
    if not path.is_file():
        return []
    rows: list[tuple[str, str]] = []
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("| Test |"):
            inside = True
            continue
        if not inside:
            continue
        if not line.startswith("|"):
            break
        match = re.match(r"^\|\s*([^|]+?)\s*\|\s*\[`([^`]+)`\]", line)
        if match:
            rows.append((match.group(1), match.group(2)))
    return rows


def ci_commands(yml: str) -> set[str]:
    """Each ``- run: ...`` command line of tests.yml, one per line, without its leading marker."""
    commands: set[str] = set()
    for line in yml.splitlines():
        stripped = line.strip()
        for marker in ("- run:", "run:"):
            if stripped.startswith(marker):
                commands.add(stripped[len(marker):].strip())
                break
    return commands


def _event_reader_problems(root: Path) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    readers: list[str] = []
    if not (root / "protocol" / "fixtures.jsonl").is_file():
        problems.append("protocol/fixtures.jsonl is missing")
    for rel, idiom in EVENT_READERS.items():
        path = root / rel
        if not path.is_file():
            problems.append(f"event reader {rel} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        ok = True
        if "fixtures.jsonl" not in text:
            problems.append(f"{rel} no longer reads protocol/fixtures.jsonl")
            ok = False
        if idiom not in text:
            problems.append(f"{rel} no longer runs every fixture ({idiom!r} is gone)")
            ok = False
        if not jobs_for(rel):
            problems.append(f"no CI job runs {rel}")
            ok = False
        if ok:
            readers.append(rel)
    return problems, readers


def evaluate(root: Path) -> dict:
    problems: list[str] = []
    entries: list[dict] = []

    reader_problems, readers = _event_reader_problems(root)
    problems.extend(reader_problems)
    types = event_types(root)
    if not types:
        problems.append("protocol/fixtures.jsonl holds no event type")
    for name in types:
        status = "covered" if readers else "gap"
        entries.append({"kind": "event", "name": name, "status": status, "evidence": ", ".join(readers)})
        if not readers:
            problems.append(f"event type {name!r} has no test that runs in CI")

    rows = benchmark_rows(root)
    if not rows:
        problems.append("docs/benchmarks.md first table has no test row")
    yml_path = root / ".github" / "workflows" / "tests.yml"
    yml = yml_path.read_text(encoding="utf-8") if yml_path.is_file() else ""
    named = {name for name, _ in rows}
    for key in BENCHMARKS:
        if key not in named:
            problems.append(f"BENCHMARKS names {key!r} but docs/benchmarks.md has no such row")
    for name, _where in rows:
        rule = BENCHMARKS.get(name)
        if rule is None:
            problems.append(f"benchmark {name!r} has no CI test and no recorded reason")
            entries.append({"kind": "benchmark", "name": name, "status": "gap", "evidence": ""})
            continue
        if "reason" in rule:
            entries.append({"kind": "benchmark", "name": name, "status": "reason", "evidence": rule["reason"]})
            continue
        ok = True
        evidence = ""
        if "test" in rule:
            rel, harness = rule["test"], rule.get("harness", "")
            evidence = rel
            path = root / rel
            if not path.is_file():
                problems.append(f"benchmark {name!r}: test {rel} is missing")
                ok = False
            else:
                if not rel.startswith(TEST_DIRS):
                    problems.append(f"benchmark {name!r}: {rel} is not under a test directory CI runs")
                    ok = False
                if not jobs_for(rel):
                    problems.append(f"benchmark {name!r}: no CI job runs {rel}")
                    ok = False
                if harness:
                    if not (root / harness).is_file():
                        problems.append(f"benchmark {name!r}: harness {harness} is missing")
                        ok = False
                    elif Path(harness).stem not in path.read_text(encoding="utf-8"):
                        problems.append(f"benchmark {name!r}: {rel} no longer mentions {Path(harness).stem}")
                        ok = False
        elif "ci_command" in rule:
            command, harness = rule["ci_command"], rule.get("harness", "")
            evidence = command
            if command not in ci_commands(yml):
                problems.append(f"benchmark {name!r}: tests.yml no longer runs {command!r}")
                ok = False
            if harness:
                if not (root / harness).is_file():
                    problems.append(f"benchmark {name!r}: harness {harness} is missing")
                    ok = False
                elif not jobs_for(harness):
                    problems.append(f"benchmark {name!r}: no CI job reads {harness}")
                    ok = False
        else:
            problems.append(f"benchmark {name!r}: entry has no test, ci_command or reason")
            ok = False
        entries.append({"kind": "benchmark", "name": name, "status": "covered" if ok else "gap",
                        "evidence": evidence})

    covered = sum(1 for entry in entries if entry["status"] == "covered")
    return {"entries": entries, "covered": covered, "total": len(entries), "problems": problems}


def format_report(result: dict) -> str:
    lines = [f"{'entry':46} {'status':8} test or reason"]
    for entry in result["entries"]:
        lines.append(f"{entry['name'][:46]:46} {entry['status']:8} {entry['evidence']}")
    lines.append("")
    lines.append(f"contract_entries_with_a_ci_test: {result['covered']} of {result['total']}")
    for problem in result["problems"]:
        lines.append(f"problem: {problem}")
    return "\n".join(lines)


def main() -> int:
    result = evaluate(ROOT)
    print(format_report(result))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
