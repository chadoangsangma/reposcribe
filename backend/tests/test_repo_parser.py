from pathlib import Path

from app.services.repo_parser import build_tree, collect_important_files


def _make_file(base: Path, rel_path: str, content: str = "# placeholder") -> Path:
    path = base / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


class TestBuildTree:
    def test_lists_files_and_dirs(self, tmp_path: Path):
        _make_file(tmp_path, "README.md")
        _make_file(tmp_path, "src/main.py")

        tree = build_tree(tmp_path)
        assert "README.md" in tree
        assert "src/" in tree
        assert "main.py" in tree

    def test_skips_ignored_dirs(self, tmp_path: Path):
        _make_file(tmp_path, "node_modules/package/index.js")
        _make_file(tmp_path, "src/app.py")

        tree = build_tree(tmp_path)
        assert "node_modules" not in tree
        assert "app.py" in tree

    def test_respects_max_depth(self, tmp_path: Path):
        _make_file(tmp_path, "a/b/c/d/e/deep.py")

        tree = build_tree(tmp_path, max_depth=2)
        assert "deep.py" not in tree

    def test_empty_dir(self, tmp_path: Path):
        empty = tmp_path / "empty"
        empty.mkdir()
        tree = build_tree(empty)
        assert tree == ""


class TestCollectImportantFiles:
    def test_finds_readme(self, tmp_path: Path):
        _make_file(tmp_path, "README.md", "# My Project")

        files = collect_important_files(tmp_path)
        paths = [f.path for f in files]
        assert "README.md" in paths

    def test_finds_nested_routes(self, tmp_path: Path):
        _make_file(tmp_path, "app/api/routes.py", "from fastapi import APIRouter")

        files = collect_important_files(tmp_path)
        paths = [f.path for f in files]
        assert "app/api/routes.py" in paths

    def test_skips_files_in_ignored_dirs(self, tmp_path: Path):
        _make_file(tmp_path, "node_modules/some_pkg/models.py", "x = 1")

        files = collect_important_files(tmp_path)
        paths = [f.path for f in files]
        assert not any("node_modules" in p for p in paths)

    def test_skips_oversized_files(self, tmp_path: Path, monkeypatch):
        from app.config import settings

        monkeypatch.setattr(settings, "max_file_size_kb", 1)  # 1 KB limit
        _make_file(tmp_path, "README.md", "x" * 2048)  # 2 KB

        files = collect_important_files(tmp_path)
        assert len(files) == 0

    def test_deduplicates_files(self, tmp_path: Path):
        # main.py matches both "**/main.py" and potentially other patterns
        _make_file(tmp_path, "main.py", "app = FastAPI()")

        files = collect_important_files(tmp_path)
        main_files = [f for f in files if f.path == "main.py"]
        assert len(main_files) == 1
