---
name: pr-code-review
description: Thoroughly review one or more GitHub pull requests from their URLs, post a "Request changes" review with inline comments on the exact lines, and finish with a Yes/No/NA dev-standards checklist table (program headers, logging, exception handling, input validation, tests, method length, secrets, debug prints, SRP/SoC/DRY). Use this whenever the user pastes a PR URL (github.com/.../pull/N) or asks to review, check, audit, or "request changes" on a PR, branch, or pull request, or mentions the dev-standards checklist, even if they do not say "code review" explicitly.
---

# PR code review

Review pull requests end to end: read the whole diff, leave inline comments on the lines that need
changes, post the review as **Request changes**, and close the review body with the 14-point
checklist table. Structure is adapted from Matt Pocock's `code-review` skill: a Standards axis and a
Spec axis, kept separate so one cannot hide the other, with a fixed smell baseline.

Named `pr-code-review` on purpose: Claude Code ships its own `/code-review`, and a skill with that
name shadows it. As part of the `code-review-pro` plugin, it also provides the `/pr-review-pro <PR_URL>` command, which runs this
workflow and always posts.

**Reviewer only.** Never edit, create or delete files in the repository under review. Never commit,
push, check out the PR branch, merge, or edit the PR. The only thing this skill sends to GitHub is one
review per PR.

`scripts/` below is relative to this skill's own folder (the folder containing this SKILL.md). When
running inside a plugin, use the full path, e.g.
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/pr-code-review/scripts/fetch_pr.py`.

## Inputs

- One or more PR URLs (`https://github.com/<owner>/<repo>/pull/<n>`). If none were given, ask.
- Optional: "dry run" / "don't post" means write the review but do not send it.
- Auth: `GH_TOKEN` or `GITHUB_TOKEN`, or a logged-in `gh`. Without a token, reading public PRs still
  works but posting does not; see step 7.

Review each PR separately and post one review per PR. For several PRs, do them one at a time and
finish with a short summary table (PR, verdict, blocking count).

## Workflow

### 1. Fetch

```bash
python scripts/fetch_pr.py <PR_URL>            # writes /tmp/pr-review/<repo>-<n>/
```

