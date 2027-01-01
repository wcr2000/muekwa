import asyncio
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from tests import release_path  # noqa: F401
import installed

CHROME = shutil.which("google-chrome") or installed.bridge_task.CHROME
# A first launch with an empty profile on a busy runner is slower than a warm one. The installed QA gives the
# same browser START_LIMIT (60 s) to load its form (qa/release/installed.py), so the test waits as long.
CHROME_START_LIMIT = 60


def tail(log: Path, size: int = 600) -> str:
    return log.read_text(errors="replace")[-size:].strip() if log.exists() else ""


def wait_for_page(page, browser, log: Path, limit: float) -> None:
    """Wait for the page's first heartbeat; fail at once, naming the reason, when the browser exits first."""
    deadline = time.monotonic() + limit
    while not page.heartbeat and time.monotonic() < deadline:
        if browser.poll() is not None:
            raise AssertionError(f"Chrome exited with code {browser.returncode} before loading the page: {tail(log)}")
        time.sleep(.05)
    assert page.heartbeat > 0, f"Chrome loaded no page within {limit:g} s: {tail(log)}"


def stop_browser(browser) -> None:
    browser.terminate()
    try:
        browser.wait(5)
    except subprocess.TimeoutExpired:
        browser.kill()
        browser.wait(5)


class FakePage:
    def __init__(self, heartbeat: int = 0) -> None:
        self.heartbeat = heartbeat


class FakeBrowser:
    def __init__(self, code: int | None = None) -> None:
        self.returncode = code

    def poll(self) -> int | None:
        return self.returncode


def test_wait_for_page_returns_at_once_when_the_heartbeat_is_there(tmp_path: Path) -> None:
    wait_for_page(FakePage(heartbeat=7), FakeBrowser(), tmp_path / "chrome.log", CHROME_START_LIMIT)


def test_wait_for_page_fails_at_once_when_the_browser_exits(tmp_path: Path) -> None:
    log = tmp_path / "chrome.log"
    log.write_text("browser stderr line")
    started = time.monotonic()
    with pytest.raises(AssertionError, match="exited with code 1 before loading the page: browser stderr line"):
        wait_for_page(FakePage(), FakeBrowser(1), log, CHROME_START_LIMIT)
    assert time.monotonic() - started < 5


def test_wait_for_page_names_the_limit_when_no_page_loads(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="Chrome loaded no page within 0.1 s"):
        wait_for_page(FakePage(), FakeBrowser(), tmp_path / "chrome.log", .1)


@pytest.mark.skipif(not Path(CHROME).is_file(), reason="Needs Chrome")
@pytest.mark.parametrize(("script", "expected"), [
    ("document.querySelector('#name').click()", True),
    ("document.dispatchEvent(new KeyboardEvent('keydown', {key:'Tab'}))", True),
    ("document.querySelector('#password').dispatchEvent(new Event('input'))", True),
    ("document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape'}))", False),
])
def test_browser_reports_form_activity(tmp_path: Path, script: str, expected: bool) -> None:
    class Probe(installed.StopPage):
        def document(self) -> bytes:
            return super().document() + f"<script>{script}</script>".encode()

    page = Probe()
    page.start()
    log = tmp_path / "chrome.log"
    try:
        with log.open("wb") as errors, subprocess.Popen(
                [CHROME, "--headless", "--no-first-run", f"--user-data-dir={tmp_path}", page.url],
                stdout=subprocess.DEVNULL, stderr=errors) as browser:
            try:
                asyncio.run(installed.wait_for_form(page, browser))
                assert bool(page.last_input) == expected
                assert not page.ops
            finally:
                stop_browser(browser)
    finally:
        page.close()
