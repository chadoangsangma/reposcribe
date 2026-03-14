from app.database import (
    create_analysis,
    find_cached,
    get_analysis,
    list_analyses,
    mark_completed,
    mark_failed,
)
from app.schemas.repo import GeneratedDocs


MOCK_DOCS = GeneratedDocs(
    architecture_overview="Test arch.",
    service_descriptions=[],
    api_endpoints=[],
)


class TestDatabase:
    def test_create_and_get(self):
        aid = create_analysis("https://github.com/test/repo")
        row = get_analysis(aid)
        assert row is not None
        assert row["repo_url"] == "https://github.com/test/repo"
        assert row["status"] == "pending"

    def test_mark_completed(self):
        aid = create_analysis("https://github.com/test/repo")
        mark_completed(aid, MOCK_DOCS)
        row = get_analysis(aid)
        assert row["status"] == "completed"
        assert row["docs_json"] is not None
        assert row["completed_at"] is not None

    def test_mark_failed(self):
        aid = create_analysis("https://github.com/test/repo")
        mark_failed(aid, "something broke")
        row = get_analysis(aid)
        assert row["status"] == "failed"
        assert row["error"] == "something broke"

    def test_find_cached_returns_latest_completed(self):
        url = "https://github.com/test/repo"
        aid1 = create_analysis(url)
        mark_completed(aid1, MOCK_DOCS)

        aid2 = create_analysis(url)
        mark_failed(aid2, "oops")

        cached = find_cached(url)
        assert cached is not None
        assert cached["id"] == aid1

    def test_find_cached_returns_none_when_no_match(self):
        assert find_cached("https://github.com/nonexistent/repo") is None

    def test_list_analyses(self):
        create_analysis("https://github.com/a/repo")
        create_analysis("https://github.com/b/repo")

        items = list_analyses()
        assert len(items) == 2
        assert items[0]["repo_url"] == "https://github.com/b/repo"  # most recent first

    def test_list_analyses_respects_limit(self):
        for i in range(5):
            create_analysis(f"https://github.com/test/repo-{i}")

        items = list_analyses(limit=3)
        assert len(items) == 3

    def test_get_nonexistent_returns_none(self):
        assert get_analysis("nonexistent") is None
