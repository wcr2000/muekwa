"""Checks scripts/loop_steps.py on a temporary Hermes-style store and the recorded page in docs/rsi/LOOP_STEPS.md."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sqlite3
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
DOC = Path(__file__).resolve().parents[2] / "docs" / "rsi" / "LOOP_STEPS.md"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import loop_steps as ls  # noqa: E402


def load_script():
    spec = importlib.util.spec_from_file_location("loop_steps_standalone", SCRIPTS / "loop_steps.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCHEMA = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT,
    started_at REAL,
    ended_at REAL,
    tool_call_count INTEGER
);
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    tool_calls TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    timestamp REAL NOT NULL
);
"""


def call(name: str, args: object) -> dict:
    """One entry of a Hermes `tool_calls` JSON list."""
    arguments = args if isinstance(args, str) else json.dumps(args)
    return {"id": f"c-{name}", "type": "function", "function": {"name": name, "arguments": arguments}}


class Store:
    """A throwaway session store holding rows shaped like the Hermes `sessions` and `messages` tables."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "state.db"
        self.connection = sqlite3.connect(self.path)
        self.connection.executescript(SCHEMA)
        self.clock = 1_800_000_000.0

    def add_run(self, name: str, title: str, calls: list[dict], started: float | None = None,
                minutes: float | None = 10.0, source: str = "cron", inactive_copies: int = 0) -> None:
        when = self.clock if started is None else started
        self.clock += 3600.0
        ended = None if minutes is None else when + minutes * 60
        self.connection.execute(
            "INSERT INTO sessions (id, source, title, started_at, ended_at, tool_call_count) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (name, source, title, when, ended, len(calls)),
        )
        for index, entry in enumerate(calls):
            for copy in range(1 + inactive_copies):
                self.connection.execute(
                    "INSERT INTO messages (session_id, role, tool_calls, active, timestamp) VALUES (?, ?, ?, ?, ?)",
                    (name, "assistant", json.dumps([entry]), 1 if copy == 0 else 0, when + index),
                )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()


def scripted_calls(prefix: str, count: int) -> list[dict]:
    """`count` tool calls of one step, for the tests that only need run sizes."""
    return [call("terminal", {"command": f"{prefix} {index}"}) for index in range(count)]


MIXED_CALLS = (
    [call("read_file", {"path": "C:/cache/muekwa-upstream/queue.jsonl"})]          # 1 queue_ledger
    + [call("read_file", {"path": "C:/work/muekwa/docs/rsi/RSI_STATE.md"})]        # 2 state_docs
    + [call("terminal", {"command": "cd /c/work/muekwa && git fetch origin && git log --oneline -3"})]  # 3 repo_orient
    + [call("terminal", {"command": "curl -s -H 'Authorization: token X' https://api.github.com/repos/wcr2000/muekwa/pulls"})]  # 4 github_read
    + [call("terminal", {"command": "cd /c/work/muekwa && sed -n '1,20p' scripts/ci_jobs.py"})]  # 5 code_read
    + [call("patch", {"path": "C:/work/muekwa/scripts/loop_steps.py", "old_string": "a", "new_string": "b"})]  # 6 edit
    + [call("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest scripts/tests/test_loop_steps.py"})]  # 7 verify
    + [call("write_file", {"path": "C:/cache/scratch/pr_body_21.md", "content": "## Why"})]  # 8 pr_text
    + [call("terminal", {"command": "cd /c/work/muekwa && git add scripts/loop_steps.py && git commit -m 'x'"})]  # 9 commit_push
    + [call("terminal", {"command": "sleep 60; curl -s https://api.github.com/repos/wcr2000/muekwa/commits/abc/check-runs"})]  # 10 ci_wait
    + [call("terminal", {"command": "curl -s -X PUT -H 'Authorization: token X' https://api.github.com/repos/wcr2000/muekwa/pulls/21/merge -d '{}'"})]  # 11 merge
)


class ClassifyTest(unittest.TestCase):
    def test_patch_and_write_file_are_edits_except_a_pr_body_path(self) -> None:
        self.assertEqual(ls.classify("patch", {"path": "C:/work/muekwa/scripts/x.py"}), "edit")
        self.assertEqual(ls.classify("write_file", {"path": "C:/work/docs/rsi/LOOP_STEPS.md"}), "edit")
        self.assertEqual(ls.classify("write_file", {"path": "C:/cache/scratch/pr_body_21.md"}), "pr_text")
        self.assertEqual(ls.classify("patch", {"path": "C:/cache/scratch/pr-body.md"}), "pr_text")
        self.assertEqual(ls.classify("skill_manage", {"name": "muekwa-dev", "action": "patch"}), "edit")

    def test_a_write_that_only_mentions_pull_request_in_its_content_is_still_an_edit(self) -> None:
        entry = {"path": "C:/work/muekwa/scripts/rsi_metrics.py",
                 "content": "reads .github/pull_request_template.md and the pull_request payload"}
        self.assertEqual(ls.classify("write_file", entry), "edit")

    def test_read_file_splits_queue_state_docs_and_source(self) -> None:
        self.assertEqual(ls.classify("read_file", {"path": "C:/x/muekwa-upstream/triage.jsonl"}), "queue_ledger")
        self.assertEqual(ls.classify("read_file", {"path": "C:/x/muekwa-upstream/delta_state.json"}), "queue_ledger")
        self.assertEqual(ls.classify("read_file", {"path": "C:/work/muekwa/docs/rsi/RSI_BACKLOG.md"}), "state_docs")
        self.assertEqual(ls.classify("read_file", {"path": "C:/work/muekwa/AGENTS.md"}), "state_docs")
        self.assertEqual(ls.classify("read_file", {"path": "C:/work/muekwa/UPSTREAM.md"}), "state_docs")
        self.assertEqual(ls.classify("read_file", {"path": "C:/work/muekwa/scripts/loop_cost.py"}), "code_read")
        self.assertEqual(ls.classify("search_files", {"pattern": "loop_steps", "path": "docs"}), "code_read")

    def test_terminal_terminal_rules_in_order(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "git status -sb && git log --oneline -3 origin/main"}),
                         "repo_orient")
        self.assertEqual(ls.classify("terminal", {"command": "git checkout -b feat/x && git branch --show-current"}),
                         "repo_orient")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && git add a.py"}), "commit_push")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && git push -u origin feat/x"}),
                         "commit_push")
        self.assertEqual(ls.classify("terminal", {"command": "python3 scripts/check_pr_text.py --pr 21"}), "pr_text")
        self.assertEqual(ls.classify("terminal", {"command": "curl -s -X POST -H 'A: b' "
                                                             "https://api.github.com/repos/wcr2000/muekwa/pulls -d @b.json"}),
                         "pr_text")
        self.assertEqual(ls.classify("terminal", {"command": "git push origin --delete feat/x"}), "merge")

    def test_github_reads_and_writes(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "curl -s https://api.github.com/repos/o/r/issues?state=open"}),
                         "github_read")
        self.assertEqual(ls.classify("terminal", {"command": "curl -s -X POST -H 'A: b' "
                                                             "https://api.github.com/repos/o/r/issues/1/labels -d '{}'"}),
                         "github_write")
        self.assertEqual(ls.classify("terminal", {"command": "curl -s -X PATCH https://api.github.com/repos/o/r/issues/1"}),
                         "github_write")

    def test_verify_commands_and_sleep(self) -> None:
        for command in ("python3 -m unittest discover -s scripts/tests",
                        "python3 -m pytest bridge/tests -q",
                        "python3 scripts/contract_coverage.py",
                        "cd /c/work/muekwa && python3 scripts/loop_cost.py",
                        "cargo clippy --all-targets",
                        "npm test -- --run"):
            self.assertEqual(ls.classify("terminal", {"command": command}), "verify", command)
        self.assertEqual(ls.classify("terminal", {"command": "sleep 45"}), "ci_wait")
        self.assertEqual(ls.classify("execute_code", {"code": "import time\ntime.sleep(30)\nprint(1)"}), "ci_wait")

    def test_a_call_of_loop_brief_is_counted_as_queue_ledger_and_its_tests_as_verify(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_brief.py"}),
                         "queue_ledger")
        self.assertEqual(ls.classify("execute_code", {"code": "subprocess.run(['python3', 'scripts/loop_brief.py'])"}),
                         "queue_ledger")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest "
                                                             "scripts/tests/test_loop_brief.py"}), "verify")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && git add scripts/loop_brief.py"}),
                         "commit_push")
        self.assertEqual(ls.classify("patch", {"path": "C:/work/muekwa/scripts/loop_brief.py"}), "edit")

    def test_a_call_of_ci_wait_is_counted_as_ci_wait_and_its_tests_as_verify(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 scripts/ci_wait.py 59b3ffe"}),
                         "ci_wait")
        self.assertEqual(ls.classify("execute_code", {"code": "subprocess.run(['python3', 'scripts/ci_wait.py', 'abc'])"}),
                         "ci_wait")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest "
                                                             "scripts/tests/test_ci_wait.py"}), "verify")
        self.assertEqual(ls.classify("patch", {"path": "C:/work/muekwa/scripts/ci_wait.py"}), "edit")

    def test_a_call_of_loop_checks_is_counted_as_verify_and_its_tests_too(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_checks.py"}), "verify")
        self.assertEqual(ls.classify("execute_code",
                                     {"code": "subprocess.run(['python3', 'scripts/loop_checks.py', '--all'])"}), "verify")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_checks.py "
                                                             "--pr-event C:/tmp/event.json"}), "verify")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest "
                                                             "scripts/tests/test_loop_checks.py"}), "verify")
        self.assertEqual(ls.classify("patch", {"path": "C:/work/muekwa/scripts/loop_checks.py"}), "edit")

    def test_loop_command_calls_are_counted_per_command_for_the_adoption_line(self) -> None:
        calls = ls.parse_tool_calls(json.dumps([
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_brief.py"}),
            call("execute_code", {"code": "subprocess.run(['python3', 'scripts/ci_wait.py', 'abc'])"}),
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_checks.py --all"}),
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_brief.py --offline"}),
        ]))
        result = ls.analyze_calls(calls)
        self.assertEqual(result["commands"], {"loop_brief.py": 2, "ci_wait.py": 1, "loop_checks.py": 1})

    def test_running_a_command_test_or_editing_the_script_is_not_a_call_of_it(self) -> None:
        calls = ls.parse_tool_calls(json.dumps([
            call("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest scripts/tests/test_loop_brief.py"}),
            call("terminal", {"command": "cd /c/work/muekwa && python3 -m unittest scripts/tests/test_ci_wait.py"}),
            call("patch", {"path": "C:/work/muekwa/scripts/loop_brief.py", "old_string": "a", "new_string": "b"}),
            call("read_file", {"path": "C:/work/muekwa/scripts/ci_wait.py"}),
        ]))
        self.assertEqual(ls.analyze_calls(calls)["commands"],
                         {"loop_brief.py": 0, "ci_wait.py": 0, "loop_checks.py": 0})

    def test_one_call_naming_two_commands_counts_for_each(self) -> None:
        calls = ls.parse_tool_calls(json.dumps([
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_brief.py && python3 scripts/ci_wait.py 9be3022"}),
        ]))
        self.assertEqual(ls.analyze_calls(calls)["commands"],
                         {"loop_brief.py": 1, "ci_wait.py": 1, "loop_checks.py": 0})

    def test_queue_state_and_source_inspection(self) -> None:
        self.assertEqual(ls.classify("terminal", {"command": "cat /c/Users/x/cache/muekwa-upstream/queue.jsonl"}),
                         "queue_ledger")
        self.assertEqual(ls.classify("terminal", {"command": "cat docs/rsi/RSI_CHANGELOG.md | tail -30"}), "state_docs")
        self.assertEqual(ls.classify("terminal", {"command": "grep -n 'def useState' src/App.tsx"}), "code_read")
        self.assertEqual(ls.classify("execute_code", {"code": "import zipfile\nz = zipfile.ZipFile('x.zip')"}),
                         "code_read")

    def test_unknown_tool_or_command_is_other(self) -> None:
        self.assertEqual(ls.classify("browser_exec", {"code": "print(1)"}), "other")
        self.assertEqual(ls.classify("terminal", {"command": "cd /c/work/muekwa && python3 scratch/scan.py"}), "other")
        self.assertEqual(ls.classify("terminal", None), "other")


class AnalyzeTest(unittest.TestCase):
    def test_step_counts_orientation_and_first_edit(self) -> None:
        result = ls.analyze_calls(ls.parse_tool_calls(json.dumps(MIXED_CALLS)))
        self.assertEqual(result["iterations"], 11)
        self.assertEqual(result["steps"]["queue_ledger"], 1)
        self.assertEqual(result["steps"]["state_docs"], 1)
        self.assertEqual(result["steps"]["repo_orient"], 1)
        self.assertEqual(result["steps"]["github_read"], 1)
        self.assertEqual(result["steps"]["code_read"], 1)
        self.assertEqual(result["steps"]["edit"], 1)
        self.assertEqual(result["steps"]["verify"], 1)
        self.assertEqual(result["steps"]["pr_text"], 1)
        self.assertEqual(result["steps"]["commit_push"], 1)
        self.assertEqual(result["steps"]["ci_wait"], 1)
        self.assertEqual(result["steps"]["merge"], 1)
        self.assertEqual(sum(result["steps"].values()), 11)
        self.assertEqual(result["orientation"], 4)
        self.assertEqual(result["before_first_edit"], 5)   # the edit is call 6

    def test_a_run_without_an_edit_has_no_first_edit(self) -> None:
        result = ls.analyze_calls(ls.parse_tool_calls(json.dumps(scripted_calls("git log", 3))))
        self.assertIsNone(result["before_first_edit"])

    def test_tool_calls_may_carry_arguments_as_a_json_string(self) -> None:
        entry = {"id": "c1", "type": "function",
                 "function": {"name": "terminal", "arguments": json.dumps({"command": "git status -sb"})}}
        self.assertEqual(ls.parse_tool_calls(json.dumps([entry])), [("terminal", {"command": "git status -sb"})])
        self.assertEqual(ls.parse_tool_calls("not json"), [])
        self.assertEqual(ls.parse_tool_calls(None), [])


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Store(self.folder)
        self.addCleanup(self.store.close)


class LoadTest(StoreCase):
    def test_completed_cron_runs_of_the_job_only_oldest_first(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", scripted_calls("git log", 25), started=1000.0)
        self.store.add_run("b", "muekwa-loop · Dec 30 04:28", scripted_calls("git log", 25), started=500.0)
        self.store.add_run("c", "muekwa-loop2 · Dec 30 05:28", scripted_calls("git log", 25))
        self.store.add_run("d", "muekwa-loop · Dec 30 06:28", scripted_calls("git log", 25), source="discord")
        self.store.add_run("e", "muekwa-loop · Dec 30 07:28", scripted_calls("git log", 25), minutes=None)
        self.store.add_run("f", "", scripted_calls("git log", 25), minutes=None)      # no title yet: not matched
        runs, unfinished = ls.load_runs(self.store.path)
        self.assertEqual([run["session_id"] for run in runs], ["b", "a"])
        self.assertEqual(unfinished, 1)

    def test_inactive_copies_of_compacted_messages_are_not_counted_twice(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", scripted_calls("git log", 30), inactive_copies=1)
        runs, _ = ls.load_step_runs(self.store.path)
        self.assertEqual(runs[0]["iterations"], 30)
        self.assertEqual(runs[0]["steps"]["repo_orient"], 30)

    def test_the_store_is_opened_read_only(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", scripted_calls("git log", 20))
        before = self.store.path.read_bytes()
        runs, _ = ls.load_step_runs(self.store.path)
        self.assertEqual(len(runs), 1)
        self.assertEqual(self.store.path.read_bytes(), before)
        with self.assertRaises(sqlite3.OperationalError):
            with contextlib.closing(ls.connect_read_only(self.store.path)) as connection:
                connection.execute("DELETE FROM messages")

    def test_a_missing_store_names_the_path(self) -> None:
        with self.assertRaises(FileNotFoundError) as caught:
            ls.load_step_runs(self.folder / "nope.db")
        self.assertIn("nope.db", str(caught.exception))


def run_record(iterations: int, steps: dict[str, int] | None = None, before: int | None = 5,
               commands: dict[str, int] | None = None) -> dict:
    counts = {step: 0 for step in ls.STEPS}
    counts.update(steps or {})
    return {"session_id": "x", "title": f"muekwa-loop · run {iterations}", "started_at": 1_800_000_000.0,
            "ended_at": 1_800_000_060.0, "recorded_iterations": iterations, "iterations": iterations,
            "steps": counts, "commands": dict(commands or {}), "orientation": sum(counts[step] for step in ls.ORIENTATION),
            "before_first_edit": before}


class SummarizeTest(unittest.TestCase):
    def test_working_vs_short_runs(self) -> None:
        runs = [run_record(81), run_record(65), run_record(12, before=None), run_record(6, before=None),
                run_record(19, before=None)]
        summary = ls.summarize(runs)
        self.assertEqual((summary["runs"], summary["working_runs"], summary["short_runs"]), (5, 2, 3))
        self.assertEqual(summary["median_iterations_per_working_run"], 73)

    def test_steps_in_every_working_run_are_the_ones_present_in_all_of_them(self) -> None:
        runs = [run_record(50, {"edit": 1, "verify": 1}), run_record(60, {"edit": 2}),
                run_record(5, {"verify": 1}, before=None)]
        summary = ls.summarize(runs)
        self.assertEqual(summary["steps_in_every_working_run"], ["edit"])
        self.assertEqual(summary["step_runs"]["verify"], 1)
        self.assertEqual(summary["step_totals"]["edit"], 3)
        self.assertEqual(summary["step_median_per_working_run"]["edit"], 1.5)

    def test_orientation_and_first_edit_medians(self) -> None:
        runs = [
            run_record(80, {"queue_ledger": 2, "state_docs": 9, "repo_orient": 4, "github_read": 7}, before=27),
            run_record(90, {"queue_ledger": 1, "state_docs": 20, "repo_orient": 3, "github_read": 0}, before=11),
            run_record(70, {"queue_ledger": 2, "state_docs": 6, "repo_orient": 4, "github_read": 18}, before=33),
        ]
        summary = ls.summarize(runs)
        self.assertEqual([run["orientation"] for run in runs], [22, 24, 30])
        self.assertEqual(summary["orientation_iterations_per_working_run"], 24)
        self.assertEqual((summary["orientation_min"], summary["orientation_max"]), (22, 30))
        self.assertEqual(summary["iterations_before_first_edit"], 27)
        self.assertEqual((summary["iterations_before_first_edit_min"],
                          summary["iterations_before_first_edit_max"]), (11, 33))
        self.assertEqual(summary["runs_with_an_edit"], 3)
        self.assertEqual(summary["steps_by_iterations"][0], "state_docs")

    def test_a_working_run_without_an_edit_is_left_out_of_the_first_edit_median(self) -> None:
        runs = [run_record(50, {"edit": 1}, before=10), run_record(60, {"edit": 1}, before=20),
                run_record(40, {}, before=None)]
        summary = ls.summarize(runs)
        self.assertEqual(summary["iterations_before_first_edit"], 15)
        self.assertEqual(summary["runs_with_an_edit"], 2)

    def test_no_working_run_has_no_median(self) -> None:
        summary = ls.summarize([run_record(6, before=None), run_record(12, before=None)])
        self.assertIsNone(summary["median_iterations_per_working_run"])
        self.assertIn("no working runs", summary["note"])

    def test_loop_command_adoption_counts_working_runs_and_calls(self) -> None:
        runs = [
            run_record(70, commands={"loop_brief.py": 1, "ci_wait.py": 2, "loop_checks.py": 0}),
            run_record(80, commands={"loop_brief.py": 0, "ci_wait.py": 1, "loop_checks.py": 3}),
            run_record(60, commands={"loop_brief.py": 2, "ci_wait.py": 0, "loop_checks.py": 0}),
            run_record(8, before=None, commands={"loop_brief.py": 5}),     # short: not in the adoption
        ]
        adoption = ls.summarize(runs)["loop_command_adoption"]
        self.assertEqual(adoption["loop_brief.py"], {"working_runs_using": 2, "working_runs": 3, "calls": 3})
        self.assertEqual(adoption["ci_wait.py"], {"working_runs_using": 2, "working_runs": 3, "calls": 3})
        self.assertEqual(adoption["loop_checks.py"], {"working_runs_using": 1, "working_runs": 3, "calls": 3})

    def test_runs_without_a_commands_field_count_as_no_use(self) -> None:
        run = run_record(70)
        del run["commands"]
        adoption = ls.summarize([run])["loop_command_adoption"]
        self.assertEqual(adoption["loop_brief.py"], {"working_runs_using": 0, "working_runs": 1, "calls": 0})


class ReportTest(StoreCase):
    def test_report_prints_step_rows_run_rows_and_the_summary_lines(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", list(MIXED_CALLS) * 2)
        self.store.add_run("b", "muekwa-loop · Dec 30 04:28", scripted_calls("git log", 6), minutes=1.0)
        runs, _ = ls.load_step_runs(self.store.path)
        text = ls.format_report(runs, ls.summarize(runs))
        self.assertIn("| Step | Iterations | Working runs | Median per run | Share | What it is |", text)
        self.assertRegex(text, r"\| edit \| 2 \| 1 of 1 \| 2 \| .*% \|")
        self.assertIn("| Started (local) | Run | Iterations | Orientation | Before first edit | edit | verify | ci_wait |",
                      text)
        self.assertRegex(text, r"\| muekwa-loop · Dec 30 03:28 \| 22 \| 8 \| 5 \| 2 \| 2 \| 2 \|")
        self.assertRegex(text, r"\| muekwa-loop · Dec 30 04:28 \| 6 \| 6 \| — \| 0 \| 0 \| 0 \|")
        self.assertIn("Runs: 2 completed `muekwa-loop` runs; 1 working (>= 20 iterations), 1 short", text)
        self.assertIn("median_iterations_per_working_run: 22 (min 22, max 22)", text)
        self.assertIn("orientation_iterations_per_working_run: 8 (min 8, max 8; "
                      "queue_ledger + state_docs + repo_orient + github_read)", text)
        self.assertIn("iterations_before_first_edit: 5 (min 5, max 5; 1 of 1 working runs edit something)", text)

    def test_short_runs_only_still_prints_a_run_table_and_no_medians(self) -> None:
        self.store.add_run("b", "muekwa-loop · Dec 30 04:28", scripted_calls("git log", 6), minutes=1.0)
        runs, _ = ls.load_step_runs(self.store.path)
        text = ls.format_report(runs, ls.summarize(runs))
        self.assertIn("no working runs", text)
        self.assertNotIn("median_iterations_per_working_run", text)

    def test_report_prints_the_loop_commands_used_line(self) -> None:
        calls = scripted_calls("git log", 18) + [
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/loop_brief.py"}),
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/ci_wait.py 9be3022"}),
            call("terminal", {"command": "cd /c/work/muekwa && python3 scripts/ci_wait.py 9be3022 --timeout 0"}),
            call("patch", {"path": "C:/work/muekwa/scripts/loop_steps.py", "old_string": "a", "new_string": "b"}),
        ]
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", calls)
        runs, _ = ls.load_step_runs(self.store.path)
        text = ls.format_report(runs, ls.summarize(runs))
        self.assertIn("loop_commands_used: loop_brief.py in 1 of 1 working runs (1 call), "
                      "ci_wait.py in 1 of 1 working runs (2 calls), "
                      "loop_checks.py in 0 of 1 working runs (0 calls)", text)


class MainTest(StoreCase):
    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ls.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_json_prints_the_summary_and_the_runs_without_a_session_id(self) -> None:
        self.store.add_run("secret-session-id", "muekwa-loop · Dec 30 03:28", list(MIXED_CALLS) * 2)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["job"], "muekwa-loop")
        self.assertEqual(data["orientation_steps"], list(ls.ORIENTATION))
        self.assertEqual(data["summary"]["median_iterations_per_working_run"], 22)
        self.assertEqual(data["runs"][0]["steps"]["edit"], 2)
        self.assertNotIn("session_id", data["runs"][0])
        self.assertNotIn("secret-session-id", out)
        self.assertIn("loop_command_adoption", data["summary"])
        self.assertEqual(data["summary"]["loop_command_adoption"]["loop_brief.py"]["working_runs"], 1)
        self.assertEqual(data["runs"][0]["commands"], {"loop_brief.py": 0, "ci_wait.py": 0, "loop_checks.py": 0})

    def test_min_iterations_option_moves_a_run_out_of_the_medians(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", list(MIXED_CALLS) * 2)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--min-iterations", "30"])
        self.assertEqual(code, 0)
        self.assertIn("no working runs (>= 30 iterations)", out)

    def test_a_missing_store_returns_2_with_a_message(self) -> None:
        code, out, err = self.run_main(["--db", str(self.folder / "none.db")])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("none.db", err)

    def test_a_store_with_no_runs_returns_1(self) -> None:
        code, _, err = self.run_main(["--db", str(self.store.path)])
        self.assertEqual(code, 1)
        self.assertIn("no completed `muekwa-loop` runs", err)

    def test_since_keeps_only_the_runs_started_at_or_after_it(self) -> None:
        bound = ls.parse_when("2027-01-01 19:46")
        self.store.add_run("before", "muekwa-loop · Jan 01 19:27", list(MIXED_CALLS) * 2, started=bound - 60.0)
        self.store.add_run("at", "muekwa-loop · Jan 01 20:00", list(MIXED_CALLS) * 2, started=bound)
        self.store.add_run("after", "muekwa-loop · Jan 01 23:47", list(MIXED_CALLS) * 3, started=bound + 3600.0)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--since", "2027-01-01 19:46"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("window: started_at >= 2027-01-01 19:46"))
        self.assertIn("Runs: 2 completed `muekwa-loop` runs; 2 working", out)
        self.assertIn("muekwa-loop · Jan 01 20:00", out)
        self.assertIn("muekwa-loop · Jan 01 23:47", out)
        self.assertNotIn("muekwa-loop · Jan 01 19:27", out)
        self.assertIn("median_iterations_per_working_run: 27.5 (min 22, max 33)", out)

    def test_until_is_exclusive_and_both_bounds_can_be_given(self) -> None:
        since, until = ls.parse_when("2027-01-01 19:46"), ls.parse_when("2027-01-02 00:02")
        self.store.add_run("a", "muekwa-loop · Jan 01 20:00", list(MIXED_CALLS) * 2, started=since + 10.0)
        self.store.add_run("b", "muekwa-loop · Jan 02 00:02", list(MIXED_CALLS) * 2, started=until)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--since", "2027-01-01 19:46",
                                      "--until", "2027-01-02 00:02"])
        self.assertEqual(code, 0)
        self.assertIn("window: started_at >= 2027-01-01 19:46, started_at < 2027-01-02 00:02", out)
        self.assertIn("Runs: 1 completed `muekwa-loop` runs; 1 working", out)
        self.assertNotIn("muekwa-loop · Jan 02 00:02", out)

    def test_json_carries_the_window(self) -> None:
        self.store.add_run("a", "muekwa-loop · Jan 01 20:00", list(MIXED_CALLS) * 2,
                           started=ls.parse_when("2027-01-01 20:00"))
        code, out, _ = self.run_main(["--db", str(self.store.path), "--since", "2027-01-01 19:46", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["since"], "2027-01-01 19:46")
        self.assertIsNone(data["until"])
        self.assertEqual(data["summary"]["runs"], 1)

    def test_a_date_alone_means_midnight(self) -> None:
        self.store.add_run("a", "muekwa-loop · Jan 02 00:03", list(MIXED_CALLS) * 2,
                           started=ls.parse_when("2027-01-02 00:03"))
        self.store.add_run("b", "muekwa-loop · Jan 01 23:47", list(MIXED_CALLS) * 2,
                           started=ls.parse_when("2027-01-01 23:47"))
        code, out, _ = self.run_main(["--db", str(self.store.path), "--since", "2027-01-02"])
        self.assertEqual(code, 0)
        self.assertIn("Runs: 1 completed `muekwa-loop` runs", out)
        self.assertIn("muekwa-loop · Jan 02 00:03", out)

    def test_an_unreadable_time_returns_2_with_the_accepted_forms(self) -> None:
        self.store.add_run("a", "muekwa-loop · Dec 30 03:28", list(MIXED_CALLS) * 2)
        for flag in ("--since", "--until"):
            code, out, err = self.run_main(["--db", str(self.store.path), flag, "yesterday"])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertIn("YYYY-MM-DD", err)

    def test_a_window_with_no_run_returns_1_and_names_the_window(self) -> None:
        self.store.add_run("a", "muekwa-loop · Jan 01 20:00", list(MIXED_CALLS) * 2,
                           started=ls.parse_when("2027-01-01 20:00"))
        code, out, err = self.run_main(["--db", str(self.store.path), "--since", "2027-01-02 04:19"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("started_at >= 2027-01-02 04:19", err)
        self.assertIn("of 1 completed runs", err)


class WindowTest(unittest.TestCase):
    def test_parse_when_accepts_the_local_date_time_forms(self) -> None:
        base = ls.parse_when("2027-01-01 19:46")
        self.assertEqual(ls.parse_when("2027-01-01 19:46:00"), base)
        self.assertEqual(ls.parse_when("2027-01-01T19:46"), base)
        self.assertEqual(ls.parse_when(" 2027-01-01 19:46 "), base)
        self.assertEqual(ls.parse_when("2027-01-01"), ls.parse_when("2027-01-01 00:00"))

    def test_parse_when_rejects_anything_else(self) -> None:
        for bad in ("yesterday", "2027-13-01", "19:46", ""):
            with self.assertRaises(ValueError) as caught:
                ls.parse_when(bad)
            self.assertIn("YYYY-MM-DD", str(caught.exception))

    def test_in_window_is_inclusive_on_since_and_exclusive_on_until(self) -> None:
        runs = [run_record(30), run_record(40), run_record(50)]
        runs[0]["started_at"], runs[1]["started_at"], runs[2]["started_at"] = 100.0, 200.0, 300.0
        self.assertEqual([run["iterations"] for run in ls.in_window(runs, since=200.0)], [40, 50])
        self.assertEqual([run["iterations"] for run in ls.in_window(runs, until=200.0)], [30])
        self.assertEqual([run["iterations"] for run in ls.in_window(runs, since=100.0, until=300.0)], [30, 40])
        self.assertEqual([run["iterations"] for run in ls.in_window(runs, since=100.0, until=100.0)], [])
        self.assertEqual(ls.in_window(runs), runs)

    def test_window_text_names_each_bound_and_is_empty_without_one(self) -> None:
        self.assertEqual(ls.window_text(), "")
        self.assertEqual(ls.window_text(since=ls.parse_when("2027-01-01 19:46")),
                         "window: started_at >= 2027-01-01 19:46")
        self.assertEqual(ls.window_text(until=ls.parse_when("2027-01-02 00:02")),
                         "window: started_at < 2027-01-02 00:02")
        self.assertEqual(ls.window_text(since=ls.parse_when("2027-01-01 19:46"), until=ls.parse_when("2027-01-02 04:19")),
                         "window: started_at >= 2027-01-01 19:46, started_at < 2027-01-02 04:19")

    def test_report_prints_the_window_line_first_when_given(self) -> None:
        runs = [run_record(40, {"edit": 2})]
        text = ls.format_report(runs, ls.summarize(runs), window=ls.window_text(since=ls.parse_when("2027-01-01 19:46")))
        self.assertTrue(text.startswith("window: started_at >= 2027-01-01 19:46\n"))
        self.assertEqual(ls.format_report(runs, ls.summarize(runs)), ls.format_report(runs, ls.summarize(runs), window=""))


class RecordedPageTest(unittest.TestCase):
    """The page records the command, the rules and the 12 runs, so the baseline cannot quietly rot."""

    def setUp(self) -> None:
        self.text = DOC.read_text(encoding="utf-8")

    def test_the_page_names_the_window_the_after_change_value_uses(self) -> None:
        self.assertIn("--since", self.text)
        self.assertIn("--until", self.text)
        self.assertIn("after_merge", self.text)

    def test_page_names_the_command_the_test_and_the_steps(self) -> None:
        self.assertIn("python3 scripts/loop_steps.py", self.text)
        self.assertIn("scripts/tests/test_loop_steps.py", self.text)
        self.assertIn("orientation_iterations_per_working_run", self.text)
        self.assertIn("iterations_before_first_edit", self.text)
        self.assertIn("read-only", self.text)
        for step in ls.STEPS:
            self.assertIn(f"| `{step}` |", self.text, step)

    def _step_rows(self) -> list[list[str]]:
        table = self.text.split("| Step | Iterations | Working runs | Median per run | Share | What it is |", 1)[1]
        rows = []
        for line in table.splitlines():
            if not line.startswith("|"):
                if rows:
                    break
                continue
            fields = [field.strip() for field in line.strip("|").split("|")]
            if len(fields) != 6 or set(fields[0]) <= set("-: "):
                continue
            rows.append(fields)
        return rows

    def _run_rows(self) -> list[list[str]]:
        table = self.text.split(
            "| Started (local) | Run | Iterations | Orientation | Before first edit | edit | verify | ci_wait |", 1)[1]
        rows = []
        for line in table.splitlines():
            if not line.startswith("|"):
                if rows:
                    break
                continue
            fields = [field.strip() for field in line.strip("|").split("|")]
            if len(fields) != 8 or set(fields[0]) <= set("-: "):
                continue
            rows.append(fields)
        return rows

    def test_step_table_has_one_row_per_step_and_sums_to_the_working_rows(self) -> None:
        steps = self._step_rows()
        self.assertEqual(sorted(row[0] for row in steps), sorted(ls.STEPS))
        self.assertAlmostEqual(sum(float(row[4].rstrip("%")) for row in steps), 100.0, delta=0.5)
        working = [row for row in self._run_rows() if int(row[2]) >= 20]
        self.assertEqual(len(working), 9)
        self.assertEqual(sum(int(row[1]) for row in steps), sum(int(row[2]) for row in working))

    def test_recorded_run_table_matches_the_summary_lines(self) -> None:
        rows = self._run_rows()
        self.assertEqual(len(rows), 12)
        working = [row for row in rows if int(row[2]) >= 20]
        self.assertEqual(len(working), 9)
        iterations = [int(row[2]) for row in working]
        orientation = [int(row[3]) for row in working]
        before = [int(row[4]) for row in working if row[4] != "—"]
        self.assertEqual(statistics.median(iterations), 81)
        self.assertEqual(statistics.median(orientation), 23)
        self.assertEqual((min(orientation), max(orientation)), (17, 34))
        self.assertEqual(statistics.median(before), 27)
        self.assertEqual((min(before), max(before)), (11, 33))
        self.assertIn("median_iterations_per_working_run: 81 (min 65, max 93)", self.text)
        self.assertIn("orientation_iterations_per_working_run: 23 (min 17, max 34;", self.text)
        self.assertIn("iterations_before_first_edit: 27 (min 11, max 33;", self.text)

    def test_the_steps_recorded_as_repeated_are_the_9_of_9_rows(self) -> None:
        present = {row[0] for row in self._step_rows() if row[2] == "9 of 9"}
        every = [step for step in ls.STEPS if step in present]
        self.assertEqual(len(every), 9)
        self.assertIn("steps_repeated_in_every_working_run: 9 of 13: " + ", ".join(every), self.text)

    def test_the_script_still_loads_on_its_own_path(self) -> None:
        module = load_script()
        self.assertEqual(module.STEPS, ls.STEPS)
        self.assertEqual(module.ORIENTATION, ("queue_ledger", "state_docs", "repo_orient", "github_read"))
        self.assertEqual([name for name, _ in module.LOOP_COMMANDS], ["loop_brief.py", "ci_wait.py", "loop_checks.py"])

    def test_the_page_names_the_loop_command_adoption_line(self) -> None:
        self.assertIn("loop_commands_used", self.text)
        self.assertIn("loop_command_adoption", self.text)


if __name__ == "__main__":
    unittest.main()
