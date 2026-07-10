import os
import re
from pathlib import Path

SUPPORTED_EXTENSIONS = {
    ".opus", ".ogg", ".oga", ".mp3", ".m4a", ".mp4", ".aac", ".wav",
    ".flac", ".webm", ".mpeg", ".mpga", ".3gp",
}


def sanitize_filename(name: str | None, fallback: str = "audio") -> str:
    value = Path(name or fallback).name
    value = re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" .")
    return value[:160] or fallback


def safe_join(base: Path, filename: str) -> Path:
    target = (base / sanitize_filename(filename)).resolve()
    base_resolved = base.resolve()
    if os.path.commonpath([base_resolved, target]) != str(base_resolved):
        raise ValueError("Invalid path")
    return target


def is_supported_extension(name: str | None) -> bool:
    if not name:
        return True
    suffix = Path(name).suffix.lower()
    return suffix in SUPPORTED_EXTENSIONS or suffix == ""


def split_telegram_text(text: str, limit: int = 3900) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()
    return chunks


def format_duration(seconds: float | None) -> str:
    seconds = int(seconds or 0)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"
