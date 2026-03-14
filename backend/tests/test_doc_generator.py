import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch, call

import pytest

from app.schemas.repo import FileChunk, FileInfo, GeneratedDocs, ChunkSummary
from app.services.doc_generator import (
    generate_docs_single,
    summarize_chunk,
    combine_summaries,
    _parse_json,
)

VALID_FINAL_DOCS = {
    "architecture_overview": "A FastAPI-based web service.",
    "service_descriptions": [
        {"name": "UserService", "file_path": "app/services.py", "description": "Manages users."}
    ],
    "api_endpoints": [
        {"method": "GET", "path": "/users", "description": "List users.", "file_path": "app/routes.py"}
    ],
}

VALID_CHUNK_RESPONSE = {
    "summary": "Handles user routes and models.",
    "services": [
        {"name": "UserService", "file_path": "app/services.py", "description": "Manages users."}
    ],
    "endpoints": [
        {"method": "GET", "path": "/users", "description": "List users.", "file_path": "app/routes.py"}
    ],
}


def _mock_claude(text: str) -> MagicMock:
    block = SimpleNamespace(text=text)
    message = SimpleNamespace(content=[block])
    client = MagicMock()
    client.messages.create.return_value = message
    return client


def _chunk(label: str = "src", n_files: int = 1) -> FileChunk:
    files = [FileInfo(path=f"src/file_{i}.py", content="pass", size_bytes=4) for i in range(n_files)]
    return FileChunk(label=label, files=files, total_chars=sum(len(f.content) for f in files))


# ---------------------------------------------------------------------------
# _parse_json
# ---------------------------------------------------------------------------

class TestParseJson:
    def test_plain_json(self):
        assert _parse_json('{"a": 1}') == {"a": 1}

    def test_strips_fences(self):
        assert _parse_json('```json\n{"a": 1}\n```') == {"a": 1}

    def test_raises_on_garbage(self):
        with pytest.raises(json.JSONDecodeError):
            _parse_json("not json")


# ---------------------------------------------------------------------------
# Phase 1: summarize_chunk
# ---------------------------------------------------------------------------

class TestSummarizeChunk:
    @patch("app.services.doc_generator.anthropic.Anthropic")
    def test_returns_chunk_summary(self, mock_cls):
        mock_cls.return_value = _mock_claude(json.dumps(VALID_CHUNK_RESPONSE))

        result = summarize_chunk(_chunk())

        assert isinstance(result, ChunkSummary)
        assert result.label == "src"
        assert "routes" in result.summary
        assert len(result.services) == 1
        assert len(result.endpoints) == 1

    @patch("app.services.doc_generator.anthropic.Anthropic")
    def test_handles_bad_json_gracefully(self, mock_cls):
        mock_cls.return_value = _mock_claude("not valid json at all")

        result = summarize_chunk(_chunk())

        assert isinstance(result, ChunkSummary)
        assert result.services == []
        assert result.endpoints == []


# ---------------------------------------------------------------------------
# Phase 2: combine_summaries
# ---------------------------------------------------------------------------

class TestCombineSummaries:
    @patch("app.services.doc_generator.anthropic.Anthropic")
    def test_produces_final_docs(self, mock_cls):
        mock_cls.return_value = _mock_claude(json.dumps(VALID_FINAL_DOCS))

        summaries = [
            ChunkSummary(label="src", summary="App code.", services=[], endpoints=[]),
            ChunkSummary(label="tests", summary="Tests.", services=[], endpoints=[]),
        ]

        result = combine_summaries("https://github.com/t/r", "src/\ntests/", summaries)

        assert isinstance(result, GeneratedDocs)
        assert "FastAPI" in result.architecture_overview

    @patch("app.services.doc_generator.anthropic.Anthropic")
    def test_raises_on_bad_json(self, mock_cls):
        mock_cls.return_value = _mock_claude("garbage")

        with pytest.raises(ValueError, match="Failed to parse"):
            combine_summaries("https://github.com/t/r", "", [])


# ---------------------------------------------------------------------------
# generate_docs_single — routing logic
# ---------------------------------------------------------------------------

class TestGenerateDocsSingle:
    @patch("app.services.doc_generator._call_claude")
    def test_single_chunk_skips_map_reduce(self, mock_call):
        mock_call.return_value = json.dumps(VALID_FINAL_DOCS)

        result = generate_docs_single("https://github.com/t/r", "tree", [_chunk()])

        assert isinstance(result, GeneratedDocs)
        assert mock_call.call_count == 1  # single call, no map step

    @patch("app.services.doc_generator._call_claude")
    def test_multi_chunk_uses_map_reduce(self, mock_call):
        # 1 preflight + 2 chunk summaries + 1 reduce = 4 calls
        mock_call.side_effect = [
            "ok",  # preflight model check
            json.dumps(VALID_CHUNK_RESPONSE),
            json.dumps(VALID_CHUNK_RESPONSE),
            json.dumps(VALID_FINAL_DOCS),
        ]

        result = generate_docs_single(
            "https://github.com/t/r",
            "tree",
            [_chunk("src"), _chunk("tests")],
        )

        assert isinstance(result, GeneratedDocs)
        assert mock_call.call_count == 4  # 1 preflight + 2 map + 1 reduce
