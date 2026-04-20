from __future__ import annotations

import json
from typing import Any


def export_markdown(book: dict[str, Any], mode: str) -> str:
    storage_mode = _storage_mode(mode)
    lines: list[str] = []
    title = book.get("title") or "Untitled Book"
    lines.append(f"# {title}")
    lines.append("")
    if book.get("creator"):
        lines.append(f"_Author: {book['creator']}_")
        lines.append("")

    for chapter in book["chapters"]:
        lines.append(f"## {chapter['title']}")
        lines.append("")
        lines.append(_chapter_text(chapter, storage_mode))
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def export_text(book: dict[str, Any], mode: str) -> str:
    storage_mode = _storage_mode(mode)
    lines: list[str] = []
    title = book.get("title") or "Untitled Book"
    lines.append(title)
    if book.get("creator"):
        lines.append(f"Author: {book['creator']}")
    lines.append("=" * max(12, len(title)))
    lines.append("")

    for chapter in book["chapters"]:
        lines.append(chapter["title"])
        lines.append("-" * max(8, len(chapter["title"])))
        lines.append(_chapter_text(chapter, storage_mode))
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def export_json(book: dict[str, Any], mode: str) -> str:
    storage_mode = _storage_mode(mode)
    payload = {
        "title": book.get("title"),
        "creator": book.get("creator"),
        "language": book.get("language"),
        "chapter_count": len(book["chapters"]),
        "chapters": [
            {
                "index": chapter["index"],
                "title": chapter["title"],
                "source_path": chapter["source_path"],
                "is_nav": chapter["is_nav"],
                "word_count": chapter[f"{storage_mode}_word_count"],
                "text": _chapter_text(chapter, storage_mode),
            }
            for chapter in book["chapters"]
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _chapter_text(chapter: dict[str, Any], mode: str) -> str:
    key = "raw_text" if mode == "raw" else "clean_text"
    return chapter.get(key, "").strip()


def _storage_mode(mode: str) -> str:
    return "raw" if mode == "raw" else "clean"
