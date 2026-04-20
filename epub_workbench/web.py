from __future__ import annotations

import io
from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import Flask, jsonify, render_template, request, send_file

from .exporters import export_json, export_markdown, export_text
from .parser import EpubParseError, parse_epub
from .session_store import SessionStore


def create_app(runtime_root: Path | None = None) -> Flask:
    package_root = Path(__file__).resolve().parent
    project_root = package_root.parent
    app = Flask(
        __name__,
        template_folder=str(project_root / "templates"),
        static_folder=str(project_root / "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

    runtime_root = runtime_root or (project_root / "runtime")
    store = SessionStore(runtime_root)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/api/books")
    def upload_book():
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return jsonify({"error": "Please choose an EPUB file first."}), 400
        if not uploaded.filename.lower().endswith(".epub"):
            return jsonify({"error": "Only .epub uploads are supported."}), 400

        with NamedTemporaryFile(delete=False, suffix=".epub") as tmp:
            uploaded.save(tmp)
            temp_path = Path(tmp.name)

        try:
            book = parse_epub(temp_path)
            session_id = store.create_session(temp_path, book)
            return jsonify(_book_response(store.get_book(session_id)))
        except EpubParseError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            temp_path.unlink(missing_ok=True)

    @app.get("/api/books/<session_id>")
    def get_book(session_id: str):
        try:
            book = store.get_book(session_id)
        except FileNotFoundError:
            return jsonify({"error": "Book session not found."}), 404
        return jsonify(_book_response(book))

    @app.get("/api/books/<session_id>/chapters/<int:chapter_index>")
    def get_chapter(session_id: str, chapter_index: int):
        mode = _mode_from_request()
        try:
            book = store.get_book(session_id)
        except FileNotFoundError:
            return jsonify({"error": "Book session not found."}), 404

        chapters = book["chapters"]
        if chapter_index < 0 or chapter_index >= len(chapters):
            return jsonify({"error": "Chapter not found."}), 404

        chapter = chapters[chapter_index]
        storage_mode = _storage_mode(mode)
        text = chapter["raw_text"] if storage_mode == "raw" else chapter["clean_text"]
        return jsonify(
            {
                "index": chapter["index"],
                "title": chapter["title"],
                "mode": mode,
                "text": text,
                "word_count": chapter[f"{storage_mode}_word_count"],
                "paragraph_count": chapter[f"{storage_mode}_paragraph_count"],
                "image_count": chapter[f"{storage_mode}_image_count"],
                "source_path": chapter["source_path"],
                "is_nav": chapter["is_nav"],
            }
        )

    @app.get("/download/<session_id>.<fmt>")
    def download_book(session_id: str, fmt: str):
        mode = _mode_from_request()
        fmt = fmt.lower()
        try:
            book = store.get_book(session_id)
        except FileNotFoundError:
            return jsonify({"error": "Book session not found."}), 404

        if fmt == "md":
            content = export_markdown(book, mode)
            mime = "text/markdown; charset=utf-8"
        elif fmt == "txt":
            content = export_text(book, mode)
            mime = "text/plain; charset=utf-8"
        elif fmt == "json":
            content = export_json(book, mode)
            mime = "application/json; charset=utf-8"
        else:
            return jsonify({"error": "Unsupported export format."}), 400

        stem = _safe_stem(book.get("title") or "book")
        return send_file(
            io.BytesIO(content.encode("utf-8")),
            mimetype=mime,
            as_attachment=True,
            download_name=f"{stem}-{mode}.{fmt}",
        )

    return app


def _book_response(book: dict) -> dict:
    chapters = book["chapters"]
    return {
        "session_id": book["session_id"],
        "title": book.get("title"),
        "creator": book.get("creator"),
        "language": book.get("language"),
        "source_file": book.get("source_file"),
        "chapter_count": len(chapters),
        "chapter_titles": [chapter["title"] for chapter in chapters],
        "stats": {
            "raw_words": sum(chapter["raw_word_count"] for chapter in chapters),
            "clean_words": sum(chapter["clean_word_count"] for chapter in chapters),
            "images": sum(chapter["raw_image_count"] for chapter in chapters),
        },
        "chapters": [
            {
                "index": chapter["index"],
                "title": chapter["title"],
                "source_path": chapter["source_path"],
                "is_nav": chapter["is_nav"],
                "raw_word_count": chapter["raw_word_count"],
                "clean_word_count": chapter["clean_word_count"],
                "raw_paragraph_count": chapter["raw_paragraph_count"],
                "clean_paragraph_count": chapter["clean_paragraph_count"],
            }
            for chapter in chapters
        ],
    }


def _mode_from_request() -> str:
    mode = request.args.get("mode", "raw").lower()
    return "light" if mode == "light" else "raw"


def _storage_mode(mode: str) -> str:
    return "raw" if mode == "raw" else "clean"


def _safe_stem(text: str) -> str:
    filtered = "".join(char if char.isalnum() else "-" for char in text.strip())
    collapsed = "-".join(part for part in filtered.split("-") if part)
    return collapsed or "book"
