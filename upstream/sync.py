"""Brings an upstream openSkydive release into MueKwa.

Usage: python3 upstream/sync.py v0.3.5            makes the branch sync/v0.3.5 and stops there
       python3 upstream/sync.py v0.3.5 --push     also pushes it and opens a pull request

1. Takes upstream's release, renames it (upstream/rebrand.py) and commits that to the branch `vendor`, which holds
   nothing but renamed upstream releases.
2. Merges `vendor` into a new branch from `main`. Git then sees only what upstream changed since the last sync, so
   our own changes stay and a conflict means that both sides changed the same lines.
It never touches `main` and never merges the pull request.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import github_api  # noqa: E402
import rebrand  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_URL = f"https://github.com/{rebrand.UPSTREAM}"
TAGS = "refs/upstream-tags"  # apart from our own tags, which start a release build


def git(*args: str, cwd: Path = ROOT, check: bool = True) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if check and done.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip() if done.returncode == 0 or check else ""


def ref(*names: str) -> str:
    """The first of these that exists, as a commit; "" for none."""
    for name in names:
        if found := git("rev-parse", "--verify", "--quiet", f"{name}^{{commit}}", check=False):
            return found
    return ""


def vendor(tag: str) -> str:
    """Commits the renamed release to `vendor` and returns the commit. A release that is there already is not repeated."""
    git("fetch", "--quiet", "--no-tags", UPSTREAM_URL, f"refs/tags/{tag}:{TAGS}/{tag}")
    source = ref(f"{TAGS}/{tag}")
    before = ref("refs/remotes/origin/vendor", "refs/heads/vendor")
    with tempfile.TemporaryDirectory() as folder:
        tree = Path(folder, "tree")
        git("-c", "core.autocrlf=false", "worktree", "add", "--quiet", "--detach", str(tree), source)
        try:
            rebrand.convert(tree)
            if left := [line for line in rebrand.leftovers(tree) if "ThinkFlowLab/nullius" not in line]:
                raise SystemExit("The old name is still there. Add a rule to upstream/rebrand.py:\n" + "\n".join(left))
            git("-c", "core.autocrlf=false", "add", "--all", "--force", cwd=tree)
            written = git("write-tree", cwd=tree)
        finally:
            git("worktree", "remove", "--force", str(tree))
    if before and git("rev-parse", f"{before}^{{tree}}") == written:
        return before
    parents = [option for parent in (before, source) if parent for option in ("-p", parent)]
    commit = git("commit-tree", written, *parents, "-m", f"vendor: openSkydive {tag}, renamed",
                 "-m", f"Upstream-Commit: {source}")
    git("update-ref", "refs/heads/vendor", commit)
    return commit


def merge(tag: str, commit: str) -> tuple[str, list[str]]:
    """A branch from main with the release merged in. Returns it and the files that conflict."""
    branch, main = f"sync/{tag}", ref("refs/remotes/origin/main", "refs/heads/main")
    if git("merge-base", main, commit, check=False) == commit:
        raise SystemExit(f"{tag} is in main already.")
    if ref(f"refs/heads/{branch}"):
        raise SystemExit(f"The branch {branch} exists already. Finish or delete it first.")
    with tempfile.TemporaryDirectory() as folder:
        tree = Path(folder, "tree")
        git("worktree", "add", "--quiet", "-b", branch, str(tree), main)
        try:
            git("merge", "--no-ff", "-m", f"Merge openSkydive {tag}", commit, cwd=tree, check=False)
            conflicts = git("diff", "--name-only", "--diff-filter=U", cwd=tree).splitlines()
            if conflicts:
                git("merge", "--abort", cwd=tree)
        finally:
            git("worktree", "remove", "--force", str(tree))
    if conflicts:
        git("branch", "-D", branch)
    return branch, conflicts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tag")
    parser.add_argument("--push", action="store_true")
    given = parser.parse_args()
    git("fetch", "--quiet", "origin")
    commit = vendor(given.tag)
    branch, conflicts = merge(given.tag, commit)
    if conflicts:
        print(f"{given.tag}: {len(conflicts)} files changed on both sides, so nothing was merged:")
        print("\n".join(f"  {name}" for name in conflicts))
        print(f"By hand: git switch -c {branch} origin/main && git merge vendor")
        return 2
    print(f"{given.tag} is merged on {branch}.")
    if given.push:
        git("push", "--quiet", "origin", "vendor", branch)
        made = github_api.call("POST", f"/repos/{rebrand.REPO}/pulls", {
            "title": f"Sync openSkydive {given.tag}", "head": branch, "base": "main",
            "body": f"Brings in upstream release {given.tag}, renamed by `upstream/rebrand.py`.\n\n"
                    f"Release notes: {github_api.quiet(UPSTREAM_URL + '/releases/tag/' + given.tag)}\n\n"
                    "Merge with **Create a merge commit**. A squash loses the link to upstream, and the next sync conflicts.",
        })
        print(made["html_url"])
    return 0


if __name__ == "__main__":
    os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
    sys.exit(main())
