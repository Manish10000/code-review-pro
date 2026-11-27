#!/usr/bin/env python3
"""
Program    : ghapi.py
Purpose    : Tiny GitHub REST helper shared by fetch_pr.py and post_review.py.
             Parses PR URLs, calls the API (stdlib only), and maps diff hunks to
             the line numbers GitHub accepts for inline review comments.
Auth       : github.com: GH_TOKEN / GITHUB_TOKEN env var, else `gh auth token`.
             GitHub Enterprise hosts: GH_ENTERPRISE_TOKEN, else `gh auth token --hostname <host>`.
             Else anonymous (reading public PRs only, low rate limits). A token is only
             ever sent to the host it belongs to, never to an arbitrary host from a URL.
"""
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request

PR_URL_RE = re.compile(r"^https?://([^/]+)/([^/]+)/([^/]+)/pull/(\d+)")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def parse_pr_url(url):
    """Return (host, owner, repo, number) or raise ValueError."""
    m = PR_URL_RE.match(url.strip())
    if not m:
        raise ValueError(f"Not a pull request URL: {url}")
    host, owner, repo, number = m.groups()
    return host, owner, repo, int(number)


def api_base(host):
    return "https://api.github.com" if host == "github.com" else f"https://{host}/api/v3"


def get_token(host="github.com"):
    """Return a token for this GitHub host only, or None.

    The github.com token (GH_TOKEN / GITHUB_TOKEN) is never sent to another host, so a
    PR URL pointing at an unknown server cannot capture it.
    """
    env_vars = ("GH_TOKEN", "GITHUB_TOKEN") if host == "github.com" else ("GH_ENTERPRISE_TOKEN",)
    for var in env_vars:
        if os.environ.get(var):
            return os.environ[var]
    if shutil.which("gh"):
        try:
            out = subprocess.run(["gh", "auth", "token", "--hostname", host],
                                 capture_output=True, text=True, timeout=10)
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout.strip()
        except Exception:
            pass
    return None


def request(method, url, token=None, body=None, accept="application/vnd.github+json"):
    """Return (status, parsed_json_or_text). Never raises on HTTP errors."""
    headers = {
        "Accept": accept,
        "User-Agent": "pr-code-review-skill",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            status = resp.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status = e.code
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def get_paged(url, token=None, max_pages=30):
    """GET a list endpoint across pages (per_page=100)."""
    items, page = [], 1
    sep = "&" if "?" in url else "?"
    while page <= max_pages:
        status, data = request("GET", f"{url}{sep}per_page=100&page={page}", token)
        if status != 200 or not isinstance(data, list):
            raise RuntimeError(f"GET {url} failed ({status}): {str(data)[:300]}")
        items.extend(data)
        if len(data) < 100:
            break
        page += 1
    return items


def parse_patch(patch):
    """
    Walk a unified-diff patch for one file.
    Returns (rows, right_lines, left_lines):
      rows        - list of (kind, old_no, new_no, text); kind in {'+','-',' ','@'}
      right_lines - new-file line numbers present in the diff (added or context)
      left_lines  - old-file line numbers present in the diff (removed or context)
    GitHub only accepts inline comments on lines that appear in a hunk.
    """
    rows, right, left = [], set(), set()
    old_no = new_no = 0
    for line in (patch or "").splitlines():
        m = HUNK_RE.match(line)
        if m:
            old_no, new_no = int(m.group(1)), int(m.group(2))
            rows.append(("@", None, None, line))
            continue
        if line.startswith("\\"):  # "\ No newline at end of file"
            continue
        if line.startswith("+"):
            rows.append(("+", None, new_no, line[1:]))
            right.add(new_no)
            new_no += 1
        elif line.startswith("-"):
            rows.append(("-", old_no, None, line[1:]))
            left.add(old_no)
            old_no += 1
        else:
            rows.append((" ", old_no, new_no, line[1:] if line.startswith(" ") else line))
            right.add(new_no)
            left.add(old_no)
            old_no += 1
            new_no += 1
    return rows, right, left
