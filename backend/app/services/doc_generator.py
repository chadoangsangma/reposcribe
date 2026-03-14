"""Two-phase LLM documentation generator.

Phase 1 (map):   Summarize each file chunk independently.
Phase 2 (reduce): Combine chunk summaries + repo tree into final docs.
"""

import json
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

import anthropic

from app.config import settings
from app.schemas.repo import ChunkSummary, FileChunk, GeneratedDocs

logger = logging.getLogger(__name__)

MAP_MODEL = "claude-haiku-4-5-20251001"  # cheap + fast for chunk summaries
REDUCE_MODEL = "claude-sonnet-4-5"       # capable for final synthesis

CHUNK_SYSTEM = (
    "You are a code analyst. You read source files and produce structured JSON "
    "summaries. Be concise and factual — describe only what the code does."
)

REDUCE_SYSTEM = (
    "You are an expert software architect. You synthesize per-module summaries "
    "into cohesive project documentation. Be concise, accurate, and well-structured."
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_json(raw: str) -> dict:
    """Strip optional markdown fences and parse JSON."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text[: text.rfind("```")]
    return json.loads(text)


def _call_claude(system: str, user: str, model: str, max_tokens: int = 4096) -> str:
    """Single Claude API call. Returns the text content."""
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return message.content[0].text


# ---------------------------------------------------------------------------
# Phase 1: Map — summarize each chunk
# ---------------------------------------------------------------------------

_CHUNK_PROMPT = """\
Summarize the following group of source files from a repository.

## Group: {label}

{files_text}

---

Return a JSON object (no markdown fences) with this exact structure:

{{
  "summary": "2-3 sentence description of what this module/group does.",
  "services": [
    {{
      "name": "Service or class name",
      "file_path": "path/to/file",
      "description": "One-line description."
    }}
  ],
  "endpoints": [
    {{
      "method": "GET",
      "path": "/example",
      "description": "What it does.",
      "file_path": "path/to/file"
    }}
  ]
}}

If no services or endpoints exist in these files, return empty lists."""


def _build_files_text(chunk: FileChunk) -> str:
    max_chars = settings.chunk_max_chars
    sections: list[str] = []
    budget = max_chars
    for f in chunk.files:
        content = f.content
        # Truncate individual files that are very large
        if len(content) > budget:
            content = content[:budget] + "\n... (truncated)"
        section = f"### {f.path}\n```\n{content}\n```"
        sections.append(section)
        budget -= len(section)
        if budget <= 0:
            break
    return "\n\n".join(sections)


def summarize_chunk(chunk: FileChunk) -> ChunkSummary:
    """Summarize a single file chunk via the Claude API."""
    files_text = _build_files_text(chunk)
    prompt = _CHUNK_PROMPT.format(label=chunk.label, files_text=files_text)

    raw = _call_claude(CHUNK_SYSTEM, prompt, model=MAP_MODEL, max_tokens=2048)

    try:
        data = _parse_json(raw)
    except (json.JSONDecodeError, KeyError):
        logger.error("Bad chunk JSON for %s: %s", chunk.label, raw[:300])
        data = {"summary": raw[:500], "services": [], "endpoints": []}

    return ChunkSummary(
        label=chunk.label,
        summary=data.get("summary", ""),
        services=data.get("services", []),
        endpoints=data.get("endpoints", []),
    )


def summarize_chunks_parallel(
    chunks: list[FileChunk],
    on_chunk_done: "Callable[[str, int, int], None] | None" = None,
) -> list[ChunkSummary]:
    """Summarize all chunks with bounded concurrency."""
    max_workers = min(settings.max_concurrent_chunks, len(chunks))
    summaries: list[ChunkSummary] = []
    completed = 0
    total = len(chunks)

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(summarize_chunk, c): c.label for c in chunks}
        for future in as_completed(futures):
            label = futures[future]
            try:
                summaries.append(future.result())
                logger.info("Summarized chunk: %s", label)
            except Exception:
                logger.exception("Failed to summarize chunk: %s", label)
                summaries.append(ChunkSummary(
                    label=label,
                    summary="(summarization failed)",
                    services=[],
                    endpoints=[],
                ))
            completed += 1
            if on_chunk_done:
                on_chunk_done(label, completed, total)

    return summaries


# ---------------------------------------------------------------------------
# Phase 2: Reduce — combine summaries into final docs
# ---------------------------------------------------------------------------

_REDUCE_PROMPT = """\
You are given per-module summaries of a codebase along with its folder structure.
Combine them into final project documentation.

## Repository
{repo_url}

## Folder Structure
```
{tree}
```

## Module Summaries
{summaries_text}

---

Return a JSON object (no markdown fences) with this exact structure:

{{
  "architecture_overview": "A 2-4 paragraph description of the overall architecture, \
tech stack, and how components relate to each other.",
  "service_descriptions": [
    {{
      "name": "Service or module name",
      "file_path": "path/to/file",
      "description": "What this service does and its responsibilities."
    }}
  ],
  "api_endpoints": [
    {{
      "method": "GET",
      "path": "/api/example",
      "description": "What this endpoint does.",
      "file_path": "path/to/file"
    }}
  ]
}}

Deduplicate any services or endpoints that appear in multiple summaries.
If no API endpoints exist, return an empty list for api_endpoints."""


def combine_summaries(
    repo_url: str,
    tree: str,
    summaries: list[ChunkSummary],
) -> GeneratedDocs:
    """Combine chunk summaries into the final documentation."""
    parts: list[str] = []
    for s in summaries:
        block = f"### {s.label}\n{s.summary}"
        if s.services:
            block += f"\nServices: {json.dumps(s.services)}"
        if s.endpoints:
            block += f"\nEndpoints: {json.dumps(s.endpoints)}"
        parts.append(block)

    summaries_text = "\n\n".join(parts)

    prompt = _REDUCE_PROMPT.format(
        repo_url=repo_url,
        tree=tree,
        summaries_text=summaries_text,
    )

    raw = _call_claude(REDUCE_SYSTEM, prompt, model=REDUCE_MODEL, max_tokens=4096)

    try:
        data = _parse_json(raw)
    except json.JSONDecodeError:
        logger.error("Bad reduce JSON: %s", raw[:500])
        raise ValueError("Failed to parse final documentation from Claude response")

    return GeneratedDocs(**data)


# ---------------------------------------------------------------------------
# Public entry point (kept for single-chunk repos / backwards compat)
# ---------------------------------------------------------------------------

def _verify_model_access(model: str) -> None:
    """Quick check that the API key can reach the model. Raises early if not."""
    try:
        _call_claude("You are a test.", "Reply with: ok", model=model, max_tokens=4)
    except anthropic.NotFoundError:
        raise ValueError(
            f"Model '{model}' is not available on your Anthropic plan. "
            "Check your API key and billing at console.anthropic.com."
        )


def generate_docs_single(
    repo_url: str,
    tree: str,
    chunks: list[FileChunk],
    on_chunk_done: "Callable[[str, int, int], None] | None" = None,
) -> GeneratedDocs:
    """Small-repo fast path: if everything fits in one chunk, skip the reduce step."""
    # Verify model access before spending credits on chunk summarization
    if len(chunks) > 1:
        _verify_model_access(REDUCE_MODEL)

    if len(chunks) == 1:
        chunk = chunks[0]
        files_text = _build_files_text(chunk)

        prompt = f"""\
Analyze the following repository and generate documentation.

## Repository
{repo_url}

## Folder Structure
```
{tree}
```

## Key Files
{files_text}

---

Return a JSON object (no markdown fences) with this exact structure:

{{
  "architecture_overview": "A 2-4 paragraph description of the overall architecture, \
tech stack, and how components relate to each other.",
  "service_descriptions": [
    {{
      "name": "Service or module name",
      "file_path": "path/to/file",
      "description": "What this service does and its responsibilities."
    }}
  ],
  "api_endpoints": [
    {{
      "method": "GET",
      "path": "/api/example",
      "description": "What this endpoint does.",
      "file_path": "path/to/file"
    }}
  ]
}}

If no API endpoints are found, return an empty list.
If no distinct services are found, describe the main modules instead."""

        raw = _call_claude(REDUCE_SYSTEM, prompt, model=REDUCE_MODEL, max_tokens=4096)
        try:
            data = _parse_json(raw)
        except json.JSONDecodeError:
            logger.error("Bad single-shot JSON: %s", raw[:500])
            raise ValueError("Failed to parse documentation from Claude response")
        return GeneratedDocs(**data)

    # Multi-chunk: map → reduce
    summaries = summarize_chunks_parallel(chunks, on_chunk_done=on_chunk_done)
    return combine_summaries(repo_url, tree, summaries)
