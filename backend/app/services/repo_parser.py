from pathlib import Path

from app.config import settings
from app.schemas.repo import FileInfo, RepoContext

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "vendor",
    "target",
    ".idea",
    ".vscode",
}

IMPORTANT_PATTERNS = [
    # Documentation
    "README*",
    "CONTRIBUTING*",
    "ARCHITECTURE*",
    "docs/**/*.md",
    # Python
    "**/*routes*.py",
    "**/*router*.py",
    "**/*views*.py",
    "**/*models*.py",
    "**/*schemas*.py",
    "**/*services*.py",
    "**/*controller*.py",
    "**/main.py",
    "**/app.py",
    "**/settings.py",
    "**/config.py",
    "pyproject.toml",
    "setup.py",
    "requirements*.txt",
    # JavaScript / TypeScript
    "**/*routes*.ts",
    "**/*routes*.js",
    "**/*controller*.ts",
    "**/*controller*.js",
    "**/*model*.ts",
    "**/*model*.js",
    "**/*service*.ts",
    "**/*service*.js",
    "package.json",
    "tsconfig.json",
    # Go
    "**/*handler*.go",
    "**/*router*.go",
    "**/*service*.go",
    "**/main.go",
    "go.mod",
    # Infra
    "Dockerfile",
    "docker-compose*.yml",
    "docker-compose*.yaml",
    "**/openapi*.json",
    "**/openapi*.yaml",
    "**/swagger*.json",
    "**/swagger*.yaml",
]


def build_tree(root: Path, prefix: str = "", max_depth: int = 4, _depth: int = 0) -> str:
    """Build a textual directory tree, skipping ignored dirs."""
    if _depth >= max_depth:
        return ""

    lines: list[str] = []
    try:
        entries = sorted(root.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except PermissionError:
        return ""

    dirs = [e for e in entries if e.is_dir() and e.name not in SKIP_DIRS]
    files = [e for e in entries if e.is_file()]

    for entry in files:
        lines.append(f"{prefix}{entry.name}")

    for entry in dirs:
        lines.append(f"{prefix}{entry.name}/")
        subtree = build_tree(entry, prefix=prefix + "  ", max_depth=max_depth, _depth=_depth + 1)
        if subtree:
            lines.append(subtree)

    return "\n".join(lines)


def collect_important_files(root: Path) -> list[FileInfo]:
    """Glob for important files and read their contents."""
    seen: set[Path] = set()
    files: list[FileInfo] = []
    max_size = settings.max_file_size_kb * 1024

    for pattern in IMPORTANT_PATTERNS:
        for path in root.glob(pattern):
            resolved = path.resolve()
            if resolved in seen or not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue

            seen.add(resolved)
            size = path.stat().st_size
            if size > max_size:
                continue

            try:
                content = path.read_text(errors="replace")
            except (OSError, UnicodeDecodeError):
                continue

            rel_path = str(path.relative_to(root))
            files.append(FileInfo(path=rel_path, content=content, size_bytes=size))

            if len(files) >= settings.max_files:
                return files

    return files


def parse_repo(repo_url: str, repo_path: Path) -> RepoContext:
    """Parse a cloned repo into a structured context for the LLM."""
    tree = build_tree(repo_path)
    files = collect_important_files(repo_path)
    return RepoContext(repo_url=repo_url, tree=tree, files=files)
