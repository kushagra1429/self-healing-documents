
import subprocess
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    """Execute a Git command and provide useful diagnostics on failure."""

    command = ["git", "-C", str(repo), *args]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Git command failed (exit {result.returncode})\n"
            f"Command: {' '.join(command)}\n"
            f"stderr: {result.stderr.strip()}\n"
            f"stdout: {result.stdout.strip()}"
        )

    return result.stdout.strip()


def changed_python_paths(
    repo: Path,
    base: str,
    head: str,
) -> list[str]:
    """Return Python files changed between base and head."""

    out = git(
        repo,
        "diff",
        "--name-only",
        "--diff-filter=ACMR",
        f"{base}...{head}",
        "--",
        "*.py",
    )

    return sorted(
        set(x for x in out.splitlines() if x)
    )


def file_at_ref(
    repo: Path,
    ref: str,
    path: str,
) -> str | None:
    """Read a file at a Git revision, or return None if it doesn't exist."""

    result = subprocess.run(
        ["git", "-C", str(repo), "show", f"{ref}:{path}"],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        return None

    return result.stdout
