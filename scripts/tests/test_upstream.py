"""The rename that turns an upstream release into MueKwa (upstream/rebrand.py)."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "upstream"))
import rebrand  # noqa: E402
import watch  # noqa: E402

# Files that name upstream on purpose: where the code comes from, and the tools that fetch it.
NAMES_UPSTREAM = {"README.md", "NOTICE", "UPSTREAM.md", "CITATION.cff", "scripts/adapted-code.json",
                  "scripts/tests/test_upstream.py"}


class Rename(unittest.TestCase):
    def test_every_form_of_the_name(self):
        for old, new in (
            ("openSkydive", "MueKwa"), ("OpenSkydiveScreenStream", "MueKwaScreenStream"),
            ("from openskydive_bridge.run import x", "from muekwa_bridge.run import x"),
            ("OPENSKYDIVE_API_KEY", "MUEKWA_API_KEY"), ("dev.thinkflowlab.openskydive.capture", "com.muekwa.desktop.capture"),
            ("Jiuwen CUA (com.openjiuwen.cua)", "MueKwa Helper (com.muekwa.helper)"),
            ("an openSkydive window", "a MueKwa window"),
            ("https://github.com/ThinkFlowLab/openSkydive/discussions/categories/q-a",
             "https://github.com/wcr2000/muekwa/discussions/categories/q-a"),
            ("https://github.com/ThinkFlowLab/openSkydive/releases/latest", "https://github.com/wcr2000/muekwa/releases/latest"),
        ):
            self.assertEqual(rebrand.rename(old), new)
            self.assertEqual(rebrand.rename(new), new)

    def test_upstream_issue_links_and_copyright_lines_stay(self):
        for line in ("[#341](https://github.com/ThinkFlowLab/openSkydive/pull/341)", "Copyright (c) 2026 openSkydive"):
            self.assertEqual(rebrand.rename(line), line)

    def test_a_prompt_can_be_read_under_the_old_name(self):
        for text in ("You run in an openSkydive window. OPENSKYDIVE_HOME, openskydive_bridge.", "a plain sentence"):
            self.assertEqual(rebrand.original(rebrand.rename(text)), text)

    def test_ours_is_dropped_and_the_licence_is_untouched(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("README.md", "LICENSE", "bridge/openskydive_bridge/run.py"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("openSkydive\n", encoding="utf-8")
            rebrand.convert(root)
            left = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
                    for path in root.rglob("*") if path.is_file()}
        self.assertEqual(left, {"LICENSE": "openSkydive\n", "bridge/muekwa_bridge/run.py": "MueKwa\n"})

    def test_the_old_name_is_nowhere_else(self):
        files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        found = []
        for name in filter(None, files.split("\0")):
            data = (ROOT / name).read_bytes() if (ROOT / name).is_file() else b"\0"
            if name in NAMES_UPSTREAM or name.startswith("upstream/") or b"\0" in data:
                continue
            for line in data.decode("utf-8", "replace").splitlines():
                if "openskydive" in rebrand.KEEP.sub("", line).lower():
                    found.append(f"{name}: {line.strip()[:120]}")
        self.assertEqual(found, [])


class Watch(unittest.TestCase):
    def test_a_title_from_upstream_mentions_nobody(self):
        self.assertEqual(watch.plain("Crash  for @mara, see #12"), "Crash for @\u200bmara, see #\u200b12")

    def test_versions_compare_as_numbers(self):
        self.assertGreater(watch.version("v0.3.10"), watch.version("v0.3.9"))


if __name__ == "__main__":
    unittest.main()
