"""scripts/contract_coverage.py: which contract entries have a CI test, on fake trees and on this repository."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import contract_coverage as cc  # noqa: E402

COLUMNS = ("| Test | Where | What it measures | macOS | Windows | Linux |\n"
           "|---|---|---|---|---|---|\n")
ROWS = (
    "| Blue-square click benchmark | [`qa/live/click_bench/`](../qa/live/click_bench/) | a | yes | yes | yes |\n"
    "| Local model desktop checks | [`qa/local-model/`](../qa/local-model/README.md) | a | yes | no | no |\n"
    "| Live tasks (calculator, form) | [`qa/live/`](../qa/live/README.md) | a | yes | no | no |\n"
    "| Spoken tasks | [`qa/live/spoken.py`](../qa/live/spoken.py) | a | not run yet | no | no |\n"
    "| Comparison demo | [`qa/demo/`](../qa/demo/README.md) | a | yes | yes | yes |\n"
    "| Tasks from user reports | [`qa/live/file_tasks.py`](../qa/live/file_tasks.py) | a | not run yet | yes | not run yet |\n"
    "| Replay bench | [`qa/replay/`](../qa/replay/README.md) | a | yes | not run yet | not run yet |\n"
)
PY_READER = ('import json\nfrom pathlib import Path\n'
             'FIXTURES = [json.loads(l) for l in (Path(__file__).parents[2] / "protocol" / "fixtures.jsonl")'
             '.read_text(encoding="utf-8").splitlines()]\n'
             'EVENTS = [f for f in FIXTURES if f["dir"] == "event"]\n'
             '@pytest.mark.parametrize("fixture", EVENTS, ids=lambda f: f["type"])\n'
             'def test_encodes_every_event_fixture_unchanged(fixture):\n    pass\n')
TS_READER = ('const fixtures = readFileSync("../protocol/fixtures.jsonl", "utf8");\n'
             'const events = fixtures.filter((f) => f.json.dir === "event");\n'
             'it.each(events)("parses the $json.type fixture", () => {});\n')
YML = "jobs:\n  demo-replay:\n    steps:\n      - run: node qa/demo/selftest.mjs\n"


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def make_tree(root: Path, *, fixtures=("heard", "done"), rows: str = ROWS, py_reader: str = PY_READER,
              ts_reader: str = TS_READER, yml: str = YML, spoken_test: str = "def test_spoken():\n    pass\n",
              replay_test: str = "def _load():\n    _load = 'bench'\n") -> None:
    lines = [json.dumps({"dir": "event", "type": name, "task": "t1"}) for name in fixtures]
    write(root, "protocol/fixtures.jsonl", "\n".join(lines) + "\n")
    write(root, "bridge/tests/test_protocol.py", py_reader)
    write(root, "tests/protocol.test.ts", ts_reader)
    write(root, "docs/benchmarks.md", "# Benchmarks\n\n" + COLUMNS + rows + "\nNot a row.\n")
    write(root, ".github/workflows/tests.yml", yml)
    write(root, "bridge/tests/test_spoken_benchmark.py", spoken_test)
    write(root, "bridge/tests/test_replay_bench.py", replay_test)
    write(root, "bridge/tests/test_file_tasks.py", "import file_tasks\n")
    write(root, "qa/live/spoken.py", "print('spoken')\n")
    write(root, "qa/live/file_tasks.py", "TASKS = {}\n")
    write(root, "qa/demo/selftest.mjs", "// selftest\n")
    write(root, "qa/replay/bench.py", "print('bench')\n")


class ContractCoverageTreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_clean_tree_has_no_problem_and_counts_its_reasons_as_uncovered(self):
        make_tree(self.root)
        result = cc.evaluate(self.root)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["total"], 9)
        self.assertEqual(result["covered"], 6)
        statuses = [entry["status"] for entry in result["entries"]]
        self.assertEqual(statuses.count("reason"), 3)

    def test_a_new_benchmark_row_without_a_test_or_reason_is_a_problem(self):
        make_tree(self.root, rows=ROWS + "| New bench | [`qa/new/`](../qa/new/README.md) | a | yes | no | no |\n")
        result = cc.evaluate(self.root)
        self.assertIn("benchmark 'New bench' has no CI test and no recorded reason", result["problems"][0])
        gap = [e for e in result["entries"] if e["name"] == "New bench"]
        self.assertEqual(gap[0]["status"], "gap")

    def test_a_mapped_benchmark_the_doc_no_longer_lists_is_a_problem(self):
        make_tree(self.root, rows=ROWS.replace(
            "| Replay bench | [`qa/replay/`](../qa/replay/README.md) | a | yes | not run yet | not run yet |\n", ""))
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("BENCHMARKS names 'Replay bench'" in p for p in problems), problems)

    def test_a_mapped_test_file_that_is_missing_is_a_problem(self):
        make_tree(self.root)
        (self.root / "bridge/tests/test_replay_bench.py").unlink()
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("test bridge/tests/test_replay_bench.py is missing" in p for p in problems), problems)

    def test_a_mapped_test_that_no_longer_mentions_the_harness_is_a_problem(self):
        make_tree(self.root, replay_test="def test_something_else():\n    pass\n")
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("no longer mentions bench" in p for p in problems), problems)

    def test_a_mapped_benchmark_pointing_outside_the_test_directories_is_a_problem(self):
        make_tree(self.root)
        with mock.patch.dict(cc.BENCHMARKS, {"Replay bench": {"test": "qa/replay/bench.py", "harness": "qa/replay/bench.py"}}):
            problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("is not under a test directory CI runs" in p for p in problems), problems)

    def test_a_reader_that_stops_looping_over_every_fixture_leaves_the_events_uncovered(self):
        broken_ts = 'const fixtures = readFileSync("../protocol/fixtures.jsonl", "utf8");\n'
        make_tree(self.root, ts_reader=broken_ts)
        result = cc.evaluate(self.root)
        self.assertTrue(any("tests/protocol.test.ts no longer runs every fixture" in p for p in result["problems"]))
        events = [e for e in result["entries"] if e["kind"] == "event"]
        self.assertEqual(events[0]["status"], "covered")
        self.assertEqual(events[0]["evidence"], "bridge/tests/test_protocol.py")

        broken_py = PY_READER.replace('parametrize("fixture", EVENTS', "parametrize(FIXTURES")
        make_tree(self.root, py_reader=broken_py, ts_reader=broken_ts)
        result = cc.evaluate(self.root)
        events = [e for e in result["entries"] if e["kind"] == "event"]
        self.assertTrue(all(e["status"] == "gap" for e in events))
        self.assertTrue(any("event type 'heard' has no test that runs in CI" in p for p in result["problems"]))

    def test_a_reader_that_no_longer_reads_the_fixtures_is_a_problem(self):
        make_tree(self.root, ts_reader=TS_READER.replace("fixtures.jsonl", "events.json"))
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("tests/protocol.test.ts no longer reads protocol/fixtures.jsonl" in p for p in problems))

    def test_a_ci_command_tests_yml_no_longer_runs_is_a_problem(self):
        make_tree(self.root, yml="jobs:\n  demo-replay:\n    steps:\n      - run: node qa/demo/selftest.mjs --other\n")
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("tests.yml no longer runs 'node qa/demo/selftest.mjs'" in p for p in problems), problems)

    def test_a_benchmark_entry_with_no_slot_at_all_is_a_problem(self):
        make_tree(self.root)
        with mock.patch.dict(cc.BENCHMARKS, {"Replay bench": {"harness": "qa/replay/bench.py"}}):
            problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("entry has no test, ci_command or reason" in p for p in problems), problems)

    def test_no_event_fixture_at_all_is_a_problem(self):
        make_tree(self.root, fixtures=())
        problems = cc.evaluate(self.root)["problems"]
        self.assertTrue(any("holds no event type" in p for p in problems), problems)

    def test_the_report_names_the_metric(self):
        make_tree(self.root)
        report = cc.format_report(cc.evaluate(self.root))
        self.assertIn("contract_entries_with_a_ci_test: 6 of 9", report)
        self.assertNotIn("problem:", report)


class ContractCoverageRepositoryTest(unittest.TestCase):
    def test_this_repository_has_no_uncovered_contract_entry(self):
        result = cc.evaluate(ROOT)
        self.assertEqual(result["problems"], [])
        reasons = [e for e in result["entries"] if e["status"] == "reason"]
        self.assertEqual(result["covered"] + len(reasons), result["total"])
        self.assertTrue(all(e["evidence"] for e in reasons))

    def test_every_fixture_event_type_and_benchmark_row_is_an_entry(self):
        fixtures = [json.loads(line) for line in
                    (ROOT / "protocol" / "fixtures.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        types = {f["type"] for f in fixtures if f["dir"] == "event"}
        rows = cc.benchmark_rows(ROOT)
        self.assertEqual(len(rows), 7)
        self.assertEqual([name for name, _ in rows], list(cc.BENCHMARKS))
        result = cc.evaluate(ROOT)
        self.assertEqual(result["total"], len(types) + len(rows))

    def test_the_benchmarks_doc_is_where_the_reasons_are_read_from(self):
        doc = (ROOT / "docs" / "rsi" / "RSI_BENCHMARKS.md").read_text(encoding="utf-8")
        self.assertIn("contract_entries_with_a_ci_test", doc)
        self.assertIn("scripts/contract_coverage.py", doc)


if __name__ == "__main__":
    unittest.main()
