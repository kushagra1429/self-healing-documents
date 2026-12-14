import argparse
import json
import os
import sys
from pathlib import Path
from self_healing_docs.analysis.analyzer import analyze
from self_healing_docs.repair.default_value_repair import propose_default_value_repairs, apply_repairs
from self_healing_docs.repair.git_repair import create_repair_branch_and_pr
from self_healing_docs.integrations.github import upsert_repair_comment

def main():
    p = argparse.ArgumentParser(description="Find and optionally repair documentation affected by Python changes")
    p.add_argument("--repo", default=".")
    p.add_argument("--base", required=True)
    p.add_argument("--head", default="HEAD")
    p.add_argument("--docs", nargs="+", default=["README.md", "docs"])
    p.add_argument("--output")
    p.add_argument("--repair-mode", choices=["report", "auto_pr"], default="report")
    p.add_argument("--github-repository", default=os.getenv("GITHUB_REPOSITORY"))
    p.add_argument("--github-base-branch", default=os.getenv("GITHUB_PR_HEAD_REF"))
    p.add_argument("--github-run-id", default=os.getenv("GITHUB_RUN_ID", "manual"))
    p.add_argument("--github-pr-number", default=os.getenv("GITHUB_PR_NUMBER", ""))
    a = p.parse_args()
    try:
        repo = Path(a.repo).resolve()
        docs = [part for item in a.docs for part in item.split()]
        changes, findings = analyze(repo, a.base, a.head, docs)
        repairs = []
        pr = None
        if a.repair_mode == "auto_pr":
            token = token = (
                os.getenv("INPUT_GITHUB-TOKEN")
                or os.getenv("INPUT_GITHUB_TOKEN")
                or os.getenv("GH_TOKEN")
                or os.getenv("GITHUB_TOKEN")
            )
            if not token:
                raise ValueError(
                    "auto_pr mode requires a GitHub token. "
                    "Pass github-token to the action."
                )
            # if not token:
            #     raise ValueError("auto_pr mode requires GH_TOKEN or GITHUB_TOKEN")
            if not a.github_repository or not a.github_base_branch:
                raise ValueError("auto_pr mode requires repository and PR head branch context")
            repairs = propose_default_value_repairs(repo, a.base, a.head, findings)
            if repairs:
                files = apply_repairs(repo, repairs)
                pr = create_repair_branch_and_pr(repo, files, token, a.github_repository,
                                                 a.github_base_branch, a.github_run_id, repairs)
                if pr and a.github_pr_number:
                    comment = upsert_repair_comment(token, a.github_repository, int(a.github_pr_number), pr, repairs)
                    pr["initial_pr_comment_id"] = comment.get("id")
        report = {
            "schema_version": "1.1", "base": a.base, "head": a.head,
            "changes": [vars(x) for x in changes],
            "findings": [x.to_dict() for x in findings],
            "repairs": [vars(x) for x in repairs],
            "repair_mode": a.repair_mode,
            "pull_request": {"url": pr.get("html_url"), "number": pr.get("number"),
                             "initial_pr_comment_id": pr.get("initial_pr_comment_id")} if pr else None
        }
        rendered = json.dumps(report, indent=2) + "\n"
        if a.output:
            out = Path(a.output)
            out = out if out.is_absolute() else repo / out
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
        summary = os.getenv("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("## Self-Healing Documentation Review\n\n")
                f.write(f"Found **{len(findings)} candidate(s)** for human review.\n")
                f.write(f"Generated **{len(repairs)} conservative repair(s)**.\n")
                for x in findings:
                    f.write(f"- `{x.documentation_file}:{x.section_start_line}` — `{x.symbol}` ({x.change_type})\n")
                if pr:
                    f.write(f"\n[Open documentation repair PR]({pr['html_url']})\n")
                    if pr.get("initial_pr_comment_id"):
                        f.write("A notice was posted or updated on the original pull request.\n")
        return 0
    except Exception as e:
        print(f"self-healing-docs: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
