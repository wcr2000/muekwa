"""GitHub's API with the standard library alone, so that it runs where gh is not installed."""
from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path


def token() -> str:
    if found := os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"):
        return found
    for env in (Path(os.environ.get("LOCALAPPDATA", "/nonexistent"), "hermes", ".env"), Path.home() / ".hermes" / ".env"):
        if env.is_file():
            match = re.search(r"^\s*(?:export\s+)?GITHUB_TOKEN\s*=\s*[\"']?([^\"'\s]+)", env.read_text("utf-8", "ignore"), re.M)
            if match:
                return match.group(1)
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def call(method: str, path: str, body: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "muekwa-upstream"}
    if key := token():
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request("https://api.github.com" + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def quiet(url: str) -> str:
    """The same page, without GitHub writing "mentioned in" on upstream's side for every link we post."""
    return url.replace("https://github.com/", "https://redirect.github.com/")
