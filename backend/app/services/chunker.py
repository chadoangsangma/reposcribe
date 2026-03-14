"""Groups parsed files into chunks that fit within the LLM context budget."""

from collections import defaultdict

from app.config import settings
from app.schemas.repo import FileChunk, FileInfo


def _top_level_dir(path: str) -> str:
    """Return the first path component, or '.' for root-level files."""
    parts = path.split("/")
    return parts[0] if len(parts) > 1 else "."


def _file_chars(f: FileInfo) -> int:
    """Estimate prompt chars for one file: path header + content + fences."""
    return len(f.path) + len(f.content) + 20


def _split_oversized_group(label: str, files: list[FileInfo], max_chars: int) -> list[FileChunk]:
    """Split a group of files into chunks that each fit within max_chars."""
    chunks: list[FileChunk] = []
    current_files: list[FileInfo] = []
    current_chars = 0
    part = 1

    for f in files:
        cost = _file_chars(f)

        # Single file exceeds budget — give it its own chunk (it will be
        # truncated at prompt-build time, but at least it won't block others).
        if cost > max_chars:
            if current_files:
                chunks.append(FileChunk(
                    label=f"{label} (part {part})",
                    files=current_files,
                    total_chars=current_chars,
                ))
                part += 1
                current_files = []
                current_chars = 0
            chunks.append(FileChunk(
                label=f"{label}/{f.path.split('/')[-1]}",
                files=[f],
                total_chars=cost,
            ))
            continue

        if current_chars + cost > max_chars and current_files:
            chunks.append(FileChunk(
                label=f"{label} (part {part})",
                files=current_files,
                total_chars=current_chars,
            ))
            part += 1
            current_files = []
            current_chars = 0

        current_files.append(f)
        current_chars += cost

    if current_files:
        suffix = f" (part {part})" if part > 1 else ""
        chunks.append(FileChunk(
            label=f"{label}{suffix}",
            files=current_files,
            total_chars=current_chars,
        ))

    return chunks


def build_chunks(files: list[FileInfo]) -> list[FileChunk]:
    """Group files by top-level directory, then split into right-sized chunks."""
    max_chars = settings.chunk_max_chars

    # Group by top-level dir
    groups: dict[str, list[FileInfo]] = defaultdict(list)
    for f in files:
        groups[_top_level_dir(f.path)].append(f)

    # Sort groups so root files come first, then alphabetical
    sorted_labels = sorted(groups.keys(), key=lambda k: (k != ".", k))

    chunks: list[FileChunk] = []
    for label in sorted_labels:
        group_files = groups[label]
        total = sum(_file_chars(f) for f in group_files)

        if total <= max_chars:
            chunks.append(FileChunk(
                label=label,
                files=group_files,
                total_chars=total,
            ))
        else:
            chunks.extend(_split_oversized_group(label, group_files, max_chars))

    return chunks
