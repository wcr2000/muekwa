"""Checks scripts/ci_wait.py on a fake GitHub API and a fake clock (no network, no real sleep) and docs/rsi/CI_WAIT.md."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "rsi" / "CI_WAIT.md"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ci_wait as cw  # noqa: E402

SLUG = "wcr2000/muekwa"
SHA = "0123456789abcdef0123456789abcdef01234567"


def load_script():
    spec = importlib.util.spec_from_file_location("ci_wait_standalone", SCRIPTS / "ci_wait.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(name: str, conclusion: str = "success", status: str = "completed") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else None}


def checks_answer(runs: list[dict], total: int | None = None) -> dict:
    return {"total_count": len(runs) if total is None else total, "check_runs": runs}


class FakeApi:
    """A stand-in for GET(path): answers from a prefix table and remembers every path asked for."""

    def __init__(self, routes: dict[str, object]) -> None:
        self.routes = routes
        self.calls: list[str] = []

    def __call__(self, path: str):
        self.calls.append(path)
        for prefix, answer in self.routes.items():
            if path.startswith(prefix):
                return answer(path) if callable(answer) else answer
        raise KeyError(path)


class SequenceApi:
    """GET(path) that answers each call with the next item of a list (the last item repeats)."""

    def __init__(self, answers: list[object]) -> None:
        self.answers = answers
        self.calls = 0

    def __call__(self, path: str):
        answer = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeClock:
    """A clock whose sleep moves time forward and records each pause."""

    def __init__(self) -> None:
        self.t = 0.0
        self.slept: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


def checks_path(ref: str) -> str:
    return f"/repos/{SLUG}/commits/{ref}/check-runs"


class FetchCheckRunsTest(unittest.TestCase):
    def test_one_page_is_read_once(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core"), check("bridge")])})
        runs = cw.fetch_check_runs(api, SLUG, SHA)
        self.assertEqual([run["name"] for run in runs], ["core", "bridge"])
        self.assertEqual(len(api.calls), 1)
        self.assertIn("per_page=100", api.calls[0])

    def test_a_long_list_is_paged_until_total_count(self) -> None:
        first = [check(f"job-{index}") for index in range(100)]
        second = [check("job-100"), check("job-101")]

        def answer(path: str) -> dict:
            return checks_answer(second, total=102) if "page=2" in path else checks_answer(first, total=102)

        api = FakeApi({checks_path(SHA): answer})
        runs = cw.fetch_check_runs(api, SLUG, SHA)
        self.assertEqual(len(runs), 102)
        self.assertEqual(len(api.calls), 2)
        self.assertIn("page=2", api.calls[1])

    def test_a_short_page_ends_the_loop_even_when_total_count_is_wrong(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core")], total=50)})
        self.assertEqual(len(cw.fetch_check_runs(api, SLUG, SHA)), 1)
        self.assertEqual(len(api.calls), 1)

    def test_an_empty_answer_has_no_runs(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([])})
        self.assertEqual(cw.fetch_check_runs(api, SLUG, SHA), [])

    def test_a_non_dict_answer_is_no_runs(self) -> None:
        api = FakeApi({checks_path(SHA): ["not", "a", "dict"]})
        self.assertEqual(cw.fetch_check_runs(api, SLUG, SHA), [])


class SummarizeTest(unittest.TestCase):
    def test_no_check_runs_is_none_and_not_settled(self) -> None:
        result = cw.summarize([])
        self.assertEqual(result["state"], "none")
        self.assertFalse(result["settled"])
        self.assertEqual(result["total"], 0)

    def test_success_and_skipped_are_green_and_settle(self) -> None:
        result = cw.summarize([check("core"), check("docs", "skipped"), check("bridge")])
        self.assertEqual(result["state"], "green")
        self.assertTrue(result["settled"])
        self.assertEqual((result["total"], result["green"], result["running"]), (3, 3, 0))
        self.assertEqual(result["not_green"], [])

    def test_a_queued_or_in_progress_check_is_running_and_not_settled(self) -> None:
        result = cw.summarize([check("core", status="in_progress"), check("bridge", status="queued"),
                               check("docs", "skipped")])
        self.assertEqual(result["state"], "running")
        self.assertFalse(result["settled"])
        self.assertEqual(result["running"], 2)
        self.assertEqual(result["running_names"], ["core", "bridge"])
        self.assertEqual(result["green"], 1)

    def test_a_completed_failure_is_red_and_listed_with_its_conclusion(self) -> None:
        result = cw.summarize([check("core", "failure"), check("bridge", "cancelled"), check("pr-text")])
        self.assertEqual(result["state"], "red")
        self.assertTrue(result["settled"])
        self.assertEqual(result["not_green"], [{"name": "core", "conclusion": "failure"},
                                               {"name": "bridge", "conclusion": "cancelled"}])
        self.assertEqual(result["green"], 1)

    def test_a_failure_next_to_a_running_check_reads_red_and_settled(self) -> None:
        result = cw.summarize([check("core", "failure"), check("bridge", status="in_progress")])
        self.assertEqual(result["state"], "red")
        self.assertTrue(result["settled"])
        self.assertEqual(result["running"], 1)

    def test_a_neutral_or_timed_out_conclusion_is_not_green(self) -> None:
        result = cw.summarize([check("a", "neutral"), check("b", "timed_out"), check("c", "action_required")])
        self.assertEqual(result["state"], "red")
        self.assertEqual([item["name"] for item in result["not_green"]], ["a", "b", "c"])

    def test_the_repo_green_list_is_success_and_skipped(self) -> None:
        self.assertEqual(tuple(cw.GREEN), ("success", "skipped"))


class ResolveRefTest(unittest.TestCase):
    def test_a_full_sha_is_returned_as_is(self) -> None:
        self.assertEqual(cw.resolve_ref(Path("no-such-folder"), SHA), SHA)

    def test_head_resolves_to_the_commit_sha_of_this_checkout(self) -> None:
        expected = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
                                  text=True).stdout.strip()
        self.assertEqual(cw.resolve_ref(REPO, "HEAD"), expected)

    def test_a_short_sha_resolves_to_the_full_sha(self) -> None:
        full = cw.resolve_ref(REPO, "HEAD")
        self.assertEqual(cw.resolve_ref(REPO, full[:7]), full)

    def test_an_unknown_ref_is_returned_unchanged(self) -> None:
        self.assertEqual(cw.resolve_ref(REPO, "no-such-ref-xyz"), "no-such-ref-xyz")

    def test_a_folder_that_is_not_a_repo_returns_the_ref_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(cw.resolve_ref(Path(folder), "abc1234"), "abc1234")


class WaitForChecksTest(unittest.TestCase):
    def test_green_on_the_first_poll_does_not_sleep(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core"), check("bridge")])})
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, sleep=clock.sleep, now=clock.now)
        self.assertEqual(result["polls"], 1)
        self.assertEqual(result["state"], "green")
        self.assertTrue(result["settled"])
        self.assertFalse(result["timed_out"])
        self.assertEqual(clock.slept, [])
        self.assertEqual(len(api.calls), 1)

    def test_running_then_green_waits_one_interval(self) -> None:
        api = SequenceApi([checks_answer([check("core", status="in_progress")]),
                           checks_answer([check("core")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=600, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertEqual(result["polls"], 2)
        self.assertEqual(result["state"], "green")
        self.assertEqual(clock.slept, [30.0])
        self.assertEqual(result["elapsed_seconds"], 30.0)

    def test_a_red_settles_without_waiting(self) -> None:
        api = SequenceApi([checks_answer([check("core", "failure"), check("bridge", status="in_progress")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, sleep=clock.sleep, now=clock.now)
        self.assertEqual(result["state"], "red")
        self.assertTrue(result["settled"])
        self.assertEqual(result["polls"], 1)
        self.assertEqual(clock.slept, [])

    def test_running_past_the_timeout_stops_at_the_timeout(self) -> None:
        api = SequenceApi([checks_answer([check("core", status="in_progress")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=60, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertTrue(result["timed_out"])
        self.assertFalse(result["settled"])
        self.assertEqual(result["state"], "running")
        self.assertEqual(result["polls"], 3)
        self.assertEqual(clock.slept, [30.0, 30.0])
        self.assertEqual(result["elapsed_seconds"], 60.0)

    def test_no_check_runs_yet_keeps_polling_until_the_timeout(self) -> None:
        api = SequenceApi([checks_answer([])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=60, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertTrue(result["timed_out"])
        self.assertFalse(result["settled"])
        self.assertEqual(result["state"], "none")
        self.assertEqual(result["polls"], 3)

    def test_the_last_pause_is_cut_to_the_time_left(self) -> None:
        api = SequenceApi([checks_answer([check("core", status="in_progress")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=45, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertEqual(clock.slept, [30.0, 15.0])
        self.assertEqual(result["polls"], 3)
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["elapsed_seconds"], 45.0)

    def test_timeout_zero_looks_once(self) -> None:
        api = SequenceApi([checks_answer([check("core", status="in_progress")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=0, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertEqual(result["polls"], 1)
        self.assertEqual(clock.slept, [])
        self.assertTrue(result["timed_out"])

    def test_a_running_check_that_finishes_before_the_last_poll_settles_green(self) -> None:
        api = SequenceApi([checks_answer([check("core", status="queued")]),
                           checks_answer([check("core", status="in_progress")]),
                           checks_answer([check("core", "success")])])
        clock = FakeClock()
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=120, interval=30,
                                    sleep=clock.sleep, now=clock.now)
        self.assertEqual(result["polls"], 3)
        self.assertFalse(result["timed_out"])
        self.assertEqual(result["state"], "green")

    def test_an_api_error_propagates_to_the_caller(self) -> None:
        api = SequenceApi([RuntimeError("HTTP 502")])
        with self.assertRaises(RuntimeError):
            cw.wait_for_checks(api, SLUG, SHA, timeout=0, sleep=lambda seconds: None, now=lambda: 0.0)

    def test_the_result_carries_the_repo_and_ref(self) -> None:
        api = SequenceApi([checks_answer([check("core")])])
        result = cw.wait_for_checks(api, SLUG, SHA, timeout=0, sleep=lambda seconds: None, now=lambda: 0.0)
        self.assertEqual((result["repo"], result["ref"]), (SLUG, SHA))


class FormatResultTest(unittest.TestCase):
    def result(self, runs: list[dict], timed_out: bool = False, ref: str = SHA, polls: int = 1,
               elapsed: float = 0.0) -> dict:
        checks = cw.summarize(runs)
        return {"repo": SLUG, "ref": ref, "polls": polls, "elapsed_seconds": elapsed,
                "settled": checks["settled"], "timed_out": timed_out, "state": checks["state"],
                "checks": checks}

    def test_a_green_result_names_the_short_commit_and_the_count(self) -> None:
        text = cw.format_result(self.result([check("core"), check("docs", "skipped")], elapsed=42, polls=3))
        self.assertIn(f"ci wait — {SLUG} {SHA[:7]}", text)
        self.assertIn("checks: 2 of 2 green [green]", text)
        self.assertIn("waited 42 s, 3 poll(s): settled, green", text)

    def test_a_red_result_lists_the_not_green_names_and_conclusions(self) -> None:
        text = cw.format_result(self.result([check("core", "failure"), check("pr-text", "cancelled")]))
        self.assertIn("not green: core=failure, pr-text=cancelled", text)
        self.assertIn("[red]", text)
        self.assertIn("settled, not green", text)

    def test_a_running_result_lists_the_running_names(self) -> None:
        runs = [check("core", status="in_progress"), check("bridge", status="queued"), check("docs", "skipped")]
        text = cw.format_result(self.result(runs))
        self.assertIn("1 of 3 green", text)
        self.assertIn("2 running (core, bridge)", text)
        self.assertIn("[running]", text)

    def test_a_timeout_reads_still_running_at_the_timeout(self) -> None:
        runs = [check("core", status="in_progress")]
        text = cw.format_result(self.result(runs, timed_out=True, elapsed=540, polls=19))
        self.assertIn("waited 540 s, 19 poll(s): still running at the timeout", text)

    def test_no_check_runs_reads_none_at_the_timeout(self) -> None:
        text = cw.format_result(self.result([], timed_out=True, elapsed=540))
        self.assertIn("checks: 0 of 0 green [none]", text)
        self.assertIn("still none at the timeout", text)

    def test_a_short_ref_is_printed_as_given(self) -> None:
        text = cw.format_result(self.result([check("core")], ref="59b3ffe"))
        self.assertIn("ci wait — wcr2000/muekwa 59b3ffe", text)

    def test_more_than_six_running_checks_show_six_names(self) -> None:
        runs = [check(f"job-{index}", status="in_progress") for index in range(9)]
        text = cw.format_result(self.result(runs))
        self.assertIn("9 running (job-0, job-1, job-2, job-3, job-4, job-5)", text)
        self.assertNotIn("job-6", text)


class MainTest(unittest.TestCase):
    def run_main(self, argv: list[str], api: object = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        original = cw._github_call
        if api is not None:
            cw._github_call = lambda: api
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cw.main(argv)
        finally:
            cw._github_call = original
        return code, out.getvalue(), err.getvalue()

    def test_green_exits_zero_and_prints_the_summary(self) -> None:
        api = FakeApi({checks_path("HEAD"): checks_answer([check("core"), check("bridge")])})
        code, out, err = self.run_main(["HEAD", "--no-resolve", "--timeout", "0"], api)
        self.assertEqual(code, 0, err)
        self.assertIn("checks: 2 of 2 green [green]", out)
        self.assertIn("settled, green", out)

    def test_red_exits_one_with_the_names(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core", "failure"), check("bridge")])})
        code, out, _ = self.run_main([SHA, "--no-resolve", "--timeout", "0"], api)
        self.assertEqual(code, 1)
        self.assertIn("core=failure", out)

    def test_still_running_at_the_timeout_exits_three(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core", status="in_progress")])})
        code, out, _ = self.run_main([SHA, "--no-resolve", "--timeout", "0"], api)
        self.assertEqual(code, 3)
        self.assertIn("still running at the timeout", out)

    def test_no_check_runs_at_the_timeout_exits_three(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([])})
        code, out, _ = self.run_main([SHA, "--no-resolve", "--timeout", "0"], api)
        self.assertEqual(code, 3)
        self.assertIn("[none]", out)

    def test_json_prints_one_object_with_the_waited_facts(self) -> None:
        api = FakeApi({checks_path(SHA): checks_answer([check("core"), check("docs", "skipped")])})
        code, out, _ = self.run_main([SHA, "--no-resolve", "--timeout", "0", "--json"], api)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["repo"], SLUG)
        self.assertEqual(data["state"], "green")
        self.assertTrue(data["settled"])
        self.assertFalse(data["timed_out"])
        self.assertEqual(data["polls"], 1)
        self.assertEqual(data["checks"]["total"], 2)

    def test_the_ref_is_passed_to_the_api(self) -> None:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
                             text=True).stdout.strip()
        api = FakeApi({checks_path(sha): checks_answer([check("core")])})
        code, _, err = self.run_main([sha[:7], "--root", str(REPO), "--timeout", "0"], api)
        self.assertEqual(code, 0, err)
        self.assertTrue(api.calls[0].startswith(checks_path(sha)))

    def test_a_missing_github_helper_exits_two_and_prints_no_verdict(self) -> None:
        original = cw._github_call

        def broken():
            raise ImportError("no helper")

        cw._github_call = broken
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cw.main([SHA, "--no-resolve", "--timeout", "0"])
        finally:
            cw._github_call = original
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("GitHub not read: ImportError: no helper", err.getvalue())

    def test_a_check_runs_read_failure_exits_two(self) -> None:
        api = SequenceApi([RuntimeError("HTTP 502")])
        code, out, err = self.run_main([SHA, "--no-resolve", "--timeout", "0"], api)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("HTTP 502", err)

    def test_the_standalone_script_loads(self) -> None:
        module = load_script()
        self.assertTrue(callable(module.main))

    def test_the_defaults_stay_under_the_terminal_limit(self) -> None:
        self.assertEqual(cw.DEFAULT_TIMEOUT, 540.0)
        self.assertEqual(cw.DEFAULT_INTERVAL, 30.0)
        self.assertLess(cw.DEFAULT_TIMEOUT, 600)
        self.assertEqual((cw.EXIT_GREEN, cw.EXIT_RED, cw.EXIT_ERROR, cw.EXIT_TIMEOUT), (0, 1, 2, 3))


class RepoTreeTest(unittest.TestCase):
    def test_the_page_names_the_command_the_rules_and_the_baseline(self) -> None:
        self.assertTrue(DOC.is_file(), DOC)
        text = DOC.read_text(encoding="utf-8")
        for needle in ("python3 scripts/ci_wait.py", "median 4", "max 10", "--timeout", "--interval", "--json",
                       "exit code", "settled", "ci_wait"):
            self.assertIn(needle, text)

    def test_the_script_lives_in_the_scripts_folder(self) -> None:
        self.assertTrue((SCRIPTS / "ci_wait.py").is_file())


if __name__ == "__main__":
    unittest.main()
