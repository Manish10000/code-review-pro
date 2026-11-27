# Privacy Policy: Code Review Pro

Last updated: 2026-11-27

Code Review Pro is a Claude plugin made only of instructions (Markdown). It has no server, no
backend and no analytics, and its author never receives any of your data.

## What the plugin reads

When you ask it to review a pull request, Claude uses your own GitHub CLI (`gh`) to read from
GitHub: the pull request's title, description, changed files, commits (which can include author
names and email addresses), full files at the PR head when needed, and standards documents in the
repository. This data is used only to write the review.

## What the plugin sends

- To GitHub only: one pull request review (line comments and a summary) on the PR you asked it to
  review. It is sent through your `gh` sign-in and is subject to
  [GitHub's privacy statement](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement).
- Nothing is sent to the plugin author or to any other service.

## Credentials

The plugin never reads, stores or asks for a token or password. All GitHub access goes through
your existing `gh` sign-in.

## What is stored

The plugin does not retain data. Claude may write temporary working files (such as the review JSON)
under `/tmp/pr-review/` on your own machine; you can delete them at any time. The posted review stays
on GitHub like any other review.

Your conversations with Claude are handled under Anthropic's own privacy policy, not this one.

## Children

The plugin is a developer tool and is not intended for users under 18.

## Contact

Questions or concerns: open an issue at https://github.com/Manish10000/code-review-pro/issues
