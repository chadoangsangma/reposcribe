from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str
    clone_base_dir: str = "/tmp/repo-docs-ai"
    max_file_size_kb: int = 100
    max_files: int = 200
    request_timeout_seconds: int = 300

    # Chunking
    chunk_max_chars: int = 30_000
    max_concurrent_chunks: int = 4

    # Database
    database_path: str = "repo_docs.db"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def clone_base_path(self) -> Path:
        return Path(self.clone_base_dir)


settings = Settings()
