from app import github
from app.config import settings
from app.github import inspect_repo


def test_safe_readonly_repository_inspection(monkeypatch):
    monkeypatch.setattr(settings, "allowed_repositories", "owner/project")

    class MockGitHub:
        def __init__(self, repo):
            assert repo == "owner/project"

        def files(self):
            return "main", [
                {"path": "src/sample.py"},
                {"path": "src/bad.py"},
                {"path": "src/style.css"},
            ]

        def content(self, path, ref):
            assert ref == "main"
            if path == "src/sample.py":
                return "try:\n    risky()\nexcept:\n    pass\n", "abc123"
            return "def broken(\n", "xyz456"

    monkeypatch.setattr(github, "GitHub", MockGitHub)
    pages, tests, findings, proposals = inspect_repo("owner/project")
    assert pages == ["src/sample.py", "src/bad.py"]
    assert [f.title for f in findings] == [
        "Silently swallowed exception",
        "Python syntax error",
    ]
    assert len(proposals) == 1
    assert "raise" in proposals[0].replacement
    assert proposals[0].status == "pending"
    assert proposals[0].base_sha == "abc123"


def test_source_change_blocks_github_write(monkeypatch):
    monkeypatch.setattr(settings, "allowed_repositories", "owner/project")
    monkeypatch.setattr(settings, "github_token", "test-value-not-real")
    import pytest
    from app.models import Proposal

    api = github.GitHub("owner/project")
    calls = []

    def fake(method, path="", **kwargs):
        calls.append(method)
        return {"default_branch": "main"}

    monkeypatch.setattr(api, "call", fake)
    monkeypatch.setattr(api, "content", lambda *args: ("changed", "new-sha"))
    p = Proposal(
        title="Test",
        finding_id="f",
        path="src/example.py",
        replacement="x=1",
        base_sha="old-sha",
    )
    with pytest.raises(ValueError, match="source changed"):
        api.pull_request(p, "12345678")
    assert calls == ["GET"]
