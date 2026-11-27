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

Everything talks to GitHub through the GitHub CLI (`gh`), which uses its own sign-in. Never read,
print or ask for a token; if `gh` is not signed in, tell the user to run `gh auth login`.

## Inputs

- One or more PR URLs (`https://github.com/<owner>/<repo>/pull/<n>`). If none were given, ask.
- Optional: "dry run" / "don't post" means write the review but do not send it.
- Auth: a signed-in `gh` (`gh auth status` shows it). For GitHub Enterprise URLs, add
  `--hostname <host>` to every `gh api` call. If `gh` is missing or not signed in, say so and stop.

Review each PR separately and post one review per PR. For several PRs, do them one at a time and
finish with a short summary table (PR, verdict, blocking count).

## Workflow

### 1. Fetch

Parse the URL into `<owner>`, `<repo>`, `<n>` (and `<host>` when it is not github.com). Use the working
folder `/tmp/pr-review/<repo>-<n>/` for any files you save.

```bash
gh pr view <PR_URL> --json number,title,body,author,state,isDraft,baseRefName,headRefName,baseRefOid,headRefOid,changedFiles,additions,deletions,commits,files
gh api --paginate "repos/<owner>/<repo>/pulls/<n>/files?per_page=100"
```

The first gives the title, description, commit messages and `headRefOid` (the head sha to review and
to pin comments to). The second gives each file's `filename`, `status` and `patch` (its unified diff).

Skip files that are noise: lockfiles (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`,
`poetry.lock`, `go.sum`, `Cargo.lock`, `uv.lock`, `*.lock`), minified or source-map files, images,
fonts, PDFs, snapshots, and anything under `vendor/` or `node_modules/`. Note which you skipped.

Look for the repo's own standards at the base sha: `CONTRIBUTING.md`, `STYLEGUIDE.md`,
`CODING_STANDARDS.md`, `AGENTS.md`, `CLAUDE.md`, the same names under `docs/` and `.github/`, and
`.github/pull_request_template.md`. Read one with:

```bash
gh api "repos/<owner>/<repo>/contents/<path>?ref=<baseRefOid>" -H "Accept: application/vnd.github.raw"
```

A 404 means the file does not exist; move on.

Stop and tell the user if the PR is closed/merged, or if the files list has fewer entries than
`changedFiles` (the review would be partial). A file with no `patch` is binary, a pure rename, or
too large for the API: read it in full (step 2) if it matters.

### 2. Build context before judging

- Read the repo standards in `standards/`. They override every default in this skill.
- For each in-scope file, read enough surrounding code to judge the change. Get the full file at the
  PR head with
  `gh api "repos/<owner>/<repo>/contents/<path>?ref=<headRefOid>" -H "Accept: application/vnd.github.raw"`.
  Line 1 matters for the header check and the diff may not show it.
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

Anchoring: comments use the line number in the **new** file, with `"side": "RIGHT"`. Work it out
from the file's `patch`: each hunk header `@@ -a,b +c,d @@` says the next new-file line is `c`; every
line starting with `+` or a space (context) takes the current number and adds one; lines starting
with `-` do not count. Only `+` and context lines inside a hunk can take a comment, and GitHub rejects
the **whole review** if any comment points elsewhere. Before posting, re-check every comment against
this rule; move any that do not fit into the review body under "Findings not attached inline". Use
`start_line` + `line` (both inside the same hunk, `start_line` < `line`) for a range. Removed lines
cannot be commented by new-line number; comment on the nearest surviving line instead. Praise only when it teaches something non-obvious; one short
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
- Never use **COMMENT** or **APPROVE** by choice. The only exception is when the signed-in user
  authored the PR: GitHub forbids Request changes there, so post it as `COMMENT` instead (step 7).

Write `/tmp/pr-review/<repo>-<n>/review.json`:

```json
{
  "event": "REQUEST_CHANGES",
  "commit_id": "<headRefOid>",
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

Skip this step for a dry run. Keep the body under 65,000 characters (GitHub's limit is 65,536).

```bash
gh api --method POST "repos/<owner>/<repo>/pulls/<n>/reviews" --input /tmp/pr-review/<repo>-<n>/review.json
```

- Success returns JSON with `html_url`: that is the review link.
- HTTP 422 mentioning your **own pull request**: change `event` to `COMMENT` and post again. Tell
  the user.
- HTTP 422 about a line that could not be resolved: one comment is outside the diff. Move it into
  the body under "Findings not attached inline", and post again.
- Not signed in, or no permission to review: do not post. Show the user the review in chat (summary,
  comments grouped by file, the tables) and tell them to run `gh auth login` and ask again.

Never claim a review was posted unless the API returned an `html_url`.

### 8. Report back

Keep it short: verdict, counts (blocking / suggestion / nit), the findings table, the checklist
table, and the review link. Mention anything that limited the review (partial file list, no spec, comments that could not
be anchored, PR authored by the signed-in user).

## Principles

- Findings are hypotheses until checked against the code. Re-read the line before commenting, and
  quote the construct, not a paraphrase of it.
- The repo's documented standards beat this skill's defaults; the checklist rows beat taste.
- Fewer, well-evidenced comments beat many vague ones. If you cannot say how to fix it, say what
  you would need to know.
- Review the code, not the author. Plain, specific, polite.
