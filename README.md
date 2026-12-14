# Self-Healing Technical Documentation

A reusable Docker-based GitHub Action and Python CLI that detects potentially affected Markdown sections after Python changes and can create a conservative documentation-repair PR.

## Current capabilities

- Git-based comparison of base and head commits.
- Python AST extraction of public module-level functions and direct class members.
- Markdown section parsing and symbol-to-section candidate matching.
- JSON report and GitHub Actions step summary.
- Optional `auto_pr` mode for a narrow, deterministic repair: a single changed **string** default argument on a public module-level function, where exactly one line in a matching Markdown section describes a default and contains the old value.
- Creates a separate `bot/docs-repair-<run-id>` branch and opens a PR targeting the feature branch that triggered the workflow.

## Important limitations

This is **not AI verification** and does not safely repair arbitrary prose. It does not prove behavioural equivalence. Unsupported or ambiguous changes are left untouched. The initial repair rule supports simple string defaults only; nested/class methods, deleted files, complex expressions, multiple changed defaults, ambiguous documentation and non-default behaviour changes are not auto-repaired.

The generated PR is a proposal and must be reviewed. The tool never merges it automatically.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pytest
```

## Consumer repository setup

Copy `examples/consumer-repo/.github/workflows/documentation-review.yml` into the target repository and replace `YOUR_GITHUB_USERNAME`.

The workflow is triggered by pull requests targeting `main`. The Docker action reads the token from GitHub Actions' automatic `INPUT_GITHUB_TOKEN` environment variable; it is not passed as a command-line argument. It checks out the PR head commit, runs the action in `auto_pr` mode for same-repository PRs, and requests `contents: write` and `pull-requests: write` permission through the workflow token. After creating the repair PR, the action posts or updates a uniquely marked comment on the original PR. Reruns update the existing comment instead of adding duplicates. Fork PRs remain report-only because their workflow token cannot safely push branches or create repair PRs.

For a same-repository PR, the action can push a repair branch and open a second PR targeting the original feature branch. Fork-originated PRs generally receive a read-only `GITHUB_TOKEN`; automatic repair is therefore not supported for forks by this workflow. Do not switch to `pull_request_target` or expose write tokens to untrusted PR code.

The bot-created PR may not trigger other workflows using `GITHUB_TOKEN`; this is a GitHub anti-recursion safeguard. Review the generated PR manually.

## Modes

- `report`: detection only; no writes, no token required.
- `auto_pr`: apply only supported deterministic repairs, open a separate PR targeting the original PR source branch, and post (or update) a bot comment on the original PR with the repair PR link and a change summary. When the repair PR is merged, its commit becomes part of the original PR source branch automatically.

## Security

Use least-privilege permissions. Never execute target-repository code. Do not use `pull_request_target` for this workflow. For production, pin third-party actions to reviewed full commit SHAs and consider a dedicated GitHub App installation token with narrowly scoped repository access.
