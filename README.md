# Self-Healing Technical Documentation

**Detect documentation drift in pull requests. Propose conservative fixes before changes are merged.**

Self-Healing Technical Documentation is a reusable **Docker-based GitHub Action** and **Python CLI** that compares Python code changes with Markdown documentation, reports potentially outdated sections, and—when a narrowly defined repair is unambiguous—opens a separate documentation-repair pull request.

The repair PR targets the **original feature branch**, not `main`. The original PR receives a comment linking to the proposed fix, so developers can review and merge the documentation change into their ongoing work.

> **Current scope:** Deterministic analysis and rule-based repair. This project does **not** currently use an LLM, verify arbitrary documentation claims, or automatically merge changes.

## 🎥 Working demo

**[▶ Watch the end-to-end demo]**
https://github.com/user-attachments/assets/8e81f61b-8fd7-4c5f-bc80-dcda65a49a04

The recording demonstrates **cross-repository usage**: a separate consumer repository calls the reusable GitHub Action hosted in this repository using `uses: kushagra1429/self-healing-documents@main`. On a pull request in the consumer repository, the action identifies a supported Python-to-Markdown documentation mismatch, proposes a conservative edit, opens a **separate repair PR targeting the original feature branch**, and comments on the original PR with a link to the repair.

The demo is an example of a supported deterministic repair—not a claim that all Python changes or arbitrary documentation can be fixed automatically.

> **Video setup:** Add your recording at `assets/self-healing-docs-demo.mp4` (exact path and capitalization). The link above works once the file is committed to the repository. Standard README Markdown links to the MP4; inline video playback is not guaranteed on GitHub. For a large recording, consider compressing it or using a GitHub-hosted video attachment instead of adding a large binary to Git history.

## How it works

```text
Developer opens or updates a PR
            |
            v
Compare base and head commits
            |
            v
Parse changed Python code (AST)
            |
            v
Match affected symbols to Markdown sections
            |
            v
Generate JSON report and Actions summary
            |
            +-----------------------------+
            |                             |
       report mode                  auto_pr mode
       (read-only)                       |
                                         v
                              Check strict repair rules
                                         |
                              +----------+----------+
                              |                     |
                         No safe match          Safe match
                              |                     |
                         Report only          Create repair branch
                                                    |
                                                    v
                                           Open repair PR targeting
                                           original feature branch
                                                    |
                                                    v
                                           Comment on original PR
                                                    |
                                                    v
                                           Developer reviews/merges
```

### Example

A developer changes:

```python
# Before
def create_user(role="admin"):
    return {"role": role}

# After
def create_user(role="viewer"):
    return {"role": role}
```

But the Markdown documentation still says:

```markdown
The default role for create_user is admin.
```

For this supported, unambiguous case, the action can propose:

```diff
-The default role for create_user is admin.
+The default role for create_user is viewer.
```

The proposed change is submitted as a **separate PR for human review**. It is not silently merged.

## Features

- **Git-aware change detection:** Compare base and head commits to identify changed Python files.
- **Python AST analysis:** Extract public module-level functions and direct class members for change analysis.
- **Markdown-aware matching:** Parse sections and identify documentation that may refer to changed symbols.
- **Reviewable reporting:** Produce a JSON report and a GitHub Actions step summary.
- **Conservative auto-repair:** Propose a deterministic edit only for a supported, unambiguous changed string default argument.
- **GitHub PR integration:** Push a `bot/docs-repair-<run-id>` branch and open a repair PR against the original feature branch.
- **Original PR notification:** Post or update a marked comment with the repair PR link and change summary, avoiding duplicate notices on reruns.
- **Safe fallback:** Leave unsupported or ambiguous documentation unchanged and report the findings instead.

## Quick start: use the GitHub Action in your repository

You do **not** need to copy the Python source or Dockerfile into your application repository. Add a workflow that references this reusable action.

### 1. Prepare your repository

Your repository should contain Python source files and Markdown documentation, such as `README.md` or files under `docs/`.

This action is designed to run **on pull requests before they are merged**. For automatic repair, the PR must originate from a branch in the same repository. Fork-originated PRs use report-only mode.

### 2. Enable GitHub Actions pull-request creation

In the **repository where you want to run the action**, open:

**Settings → Actions → General → Workflow permissions**

- Ensure the workflow can receive the permissions it requests. The example below explicitly requests `contents: write` and `pull-requests: write`.
- Enable **Allow GitHub Actions to create and approve pull requests**.
- Save the settings.

If this option is unavailable or disabled, an organization or enterprise policy may control it. Automatic PR creation will fail until that policy permits it.

### 3. Add the workflow

Create this file in your application repository:

`.github/workflows/documentation-review.yml`

You can also copy the maintained example from:

[`examples/consumer-repo/.github/workflows/documentation-review.yml`](examples/consumer-repo/.github/workflows/documentation-review.yml)

```yaml
name: Self-Healing Documentation Review

on:
  pull_request:
    branches: [main]
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: write
  pull-requests: write

jobs:
  documentation-review:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout PR code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          ref: ${{ github.event.pull_request.head.sha }}

      - name: Detect and propose documentation repairs
        uses: kushagra1429/self-healing-documents@main
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        with:
          base: ${{ github.event.pull_request.base.sha }}
          head: ${{ github.event.pull_request.head.sha }}
          docs: README.md
          repair-mode: ${{ github.event.pull_request.head.repo.full_name == github.repository && 'auto_pr' || 'report' }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          github-repository: ${{ github.repository }}
          github-base-branch: ${{ github.event.pull_request.head.ref }}
          github-run-id: ${{ github.run_id }}
          github-pr-number: ${{ github.event.pull_request.number }}
```

