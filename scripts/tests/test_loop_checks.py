"""Checks scripts/loop_checks.py on fake runners and tiny temporary trees (no network) and docs/rsi/LOOP_CHECKS.md."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "rsi" / "LOOP_CHECKS.md"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import loop_checks as lc  # noqa: E402

OK_OUTPUT = ".......\n----------------------------------------------------------------------\nRan 7 tests in 0.699s\n\nOK\n"
SKIP_OUTPUT = "Ran 46 tests in 0.137s\n\nOK (skipped=45)\n"
FAIL_OUTPUT = ("F..E\n======================================================================\nFAIL: test_one (test_x.Case)\n"
               "----------------------------------------------------------------------\nAssertionError: 1 != 2\n\n"
               "Ran 33 tests in 0.301s\n\nFAILED (failures=1, errors=2)\n")


def completed(code: int = 0, stdout: str = "", stderr: str = "") -> SimpleNamespace:
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


class FakeRunner:
    """Stands in for subprocess.run: answers each call with the next item and remembers the arguments."""

    def __init__(self, answers: list[object]) -> None:
        self.answers = list(answers)
        self.calls: list[dict] = []

    def __call__(self, argv, **kwargs):
        self.calls.append({"argv": list(argv), **kwargs})
        answer = self.answers[min(len(self.calls) - 1, len(self.answers) - 1)]
        if isinstance(answer, Exception):
            raise answer
        return answer


class TestForScriptTest(unittest.TestCase):
    def test_a_script_maps_to_its_test_file(self) -> None:
        self.assertEqual(lc.test_for_script("scripts/loop_checks.py"), "scripts/tests/test_loop_checks.py")

    def test_a_dashed_script_name_becomes_underscores(self) -> None:
        self.assertEqual(lc.test_for_script("scripts/run-times.py"), "scripts/tests/test_run_times.py")

    def test_a_test_file_maps_to_nothing(self) -> None:
        self.assertIsNone(lc.test_for_script("scripts/tests/test_loop_checks.py"))

    def test_a_path_outside_scripts_maps_to_nothing(self) -> None:
        self.assertIsNone(lc.test_for_script("upstream/sync.py"))

    def test_a_non_python_file_maps_to_nothing(self) -> None:
        self.assertIsNone(lc.test_for_script("scripts/build-dmg.sh"))


class SelectTestsTest(unittest.TestCase):
    def test_a_changed_test_file_is_picked(self) -> None:
        self.assertEqual(lc.select_tests(["scripts/tests/test_ci_wait.py"]),
                         ["scripts/tests/test_ci_wait.py", "scripts/tests/test_upstream.py"])

    def test_a_changed_script_pulls_its_existing_test(self) -> None:
        picked = lc.select_tests(["scripts/loop_steps.py"], exists=lambda path: path.endswith("test_loop_steps.py"))
        self.assertIn("scripts/tests/test_loop_steps.py", picked)

    def test_a_changed_script_without_a_test_file_adds_nothing(self) -> None:
        self.assertEqual(lc.select_tests(["scripts/new_thing.py"], exists=lambda path: False),
                         ["scripts/tests/test_upstream.py"])

    def test_test_upstream_is_always_there(self) -> None:
        self.assertEqual(lc.select_tests([]), ["scripts/tests/test_upstream.py"])

    def test_a_docs_change_adds_no_test_but_upstream(self) -> None:
        self.assertEqual(lc.select_tests(["docs/rsi/LOOP_CHECKS.md", "README.md"]),
                         ["scripts/tests/test_upstream.py"])

    def test_a_change_in_both_a_script_and_its_test_is_listed_once(self) -> None:
        changed = ["scripts/loop_checks.py", "scripts/tests/test_loop_checks.py"]
        self.assertEqual(lc.select_tests(changed, exists=lambda path: True),
                         ["scripts/tests/test_loop_checks.py", "scripts/tests/test_upstream.py"])

    def test_the_result_is_sorted(self) -> None:
        changed = ["scripts/zeta.py", "scripts/tests/test_alpha.py", "scripts/alpha.py"]
        self.assertEqual(lc.select_tests(changed, exists=lambda path: True),
                         ["scripts/tests/test_alpha.py", "scripts/tests/test_upstream.py", "scripts/tests/test_zeta.py"])


class ChangedPathsTest(unittest.TestCase):
    def test_a_folder_that_is_not_a_checkout_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(lc.changed_paths(Path(folder)))

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_a_modified_file_and_an_untracked_file_are_both_listed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            git = ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], cwd=root, check=True)
            (root / "scripts").mkdir()
            (root / "scripts" / "a.py").write_text("one\n", encoding="utf-8")
            (root / "README.md").write_text("hi\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], cwd=root, check=True)
            subprocess.run([*git, "commit", "-q", "-m", "one"], cwd=root, check=True)
            (root / "scripts" / "a.py").write_text("two\n", encoding="utf-8")
            (root / "scripts" / "b.py").write_text("new\n", encoding="utf-8")
            changed = lc.changed_paths(root, base="HEAD")
        self.assertEqual(changed, ["scripts/a.py", "scripts/b.py"])

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_an_unknown_base_falls_back_to_head(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            git = ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], cwd=root, check=True)
            (root / "a.txt").write_text("one\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], cwd=root, check=True)
            subprocess.run([*git, "commit", "-q", "-m", "one"], cwd=root, check=True)
            (root / "a.txt").write_text("two\n", encoding="utf-8")
            changed = lc.changed_paths(root, base="origin/no-such-branch")
        self.assertEqual(changed, ["a.txt"])


class BuildChecksTest(unittest.TestCase):
    def test_one_check_per_test_file_with_its_name(self) -> None:
        checks = lc.build_checks(REPO, tests=["scripts/tests/test_ci_wait.py", "scripts/tests/test_upstream.py"])
        self.assertEqual([check["name"] for check in checks], ["test_ci_wait.py", "test_upstream.py"])
        self.assertEqual(checks[0]["argv"], [sys.executable, "-m", "unittest", "scripts/tests/test_ci_wait.py"])

    def test_all_runs_the_discovery_as_one_check(self) -> None:
        checks = lc.build_checks(REPO, all_tests=True)
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]["name"], "scripts/tests (discover)")
        self.assertEqual(checks[0]["argv"], [sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests"])

    def test_only_accepts_bare_names_and_paths(self) -> None:
        checks = lc.build_checks(REPO, only=["test_ci_wait.py", "scripts/tests/test_loop_steps.py"])
        self.assertEqual([check["name"] for check in checks], ["test_ci_wait.py", "test_loop_steps.py"])
        self.assertEqual(checks[1]["argv"][-1], "scripts/tests/test_loop_steps.py")

    def test_the_pr_event_check_comes_last(self) -> None:
        checks = lc.build_checks(REPO, tests=["scripts/tests/test_upstream.py"], pr_event="C:/tmp/event.json")
        self.assertEqual([check["name"] for check in checks], ["test_upstream.py", "pr-text"])
        self.assertEqual(checks[1]["argv"], [sys.executable, "scripts/check_pr_text.py", "C:/tmp/event.json"])

    def test_no_pr_event_means_no_pr_check(self) -> None:
        checks = lc.build_checks(REPO, tests=["scripts/tests/test_upstream.py"])
        self.assertNotIn("pr-text", [check["name"] for check in checks])


class SummarizeTest(unittest.TestCase):
    def check(self, name: str = "test_x.py") -> dict:
        return {"name": name, "argv": ["python3", "-m", "unittest"]}

    def test_ok_output_passes_with_its_test_count(self) -> None:
        result = lc.summarize(self.check(), 0, OK_OUTPUT, 0.75)
        self.assertTrue(result["passed"])
        self.assertEqual(result["tests"], 7)
        self.assertEqual(result["detail"], "7 tests in 0.7 s")
        self.assertEqual(result["tail"], [])

    def test_skipped_tests_are_named_in_the_detail(self) -> None:
        result = lc.summarize(self.check(), 0, SKIP_OUTPUT, 0.2)
        self.assertTrue(result["passed"])
        self.assertEqual(result["skipped"], 45)
        self.assertEqual(result["detail"], "46 tests (45 skipped) in 0.1 s")

    def test_failed_output_keeps_the_counts_and_the_tail(self) -> None:
        result = lc.summarize(self.check(), 1, FAIL_OUTPUT, 0.3)
        self.assertFalse(result["passed"])
        self.assertEqual(result["tests"], 33)
        self.assertEqual((result["failures"], result["errors"]), (1, 2))
        self.assertIn("33 tests, 1 failures, 2 errors", result["detail"])
        self.assertEqual(result["tail"][-1], "FAILED (failures=1, errors=2)")
        self.assertTrue(any("AssertionError" in line for line in result["tail"]))

    def test_a_zero_exit_without_a_unittest_summary_is_not_a_pass(self) -> None:
        result = lc.summarize(self.check(), 0, "usage: unittest [-h]\n", 0.1)
        self.assertFalse(result["passed"])

    def test_a_timeout_is_a_failure_with_its_own_detail(self) -> None:
        result = lc.summarize(self.check(), None, "partial\ntimed out after 240 s", 240.0, timed_out=True)
        self.assertFalse(result["passed"])
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["detail"], "")

    def test_pr_text_ok_reads_template_followed(self) -> None:
        result = lc.summarize(self.check("pr-text"), 0, f"{lc.TEMPLATE_OK}\n", 0.1)
        self.assertTrue(result["passed"])
        self.assertEqual(result["detail"], "template followed")

    def test_pr_text_problems_fail_and_keep_the_tail(self) -> None:
        output = "1. Section \"Why\" is missing. Keep every heading of the template.\n"
        result = lc.summarize(self.check("pr-text"), 1, output, 0.1)
        self.assertFalse(result["passed"])
        self.assertEqual(result["tail"], [output.strip()])

    def test_the_tail_keeps_only_the_last_lines(self) -> None:
        output = "\n".join(f"line {index}" for index in range(30)) + "\n"
        result = lc.summarize(self.check(), 1, output, 0.1)
        self.assertEqual(len(result["tail"]), lc.TAIL_LINES)
        self.assertEqual(result["tail"][-1], "line 29")

    def test_blank_lines_are_dropped_from_the_tail(self) -> None:
        result = lc.summarize(self.check(), 1, "FAILED\n\n\n", 0.1)
        self.assertEqual(result["tail"], ["FAILED"])


class RunCheckTest(unittest.TestCase):
    def check(self, name: str = "test_x.py") -> dict:
        return {"name": name, "argv": ["python3", "-m", "unittest", "scripts/tests/test_x.py"]}

    def test_the_runner_gets_the_argv_the_root_and_the_timeout(self) -> None:
        runner = FakeRunner([completed(0, "", OK_OUTPUT)])
        result = lc.run_check(self.check(), REPO, timeout=12.0, runner=runner)
        self.assertTrue(result["passed"])
        self.assertEqual(runner.calls[0]["argv"], self.check()["argv"])
        self.assertEqual(runner.calls[0]["cwd"], REPO)
        self.assertEqual(runner.calls[0]["timeout"], 12.0)
        self.assertTrue(runner.calls[0]["capture_output"])

    def test_stdout_and_stderr_are_read_together(self) -> None:
        runner = FakeRunner([completed(1, "out line\n", "FAIL_OUTPUT\n\nRan 33 tests in 0.301s\n\nFAILED (failures=1)\n")])
        result = lc.run_check(self.check(), REPO, runner=runner)
        self.assertFalse(result["passed"])
        self.assertEqual(result["tests"], 33)
        self.assertIn("out line", result["tail"])

    def test_a_timeout_is_reported_as_a_timed_out_check(self) -> None:
        runner = FakeRunner([subprocess.TimeoutExpired("python", 5.0, output="partial\n")])
        result = lc.run_check(self.check(), REPO, timeout=5.0, runner=runner)
        self.assertFalse(result["passed"])
        self.assertTrue(result["timed_out"])
        self.assertIsNone(result["exit_code"])
        self.assertIn("timed out after 5 s", " ".join(result["tail"]))

    def test_a_missing_python_is_a_failed_check_not_a_crash(self) -> None:
        runner = FakeRunner([OSError("no such file")])
        result = lc.run_check(self.check(), REPO, runner=runner)
        self.assertFalse(result["passed"])
        self.assertEqual(result["exit_code"], None)
        self.assertIn("OSError", " ".join(result["tail"]))

    def test_the_seconds_are_measured(self) -> None:
        runner = FakeRunner([completed(0, "", OK_OUTPUT)])
        result = lc.run_check(self.check(), REPO, runner=runner)
        self.assertGreaterEqual(result["seconds"], 0.0)


class RunChecksTest(unittest.TestCase):
    def test_the_passed_count_and_the_total(self) -> None:
        checks = [{"name": "a.py", "argv": ["a"]}, {"name": "b.py", "argv": ["b"]}, {"name": "c.py", "argv": ["c"]}]
        runner = FakeRunner([completed(0, "", OK_OUTPUT), completed(1, "", FAIL_OUTPUT), completed(0, "", SKIP_OUTPUT)])
        report = lc.run_checks(checks, REPO, runner=runner)
        self.assertEqual((report["passed"], report["total"]), (2, 3))
        self.assertEqual([result["name"] for result in report["checks"]], ["a.py", "b.py", "c.py"])
        self.assertEqual(len(runner.calls), 3)

    def test_no_checks_is_zero_of_zero(self) -> None:
        report = lc.run_checks([], REPO, runner=FakeRunner([]))
        self.assertEqual((report["passed"], report["total"]), (0, 0))


class FormatReportTest(unittest.TestCase):
    def report(self, results: list[dict]) -> dict:
        return {"root": "C:/work/muekwa", "checks": results, "passed": sum(r["passed"] for r in results),
                "total": len(results), "seconds": 1.4}

    def result(self, name: str, passed: bool, detail: str = "", tail: list[str] | None = None) -> dict:
        return {"name": name, "argv": [], "passed": passed, "exit_code": 0 if passed else 1, "tests": None,
                "skipped": None, "failures": 0, "errors": 0, "seconds": 0.3, "timed_out": False,
                "detail": detail, "tail": tail or []}

    def test_one_line_per_check_and_the_summary(self) -> None:
        text = lc.format_report(self.report([self.result("test_a.py", True, "7 tests in 0.7 s")]))
        self.assertEqual(text.splitlines()[1], "  test_a.py: ok — 7 tests in 0.7 s")
        self.assertEqual(text.splitlines()[-1], "checks: 1 of 1 passed in 1.4 s")

    def test_a_failed_check_prints_its_tail_indented(self) -> None:
        text = lc.format_report(self.report([self.result("test_a.py", False, "33 tests", ["FAIL: test_one", "FAILED (failures=1)"])]))
        lines = text.splitlines()
        self.assertEqual(lines[1], "  test_a.py: FAILED — 33 tests")
        self.assertEqual(lines[2], "    FAIL: test_one")
        self.assertEqual(lines[3], "    FAILED (failures=1)")
        self.assertEqual(lines[-1], "checks: 0 of 1 passed in 1.4 s")

    def test_a_check_without_a_detail_says_its_exit_code(self) -> None:
        text = lc.format_report(self.report([self.result("test_a.py", False, "")]))
        self.assertIn("test_a.py: FAILED — exit 1", text)

    def test_a_timed_out_check_says_so(self) -> None:
        result = self.result("test_a.py", False, "")
        result["timed_out"] = True
        result["seconds"] = 240.0
        text = lc.format_report(self.report([result]))
        self.assertIn("test_a.py: FAILED — timed out after 240 s", text)

    def test_the_header_names_the_root(self) -> None:
        self.assertIn("C:/work/muekwa", lc.format_report(self.report([])).splitlines()[0])


class MainTest(unittest.TestCase):
    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lc.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_list_prints_the_checks_and_runs_nothing(self) -> None:
        with mock.patch.object(lc, "run_checks") as runner:
            code, out, _ = self.run_main(["--root", str(REPO), "--only", "test_upstream.py", "--list"])
        self.assertEqual(code, 0)
        runner.assert_not_called()
        self.assertIn("-m unittest scripts/tests/test_upstream.py", out)

    def test_a_missing_only_file_exits_two_and_names_it(self) -> None:
        code, _, err = self.run_main(["--root", str(REPO), "--only", "test_no_such_file.py"])
        self.assertEqual(code, lc.EXIT_NOTHING)
        self.assertIn("test_no_such_file.py", err)

    def test_a_folder_that_is_not_a_checkout_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            code, _, err = self.run_main(["--root", folder])
        self.assertEqual(code, lc.EXIT_NOTHING)
        self.assertIn("not a git checkout", err)

    def test_only_runs_the_file_and_a_passing_file_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts" / "tests").mkdir(parents=True)
            (root / "scripts" / "tests" / "test_ok.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertTrue(True)\n"
                "if __name__ == '__main__':\n    unittest.main()\n", encoding="utf-8")
            code, out, _ = self.run_main(["--root", folder, "--only", "test_ok.py"])
        self.assertEqual(code, lc.EXIT_OK)
        self.assertIn("test_ok.py: ok — 1 tests in", out)
        self.assertIn("checks: 1 of 1 passed in", out)

    def test_a_failing_file_exits_one_and_prints_the_failure_lines(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts" / "tests").mkdir(parents=True)
            (root / "scripts" / "tests" / "test_bad.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertEqual(1, 2)\n"
                "if __name__ == '__main__':\n    unittest.main()\n", encoding="utf-8")
            code, out, _ = self.run_main(["--root", folder, "--only", "test_bad.py"])
        self.assertEqual(code, lc.EXIT_FAILED)
        self.assertIn("test_bad.py: FAILED — 1 tests, 1 failures, 0 errors", out)
        self.assertIn("AssertionError: 1 != 2", out)
        self.assertIn("checks: 0 of 1 passed in", out)

    def test_json_prints_one_object(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts" / "tests").mkdir(parents=True)
            (root / "scripts" / "tests" / "test_ok.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_one(self):\n        pass\n"
                "if __name__ == '__main__':\n    unittest.main()\n", encoding="utf-8")
            code, out, _ = self.run_main(["--root", folder, "--only", "test_ok.py", "--json"])
        self.assertEqual(code, lc.EXIT_OK)
        report = json.loads(out)
        self.assertEqual((report["passed"], report["total"]), (1, 1))
        self.assertEqual(report["checks"][0]["name"], "test_ok.py")
        self.assertTrue(report["checks"][0]["passed"])

    def test_pr_event_runs_check_pr_text_and_reports_a_followed_template(self) -> None:
        template = (REPO / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        event = {"pull_request": {"title": "[Feat] Add sample tests", "body": self.filled_body(template)}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            code, out, _ = self.run_main(["--root", str(REPO), "--only", "test_upstream.py", "--pr-event", str(path)])
        self.assertEqual(code, lc.EXIT_OK)
        self.assertIn("pr-text: ok — template followed", out)

    def test_a_pr_event_with_a_bad_title_fails_the_pr_text_check(self) -> None:
        template = (REPO / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        event = {"pull_request": {"title": "add sample tests", "body": self.filled_body(template)}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            code, out, _ = self.run_main(["--root", str(REPO), "--only", "test_upstream.py", "--pr-event", str(path)])
        self.assertEqual(code, lc.EXIT_FAILED)
        self.assertIn("pr-text: FAILED", out)
        self.assertIn("Title: start with [Fix]", out)

    @staticmethod
    def filled_body(template: str) -> str:
        """A description that keeps every heading and fills each with one own line."""
        lines = []
        for line in template.splitlines():
            if line.startswith("## "):
                lines.append(line)
                lines.append("")
                lines.append("- something the author wrote")
            elif line.startswith("- AI tools used:"):
                lines.append("- AI tools used: none")
            elif line.startswith("- Tried on:") or line.startswith("- Not checked:"):
                lines.append(line.split("<!--")[0].strip())
        return "\n".join(lines) + "\n"


class ScriptShapeTest(unittest.TestCase):
    def test_the_script_lives_in_the_scripts_folder(self) -> None:
        self.assertTrue((SCRIPTS / "loop_checks.py").is_file())

    def test_the_script_loads_on_its_own_path(self) -> None:
        spec = importlib.util.spec_from_file_location("loop_checks_standalone", SCRIPTS / "loop_checks.py")
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.DEFAULT_BASE, "origin/main")
        self.assertLessEqual(module.DEFAULT_TIMEOUT, 600)

    def test_the_repository_has_the_test_upstream_file_the_script_adds(self) -> None:
        self.assertTrue((REPO / lc.UPSTREAM_TEST).is_file())
        self.assertTrue((REPO / lc.PR_TEXT_SCRIPT).is_file())


class RecordedPageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.text = DOC.read_text(encoding="utf-8")

    def test_the_page_exists(self) -> None:
        self.assertTrue(DOC.is_file())

    def test_the_page_names_the_command_the_rules_and_the_baseline(self) -> None:
        for needle in ("scripts/loop_checks.py", "checks: N of M passed", "test_upstream.py", "check_pr_text.py",
                      "--pr-event", "--all", "--only", "verify"):
            self.assertIn(needle, self.text)

    def test_the_page_records_the_numbers_it_replaces(self) -> None:
        self.assertIn("median 10.5", self.text)
        self.assertIn("13 of 14", self.text)


if __name__ == "__main__":
    unittest.main()
