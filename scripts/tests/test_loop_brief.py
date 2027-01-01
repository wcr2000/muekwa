"""Checks scripts/loop_brief.py on fake trees and fake GitHub answers (no network) and the page docs/rsi/LOOP_BRIEF.md."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "rsi" / "LOOP_BRIEF.md"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import loop_brief as lb  # noqa: E402

SLUG = "wcr2000/muekwa"


def load_script():
    spec = importlib.util.spec_from_file_location("loop_brief_standalone", SCRIPTS / "loop_brief.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(name: str, conclusion: str = "success", status: str = "completed") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else None}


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


def checks_answer(runs: list[dict], total: int | None = None) -> dict:
    return {"total_count": len(runs) if total is None else total, "check_runs": runs}


class ReadJsonlTest(unittest.TestCase):
    def test_reads_rows_and_skips_blank_and_bad_lines(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queue.jsonl"
            path.write_text('{"key":"a"}\n\nnot json\n{"key":"b"}\n', encoding="utf-8")
            rows, note = lb.read_jsonl(path)
            self.assertEqual([row["key"] for row in rows], ["a", "b"])
            self.assertIn("1 unreadable", note)

    def test_a_missing_file_is_empty_with_a_note_and_no_error(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rows, note = lb.read_jsonl(Path(folder) / "triage.jsonl")
            self.assertEqual(rows, [])
            self.assertEqual(note, "triage.jsonl not found")


class QueueKeysTest(unittest.TestCase):
    TODAY = date(2027, 1, 1)

    def queue(self, *keys: tuple[str, str]) -> list[dict]:
        return [{"key": key, "kind": kind, "title": f"title {key}", "url": f"https://example.test/{key}"}
                for key, kind in keys]

    def test_a_key_not_in_the_ledger_is_unprocessed(self) -> None:
        result = lb.queue_keys(self.queue(("issue-1158", "bug")), [], self.TODAY)
        self.assertEqual([entry["key"] for entry in result["unprocessed"]], ["issue-1158"])
        self.assertEqual(result["unprocessed"][0]["kind"], "bug")
        self.assertEqual(result["settled"], 0)

    def test_a_key_with_any_verdict_other_than_deferred_is_settled(self) -> None:
        ledger = [{"date": "2026-12-31", "key": "k1", "verdict": "fixed-label"},
                  {"date": "2027-01-01", "key": "k2", "verdict": "sync-pr"},
                  {"date": "2027-01-01", "key": "k3", "verdict": "already-handled"}]
        result = lb.queue_keys(self.queue(("k1", "fixed"), ("k2", "release"), ("k3", "bug")), ledger, self.TODAY)
        self.assertEqual(result["unprocessed"], [])
        self.assertEqual(result["settled"], 3)

    def test_a_deferred_key_is_listed_but_not_unprocessed(self) -> None:
        ledger = [{"date": "2027-01-01", "key": "k1", "verdict": "deferred"}]
        result = lb.queue_keys(self.queue(("k1", "bug"), ("k2", "bug")), ledger, self.TODAY)
        self.assertEqual([entry["key"] for entry in result["deferred"]], ["k1"])
        self.assertEqual([entry["key"] for entry in result["unprocessed"]], ["k2"])

    def test_a_key_seen_twice_in_the_queue_counts_once(self) -> None:
        result = lb.queue_keys(self.queue(("k1", "bug"), ("k1", "bug")), [], self.TODAY)
        self.assertEqual(result["queue_keys"], 1)
        self.assertEqual(len(result["unprocessed"]), 1)

    def test_only_issue_verdicts_inside_seven_days_count(self) -> None:
        ledger = [{"date": "2027-01-01", "key": "today", "verdict": "issue"},
                  {"date": "2026-12-26", "key": "six-days-ago", "verdict": "issue"},
                  {"date": "2026-12-25", "key": "seven-days-ago", "verdict": "issue"},
                  {"date": "2026-12-31", "key": "sync", "verdict": "sync-pr"},
                  {"date": "not-a-date", "key": "odd", "verdict": "issue"}]
        result = lb.queue_keys(self.queue(), ledger, self.TODAY)
        self.assertEqual(result["issue_verdicts_last_7_days"], 2)
        self.assertTrue(result["issue_cap_reached"])

    def test_under_the_cap_reads_not_reached(self) -> None:
        ledger = [{"date": "2027-01-01", "key": "today", "verdict": "issue"}]
        result = lb.queue_keys(self.queue(), ledger, self.TODAY)
        self.assertEqual(result["issue_cap_per_week"], 2)
        self.assertFalse(result["issue_cap_reached"])


class RsiStateTest(unittest.TestCase):
    TEXT = "\n".join([
        "# RSI state",
        "## Iteration status",
        "",
        "| | |",
        "|---|---|",
        "| Current iteration | RSI-011 — B12 |",
        "| Next iteration | B13 |",
        "",
        "## Other table",
        "| Current iteration | not this one |",
    ])

    def test_reads_the_iteration_status_rows(self) -> None:
        rows = lb.rsi_state(self.TEXT)
        self.assertEqual(rows["Current iteration"], "RSI-011 — B12")
        self.assertEqual(rows["Next iteration"], "B13")
        self.assertEqual(len(rows), 2)

    def test_a_file_without_the_table_gives_no_rows(self) -> None:
        self.assertEqual(lb.rsi_state("# RSI state\n\ntext only\n"), {})


class ChecksTest(unittest.TestCase):
    def test_success_and_skipped_are_green(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/commits/abc/check-runs": checks_answer(
            [check("core"), check("overlay", "skipped"), check("core-windows")])})
        result = lb._checks(api, SLUG, "abc")
        self.assertEqual(result["state"], "green")
        self.assertEqual(result["green"], 3)
        self.assertEqual(result["not_green"], [])

    def test_a_failed_check_puts_the_state_red_and_is_named(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/commits/abc/check-runs": checks_answer(
            [check("core"), check("core-windows", "failure")])})
        result = lb._checks(api, SLUG, "abc")
        self.assertEqual(result["state"], "red")
        self.assertEqual(result["not_green"], [{"name": "core-windows", "state": "failure"}])

    def test_a_running_check_is_counted_apart_from_one_that_finished_not_green(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/commits/abc/check-runs": checks_answer(
            [check("core"), check("overlay-macos", status="in_progress")])})
        result = lb._checks(api, SLUG, "abc")
        self.assertEqual(result["state"], "running")
        self.assertEqual(result["running"], 1)
        self.assertEqual(result["running_names"], ["overlay-macos"])
        self.assertEqual(result["not_green"], [])

    def test_no_checks_reads_none(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/commits/abc/check-runs": checks_answer([])})
        self.assertEqual(lb._checks(api, SLUG, "abc")["state"], "none")

    def test_a_long_list_is_read_over_more_than_one_page(self) -> None:
        first = [check(f"job-{n}") for n in range(100)]
        second = [check("job-100", "failure")]

        def answer(path: str) -> dict:
            return checks_answer(first, total=101) if path.endswith("page=1") else checks_answer(second, total=101)

        api = FakeApi({f"/repos/{SLUG}/commits/abc/check-runs": answer})
        result = lb._checks(api, SLUG, "abc")
        self.assertEqual(result["total"], 101)
        self.assertEqual(result["state"], "red")

    def test_a_full_head_sha_is_shortened_for_the_line(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/commits/{'a' * 40}/check-runs": checks_answer([check("core")])})
        self.assertEqual(lb._checks(api, SLUG, "a" * 40)["ref"], "a" * 7)


class OpenPrsTest(unittest.TestCase):
    def test_lists_open_prs_with_mergeable_state_and_checks_on_the_head(self) -> None:
        sha = "b" * 40
        api = FakeApi({
            f"/repos/{SLUG}/pulls?state=open": [{"number": 22, "title": "Sync v0.4.0", "draft": False,
                                                 "head": {"ref": "sync/v0.4.0", "sha": sha},
                                                 "updated_at": "2027-01-01T04:23:20Z"}],
            f"/repos/{SLUG}/pulls/22": {"number": 22, "mergeable": True, "mergeable_state": "unstable",
                                        "head": {"sha": sha}},
            f"/repos/{SLUG}/commits/{sha}/check-runs": checks_answer([check("core", "failure")]),
        })
        pulls = lb.open_prs(api, SLUG)
        self.assertEqual(len(pulls), 1)
        self.assertEqual(pulls[0]["mergeable_state"], "unstable")
        self.assertFalse(pulls[0]["draft"])
        self.assertEqual(pulls[0]["head_ref"], "sync/v0.4.0")
        self.assertEqual(pulls[0]["checks"]["state"], "red")
        self.assertIn(f"/repos/{SLUG}/commits/{sha}/check-runs?per_page=100&page=1", api.calls)

    def test_a_draft_is_marked_draft(self) -> None:
        api = FakeApi({
            f"/repos/{SLUG}/pulls?state=open": [{"number": 5, "title": "WIP", "draft": True,
                                                 "head": {"ref": "wip", "sha": "c" * 40}}],
            f"/repos/{SLUG}/pulls/5": {"number": 5, "mergeable": None, "mergeable_state": "draft"},
            f"/repos/{SLUG}/commits/{'c' * 40}/check-runs": checks_answer([]),
        })
        pull = lb.open_prs(api, SLUG)[0]
        self.assertTrue(pull["draft"])
        self.assertEqual(pull["mergeable_state"], "draft")

    def test_no_open_prs_gives_an_empty_list(self) -> None:
        api = FakeApi({f"/repos/{SLUG}/pulls?state=open": []})
        self.assertEqual(lb.open_prs(api, SLUG), [])


def fake_repo(folder: Path) -> Path:
    """A throwaway tree shaped like the repository: the state file, and a git folder is not needed for offline."""
    state = folder / "docs" / "rsi" / "RSI_STATE.md"
    state.parent.mkdir(parents=True)
    state.write_text("\n".join(["# RSI state", "## Iteration status", "| | |", "|---|---|",
                                "| Current iteration | RSI-011 — B12 |", "| Next iteration | B13 |"]),
                     encoding="utf-8")
    return folder


def fake_cache(folder: Path) -> Path:
    cache = folder / "cache"
    cache.mkdir()
    (cache / "queue.jsonl").write_text(
        '{"key": "issue-1158", "kind": "bug", "title": "Bar says continue", "url": "https://example.test/1158"}\n'
        '{"key": "fixed-1093", "kind": "fixed", "title": "Panes block", "our_url": "https://example.test/11"}\n',
        encoding="utf-8")
    (cache / "triage.jsonl").write_text(
        '{"date": "2026-12-31", "key": "fixed-1093", "verdict": "fixed-label"}\n',
        encoding="utf-8")
    return cache


class FormatBriefTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeApi({
            f"/repos/{SLUG}/pulls?state=open": [{"number": 14, "title": "CI on docs", "draft": False,
                                                 "head": {"ref": "ci/docs", "sha": "d" * 40}}],
            f"/repos/{SLUG}/pulls/14": {"number": 14, "mergeable": False, "mergeable_state": "dirty"},
            f"/repos/{SLUG}/commits/{'d' * 40}/check-runs": checks_answer(
                [check("core"), check("overlay", "skipped"), check("bridge", "failure")]),
            f"/repos/{SLUG}/commits/main/check-runs": checks_answer([check("core"), check("bridge")]),
        })

    def test_the_lines_name_every_section(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = fake_repo(Path(folder))
            cache = fake_cache(Path(folder))
            brief = lb.build_brief(root, cache, get=self.api, today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
        self.assertIn("loop brief", text)
        self.assertIn("fetch skipped", text)
        self.assertIn("queue: 1 unprocessed of 2 keys, 0 deferred, 1 settled", text)
        self.assertIn("issue verdicts last 7 days 0 of 2", text)
        self.assertIn("unprocessed: issue-1158 [bug] Bar says continue — https://example.test/1158", text)
        self.assertIn("rsi state: Current iteration: RSI-011 — B12", text)
        self.assertIn("open pull requests: 1", text)
        self.assertIn("#14 CI on docs — ci/docs ready, mergeable_state dirty", text)
        self.assertIn("checks ddddddd: 2 of 3 green, not green: bridge=failure [red]", text)
        self.assertIn("main: 2 of 2 green [green]", text)

    def test_a_running_check_is_named_on_the_line(self) -> None:
        api = FakeApi({
            f"/repos/{SLUG}/pulls?state=open": [],
            f"/repos/{SLUG}/commits/main/check-runs": checks_answer([check("core"), check("bridge", status="queued")]),
        })
        with tempfile.TemporaryDirectory() as folder:
            brief = lb.build_brief(fake_repo(Path(folder)), fake_cache(Path(folder)), get=api,
                                   today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
        self.assertIn("main: 1 of 2 green, 1 running (bridge) [running]", text)

    def test_offline_says_github_was_not_read_and_makes_no_call(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            brief = lb.build_brief(fake_repo(Path(folder)), fake_cache(Path(folder)), get=None,
                                   today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
            self.assertIsNone(brief["github"])
        self.assertIn("github: not read (--offline)", text)

    def test_the_cap_reached_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = fake_repo(Path(folder))
            cache = fake_cache(Path(folder))
            (cache / "triage.jsonl").write_text(
                '{"date": "2027-01-01", "key": "a", "verdict": "issue"}\n'
                '{"date": "2026-12-30", "key": "b", "verdict": "issue"}\n', encoding="utf-8")
            brief = lb.build_brief(root, cache, get=None, today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
        self.assertIn("issue verdicts last 7 days 2 of 2 (cap reached)", text)

    def test_a_missing_state_file_is_named_not_faked(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "empty"
            root.mkdir()
            brief = lb.build_brief(root, fake_cache(Path(folder)), get=None, today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
        self.assertIn("rsi state: not read (docs/rsi/RSI_STATE.md not found)", text)

    def test_missing_queue_and_ledger_files_are_noted(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = fake_repo(Path(folder))
            empty_cache = Path(folder) / "cache"
            empty_cache.mkdir()
            brief = lb.build_brief(root, empty_cache, get=None, today=date(2027, 1, 1), fetch=False)
            text = lb.format_brief(brief)
        self.assertIn("queue.jsonl not found", text)
        self.assertIn("triage.jsonl not found", text)
        self.assertIn("queue: 0 unprocessed of 0 keys", text)


class MainTest(unittest.TestCase):
    def run_main(self, argv: list[str]) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lb.main(argv)
        self.assertEqual(code, 0)
        return out.getvalue()

    def test_offline_json_is_one_object_with_a_null_github(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = fake_repo(Path(folder))
            cache = fake_cache(Path(folder))
            text = self.run_main(["--root", str(root), "--cache-dir", str(cache), "--offline",
                                  "--today", "2027-01-01", "--json"])
        data = json.loads(text)
        self.assertIsNone(data["github"])
        self.assertEqual(data["queue"]["unprocessed"][0]["key"], "issue-1158")
        self.assertEqual(data["rsi_state"]["Current iteration"], "RSI-011 — B12")
        self.assertNotIn("session", json.dumps(data))

    def test_online_from_a_fake_api_prints_the_prs_and_the_main_head(self) -> None:
        api = FakeApi({
            f"/repos/{SLUG}/pulls?state=open": [],
            f"/repos/{SLUG}/commits/main/check-runs": checks_answer([check("core")]),
        })
        original = lb._github_call
        lb._github_call = lambda: api
        try:
            with tempfile.TemporaryDirectory() as folder:
                root = fake_repo(Path(folder))
                cache = fake_cache(Path(folder))
                text = self.run_main(["--root", str(root), "--cache-dir", str(cache), "--no-fetch",
                                      "--today", "2027-01-01"])
        finally:
            lb._github_call = original
        self.assertIn("open pull requests: 0", text)
        self.assertIn("main: 1 of 1 green [green]", text)
        self.assertIn("unprocessed: issue-1158", text)

    def test_a_github_helper_failure_still_prints_the_local_half(self) -> None:
        original = lb._github_call

        def broken():
            raise ImportError("no helper")

        lb._github_call = broken
        try:
            with tempfile.TemporaryDirectory() as folder:
                root = fake_repo(Path(folder))
                cache = fake_cache(Path(folder))
                text = self.run_main(["--root", str(root), "--cache-dir", str(cache), "--no-fetch",
                                      "--today", "2027-01-01"])
        finally:
            lb._github_call = original
        self.assertIn("unprocessed: issue-1158", text)
        self.assertIn("GitHub not read: ImportError: no helper", text)

    def test_the_standalone_script_loads(self) -> None:
        module = load_script()
        self.assertTrue(callable(module.main))


class RepoTreeTest(unittest.TestCase):
    def test_the_state_file_of_this_checkout_has_the_rows_the_brief_prints(self) -> None:
        text = (REPO / "docs" / "rsi" / "RSI_STATE.md").read_text(encoding="utf-8")
        rows = lb.rsi_state(text)
        for name in lb.STATE_ROWS:
            self.assertIn(name, rows)

    def test_the_page_names_the_command_the_metrics_and_the_recorded_rows(self) -> None:
        self.assertTrue(DOC.is_file(), DOC)
        text = DOC.read_text(encoding="utf-8")
        for needle in ("python3 scripts/loop_brief.py", "orientation_iterations_per_working_run",
                       "iterations_before_first_edit", "median 23", "median 27",
                       "queue.jsonl", "triage.jsonl", "RSI_STATE.md", "--offline", "--json"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
