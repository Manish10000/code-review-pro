#!/usr/bin/env python3
"""
Program    : post_review.py
Purpose    : Post one pull request review (summary + checklist table + inline comments)
             to GitHub. Inline comments whose line is not part of the diff would make
             GitHub reject the whole review, so they are checked first and any that do
             not anchor are moved into the review body instead of being lost.
Usage      : python post_review.py --pr <PR_URL> --review review.json [--dry-run]
Input      : review.json = {
               "event": "REQUEST_CHANGES" | "COMMENT" | "APPROVE",
               "body": "<markdown summary; checklist table goes last>",
               "commit_id": "<optional head sha that was reviewed>",
               "comments": [ {"path": "a/b.py", "line": 42, "side": "RIGHT", "body": "..."},
                             {"path": "a/b.py", "start_line": 10, "line": 20, "body": "..."} ]
             }
Behaviour  : - REQUEST_CHANGES on your own PR is refused by GitHub; it is retried as COMMENT.
             - No token: writes <review>.payload.json and exits non-zero, nothing is posted.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ghapi  # noqa: E402

BODY_LIMIT = 65000  # GitHub caps review bodies at 65536 characters


def load_valid_lines(base, owner, repo, number, token):
    """Map filename -> {'RIGHT': set, 'LEFT': set} for every file in the PR diff."""
    files = ghapi.get_paged(f"{base}/repos/{owner}/{repo}/pulls/{number}/files", token)
    valid = {}
    for x in files:
        _, right, left = ghapi.parse_patch(x.get("patch"))
        valid[x["filename"]] = {"RIGHT": right, "LEFT": left}
    return valid


def split_comments(comments, valid):
    """Return (anchored, orphaned). Orphans are comments GitHub could not attach inline."""
    anchored, orphaned = [], []
    for c in comments:
        side = c.get("side", "RIGHT")
        line, start = c.get("line"), c.get("start_line")
        lines = valid.get(c.get("path"), {}).get(side, set())
        needed = range(start, line + 1) if start and line else [line]
        if line and all(n in lines for n in needed) and (not start or start < line):
            item = {"path": c["path"], "line": line, "side": side, "body": c["body"]}
            if start:
                item.update({"start_line": start, "start_side": side})
            anchored.append(item)
        else:
            orphaned.append(c)
    return anchored, orphaned


def orphan_section(orphaned):
    out = ["", "### Findings not attached inline (lines outside the diff)"]
    for c in orphaned:
        where = f"`{c.get('path', '?')}`" + (f":{c['line']}" if c.get("line") else "")
        out.append(f"- {where}: {c['body']}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr", required=True)
    ap.add_argument("--review", required=True)
    ap.add_argument("--dry-run", action="store_true", help="validate and print, post nothing")
    args = ap.parse_args()

    host, owner, repo, number = ghapi.parse_pr_url(args.pr)
    base, token = ghapi.api_base(host), ghapi.get_token(host)
    with open(args.review) as f:
        review = json.load(f)

    status, pr = ghapi.request("GET", f"{base}/repos/{owner}/{repo}/pulls/{number}", token)
    if status != 200:
        sys.exit(f"Could not read PR ({status}): {str(pr)[:300]}")
    head_sha = pr["head"]["sha"]
    if review.get("commit_id") and review["commit_id"] != head_sha:
        print(f"NOTE: PR head moved since review ({review['commit_id'][:8]} -> {head_sha[:8]}); "
              f"comments are pinned to the reviewed commit and may show as outdated.")

    valid = load_valid_lines(base, owner, repo, number, token)
    anchored, orphaned = split_comments(review.get("comments", []), valid)

    body = review["body"] + (orphan_section(orphaned) if orphaned else "")
    if len(body) > BODY_LIMIT:
        body = body[:BODY_LIMIT] + "\n\n_(truncated)_"
    event = review.get("event", "COMMENT")
    payload = {"commit_id": review.get("commit_id") or head_sha, "body": body, "event": event, "comments": anchored}

    print(f"inline comments: {len(anchored)} anchored, {len(orphaned)} moved to body | event={event}")
    for c in orphaned:
        print(f"  not anchored: {c.get('path')}:{c.get('line')} (side {c.get('side', 'RIGHT')})")

    if args.dry_run or not token:
        out = args.review.replace(".json", "") + ".payload.json"
        with open(out, "w") as f:
            json.dump(payload, f, indent=2)
        print(f"{'dry run' if args.dry_run else 'NO TOKEN (set GH_TOKEN or run gh auth login)'}: "
              f"payload saved to {out}, nothing posted.")
        sys.exit(0 if args.dry_run else 2)

    url = f"{base}/repos/{owner}/{repo}/pulls/{number}/reviews"
    status, resp = ghapi.request("POST", url, token, payload)
    if status == 422 and event == "REQUEST_CHANGES" and "own pull request" in json.dumps(resp).lower():
        print("You authored this PR, so GitHub refuses REQUEST_CHANGES. Posting as COMMENT instead.")
        payload["event"] = "COMMENT"
        status, resp = ghapi.request("POST", url, token, payload)
    if status not in (200, 201):
        sys.exit(f"GitHub rejected the review ({status}): {str(resp)[:600]}")
    print(f"POSTED {payload['event']}: {resp.get('html_url')}")


if __name__ == "__main__":
    main()
