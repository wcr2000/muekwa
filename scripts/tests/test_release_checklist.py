"""Checks docs/release-checklist.md against the three release workflows it describes; no network.

The checklist is what a maintainer reads before publishing a release. These tests fail when a workflow starts
reading a new secret, variable or environment that the checklist does not name, or when the checklist is no longer
linked from the guides index, so the two cannot drift apart.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKLIST = ROOT / "docs" / "release-checklist.md"
GUIDES = ROOT / "docs" / "README.md"
WORKFLOWS = (
    ROOT / ".github" / "workflows" / "build.yml",
    ROOT / ".github" / "workflows" / "release-check.yml",
    ROOT / ".github" / "workflows" / "release-installed.yml",
)


def checklist_text() -> str:
    return CHECKLIST.read_text(encoding="utf-8")


class ReleaseChecklistTest(unittest.TestCase):
    def test_the_checklist_exists(self):
        self.assertTrue(CHECKLIST.is_file(), f"{CHECKLIST} is missing")

    def test_every_secret_and_variable_the_workflows_read_is_named(self):
        used = set()
        for workflow in WORKFLOWS:
            used.update(re.findall(r"(?:secrets|vars)\.([A-Z0-9_]+)", workflow.read_text(encoding="utf-8")))
        self.assertGreater(len(used), 0, "no secret or variable found in the release workflows")
        text = checklist_text()
        for name in sorted(used):
            self.assertIn(name, text, f"{name} is read by a release workflow but not named in the checklist")

    def test_every_environment_the_workflows_use_is_named(self):
        used = set()
        for workflow in WORKFLOWS:
            used.update(re.findall(r"^\s+environment:\s*(\S+)\s*$", workflow.read_text(encoding="utf-8"), re.M))
        self.assertEqual(used, {"release", "release-check"})
        text = checklist_text()
        for name in sorted(used):
            self.assertRegex(text, rf"Environment `{re.escape(name)}`", f"{name} is not named in the checklist")

    def test_every_release_workflow_is_named(self):
        text = checklist_text()
        for workflow in WORKFLOWS:
            self.assertIn(workflow.name, text, f"{workflow.name} is not named in the checklist")

    def test_the_first_published_release_is_recorded(self):
        text = checklist_text()
        for fact in ("v0.3.6", "2026-12-29T10:51:42Z", "releases/latest/download/", "404", "release not found"):
            self.assertIn(fact, text, f"the first-release record lost {fact!r}")

    def test_the_guides_index_links_it(self):
        self.assertIn("release-checklist.md", GUIDES.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
