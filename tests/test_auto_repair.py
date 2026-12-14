import subprocess
from pathlib import Path
from self_healing_docs.analysis.analyzer import analyze
from self_healing_docs.repair.default_value_repair import propose_default_value_repairs, apply_repairs

def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()

def make_repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.com")
    (tmp_path / "app.py").write_text('def create_user(role="admin"):\n    return role\n')
    (tmp_path / "README.md").write_text("# Users\n\nThe default role for create_user is admin.\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    base = git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "app.py").write_text('def create_user(role="viewer"):\n    return role\n')
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "change default")
    head = git(tmp_path, "rev-parse", "HEAD")
    return base, head

def test_proposes_and_applies_unambiguous_string_default_repair(tmp_path):
    base, head = make_repo(tmp_path)
    _, findings = analyze(tmp_path, base, head, ["README.md"])
    repairs = propose_default_value_repairs(tmp_path, base, head, findings)
    assert len(repairs) == 1
    assert repairs[0].old_value == "admin"
    assert repairs[0].new_value == "viewer"
    files = apply_repairs(tmp_path, repairs)
    assert files == ["README.md"]
    assert "default role for create_user is viewer" in (tmp_path / "README.md").read_text()

def test_does_not_repair_ambiguous_default_lines(tmp_path):
    base, head = make_repo(tmp_path)
    (tmp_path / "README.md").write_text(
        "# Users\nThe default role for create_user is admin.\nAnother default role is admin.\n"
    )
    _, findings = analyze(tmp_path, base, head, ["README.md"])
    repairs = propose_default_value_repairs(tmp_path, base, head, findings)
    assert repairs == []

def test_does_not_repair_when_old_value_is_not_documented(tmp_path):
    base, head = make_repo(tmp_path)
    (tmp_path / "README.md").write_text("# Users\nThe default role for create_user is owner.\n")
    _, findings = analyze(tmp_path, base, head, ["README.md"])
    assert propose_default_value_repairs(tmp_path, base, head, findings) == []
