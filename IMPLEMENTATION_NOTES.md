# Auto-repair implementation notes

This increment adds an intentionally narrow deterministic repair path to Phase 1.

## Supported repair

- A changed public module-level Python function.
- Exactly one changed parameter default.
- Both old and new defaults are simple string literals.
- The matching Markdown section is already a Phase 1 candidate.
- Exactly one line in that section contains the old value and describes a default.

Only that value is replaced. Ambiguous or unsupported cases are left untouched.

## GitHub flow

The consumer workflow checks out the PR head SHA, runs the Docker action, and supplies a token with `contents: write` and `pull-requests: write`. The action creates a `bot/docs-repair-<run-id>` branch and a PR targeting the original feature branch.

Fork PRs use report-only mode because their workflow token is read-only. The generated PR is not merged automatically. GitHub's GITHUB_TOKEN anti-recursion behavior can prevent bot-created PRs from triggering additional workflows.

## Not included yet

- LLM-based claim extraction or verification.
- Semantic or behavioural inference.
- Complex Python defaults, nested functions, class methods, deleted source files.
- General prose rewriting.
- Automatic merge.


## Initial pull-request notification

When `auto_pr` successfully creates a repair PR and `github-pr-number` is supplied, the action posts a comment on the original application PR. The comment links to the repair PR and lists the proposed documentation edits. It uses a stable hidden marker (`<!-- self-healing-docs:repair-notice -->`) to find and update its previous comment on reruns, rather than posting duplicates. The repair PR targets the original PR's source branch; merging it therefore adds the documentation commit to the original PR automatically.

The comment uses the same GitHub token as PR creation and requires `pull-requests: write` permission. The example consumer workflow passes `github.event.pull_request.number`. This integration is covered by mocked API tests; it has not been exercised against a live GitHub repository.
