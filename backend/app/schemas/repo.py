from pydantic import BaseModel, Field, field_validator


class AnalyzeRepoRequest(BaseModel):
    repo_url: str = Field(
        ...,
        examples=["https://github.com/tiangolo/fastapi"],
    )

    @field_validator("repo_url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v.startswith("https://github.com/"):
            raise ValueError("Only public GitHub HTTPS URLs are supported")
        parts = v.removeprefix("https://github.com/").split("/")
        if len(parts) < 2 or not all(parts[:2]):
            raise ValueError("URL must be in the format https://github.com/owner/repo")
        return v


class FileInfo(BaseModel):
    path: str
    content: str
    size_bytes: int


class FileChunk(BaseModel):
    """A group of related files small enough for a single LLM call."""
    label: str
    files: list[FileInfo]
    total_chars: int


class ChunkSummary(BaseModel):
    """LLM-generated summary of one chunk."""
    label: str
    summary: str
    services: list[dict]
    endpoints: list[dict]


class RepoContext(BaseModel):
    repo_url: str
    tree: str
    files: list[FileInfo]


class GeneratedDocs(BaseModel):
    architecture_overview: str
    service_descriptions: list[dict]
    api_endpoints: list[dict]


class AnalyzeRepoResponse(BaseModel):
    repo_url: str
    documentation: GeneratedDocs
    cached: bool = False


class AnalysisSummary(BaseModel):
    id: str
    repo_url: str
    status: str
    created_at: str
    completed_at: str | None = None
