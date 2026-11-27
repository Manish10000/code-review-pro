#!/usr/bin/env python3
"""
Program    : fetch_pr.py
Purpose    : Download everything needed to review one GitHub pull request:
             metadata, commit messages, a line-numbered diff, and any repo
             standards documents. Can also print one file as it is at the PR head.
Usage      : python fetch_pr.py <PR_URL> [--out DIR]
             python fetch_pr.py <PR_URL> --cat path/to/file.py
Output     : DIR/meta.json, DIR/diff.annotated.txt, DIR/files.json, DIR/standards/*
"""
import argparse
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ghapi  # noqa: E402

STANDARDS_PATHS = [
    "CODING_STANDARDS.md", "CONTRIBUTING.md", "STYLEGUIDE.md", "STYLE_GUIDE.md", "AGENTS.md", "CLAUDE.md",
    "docs/CODING_STANDARDS.md", "docs/CONTRIBUTING.md", "docs/standards.md", "docs/style-guide.md",
    ".github/CONTRIBUTING.md", ".github/PULL_REQUEST_TEMPLATE.md", ".github/pull_request_template.md",
]
# Diffs of these files add noise, not signal. They stay in the file list but are not annotated.
SKIP_SUFFIXES = (".lock", ".min.js", ".min.css", ".map", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".ico",
                 ".woff", ".woff2", ".pdf", ".snap")
SKIP_NAMES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock", "go.sum",
              "Cargo.lock", "composer.lock", "uv.lock")


def is_noise(path):
    name = path.rsplit("/", 1)[-1]
    return name in SKIP_NAMES or path.endswith(SKIP_SUFFIXES) or "/vendor/" in path or "/node_modules/" in path


def get_file(base, owner, repo, path, ref, token):
    """Return decoded text of a repo file at a ref, or None if missing."""
    status, data = ghapi.request("GET", f"{base}/repos/{owner}/{repo}/contents/{path}?ref={ref}", token)
    if status != 200 or not isinstance(data, dict) or data.get("encoding") != "base64":
        return None
    return base64.b64decode(data["content"]).decode("utf-8", "replace")


def render_annotated(files):
    """Build the line-numbered diff text; return (lines, skipped, no_patch)."""
    lines, skipped, no_patch = [], [], []
    for x in files:
        path = x["filename"]
        if is_noise(path):
            skipped.append(path)
            continue
        if not x.get("patch"):
            no_patch.append(path)  # binary, pure rename, or too large for the API
            continue
        rows, _, _ = ghapi.parse_patch(x["patch"])
        lines.append(f"\n=== {path}  [{x['status']}  +{x['additions']} -{x['deletions']}] ===")
        lines.append("# columns: <new-line-no> <+ added | space context> <code>; removed lines show ---- (not commentable by line no)")
        for kind, _old_no, new_no, text in rows:
            if kind == "@":
                lines.append(text)
            elif kind == "-":
                lines.append(f"{'----':>6} - {text}")
            else:
                lines.append(f"{new_no:>6} {kind} {text}")
    return lines, skipped, no_patch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pr_url")
    ap.add_argument("--out", default=None, help="output dir (default /tmp/pr-review/<repo>-<n>)")
    ap.add_argument("--cat", default=None, help="print this file as it is at the PR head, then exit")
    args = ap.parse_args()

    host, owner, repo, number = ghapi.parse_pr_url(args.pr_url)
    base, token = ghapi.api_base(host), ghapi.get_token(host)
    pr_api = f"{base}/repos/{owner}/{repo}/pulls/{number}"

    status, pr = ghapi.request("GET", pr_api, token)
    if status != 200:
        sys.exit(f"Could not read PR ({status}): {str(pr)[:300]}. Private repo? Set GH_TOKEN.")
    head_sha = pr["head"]["sha"]

    if args.cat:
        text = get_file(base, owner, repo, args.cat, head_sha, token)
        if text is None:
            sys.exit(f"{args.cat} not found at {head_sha[:8]}")
        print(text)
        return

    out = args.out or f"/tmp/pr-review/{repo}-{number}"
    os.makedirs(os.path.join(out, "standards"), exist_ok=True)

    files = ghapi.get_paged(f"{pr_api}/files", token)
    commits = ghapi.get_paged(f"{pr_api}/commits", token)

    meta = {
        "url": args.pr_url, "host": host, "owner": owner, "repo": repo, "number": number,
        "title": pr["title"], "body": pr.get("body") or "", "author": pr["user"]["login"],
        "state": pr["state"], "draft": pr.get("draft", False),
        "base_ref": pr["base"]["ref"], "head_ref": pr["head"]["ref"], "head_sha": head_sha,
        "changed_files": pr["changed_files"], "additions": pr["additions"], "deletions": pr["deletions"],
        "commit_messages": [c["commit"]["message"] for c in commits],
        "authenticated": bool(token),
    }
    with open(os.path.join(out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    with open(os.path.join(out, "files.json"), "w") as f:
        json.dump([{k: x.get(k) for k in ("filename", "status", "additions", "deletions", "previous_filename")}
                   for x in files], f, indent=2)

    lines, skipped, no_patch = render_annotated(files)
    with open(os.path.join(out, "diff.annotated.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")

    found = []
    for p in STANDARDS_PATHS:
        text = get_file(base, owner, repo, p, pr["base"]["sha"], token)
        if text:
            with open(os.path.join(out, "standards", p.replace("/", "__")), "w") as f:
                f.write(text)
            found.append(p)

    print(f"PR #{number}: {meta['title']}  (by {meta['author']}, {meta['state']}{', draft' if meta['draft'] else ''})")
    print(f"head {head_sha[:10]}  {meta['base_ref']} <- {meta['head_ref']}   "
          f"{meta['changed_files']} files +{meta['additions']} -{meta['deletions']}   "
          f"auth={'yes' if token else 'NO (read-only, cannot post)'}")
    print(f"annotated diff : {out}/diff.annotated.txt")
    print(f"standards docs : {', '.join(found) if found else 'none found (follow naming/style of surrounding code)'}")
    if skipped:
        print(f"skipped (noise): {len(skipped)} files, e.g. {', '.join(skipped[:3])}")
    if no_patch:
        print(f"no patch from API (use --cat to read): {', '.join(no_patch[:8])}")
    if meta["changed_files"] > len(files):
        print("WARNING: API returned fewer files than the PR changed; review is partial.")


if __name__ == "__main__":
    main()
