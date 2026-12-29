"""Turns a checkout of openSkydive into MueKwa: names, addresses and file names.

Usage: python3 upstream/rebrand.py <folder>

The same input always gives the same output, so upstream releases can be converted and merged again and again
(upstream/sync.py). Never rename by hand: add the rule here, or the next release brings the old name back.

What stays as it is, on purpose:
- LICENSE, the licence texts and every copyright line (Apache-2.0, section 4);
- links to upstream's numbered issues, pull requests, runs and commits, which do not exist in our repository.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = "wcr2000/muekwa"
APP_ID = "com.muekwa.desktop"
UPSTREAM = "ThinkFlowLab/openSkydive"

# Ours, written by hand: upstream's version is dropped before the merge, so it can never replace ours.
# A name that ends in "/" is a folder.
OWNED = (
    "README.md", "README.zh-CN.md", "CITATION.cff", "NOTICE", "UPSTREAM.md", ".github/CODEOWNERS",
    "assets/", "brand/", "public/brand/", "public/mascot/", "src-tauri/icons/",
    "src-tauri/update-key.pub", "upstream/",
)
# Legal texts, copied byte for byte.
VERBATIM = ("LICENSE", "scripts/license-texts/")

KEEP = re.compile(rf"(?:https://github\.com/)?{UPSTREAM}/"
                  r"(?:(?:issues|pull|actions/runs|discussions)/\d+|commit/[0-9a-f]{7,})")
RULES: tuple[tuple[re.Pattern[str], str], ...] = tuple((re.compile(find), put) for find, put in (
    (r"https://thinkflowlab\.ai/openskydive/?", f"https://github.com/{REPO}"),
    (UPSTREAM, REPO),
    (r"dev\.thinkflowlab\.openskydive", APP_ID),
    (r"\b([Aa])n (?=[`*\"]*open-?skydive)", r"\1 "),
    (r"\b([Aa])n (?=[`*\"]*[Oo]penSkydive)", r"\1 "),
    (r"open-skydive", "mue-kwa"),  # how Tauri writes the product name in the .deb
    (r"[Oo]penSkydive", "MueKwa"),
    (r"openskydive", "muekwa"),
    (r"OPENSKYDIVE", "MUEKWA"),
    (r"\bGlide the owl\b", "Kwa the helping hand"),
    (r"\bGlide\b", "Kwa"),
    (r"\bglide-(?=\$|happy|hop|laptop|left|peek|sitting|sleepy)", "kwa-"),
))
# The driver's Mac helper. The driver's own source gets the same names from computer-use-patches/0999-*.patch, so the
# other patches must keep the names that they find there.
HELPER = ((re.compile(r"Jiuwen CUA"), "MueKwa Helper"), (re.compile(r"com\.openjiuwen\.cua"), "com.muekwa.helper"))
COPYRIGHT = re.compile(r"copyright (?:\(c\)|©|\d{4})", re.IGNORECASE)


def under(path: str, names: tuple[str, ...]) -> bool:
    return any(path.startswith(name) if name.endswith("/") else path == name for name in names)


def rename(text: str, rules: tuple[tuple[re.Pattern[str], str], ...] = RULES + HELPER) -> str:
    kept: list[str] = []

    def hide(found: re.Match[str]) -> str:
        kept.append(found.group())
        return f"\0{len(kept) - 1}\0"

    lines = []
    for line in text.split("\n"):
        if not COPYRIGHT.search(line):
            line = KEEP.sub(hide, line)
            for find, put in rules:
                line = find.sub(put, line)
        lines.append(line)
    return re.sub("\0(\\d+)\0", lambda found: kept[int(found.group(1))], "\n".join(lines))


def original(text: str) -> str:
    """Our name turned back into upstream's. qa/demo compares prompts with recordings that upstream made."""
    for find, put in ((r"\b([Aa]) (?=[`*\"]*(?:MueKwa|muekwa))", r"\1n "), (re.escape(APP_ID), "dev.thinkflowlab.openskydive"),
                      (re.escape(REPO), UPSTREAM), ("MueKwa", "openSkydive"), ("muekwa", "openskydive"), ("MUEKWA", "OPENSKYDIVE")):
        text = re.sub(find, put, text)
    return text


def sort_cargo_lock(text: str) -> str:
    """Cargo keeps the packages in order of name, and `--locked` refuses a file that is not."""
    head, *packages = text.split("[[package]]\n")
    packages = [package.rstrip("\n") for package in packages]
    packages.sort(key=lambda package: re.search(r'^name = "(.+)"$', package, re.M).group(1))
    return head + "\n\n".join("[[package]]\n" + package for package in packages) + "\n"


def convert(root: Path) -> int:
    files = [path for path in root.rglob("*") if ".git" not in path.relative_to(root).parts
             and (path.is_file() or path.is_symlink())]
    changed = 0
    for path in files:
        name = path.relative_to(root).as_posix()
        if under(name, OWNED):
            path.unlink()
            continue
        if under(name, VERBATIM) or path.is_symlink():
            continue
        data = path.read_bytes()
        if b"\0" not in data:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = None
            if text is not None:
                new = rename(text, RULES if name.endswith(".patch") else RULES + HELPER)
                if name.endswith("Cargo.lock") and new != text:
                    new = sort_cargo_lock(new)
                if new != text:
                    path.write_bytes(new.encode("utf-8"))
                    changed += 1
        target = root / rename(name)
        if target != path:
            target.parent.mkdir(parents=True, exist_ok=True)
            path.rename(target)
    for folder in sorted((p for p in root.rglob("*") if p.is_dir() and ".git" not in p.relative_to(root).parts),
                         key=lambda p: -len(p.parts)):
        if not any(folder.iterdir()):
            folder.rmdir()
    return changed


def leftovers(root: Path) -> list[str]:
    """Lines that still say the old name, apart from what stays on purpose."""
    found = []
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if not path.is_file() or name.startswith(".git/") or under(name, OWNED + VERBATIM):
            continue
        data = path.read_bytes()
        if b"\0" in data:
            continue
        for number, line in enumerate(data.decode("utf-8", "replace").split("\n"), 1):
            if re.search(r"open-?skydive|thinkflow", KEEP.sub("", line), re.IGNORECASE):
                found.append(f"{name}:{number}: {line.strip()[:140]}")
    return found


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    print(f"{convert(folder)} files changed")
    for line in leftovers(folder):
        print("still the old name:", line)
