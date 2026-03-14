import json
import logging
import queue
import signal
import threading
from contextlib import contextmanager
from typing import Generator

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.config import settings
from app.database import (
    create_analysis,
    find_cached,
    get_analysis,
    list_analyses,
    mark_completed,
    mark_failed,
)
from app.schemas.repo import (
    AnalysisSummary,
    AnalyzeRepoRequest,
    AnalyzeRepoResponse,
    GeneratedDocs,
)
from app.services.pipeline import analyze_repo
from app.services.repo_cloner import CloneError

logger = logging.getLogger(__name__)
router = APIRouter()


class AnalysisTimeout(Exception):
    pass


@contextmanager
def timeout(seconds: int) -> Generator[None, None, None]:
    """SIGALRM-based timeout. Silently becomes a no-op off the main thread."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def _raise(signum: int, frame: object) -> None:
        raise AnalysisTimeout(f"Analysis timed out after {seconds}s")

    prev = signal.signal(signal.SIGALRM, _raise)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev)


# ---------------------------------------------------------------------------
# Original endpoint (kept for backwards compat / simple clients)
# ---------------------------------------------------------------------------

@router.post("/analyze-repo", response_model=AnalyzeRepoResponse)
def analyze_repository(request: AnalyzeRepoRequest) -> AnalyzeRepoResponse:
    """Clone a public GitHub repo, analyze it, and return generated documentation."""
    # Check cache first
    cached = find_cached(request.repo_url)
    if cached:
        docs = GeneratedDocs(**json.loads(cached["docs_json"]))
        return AnalyzeRepoResponse(repo_url=request.repo_url, documentation=docs, cached=True)

    analysis_id = create_analysis(request.repo_url)
    try:
        with timeout(settings.request_timeout_seconds):
            result = analyze_repo(request.repo_url)
        mark_completed(analysis_id, result.documentation)
        return result
    except CloneError as exc:
        mark_failed(analysis_id, str(exc))
        logger.warning("Clone failed for %s: %s", request.repo_url, exc)
        raise HTTPException(status_code=400, detail=str(exc))
    except AnalysisTimeout as exc:
        mark_failed(analysis_id, str(exc))
        logger.warning("Timeout analyzing %s: %s", request.repo_url, exc)
        raise HTTPException(status_code=504, detail=str(exc))
    except ValueError as exc:
        mark_failed(analysis_id, str(exc))
        logger.error("Doc generation failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception:
        mark_failed(analysis_id, "Internal server error")
        logger.exception("Unexpected error analyzing %s", request.repo_url)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# SSE streaming endpoint — sends progress events, then the final result
# ---------------------------------------------------------------------------

def _sse_event(event: str, data: dict) -> str:
    """Format a single SSE event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/analyze-repo/stream")
def analyze_repository_stream(request: AnalyzeRepoRequest) -> StreamingResponse:
    """Stream progress updates via SSE, ending with the final documentation."""

    # Check cache first — return immediately if we have results
    cached = find_cached(request.repo_url)
    if cached:
        docs = GeneratedDocs(**json.loads(cached["docs_json"]))
        result = AnalyzeRepoResponse(repo_url=request.repo_url, documentation=docs, cached=True)

        def cached_response() -> Generator[str, None, None]:
            yield _sse_event("progress", {"step": "done", "message": "Loaded from cache"})
            yield _sse_event("result", result.model_dump())

        return StreamingResponse(
            cached_response(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    analysis_id = create_analysis(request.repo_url)
    progress_queue: queue.Queue[dict | None] = queue.Queue()

    def on_progress(step: str, message: str, data: dict | None = None) -> None:
        progress_queue.put({"step": step, "message": message, **(data or {})})

    def generate() -> Generator[str, None, None]:
        result_holder: list[AnalyzeRepoResponse | None] = [None]
        error_holder: list[Exception | None] = [None]

        def run_pipeline() -> None:
            try:
                result_holder[0] = analyze_repo(request.repo_url, on_progress=on_progress)
            except Exception as exc:
                error_holder[0] = exc
            finally:
                progress_queue.put(None)

        thread = threading.Thread(target=run_pipeline, daemon=True)
        thread.start()

        while True:
            item = progress_queue.get()
            if item is None:
                break
            yield _sse_event("progress", item)

        thread.join()

        if error_holder[0] is not None:
            exc = error_holder[0]
            detail = str(exc) if isinstance(exc, (CloneError, ValueError)) else "Internal server error"
            if not isinstance(exc, (CloneError, ValueError)):
                logger.exception("Unexpected error in stream", exc_info=exc)
            mark_failed(analysis_id, detail)
            yield _sse_event("error", {"detail": detail})
        elif result_holder[0] is not None:
            mark_completed(analysis_id, result_holder[0].documentation)
            yield _sse_event("result", result_holder[0].model_dump())
        else:
            mark_failed(analysis_id, "No result produced")
            yield _sse_event("error", {"detail": "No result produced"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# History endpoints
# ---------------------------------------------------------------------------

@router.get("/analyses", response_model=list[AnalysisSummary])
def get_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    """List past analyses."""
    return list_analyses(limit=limit, offset=offset)


@router.get("/analyses/{analysis_id}")
def get_analysis_by_id(analysis_id: str) -> dict:
    """Get a specific analysis by ID, including docs if completed."""
    row = get_analysis(analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found")

    result: dict = {
        "id": row["id"],
        "repo_url": row["repo_url"],
        "status": row["status"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }

    if row["status"] == "completed" and row["docs_json"]:
        result["documentation"] = json.loads(row["docs_json"])
    if row["status"] == "failed" and row["error"]:
        result["error"] = row["error"]

    return result
