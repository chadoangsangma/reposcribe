import pytest
from pydantic import ValidationError

from app.schemas.repo import AnalyzeRepoRequest


class TestAnalyzeRepoRequest:
    def test_valid_url(self):
        req = AnalyzeRepoRequest(repo_url="https://github.com/owner/repo")
        assert req.repo_url == "https://github.com/owner/repo"

    def test_strips_trailing_slash(self):
        req = AnalyzeRepoRequest(repo_url="https://github.com/owner/repo/")
        assert req.repo_url == "https://github.com/owner/repo"

    def test_rejects_non_github_url(self):
        with pytest.raises(ValidationError, match="Only public GitHub HTTPS URLs"):
            AnalyzeRepoRequest(repo_url="https://gitlab.com/owner/repo")

    def test_rejects_missing_repo_name(self):
        with pytest.raises(ValidationError, match="owner/repo"):
            AnalyzeRepoRequest(repo_url="https://github.com/owner")

    def test_rejects_empty_segments(self):
        with pytest.raises(ValidationError, match="owner/repo"):
            AnalyzeRepoRequest(repo_url="https://github.com//repo")

    def test_accepts_url_with_subpath(self):
        req = AnalyzeRepoRequest(repo_url="https://github.com/owner/repo/tree/main")
        assert req.repo_url == "https://github.com/owner/repo/tree/main"
