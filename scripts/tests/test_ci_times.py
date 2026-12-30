"""Checks scripts/ci_times.py on fake GitHub answers (no network) and the recorded table in docs/rsi/CI_JOB_TIMES.md."""

from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "ci_times.py"
DOC = Path(__file__).resolve().parents[2] / "docs" / "rsi" / "CI_JOB_TIMES.md"


def load_script():
    spec = importlib.util.spec_from_file_location("ci_times", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ci_times = load_script()


def job(name: str, seconds: float | None, conclusion: str = "success") -> dict:
    """One API job object, starting at 2026-12-30T00:00:00Z and lasting `seconds`."""
    if seconds is None:
        return {"name": name, "conclusion": conclusion, "started_at": None, "completed_at": None}
    start = datetime(2026, 12, 30, tzinfo=timezone.utc)
    end = start + timedelta(seconds=seconds)
    return {"name": name, "conclusion": conclusion,
            "started_at": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "completed_at": end.strftime("%Y-%m-%dT%H:%M:%SZ")}


def run(*jobs: dict, run_id: int = 1, sha: str = "aaaaaaa", conclusion: str = "success") -> dict:
    return {"id": run_id, "head_sha": sha, "conclusion": conclusion, "created_at": "", "jobs": list(jobs)}


def rows_by_job(rows: list[dict]) -> dict[str, dict]:
    return {row["job"]: row for row in rows}


class JobSecondsTest(unittest.TestCase):
    def test_wall_time_is_completed_minus_started(self) -> None:
        self.assertEqual(ci_times.job_seconds(job("core", 281)), 281)
        self.assertEqual(ci_times.job_seconds(job("core", 95)), 95)

    def test_skipped_cancelled_and_untimestamped_jobs_are_not_timed(self) -> None:
        for state in ("skipped", "cancelled", "neutral", "stale"):
            self.assertIsNone(ci_times.job_seconds(job("overlay-macos", 100, state)), state)
        self.assertIsNone(ci_times.job_seconds({"name": "x", "conclusion": "success", "started_at": None,
                                               "completed_at": None}))

    def test_a_failed_job_that_ran_is_timed(self) -> None:
        self.assertEqual(ci_times.job_seconds(job("core", 279, "failure")), 279)


class SummarizeTest(unittest.TestCase):
    def test_median_uses_the_older_runs_only(self) -> None:
        runs = [run(job("core", 400), run_id=1), run(job("core", 100), run_id=2), run(job("core", 200), run_id=3),
                run(job("core", 300), run_id=4)]
        row = rows_by_job(ci_times.summarize(runs))["core"]
        self.assertEqual(row["median"], 200)          # median of 100, 200, 300 — not including 400
        self.assertEqual(row["runs"], 3)
        self.assertEqual(row["latest"], 400)
        self.assertEqual(row["change_percent"], 100)

    def test_even_number_of_samples_takes_the_mean_of_the_middle_two(self) -> None:
        runs = [run(job("x", 10), run_id=1), run(job("x", 10), run_id=2), run(job("x", 20), run_id=3),
                run(job("x", 30), run_id=4), run(job("x", 60), run_id=5)]
        self.assertEqual(rows_by_job(ci_times.summarize(runs))["x"]["median"], 25)

    def test_skipped_and_cancelled_jobs_leave_the_baseline_alone(self) -> None:
        runs = [run(job("mac", 100, "cancelled"), run_id=1), run(job("mac", 100), run_id=2),
                run(job("mac", 90, "success"), run_id=3), run(job("mac", 110, "skipped"), run_id=4)]
        row = rows_by_job(ci_times.summarize(runs))["mac"]
        self.assertEqual(row["median"], 95)
        self.assertEqual(row["runs"], 2)
        self.assertIsNone(row["latest"])
        self.assertIsNone(row["change_percent"])
        self.assertFalse(row["flagged"])

    def test_a_job_only_the_newest_run_has_is_new_and_not_flagged(self) -> None:
        runs = [run(job("core", 300), job("brand-new", 900), run_id=1), run(job("core", 300), run_id=2)]
        row = rows_by_job(ci_times.summarize(runs))["brand-new"]
        self.assertIsNone(row["median"])
        self.assertEqual(row["latest"], 900)
        self.assertEqual(row["runs"], 0)
        self.assertFalse(row["flagged"])

    def test_a_flag_needs_over_20_percent_and_at_least_30_seconds(self) -> None:
        flagged = rows_by_job(ci_times.summarize([run(job("core", 300), run_id=1), run(job("core", 100), run_id=2)]))
        self.assertTrue(flagged["core"]["flagged"])

    def test_exactly_20_percent_is_not_over_20_percent(self) -> None:
        rows = rows_by_job(ci_times.summarize([run(job("core", 120), run_id=1), run(job("core", 100), run_id=2)]))
        self.assertEqual(rows["core"]["change_percent"], 20)
        self.assertFalse(rows["core"]["flagged"])

    def test_a_big_percentage_on_a_tiny_job_is_not_flagged(self) -> None:
        rows = rows_by_job(ci_times.summarize([run(job("bridge", 5), run_id=1), run(job("bridge", 3), run_id=2)]))
        self.assertGreater(rows["bridge"]["change_percent"], 20)
        self.assertFalse(rows["bridge"]["flagged"])

    def test_a_small_percentage_with_a_big_gain_is_not_flagged(self) -> None:
        rows = rows_by_job(ci_times.summarize([run(job("linux-remote-start", 560), run_id=1),
                                               run(job("linux-remote-start", 470), run_id=2)]))
        self.assertGreaterEqual(rows["linux-remote-start"]["latest"] - rows["linux-remote-start"]["median"], 30)
        self.assertFalse(rows["linux-remote-start"]["flagged"])

    def test_the_thresholds_can_be_changed(self) -> None:
        runs = [run(job("core", 125), run_id=1), run(job("core", 100), run_id=2)]
        self.assertFalse(rows_by_job(ci_times.summarize(runs))["core"]["flagged"])
        self.assertTrue(rows_by_job(ci_times.summarize(runs, threshold=10, min_gain=10))["core"]["flagged"])

    def test_no_runs_give_no_rows(self) -> None:
        self.assertEqual(ci_times.summarize([]), [])

    def test_the_newest_run_alone_gives_new_rows_without_a_median(self) -> None:
        row = rows_by_job(ci_times.summarize([run(job("core", 281), run_id=1)]))["core"]
        self.assertIsNone(row["median"])
        self.assertFalse(row["flagged"])


class FetchRunsTest(unittest.TestCase):
    def test_keeps_only_the_named_workflow_on_the_branch_and_pages_the_jobs(self) -> None:
        asked: list[str] = []

        def get(path: str):
            asked.append(path)
            if path.startswith("/repos/o/r/actions/runs?"):
                self.assertIn("branch=main", path)
                self.assertIn("status=completed", path)
                return {"total_count": 3, "workflow_runs": [
                    {"id": 11, "name": "tests", "head_sha": "b" * 40, "conclusion": "failure"},
                    {"id": 12, "name": "release-check", "head_sha": "c" * 40, "conclusion": "success"},
                    {"id": 13, "name": "tests", "head_sha": "d" * 40, "conclusion": "success"},
                ]}
            if path.startswith("/repos/o/r/actions/runs/11/jobs"):
                self.assertIn("per_page=100", path)
                if path.endswith("&page=1"):
                    return {"total_count": 2, "jobs": [job("core", 200)]}
                if path.endswith("&page=2"):
                    return {"total_count": 2, "jobs": [job("overlay", 80)]}
            if path.startswith("/repos/o/r/actions/runs/13/jobs"):
                return {"total_count": 0, "jobs": []}
            self.fail(f"unexpected path {path}")

        runs = ci_times.fetch_runs(get, "o/r", "main", "tests", 10)
        self.assertEqual([r["id"] for r in runs], [11, 13])
        self.assertEqual([j["name"] for j in runs[0]["jobs"]], ["core", "overlay"])
        self.assertEqual(runs[0]["head_sha"], "b" * 40)
        self.assertEqual(runs[0]["conclusion"], "failure")
        self.assertTrue(any("/repos/o/r/actions/runs/11/jobs" in path and "page=2" in path for path in asked))

    def test_limit_cuts_the_window_after_the_workflow_filter(self) -> None:
        def get(path: str):
            if path.startswith("/repos/o/r/actions/runs?"):
                return {"total_count": 3, "workflow_runs": [
                    {"id": 1, "name": "tests", "head_sha": "a", "conclusion": "success"},
                    {"id": 2, "name": "Build installers", "head_sha": "b", "conclusion": "success"},
                    {"id": 3, "name": "tests", "head_sha": "c", "conclusion": "success"},
                ]}
            return {"total_count": 0, "jobs": []}

        self.assertEqual([r["id"] for r in ci_times.fetch_runs(get, "o/r", "main", "tests", 1)], [1])


class ReportTest(unittest.TestCase):
    def test_report_names_the_flag_the_median_and_the_change(self) -> None:
        runs = [run(job("core", 400), job("overlay", 100), run_id=1, sha="5edb0cb0000", conclusion="failure"),
                run(job("core", 200), job("overlay", 100), run_id=2)]
        text = ci_times.format_report(ci_times.summarize(runs), runs)
        self.assertIn("| Job | Median s | Runs | Latest s | Change | Flag |", text)
        self.assertIn("| core | 200 | 1 | 400 | +100% | flag |", text)
        self.assertIn("| overlay | 100 | 1 | 100 | +0.0% |  |", text)
        self.assertIn("Flagged: core 400 s vs 200 s median (+100%)", text)
        self.assertIn("newest 1 (5edb0cb, failure)", text)
        self.assertIn("median of the older 1", text)

    def test_report_says_none_when_nothing_is_flagged(self) -> None:
        runs = [run(job("core", 205), run_id=1), run(job("core", 200), run_id=2)]
        self.assertIn("Flagged: none", ci_times.format_report(ci_times.summarize(runs), runs))

    def test_report_marks_new_and_not_timed_jobs(self) -> None:
        runs = [run(job("core", 200), job("fresh", 50), job("mac", 100, "cancelled"), run_id=1),
                run(job("core", 200), job("mac", 100), run_id=2)]
        text = ci_times.format_report(ci_times.summarize(runs), runs)
        self.assertIn("| fresh | — | 0 | 50 | new |  |", text)
        self.assertIn("| mac | 100 | 1 | — | not timed |  |", text)


class RecordedTableTest(unittest.TestCase):
    """The page records the command, the rule and one row per job, so the baseline cannot quietly rot."""

    def setUp(self) -> None:
        self.text = DOC.read_text(encoding="utf-8")

    def test_page_names_the_command_and_the_rule(self) -> None:
        self.assertIn("python3 scripts/ci_times.py", self.text)
        self.assertIn("scripts/tests/test_ci_times.py", self.text)
        self.assertIn("over 20%", self.text)
        self.assertIn("30 s", self.text)

    def test_baseline_table_has_one_clean_row_per_job(self) -> None:
        table = self.text.split("| Job | Median s | Runs | Latest s | Change | Flag |", 1)[1]
        rows = []
        for line in table.splitlines():
            if not line.startswith("|"):
                if rows:
                    break
                continue
            fields = [field.strip() for field in line.strip("|").split("|")]
            if len(fields) != 6 or fields[0].startswith("---") or set(fields[0]) <= set("-: "):
                continue
            rows.append(fields)
        self.assertGreaterEqual(len(rows), 20)
        for name, median, runs, latest, change, flag in rows:
            self.assertTrue(name, "empty job name")
            self.assertRegex(median, r"^\d+$")
            self.assertRegex(runs, r"^[1-9]$")
            self.assertRegex(latest, r"^(—|\d+)$")
            self.assertIn(flag, ("", "flag"))
        flagged = [row[0] for row in rows if row[5] == "flag"]
        self.assertTrue(any(f"Flagged: {name}" in self.text for name in flagged) if flagged
                        else "Flagged: none" in self.text)

    def test_window_table_lists_the_newest_run_the_report_names(self) -> None:
        self.assertRegex(self.text, r"Window: 10 completed `tests` runs on main; newest \d{11}")
        self.assertRegex(self.text, r"\| 52767066157 \| `5edb0cb` \|")


if __name__ == "__main__":
    unittest.main()
