from unittest.mock import patch
from self_healing_docs.integrations.github import create_pull_request

def test_create_pull_request_sends_expected_payload():
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return b'{"html_url":"https://github.com/o/r/pull/1","number":1}'
    with patch("urllib.request.urlopen", return_value=Response()) as mocked:
        result = create_pull_request("token", "o/r", "bot/branch", "feature/change", "title", "body")
    assert result["number"] == 1
    request = mocked.call_args.args[0]
    assert request.full_url == "https://api.github.com/repos/o/r/pulls"


def test_repair_comment_is_created_on_initial_pr():
    from types import SimpleNamespace
    from self_healing_docs.integrations.github import upsert_repair_comment

    class Response:
        def __init__(self, payload): self.payload = payload
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self):
            import json
            return json.dumps(self.payload).encode()

    repair_pr = {"html_url": "https://github.com/o/r/pull/42", "number": 42}
    repair = SimpleNamespace(documentation_file="docs/api.md", line_number=8,
                             symbol="get_user", old_line="Default: 'old'", new_line="Default: 'new'")
    with patch("urllib.request.urlopen", side_effect=[Response([]), Response({"id": 99})]) as mocked:
        result = upsert_repair_comment("token", "o/r", 7, repair_pr, [repair])

    assert result["id"] == 99
    request = mocked.call_args_list[1].args[0]
    assert request.full_url == "https://api.github.com/repos/o/r/issues/7/comments"
    assert request.get_method() == "POST"
    import json
    payload = json.loads(request.data)
    assert "https://github.com/o/r/pull/42" in payload["body"]
    assert "Once merged" in payload["body"]
    assert "<!-- self-healing-docs:repair-notice -->" in payload["body"]


def test_repair_comment_updates_existing_bot_comment_instead_of_duplicating():
    from types import SimpleNamespace
    from self_healing_docs.integrations.github import upsert_repair_comment

    class Response:
        def __init__(self, payload): self.payload = payload
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self):
            import json
            return json.dumps(self.payload).encode()

    existing = [{"id": 123, "body": "<!-- self-healing-docs:repair-notice --> old notice"}]
    repair_pr = {"html_url": "https://github.com/o/r/pull/42", "number": 42}
    repair = SimpleNamespace(documentation_file="docs/api.md", line_number=8,
                             symbol="get_user", old_line="Default: 'old'", new_line="Default: 'new'")
    with patch("urllib.request.urlopen", side_effect=[Response(existing), Response({"id": 123})]) as mocked:
        result = upsert_repair_comment("token", "o/r", 7, repair_pr, [repair])

    assert result["id"] == 123
    request = mocked.call_args_list[1].args[0]
    assert request.full_url == "https://api.github.com/repos/o/r/issues/comments/123"
    assert request.get_method() == "PATCH"
