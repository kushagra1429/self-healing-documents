import json
import urllib.error
import urllib.request

def create_pull_request(token: str, repository: str, head: str, base: str, title: str, body: str):
    if not token:
        raise ValueError("A GitHub token is required to create a repair pull request")
    if repository.count("/") != 1:
        raise ValueError("Repository must be in OWNER/REPO format")
    payload = json.dumps({
        "title": title, "head": head, "base": base, "body": body,
        "draft": False
    }).encode()
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repository}/pulls",
        data=payload,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "self-healing-docs"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"GitHub PR creation failed ({exc.code}): {detail}") from exc


def upsert_repair_comment(token: str, repository: str, pull_request_number: int,
                         repair_pull_request: dict, repairs):
    """Create or update this tool's comment on the original application PR."""
    if not token:
        raise ValueError("A GitHub token is required to comment on the original pull request")
    if repository.count("/") != 1:
        raise ValueError("Repository must be in OWNER/REPO format")
    if not pull_request_number:
        raise ValueError("The original pull request number is required to post a repair comment")

    marker = "<!-- self-healing-docs:repair-notice -->"
    details = "\n".join(
        f"- `{r.documentation_file}:{r.line_number}` — `{r.symbol}`: "
        f"`{r.old_line.strip()}` → `{r.new_line.strip()}`"
        for r in repairs
    )
    body = (
        f"{marker}\n"
        "## Self-Healing Documentation: repair proposed\n\n"
        "Documentation drift was detected in this pull request, and a separate repair pull request has been opened.\n\n"
        f"**[Review the documentation repair PR #{repair_pull_request['number']}]({repair_pull_request['html_url']})**\n\n"
        "### Proposed changes\n" + (details or "- See the repair PR diff for the exact changes.") +
        "\n\n**Next step:** Review and merge the repair PR if the changes are correct. "
        "Once merged, its documentation commit will automatically become part of this PR's source branch.\n\n"
        "No changes have been made directly to your branch by this repair workflow."
    )
    base_url = f"https://api.github.com/repos/{repository}/issues/{pull_request_number}/comments"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "self-healing-docs"
    }

    def request_json(url: str, method: str = "GET", payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read().decode()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise RuntimeError(f"GitHub comment API failed ({exc.code}): {detail}") from exc

    comments = request_json(base_url + "?per_page=100")
    existing = next((c for c in comments if marker in c.get("body", "")), None)
    if existing:
        return request_json(
            f"https://api.github.com/repos/{repository}/issues/comments/{existing['id']}",
            method="PATCH", payload={"body": body}
        )
    return request_json(base_url, method="POST", payload={"body": body})
