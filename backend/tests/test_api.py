import json
from unittest.mock import patch

from app.schemas.repo import AnalyzeRepoResponse, GeneratedDocs


MOCK_DOCS = GeneratedDocs(
    architecture_overview="Test architecture.",
    service_descriptions=[],
    api_endpoints=[],
)

MOCK_RESPONSE = AnalyzeRepoResponse(
    repo_url="https://github.com/test/repo",
    documentation=MOCK_DOCS,
)


class TestHealthEndpoint:
    def test_health_returns_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestAnalyzeRepoEndpoint:
    @patch("app.api.routes.analyze_repo", return_value=MOCK_RESPONSE)
    def test_success(self, mock_pipeline, client):
        resp = client.post(
            "/api/analyze-repo",
            json={"repo_url": "https://github.com/test/repo"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["repo_url"] == "https://github.com/test/repo"
        assert "architecture_overview" in body["documentation"]

    def test_rejects_invalid_url(self, client):
        resp = client.post(
            "/api/analyze-repo",
            json={"repo_url": "https://gitlab.com/test/repo"},
        )
        assert resp.status_code == 422

    def test_rejects_missing_body(self, client):
        resp = client.post("/api/analyze-repo", json={})
        assert resp.status_code == 422

    @patch("app.api.routes.analyze_repo", side_effect=ValueError("parse failed"))
    def test_returns_502_on_generation_error(self, mock_pipeline, client):
        resp = client.post(
            "/api/analyze-repo",
            json={"repo_url": "https://github.com/test/repo"},
        )
        assert resp.status_code == 502

    @patch("app.api.routes.analyze_repo", side_effect=RuntimeError("boom"))
    def test_returns_500_on_unexpected_error(self, mock_pipeline, client):
        resp = client.post(
            "/api/analyze-repo",
            json={"repo_url": "https://github.com/test/repo"},
        )
        assert resp.status_code == 500
