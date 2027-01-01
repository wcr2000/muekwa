"""Runs scripts/rsi_metrics.py on a small tracked tree and on fake GitHub answers; no network."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "rsi_metrics.py"


def load_script():
    spec = importlib.util.spec_from_file_location("rsi_metrics", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rsi_metrics = load_script()

# Rows of the RSI_BENCHMARKS.md baseline table that this script does not print: the hand-counted baseline,
# ci_median_seconds (scripts/ci_times.py, recorded in docs/rsi/CI_JOB_TIMES.md), contract_entries_with_a_ci_test
# (scripts/contract_coverage.py), the loop's own targets (scripts/loop_cost.py, scripts/loop_steps.py).
NOT_COMPUTED = {"manual_steps_per_evaluate", "ci_median_seconds", "median_iterations_per_unit",
                "contract_entries_with_a_ci_test", "orientation_iterations_per_working_run",
                "iterations_before_first_edit"}
REPOSITORY = "wcr2000/muekwa"


def fake_api(answers: list[tuple[str, object]]):
    def get(path: str):
        for prefix, answer in answers:
            if path.startswith(prefix):
                return answer
        raise AssertionError(f"unexpected path {path}")
    return get


class LocalMetricsTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        self.write("src/app.ts", "a\nb\nc\n")
        self.write("src/part.ts", "x\ny")                    # no newline at the end: 1 line, like wc -l
        self.write("src-tauri/src/lib.rs", "#[test]\nfn a() {}\n#[test]\nfn b() {}\n")
        self.write("src-tauri/build.rs", "fn main() {}\n")
        self.write("bridge/muekwa_bridge/x.py", "def f():\n    pass\n")
        self.write("bridge/tests/test_x.py", "import unittest\n\nclass T(unittest.TestCase):\n"
                                             "    def test_a(self):\n        pass\n"
                                             "    def test_b(self):\n        pass\n")
        self.write("tests/overlay.test.ts", "it('one', () => {});\ntest('two', () => {});\n"
                                            "  test.each([1])('three', () => {});\nit.each([2])('four', () => {});\n"
                                            "const x = 'it(';\n")
        self.write("tests/helper.ts", "export const a = 1;\n")
        self.write("docs/guide.md", "# guide\n")
        self.write("docs/sub/notes.md", "# notes\n")
        self.write("docs/benchmarks.md", "# Benchmarks\n\n"
                                         "| Test | Where | What it measures | macOS | Windows | Linux |\n"
                                         "|---|---|---|---|---|---|\n"
                                         "| A | `qa/a/` | x | yes | not run yet | no |\n"
                                         "| B | `qa/b/` | y | yes | yes | yes |\n\n"
                                         "| Other | table |\n|---|---|\n| z | not run yet |\n")
        self.write("protocol/fixtures.jsonl", '{"event":"a"}\n{"event":"b"}\n')
        self.commit()
        self.write("untracked.ts", "not\ntracked\nat\nall\n")   # never added: must not count
        self.write("bridge/tests/test_untracked.py", "def test_untracked():\n    pass\n")

    def git(self, *arguments: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        return subprocess.check_output(["git", *identity, *arguments], cwd=self.root, text=True).strip()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self) -> None:
        self.git("add", "--", ".")
        self.git("commit", "-q", "-m", "fixture")

    def test_local_metrics_count_only_tracked_files(self) -> None:
        self.assertEqual(rsi_metrics.local_metrics(self.root), {
            "ts_loc": 10,                 # 3 + 1 + 5 + 1
            "rs_loc": 5,
            "py_loc": 9,
            "vitest_files": 1,
            "vitest_cases": 4,            # the line that only holds the string "it(" is not a case
            "pytest_files": 1,
            "pytest_cases": 2,
            "rust_test_fns": 2,
            "tracked_files": 12,
            "docs_md": 3,                 # guide.md, sub/notes.md, benchmarks.md
            "protocol_fixture_lines": 2,
            "benchmark_rows_filled": '2 rows, 1 "not run yet" cells',
        })

    def test_a_file_without_a_final_newline_counts_its_newlines_like_wc(self) -> None:
        self.assertEqual(rsi_metrics.line_count(self.root, ["src/part.ts"]), 1)
        wc = subprocess.check_output(["wc", "-l", "src/part.ts"], cwd=self.root, text=True).split()[0]
        self.assertEqual(int(wc), 1)


class GitHubMetricsTest(unittest.TestCase):
    def test_counts_skip_pull_requests_and_drafts(self) -> None:
        get = fake_api([
            (f"/repos/{REPOSITORY}/issues?state=open", [
                {"number": 1}, {"number": 2}, {"number": 3, "pull_request": {"url": "x"}}]),
            (f"/repos/{REPOSITORY}/pulls?state=open", [{"number": 3}]),
            (f"/repos/{REPOSITORY}/releases", [{"draft": False, "tag_name": "v1"}, {"draft": True, "tag_name": "v2"}]),
            (f"/repos/{REPOSITORY}/commits/main/check-runs", {"total_count": 5, "check_runs": [
                {"name": "core", "conclusion": "success"},
                {"name": "docs-tests", "conclusion": "skipped"},
                {"name": "bridge", "conclusion": "success"},
                {"name": "bridge-macos", "conclusion": "cancelled"},
                {"name": "overlay-macos", "conclusion": "cancelled"},
            ]}),
        ])
        self.assertEqual(rsi_metrics.github_metrics(get), {
            "open_issues": 2,
            "open_prs": 1,
            "releases_published": "1 (and 1 draft)",
            "main_head_jobs_green": "3 of 5 (not green: bridge-macos=cancelled, overlay-macos=cancelled)",
        })

    def test_no_release_and_no_draft_is_a_plain_count(self) -> None:
        get = fake_api([
            (f"/repos/{REPOSITORY}/issues?state=open", []),
            (f"/repos/{REPOSITORY}/pulls?state=open", []),
            (f"/repos/{REPOSITORY}/releases", []),
            (f"/repos/{REPOSITORY}/commits/main/check-runs", {"total_count": 1, "check_runs": [
                {"name": "core", "conclusion": "success"}]}),
        ])
        self.assertEqual(rsi_metrics.github_metrics(get), {
            "open_issues": 0, "open_prs": 0, "releases_published": 0, "main_head_jobs_green": "1 of 1"})

    def test_a_running_job_is_named_with_its_status(self) -> None:
        get = fake_api([
            (f"/repos/{REPOSITORY}/issues?state=open", []),
            (f"/repos/{REPOSITORY}/pulls?state=open", []),
            (f"/repos/{REPOSITORY}/releases", []),
            (f"/repos/{REPOSITORY}/commits/main/check-runs", {"total_count": 2, "check_runs": [
                {"name": "core", "conclusion": "success"},
                {"name": "core-windows", "conclusion": None, "status": "in_progress"}]}),
        ])
        self.assertEqual(rsi_metrics.github_metrics(get)["main_head_jobs_green"],
                         "1 of 2 (not green: core-windows=in_progress)")

    def test_more_than_one_page_is_read(self) -> None:
        first = [{"number": number} for number in range(100)]
        get = fake_api([
            (f"/repos/{REPOSITORY}/issues?state=open&per_page=100&page=1", first),
            (f"/repos/{REPOSITORY}/issues?state=open&per_page=100&page=2", [{"number": 100}, {"number": 101}]),
            (f"/repos/{REPOSITORY}/pulls?state=open", []),
            (f"/repos/{REPOSITORY}/releases", []),
            (f"/repos/{REPOSITORY}/commits/main/check-runs", {"total_count": 0, "check_runs": []}),
        ])
        self.assertEqual(rsi_metrics.github_metrics(get)["open_issues"], 102)
        self.assertEqual(rsi_metrics.github_metrics(get)["main_head_jobs_green"], "0 of 0")


class BlockTest(unittest.TestCase):
    def test_the_block_lists_the_metrics_in_order_with_a_note_for_missing_github_numbers(self) -> None:
        local = {name: 1 for name in rsi_metrics.METRICS}
        block = rsi_metrics.format_block("abc1234", "main", 0, local, None, "GitHub metrics not measured: offline")
        self.assertIn("commit abc1234 on main, clean", block)
        self.assertIn("| `ts_loc` | 1 |", block)
        self.assertIn("GitHub metrics not measured: offline", block)
        self.assertNotIn("open_issues", block)
        dirty = rsi_metrics.format_block("abc1234", "feat/x", 2, local, {}, "")
        self.assertIn("commit abc1234 on feat/x, 2 changed paths", dirty)

    def test_the_script_prints_every_metric_of_the_benchmark_table(self) -> None:
        table = (SCRIPT.parents[1] / "docs" / "rsi" / "RSI_BENCHMARKS.md").read_text(encoding="utf-8")
        baseline = table.split("## Baseline", 1)[1].split("## Reproduce", 1)[0]
        named = set(re.findall(r"^\| `([a-z_]+)` \|", baseline, re.M))
        self.assertEqual(named - NOT_COMPUTED, set(rsi_metrics.METRICS) | set(rsi_metrics.GITHUB_METRICS))

    def test_offline_run_in_this_repository_prints_the_local_rows_only(self) -> None:
        printed = subprocess.run([sys.executable, str(SCRIPT), "--offline"], cwd=SCRIPT.parents[1],
                                 capture_output=True, text=True, check=True).stdout
        for name in rsi_metrics.METRICS:
            self.assertIn(f"| `{name}` |", printed)
        self.assertRegex(printed, r"\| `ts_loc` \| \d+ \|")
        self.assertNotIn("`open_issues`", printed)