**Customize before committing:**

- Change `branches: [main]` if your repository uses another target branch.
- Change `docs: README.md` to the Markdown paths you want analyzed (for example, `"README.md docs"`).
- For detection only, set `repair-mode: report` and remove the write-token configuration; use read-only permissions instead.
- For production, pin the action and `actions/checkout` to reviewed full commit SHAs rather than moving tags or `@main`.

The `env: GH_TOKEN` mapping supplies the token to the CLI in the Docker container. The `github-token` input is also provided for compatibility with the action's input handling. The token is **not** passed as a command-line argument.

> **Security note:** This example enables write permissions for the workflow job. Use it only with a reviewed, trusted action and an appropriate repository trust model. The action must not execute code from the PR. Fork PRs remain report-only; do not switch to `pull_request_target` or expose write credentials to untrusted PR code.

### 4. Open a test pull request

On a feature branch in your application repository:

1. Change a supported Python function's **string default argument**, such as `role="admin"` to `role="viewer"`.
2. Leave a matching Markdown sentence describing the old default unchanged.
3. Push the branch and open a PR targeting `main`.
4. Open the PR's **Checks** tab and inspect the **Self-Healing Documentation Review** workflow.

For an unambiguous supported change, the action should:

1. Detect the changed Python function and the potentially outdated Markdown section.
2. Generate its report and Actions step summary.
3. Create a `bot/docs-repair-<run-id>` branch containing the proposed Markdown edit.
4. Open a **second PR targeting your feature branch**.
5. Post or update a comment on your original PR linking to the repair PR.

Review the repair PR, then merge it if the change is correct. Because its base is the original feature branch, the documentation fix becomes part of the original PR. The original PR can then be reviewed and merged through your normal process.

**A repair PR is not guaranteed for every detected finding.** If the edit is unsupported or ambiguous, the action reports the issue without modifying documentation.

## Operating modes

| Mode | Behavior | GitHub write access |
| --- | --- | --- |
| `report` | Analyze changes and produce findings; never edit or push documentation. | Not required |
| `auto_pr` | Perform only supported deterministic repairs, open a separate repair PR, and notify the original PR. | Required for same-repository PRs |

For fork-originated PRs, use `report` mode. The example workflow selects the mode automatically.

## Current repair rules and limitations

The current automatic repair is deliberately narrow. It applies only when all relevant safety conditions are met, including:

- A **single changed string default argument** on a **public module-level Python function**.
- A matching Markdown section with **exactly one unambiguous line** describing the previous default value.
- A conservative replacement of that documented value with the new value.

The action does **not** currently auto-repair:

- Arbitrary prose or semantic/behavioral changes.
- Nested functions or class methods.
- Complex default expressions or multiple changed defaults.
- Deleted files or ambiguous documentation references.
- Documentation where the correct edit cannot be established by the deterministic rule.

AST parsing and symbol matching help identify **potentially affected** documentation. They do not establish semantic correctness or prove behavioral equivalence. A generated PR is a suggestion and always requires human review.

## Local development

Requires Python 3.12 (recommended), Git, and a working Python environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest -v
```

The Python CLI can also run locally against a Git repository. For the available command-line options, run:

```bash
python -m self_healing_docs.cli --help
```

Use `report` mode for local inspection unless you have intentionally configured a supported GitHub authentication and PR workflow.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `Unrecognized named-value: 'github'` in `action.yml` | Docker action `runs.args` should reference defined `inputs.*`; pass `github.repository` and `github.run_id` from the consumer workflow. |
| Git diff fails inside Docker | Ensure checkout uses `fetch-depth: 0`; inspect Git stderr; verify the container trusts `/github/workspace` as a Git safe directory. |
| `auto_pr mode requires GH_TOKEN or GITHUB_TOKEN` | Confirm the workflow passes `env: GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` or the action reads its `github-token` input. |
| `403: GitHub Actions is not permitted to create or approve pull requests` | Enable the pull-request creation setting under **Settings → Actions → General → Workflow permissions**. |
| No repair PR appears | Check whether the findings meet the strict repair rules; detection alone does not imply a safe automatic edit. |
| Bot-created PR does not start another workflow | PRs and commits created using `GITHUB_TOKEN` generally do not trigger new workflow runs; this is GitHub's anti-recursion behavior. |

## Security and design principles

- **Human-in-the-loop:** No automatic merge of generated repair PRs.
- **Conservative edits:** Skip uncertain changes instead of guessing.
- **Least privilege:** Request only the permissions required for the selected mode.
- **No execution of application code:** Analyze source rather than importing or running target-repository modules.
- **Fork safety:** Do not grant untrusted fork PRs write access.
- **Supply-chain hygiene:** Pin third-party actions to reviewed full commit SHAs in production; consider a narrowly scoped GitHub App token for advanced deployments.

## Roadmap

**Next milestone: LLM-assisted documentation analysis and repair.**

Planned exploration includes:

- Understanding code changes beyond simple string-default updates.
- Proposing context-aware documentation edits for more complex changes.
- Improving symbol-to-documentation matching and reducing irrelevant findings.
- Validating suggestions against structured checks before creating a PR.
- Preserving deterministic safety gates and human approval for proposed changes.

LLM functionality is **planned, not implemented**. The current system is rule-based by design.

## Project status

The deterministic GitHub Actions workflow has been exercised end-to-end in a demo repository, including creation of a repair PR and notification on the original PR. This is an early-stage developer tool with intentionally limited repair coverage; evaluate generated suggestions before adopting it in production.

## Contributing

Issues, suggestions, and pull requests are welcome—especially ideas for safer repair rules, better documentation matching, test coverage, and evaluation methods for future LLM-assisted changes.