Read `meta.json` (title, description, commit messages, head sha), `diff.annotated.txt` (every changed
line with its new-file line number, which is what inline comments anchor to), and `standards/*`
(the repo's own rules, if any). The script reports files it skipped as noise and files whose patch
the API did not return.

Stop and tell the user if the PR is closed/merged, or if the API returned fewer files than the PR
changed (the review would be partial).

### 2. Build context before judging

- Read the repo standards in `standards/`. They override every default in this skill.
- For each in-scope file, read enough surrounding code to judge the change: use
  `python scripts/fetch_pr.py <PR_URL> --cat <path>` for the full file at the PR head. Line 1 matters
  for the header check and the diff may not show it.
- Find the spec: issues referenced in the PR body or commit messages (`Closes #12`), fetched with the
  API; otherwise the PR description. If there is no spec, say "no spec available" and skip the Spec
  axis rather than inventing requirements.

### 3. Review on two axes

If sub-agents are available, run the axes in parallel with fresh contexts (and tell each not to start
another review or spawn agents). Otherwise do them one after the other. Do not merge or re-rank the
axes in the report.

**Standards axis** — is it built right?
- The 14-point checklist in `references/checklist.md`. Read it now; it has the decision rules.
- Correctness and robustness: logic errors, off-by-one, null paths, race conditions, resource leaks,
  error handling that hides failures, timezone/encoding bugs, N+1 queries, unbounded loops.
- Security: injection, authz gaps, secrets, unsafe deserialization, SSRF, path traversal.
- Smell baseline in `references/smells.md`, always as judgement calls.

**Spec axis** — is it the right thing?
- Requirements the spec asked for that are missing or partial.
- Behaviour in the diff nobody asked for (scope creep).
- Requirements that look done but are implemented wrongly. Quote the spec line for each.

Be thorough, but only comment on what the PR changed. Pre-existing problems go in the summary as
"outside this PR", not as inline comments.

### 4. Write inline comments

One comment per issue, anchored to the exact line in the new file. Every comment:

- starts with a severity tag: `[blocking]` must change before merge, `[suggestion]` worth doing,
  `[nit]` optional polish. Keep nits few; a flood of them buries the real problems.
- says what is wrong, why it matters, and how to fix it. When the fix is a few lines on the changed
  code, include a GitHub suggestion block so the author can apply it in one click:

  ````
  [blocking] Exception is swallowed, so a failed write looks like success (checklist #6).

  ```suggestion
  except SQLAlchemyError as exc:
      logger.info("Order save failed for order_id=%s: %s", order_id, exc)
      raise
  ```
  ````
- cites the checklist row (`checklist #8`), the repo standard (file + rule), the smell
  ("possible Feature Envy"), or the spec line it comes from.
- never repeats a secret's value. Say where it is and that it must be rotated.

Anchoring: use the number from the left column of `diff.annotated.txt`, `"side": "RIGHT"`. Use
`start_line` + `line` for a range. Removed lines cannot be commented by new-line number; comment on
the nearest surviving line instead. Praise only when it teaches something non-obvious; one short
line in the summary is enough.

### 5. Fill the checklist

Answer all 14 rows (Yes / No / NA; row 10 is Yes / No) using `references/checklist.md`. Every **No**
needs a matching inline comment. Use this exact table, as the **last thing in the review body**:

```markdown
### Dev-standards checklist

| # | Check | Result | Evidence |
|---|-------|--------|----------|
| 1 | Does each file have a completed Program header? | Yes / No / NA | file:line or why |
| 2 | Do headers explain in plain English what the module does? | Yes / No / NA | |
| 3 | Does code follow the algorithmic description in comments? | Yes / No / NA | |
| 4 | Do headers explain what the code does? | Yes / No / NA | |
| 5 | Do names (class, variable) adhere to project conventions? | Yes / No / NA | |
| 6 | All exceptions caught with INFO-level logging + clear message? | Yes / No / NA | |
| 7 | Inputs validated early (no null/empty crashes)? | Yes / No / NA | |
| 8 | Do all DB/File write operations have INFO logging with dynamic parameters? | Yes / No / NA | |
| 9 | Do all external interface calls have exception handling and INFO logging? | Yes / No / NA | |
| 10 | Are there unit/integration tests for new logic? | Yes / No | |
| 11 | Is code easy to read (short methods < 70 lines)? | Yes / No / NA | |
| 12 | No hardcoded secrets; inputs sanitized? | Yes / No / NA | |
| 13 | No System/console for debug prints? | Yes / No / NA | |
| 14 | Code refactored by AI for SRP, SoC and DRY with best practices? | Yes / No / NA | |
```

Replace the placeholders with one answer per row. Evidence is one short line.

### 6. Decide the verdict and compose the review

- **Always REQUEST_CHANGES**, posted directly on GitHub. This is the plugin's rule for every review,
  whatever the findings. If there are no findings, still request changes and say in the summary
  that the author should confirm the checklist and re-request review.
- Never use **COMMENT** or **APPROVE** by choice. The only exception is when the token's user authored
  the PR: GitHub forbids Request changes there, and `post_review.py` posts it as a comment instead.

Write `/tmp/pr-review/<repo>-<n>/review.json`:

```json
{
  "event": "REQUEST_CHANGES",
  "commit_id": "<head_sha from meta.json>",
  "body": "## Review summary\n<2-4 sentences: verdict and the biggest issues>\n\n**Standards:** N findings, worst: ...\n**Spec:** N findings, worst: ... (or 'no spec available')\n**Outside this PR:** ...\n\n### Findings\n| # | Severity | File:Line | Issue | Suggested fix |\n| ... table ...\n\n### Dev-standards checklist\n| # | ... table ...",
  "comments": [
    {"path": "src/orders.py", "line": 42, "side": "RIGHT", "body": "[blocking] ..."}
  ]
}
```

The body states the worst issue per axis and does not crown one overall winner.

Between the summary and the checklist, the body must include a **Findings table** with one row
per finding: every inline comment, plus anything that could not be anchored. The checklist table
stays the last thing in the body.

```markdown
### Findings

| # | Severity | File:Line | Issue | Suggested fix |
|---|----------|-----------|-------|---------------|
| 1 | 🔴 blocking | `src/orders.py:42` | Exception swallowed; failed write looks like success | Log at INFO and re-raise |
| 2 | 🟠 suggestion | `src/api.ts:18` | ... | ... |
| 3 | 🟡 nit | `README.md:5` | ... | ... |
```

Order the rows blocking first, then suggestion, then nit. If there are no findings, write
`No findings.` in place of the table.

### 7. Post

```bash
python scripts/post_review.py --pr <PR_URL> --review /tmp/pr-review/<repo>-<n>/review.json
```

The script checks that each comment's line is inside the diff (GitHub rejects the whole review
otherwise) and moves any that do not anchor into the review body. If the token's user authored the PR,
GitHub forbids Request changes and the script posts it as a plain comment review; tell the user.

If there is no token, the script saves `review.payload.json` and exits with code 2 without posting.
Then show the user the review in chat (summary, comments grouped by file, the table) and tell them
exactly how to post it: set `GH_TOKEN` (needs `pull_requests: write`) and re-run the command above.
Never claim a review was posted unless the script printed `POSTED`.

### 8. Report back

Keep it short: verdict, counts (blocking / suggestion / nit), the findings table, the checklist
table, and the review link. Mention anything that limited the review (partial file list, no spec, comments that could not
be anchored, PR authored by the token's user).

## Principles

- Findings are hypotheses until checked against the code. Re-read the line before commenting, and
  quote the construct, not a paraphrase of it.
- The repo's documented standards beat this skill's defaults; the checklist rows beat taste.
- Fewer, well-evidenced comments beat many vague ones. If you cannot say how to fix it, say what
  you would need to know.
- Review the code, not the author. Plain, specific, polite.
