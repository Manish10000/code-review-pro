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
skill in [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, see `THIRD_PARTY_NOTICES.md`).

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

- The [GitHub CLI](https://cli.github.com/), signed in with `gh auth login`. Claude asks your
  permission before it runs `gh` commands. Without a signed-in `gh`, the review is shown in chat but
  not posted.
- GitHub does not allow Request changes on your own PR, so on your own PRs the review is posted as a
  comment instead.

## What it accesses (data and network)

- **Credentials:** none. The plugin never reads, stores or asks for a token. All GitHub access goes
  through your own `gh` CLI and its existing sign-in.
- **Network:** only GitHub, through `gh` (`gh pr view` and `gh api`). It reads the PR, its changed
  files and commits, full files at the PR head when needed, and a few standards documents from the
  repository (such as `CONTRIBUTING.md` or a style guide). It sends nothing anywhere else and collects
  no telemetry.
- **Writes to GitHub:** exactly one pull request review per PR (line comments plus the summary),
  posted **without asking for confirmation** when you run `/pr-review-pro`. It never commits, pushes,
  merges, checks out branches, or edits the PR.
- **Local files:** may save working files (the review JSON) under `/tmp/pr-review/<repo>-<number>/`.
  It does not modify your repository.

## Layout

Markdown only, no scripts:

- `.claude-plugin/plugin.json`: plugin manifest
- `commands/pr-review-pro.md`: the `/pr-review-pro <PR_URL>` command
- `skills/pr-code-review/SKILL.md`: workflow, `gh` commands and review format
- `skills/pr-code-review/references/checklist.md`: the 14 checks and how to decide Yes / No / NA
- `skills/pr-code-review/references/smells.md`: Fowler code-smell baseline

## Privacy

See the [Privacy Policy](PRIVACY.md). In short: no server, no telemetry, no tokens read; it talks
only to GitHub through your own `gh` sign-in.

## License

MIT. See `LICENSE`. Portions adapted from mattpocock/skills, see `THIRD_PARTY_NOTICES.md`.
