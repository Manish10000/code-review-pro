# Code Review Pro

A Claude Code plugin that reviews GitHub pull requests from their URLs, **as a reviewer only**. It
never changes code. For each PR it posts one review on GitHub containing:

- **Line comments** on the exact changed lines, tagged `[blocking]`, `[suggestion]` or `[nit]`, each
  with the problem, why it matters, and a fix (a one-click GitHub `suggestion` block when the fix is short).
- **An overall review comment** with a summary, a **Findings table**, and a 14-point dev-standards
  checklist (Yes / No / NA) covering file headers, logging, exception handling, input validation,
  tests, method length, secrets, debug prints and SRP / SoC / DRY.
- **Request changes** as the review event, every time.

It provides the `/pr-review-pro` command and the `pr-code-review` skill. The review structure (a
Standards axis and a Spec axis, plus a Fowler code-smell baseline) is adapted from the `code-review`
skill in [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, see `LICENSE.mattpocock`).

## Install

In Claude Code:

```
/plugin marketplace add Manish10000/code-review-pro
/plugin install code-review-pro@manish10000-plugins
```

Or from a terminal:

```bash
claude plugin marketplace add Manish10000/code-review-pro
claude plugin install code-review-pro@manish10000-plugins
```

## Use

```
/pr-review-pro https://github.com/OWNER/REPO/pull/123
```

The command takes one or more PR URLs, reviews each one thoroughly, and posts the review right away.
You can also just say "Review https://github.com/OWNER/REPO/pull/123" and the skill triggers. Say
"dry run" or "don't post" to get the review in chat without sending it.

## Requirements

- Python 3 (standard library only).
- To post: a signed-in GitHub CLI (`gh auth login`) or a `GH_TOKEN` / `GITHUB_TOKEN` environment
  variable (a fine-grained token with *Pull requests: Read and write*). Without a token, public PRs can
  still be read; the review is saved locally and shown in chat but not posted.
- GitHub does not allow Request changes on your own PR, so on your own PRs the review is posted as a
  comment instead.

## What it accesses (data and network)

- **Credentials:** reads `GH_TOKEN` or `GITHUB_TOKEN`, or runs `gh auth token`, to get your GitHub
  token. For GitHub Enterprise hosts it uses `GH_ENTERPRISE_TOKEN` or `gh auth token --hostname <host>`.
  A token is only sent to the GitHub host it belongs to.
- **Network:** talks only to the GitHub REST API of the host in the PR URL (`api.github.com`, or
  `https://<host>/api/v3` for GitHub Enterprise). It reads the PR, its files, commits, and a few
  standards documents (`CONTRIBUTING.md`, `CLAUDE.md`, `AGENTS.md`, style guides) from the repository.
  It sends nothing anywhere else and collects no telemetry.
- **Writes to GitHub:** exactly one pull request review per PR (line comments plus the summary), posted
  **without asking for confirmation** when you run `/pr-review-pro`. It never commits, pushes, merges,
  checks out branches, or edits the PR.
- **Local files:** writes working files under `/tmp/pr-review/<repo>-<number>/` (PR metadata,
  annotated diff, the review JSON). It does not modify your repository.

## Layout

- `.claude-plugin/plugin.json`: plugin manifest
- `commands/pr-review-pro.md`: the `/pr-review-pro <PR_URL>` command
- `skills/pr-code-review/SKILL.md`: workflow and review format
- `skills/pr-code-review/references/checklist.md`: the 14 checks and how to decide Yes / No / NA
- `skills/pr-code-review/references/smells.md`: Fowler code-smell baseline
- `skills/pr-code-review/scripts/`: `fetch_pr.py` (PR data and line-numbered diff), `post_review.py`
  (checks comment anchors, posts the review), `ghapi.py` (small GitHub REST helper)

## License

MIT. See `LICENSE`. Portions adapted from mattpocock/skills, see `LICENSE.mattpocock`.
