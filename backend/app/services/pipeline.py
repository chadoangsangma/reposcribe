import json
import logging
from typing import Callable, Generator

from app.schemas.repo import AnalyzeRepoResponse
from app.services.chunker import build_chunks
from app.services.doc_generator import generate_docs_single
from app.services.repo_cloner import cloned_repo
from app.services.repo_parser import parse_repo

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, str, dict | None], None]


def _noop_progress(step: str, message: str, data: dict | None = None) -> None:
    pass


def analyze_repo(
    repo_url: str,
    on_progress: ProgressCallback = _noop_progress,
) -> AnalyzeRepoResponse:
    """Full pipeline: clone -> parse -> chunk -> summarize -> combine."""
    logger.info("Starting analysis for %s", repo_url)
    on_progress("cloning", "Cloning repository...")

    with cloned_repo(repo_url) as repo_path:
        logger.info("Cloned to %s", repo_path)
        on_progress("parsing", "Analyzing folder structure and key files...")

        ctx = parse_repo(repo_url, repo_path)
        logger.info(
            "Parsed repo: %d files, tree length %d chars",
            len(ctx.files),
            len(ctx.tree),
        )

        chunks = build_chunks(ctx.files)
        chunk_labels = [c.label for c in chunks]
        logger.info("Split into %d chunk(s): %s", len(chunks), chunk_labels)
        on_progress(
            "chunked",
            f"Split into {len(chunks)} chunk(s) for analysis",
            {"chunks": chunk_labels},
        )

        def chunk_done_callback(label: str, current: int, total: int) -> None:
            on_progress(
                "summarizing",
                f"Analyzed {current} of {total} sections",
                {"current": current, "total": total},
            )

        on_progress("summarizing", f"Analyzing {len(chunks)} section(s) with AI...")
        docs = generate_docs_single(
            ctx.repo_url,
            ctx.tree,
            chunks,
            on_chunk_done=chunk_done_callback,
        )
        logger.info("Documentation generated successfully")
        on_progress("done", "Documentation generated successfully")

    return AnalyzeRepoResponse(repo_url=repo_url, documentation=docs)
