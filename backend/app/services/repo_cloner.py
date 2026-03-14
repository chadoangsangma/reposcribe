import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from git import Repo
from git.exc import GitCommandError

from app.config import settings


class CloneError(Exception):
    pass


@contextmanager
def cloned_repo(repo_url: str) -> Generator[Path, None, None]:
    """Clone a GitHub repo into a temp directory and clean up on exit."""
    clone_dir = settings.clone_base_path / uuid.uuid4().hex
    clone_dir.mkdir(parents=True, exist_ok=True)

    try:
        Repo.clone_from(
            repo_url,
            str(clone_dir),
            depth=1,
            single_branch=True,
            env={"GIT_TERMINAL_PROMPT": "0"},
        )
        yield clone_dir
    except GitCommandError as exc:
        raise CloneError(f"Failed to clone repository: {exc.stderr}") from exc
    finally:
        shutil.rmtree(clone_dir, ignore_errors=True)
