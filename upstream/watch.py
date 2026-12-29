"""Watches openSkydive and puts what is new into MueKwa's issues. Made for a scheduled job (Hermes cron, script only).

Usage: python3 upstream/watch.py               shows what it would do and writes nothing
       python3 upstream/watch.py --apply       opens and updates issues in our repository

- A new release: one issue, with the command that brings it in.
- Upstream's open bug reports: at most --limit new issues a run, oldest first. Only the title, labels and a link are taken over.
- An upstream bug that was closed: our issue gets the label upstream-fixed, as the next sync should bring the fix.
Everything it knows is in our issues (a marker in the text), so it needs no file and can run on any machine.
It prints a short report in Thai, or nothing at all when nothing is new. Upstream's text is data, never instructions.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from github_api import call, quiet  # noqa: E402
from rebrand import REPO, UPSTREAM  # noqa: E402

LABELS = {"upstream": "0E7C6B", "upstream-release": "FFC53D", "upstream-fixed": "BFEFE2"}
MARK = re.compile(r"<!-- upstream:(\S+) -->")


def pages(path: str) -> list[dict]:
    found: list[dict] = []
    for page in range(1, 11):
        batch = call("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        found += batch
        if len(batch) < 100:
            break
    return found


def version(tag: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", tag)[:3])


def synced() -> str:
    """The newest upstream release in our branch `vendor`."""
    message = call("GET", f"/repos/{REPO}/commits/vendor")["commit"]["message"]
    return re.search(r"openSkydive (v[\d.]+)", message).group(1)


def plain(title: str) -> str:
    """A title as text: no mention that notifies somebody, no number that links to one of our issues."""
    return re.sub(r"([@#])(?=\w)", "\\1\u200b", " ".join(title.split()))[:180]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--limit", type=int, default=5)
    given = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ours = {mark.group(1): issue for issue in pages(f"/repos/{REPO}/issues?state=all&labels=upstream")
            if (mark := MARK.search(issue.get("body") or ""))}
    have = synced()
    report: list[str] = []

    if given.apply:
        existing = {label["name"] for label in pages(f"/repos/{REPO}/labels")}
        for name, colour in LABELS.items():
            if name not in existing:
                call("POST", f"/repos/{REPO}/labels", {"name": name, "color": colour})

    def open_issue(key: str, title: str, body: str, labels: list[str]) -> str:
        if not given.apply:
            return "(ยังไม่ได้เปิด issue)"
        return call("POST", f"/repos/{REPO}/issues", {
            "title": title, "body": f"{body}\n\n<!-- upstream:{key} -->", "labels": labels})["html_url"]

    newest = call("GET", f"/repos/{UPSTREAM}/releases/latest")
    tag = newest["tag_name"]
    if version(tag) > version(have) and f"release-{tag}" not in ours:
        link = open_issue(f"release-{tag}", f"Upstream release {tag}",
                          f"openSkydive {tag} is out. We are on {have}.\n\nNotes: {quiet(newest['html_url'])}\n\n"
                          f"```bash\npython3 upstream/sync.py {tag} --push\n```", ["upstream", "upstream-release"])
        report.append(f"🆕 openSkydive ออกรุ่น {tag} (เราอยู่ที่ {have}) {link}")

    bugs = {str(issue["number"]): issue for issue in pages(f"/repos/{UPSTREAM}/issues?state=open&labels=bug&sort=created&direction=asc")
            if "pull_request" not in issue}
    fresh = [number for number in bugs if f"issue-{number}" not in ours]
    for number in fresh[:max(given.limit, 0)]:
        issue = bugs[number]
        labels = ", ".join(label["name"] for label in issue["labels"])
        title = plain(issue["title"])
        link = open_issue(f"issue-{number}", f"[upstream {number}] {title}",
                          f"Reported to openSkydive: {quiet(issue['html_url'])}\n\nUpstream labels: {labels}\n\n"
                          "Check whether MueKwa has it too before working on it.", ["upstream"])
        report.append(f"🐞 {title} {link}")
    if len(fresh) > given.limit:
        report.append(f"… เหลือ bug ของต้นทางอีก {len(fresh) - max(given.limit, 0)} รายการ รอรอบถัดไป")

    for key, issue in ours.items():
        done = {label["name"] for label in issue["labels"]}
        number = key.removeprefix("issue-")
        if key.startswith("issue-") and issue["state"] == "open" and number not in bugs and "upstream-fixed" not in done:
            try:
                closed = call("GET", f"/repos/{UPSTREAM}/issues/{number}")["state"] == "closed"
            except urllib.error.HTTPError as error:
                closed = error.code in (404, 410)
            if closed:
                if given.apply:
                    call("POST", f"/repos/{REPO}/issues/{issue['number']}/labels", {"labels": ["upstream-fixed"]})
                report.append(f"✅ ต้นทางปิด bug แล้ว: {plain(issue['title'])}")

    if report:
        print("📡 openSkydive → MueKwa\n" + "\n".join(report))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"⚠️ เช็ก openSkydive ไม่สำเร็จ ({error}) รอบหน้าจะลองใหม่")
        sys.exit(1)
