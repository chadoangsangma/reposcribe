import pytest

from app.schemas.repo import FileInfo
from app.services.chunker import build_chunks


def _file(path: str, size: int = 100) -> FileInfo:
    return FileInfo(path=path, content="x" * size, size_bytes=size)


class TestBuildChunks:
    def test_single_small_group(self):
        files = [_file("README.md", 50), _file("setup.py", 50)]
        chunks = build_chunks(files)
        assert len(chunks) == 1
        assert chunks[0].label == "."
        assert len(chunks[0].files) == 2

    def test_groups_by_top_level_dir(self):
        files = [
            _file("src/main.py"),
            _file("src/routes.py"),
            _file("tests/test_main.py"),
        ]
        chunks = build_chunks(files)
        labels = {c.label for c in chunks}
        assert "src" in labels
        assert "tests" in labels

    def test_splits_oversized_group(self, monkeypatch):
        from app.config import settings
        monkeypatch.setattr(settings, "chunk_max_chars", 300)

        files = [_file(f"src/file_{i}.py", 100) for i in range(5)]
        chunks = build_chunks(files)
        assert len(chunks) > 1
        for c in chunks:
            assert c.total_chars <= 350  # small overhead from path headers

    def test_root_files_come_first(self):
        files = [
            _file("zzz/deep.py"),
            _file("README.md"),
            _file("aaa/first.py"),
        ]
        chunks = build_chunks(files)
        assert chunks[0].label == "."

    def test_oversized_single_file_gets_own_chunk(self, monkeypatch):
        from app.config import settings
        monkeypatch.setattr(settings, "chunk_max_chars", 200)

        files = [
            _file("src/small.py", 50),
            _file("src/huge.py", 500),
            _file("src/other.py", 50),
        ]
        chunks = build_chunks(files)
        huge_chunks = [c for c in chunks if any("huge" in f.path for f in c.files)]
        assert len(huge_chunks) == 1
        assert len(huge_chunks[0].files) == 1

    def test_empty_input(self):
        assert build_chunks([]) == []
