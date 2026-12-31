"""Checks scripts/loop_cost.py on a temporary Hermes-style session store and the recorded page in docs/rsi/LOOP_COST.md."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "loop_cost.py"
DOC = Path(__file__).resolve().parents[2] / "docs" / "rsi" / "LOOP_COST.md"

SCHEMA = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT,
    started_at REAL,
    ended_at REAL,
    message_count INTEGER,
    tool_call_count INTEGER,
    api_call_count INTEGER,
    input_tokens INTEGER,
    cache_read_tokens INTEGER,
    output_tokens INTEGER,
    model TEXT
)
"""


def load_script():
    spec = importlib.util.spec_from_file_location("loop_cost", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


loop_cost = load_script()


class Store:
    """A throwaway session store holding rows shaped like the Hermes `sessions` table."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "state.db"
        self.connection = sqlite3.connect(self.path)
        self.connection.execute(SCHEMA)

    def add(self, name: str, title: str, started: float, minutes: float | None, iterations: int,
            api_calls: int = 10, messages: int = 20, output_tokens: int = 1000,
            source: str = "cron", model: str = "deepseek-v4.1-flash") -> None:
        ended = None if minutes is None else started + minutes * 60
        self.connection.execute(
            "INSERT INTO sessions (id, source, title, started_at, ended_at, message_count, tool_call_count, "
            "api_call_count, input_tokens, cache_read_tokens, output_tokens, model) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name, source, title, started, ended, messages, iterations, api_calls, 1000, 5000, output_tokens, model),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Store(self.folder)
        self.addCleanup(self.store.close)

    def load(self, job: str = "muekwa-loop"):
        return loop_cost.load_runs(self.store.path, job)


class LoadRunsTest(StoreCase):
    def test_counts_only_completed_cron_runs_of_the_named_job(self) -> None:
        base = 1_800_000_000.0
        self.store.add("a", "muekwa-loop · Dec 30 03:28", base, 10.0, 65)
        self.store.add("b", "muekwa-loop · Dec 30 04:28", base + 3600, 20.5, 87)
        self.store.add("c", "muekwa-loop2 · Dec 30 05:28", base + 7200, 5.0, 99)   # another job
        self.store.add("d", "muekwa-loop · Dec 30 06:28", base + 10800, 5.0, 50, source="discord")
        self.store.add("e", "", base + 14400, None, 4)                              # run still going: no title
        self.store.add("f", "muekwa-loop · Dec 30 07:28", base + 18000, None, 12)   # never finished
        runs, unfinished = self.load()
        self.assertEqual([run["title"] for run in runs],
                         ["muekwa-loop · Dec 30 03:28", "muekwa-loop · Dec 30 04:28"])
        self.assertEqual([run["iterations"] for run in runs], [65, 87])
        self.assertEqual(unfinished, 1)

    def test_a_title_that_is_exactly_the_job_name_matches(self) -> None:
        self.store.add("a", "muekwa-loop", 1_800_000_000.0, 1.0, 7)
        runs, _ = self.load()
        self.assertEqual(len(runs), 1)

    def test_rows_are_oldest_first_and_carry_the_run_numbers(self) -> None:
        base = 1_800_000_000.0
        self.store.add("late", "muekwa-loop · Dec 31 22:42", base + 86400, 22.1, 88, api_calls=66, messages=155,
                       output_tokens=46798)
        self.store.add("early", "muekwa-loop · Dec 30 03:28", base, 30.2, 65, api_calls=52, messages=118,
                       output_tokens=29932)
        runs, _ = self.load()
        self.assertEqual([run["title"] for run in runs],
                         ["muekwa-loop · Dec 30 03:28", "muekwa-loop · Dec 31 22:42"])
        first = runs[0]
        self.assertEqual(first["duration_seconds"], 1812.0)
        self.assertEqual((first["iterations"], first["api_calls"], first["messages"], first["output_tokens"]),
                         (65, 52, 118, 29932))
        self.assertEqual(first["model"], "deepseek-v4.1-flash")
        self.assertEqual(runs[1]["duration_seconds"], 1326.0)

    def test_the_store_is_opened_read_only(self) -> None:
        self.store.add("a", "muekwa-loop · Dec 30 03:28", 1_800_000_000.0, 10.0, 65)
        before = self.store.path.read_bytes()
        runs, _ = self.load()
        self.assertEqual(len(runs), 1)
        self.assertEqual(self.store.path.read_bytes(), before)
        with self.assertRaises(sqlite3.OperationalError):
            with contextlib.closing(loop_cost._connect_read_only(self.store.path)) as connection:
                connection.execute("DELETE FROM sessions")

    def test_a_missing_store_names_the_path(self) -> None:
        missing = self.folder / "nope.db"
        with self.assertRaises(FileNotFoundError) as caught:
            loop_cost.load_runs(missing)
        self.assertIn("nope.db", str(caught.exception))


def sample(iterations: list[int]) -> list[dict]:
    return [{"title": f"muekwa-loop · run {index}", "started_at": 1_800_000_000.0 + index,
             "ended_at": 1_800_000_060.0 + index, "duration_seconds": 60.0, "messages": 10,
             "iterations": value, "api_calls": 5, "input_tokens": 100, "cache_read_tokens": 1000,
             "output_tokens": 500, "model": "m"}
            for index, value in enumerate(iterations)]


class SummarizeTest(unittest.TestCase):
    def test_median_is_the_middle_run_for_an_odd_count_and_the_mean_of_two_for_an_even_count(self) -> None:
        self.assertEqual(loop_cost.summarize(sample([65, 87, 69, 76, 88]))["median_iterations_per_unit"], 76)
        self.assertEqual(loop_cost.summarize(sample([6, 16, 12, 88]))["median_iterations_per_unit"], 14)

    def test_cap_counts_runs_at_or_over_it_and_names_the_maximum(self) -> None:
        summary = loop_cost.summarize(sample([6, 99, 100, 120]), cap=100)
        self.assertEqual(summary["runs_at_or_over_cap"], 2)
        self.assertEqual(summary["max_iterations"], 120)
        self.assertEqual(loop_cost.summarize(sample([99]), cap=100)["runs_at_or_over_cap"], 0)

    def test_short_runs_are_under_twenty_iterations(self) -> None:
        summary = loop_cost.summarize(sample([6, 12, 16, 19, 20, 65]))
        self.assertEqual(summary["short_runs"], 4)

    def test_tokens_sums_and_medians_are_over_the_runs(self) -> None:
        runs = sample([65, 87, 69])
        runs[0]["output_tokens"], runs[1]["output_tokens"], runs[2]["output_tokens"] = 100, 400, 1000
        summary = loop_cost.summarize(runs)
        self.assertEqual(summary["median_output_tokens"], 400)
        self.assertEqual(summary["total_output_tokens"], 1500)

    def test_an_empty_run_list_has_no_median(self) -> None:
        self.assertIsNone(loop_cost.summarize([])["median_iterations_per_unit"])


class ReportTest(unittest.TestCase):
    def test_report_prints_the_rows_the_cap_flag_and_the_summary_lines(self) -> None:
        runs = sample([65, 100, 6])
        text = loop_cost.format_report(runs, loop_cost.summarize(runs, 100), 100, unfinished=1)
        self.assertIn("| Started (local) | Run | Minutes | Iterations | API calls | Messages | Output tokens | Flag |",
                      text)
        self.assertRegex(text, r"\| muekwa-loop · run 1 \| 1\.0 \| 100 \| 5 \| 10 \| 500 \| cap \|")
        self.assertRegex(text, r"\| muekwa-loop · run 0 \| 1\.0 \| 65 \| 5 \| 10 \| 500 \|  \|")
        self.assertIn("Runs: 3 completed `muekwa-loop` runs (1 unfinished excluded)", text)
        self.assertIn("median_iterations_per_unit: 65 ", text)
        self.assertIn("runs_at_or_over_cap: 1 of 3 (cap 100)", text)
        self.assertIn("short_runs_under_20_iterations: 1", text)
        self.assertIn("median_duration_seconds: 60", text)
        self.assertIn("total_output_tokens: 1500", text)

    def test_report_has_no_unfinished_note_when_every_run_finished(self) -> None:
        runs = sample([65])
        text = loop_cost.format_report(runs, loop_cost.summarize(runs), 100)
        self.assertIn("Runs: 1 completed `muekwa-loop` runs;", text)
        self.assertNotIn("unfinished", text)


class MainTest(StoreCase):
    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = loop_cost.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_json_prints_the_summary_and_the_runs(self) -> None:
        self.store.add("a", "muekwa-loop · Dec 30 03:28", 1_800_000_000.0, 10.0, 65)
        self.store.add("b", "muekwa-loop · Dec 30 04:28", 1_800_003_600.0, 20.0, 87)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["job"], "muekwa-loop")
        self.assertEqual(data["summary"]["median_iterations_per_unit"], 76)
        self.assertEqual([run["iterations"] for run in data["runs"]], [65, 87])

    def test_cap_option_changes_the_flag_and_the_count(self) -> None:
        self.store.add("a", "muekwa-loop · Dec 30 03:28", 1_800_000_000.0, 10.0, 65)
        code, out, _ = self.run_main(["--db", str(self.store.path), "--cap", "60"])
        self.assertEqual(code, 0)
        self.assertIn("runs_at_or_over_cap: 1 of 1 (cap 60)", out)
        self.assertIn("| 65 |", out.splitlines()[2])
        self.assertIn("| cap |", out.splitlines()[2])

    def test_a_missing_store_returns_2_with_a_message(self) -> None:
        code, out, err = self.run_main(["--db", str(self.folder / "none.db")])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("none.db", err)

    def test_a_store_with_no_runs_returns_1(self) -> None:
        code, _, err = self.run_main(["--db", str(self.store.path)])
        self.assertEqual(code, 1)
        self.assertIn("no completed `muekwa-loop` runs", err)


class RecordedPageTest(unittest.TestCase):
    """The page records the command, the rule and the 11 runs, so the baseline cannot quietly rot."""

    def setUp(self) -> None:
        self.text = DOC.read_text(encoding="utf-8")

    def test_page_names_the_command_the_test_and_the_cap(self) -> None:
        self.assertIn("python3 scripts/loop_cost.py", self.text)
        self.assertIn("scripts/tests/test_loop_cost.py", self.text)
        self.assertIn("median_iterations_per_unit", self.text)
        self.assertIn("cap 100", self.text)
        self.assertIn("read-only", self.text)

    def test_baseline_table_has_one_row_per_recorded_run(self) -> None:
        table = self.text.split(
            "| Started (local) | Run | Minutes | Iterations | API calls | Messages | Output tokens | Flag |", 1)[1]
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
        self.assertEqual(len(rows), 11)
        for when, title, minutes, iterations, api_calls, messages, tokens, flag in rows:
            self.assertRegex(when, r"^2026-12-(30|31) \d\d:\d\d$")
            self.assertRegex(title, r"^muekwa-loop · Dec (30|31) \d\d:\d\d$")
            for value in (minutes, iterations, api_calls, messages, tokens):
                self.assertRegex(value, r"^\d+(\.\d)?$")
            self.assertEqual(flag, "")
        self.assertIn("median_iterations_per_unit: 76 (mean 61.4, min 6, max 93)", self.text)
        self.assertIn("runs_at_or_over_cap: 0 of 11 (cap 100)", self.text)
        self.assertIn("short_runs_under_20_iterations: 3", self.text)

    def test_recorded_median_is_the_median_of_the_table_rows(self) -> None:
        import statistics
        table = self.text.split(
            "| Started (local) | Run | Minutes | Iterations | API calls | Messages | Output tokens | Flag |", 1)[1]
        iterations = []
        for line in table.splitlines():
            if not line.startswith("|"):
                if iterations:
                    break
                continue
            fields = [field.strip() for field in line.strip("|").split("|")]
            if len(fields) == 8 and fields[0].startswith("2026-12-"):
                iterations.append(int(fields[3]))
        self.assertEqual(len(iterations), 11)
        self.assertEqual(statistics.median(iterations), 76)


if __name__ == "__main__":
    unittest.main()
