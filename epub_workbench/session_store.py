from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any


class SessionStore:
    def __init__(self, root: Path):
        self.root = root
        self.upload_root = root / "uploads"
        self.session_root = root / "sessions"
        self.upload_root.mkdir(parents=True, exist_ok=True)
        self.session_root.mkdir(parents=True, exist_ok=True)

    def create_session(self, source_file: Path, book: dict[str, Any]) -> str:
        session_id = uuid.uuid4().hex
        session_dir = self.session_root / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        target_file = self.upload_root / f"{session_id}{source_file.suffix.lower()}"
        shutil.copy2(source_file, target_file)

        payload = dict(book)
        payload["source_file"] = str(target_file)
        payload["session_id"] = session_id

        with (session_dir / "book.json").open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

        return session_id

    def get_book(self, session_id: str) -> dict[str, Any]:
        session_file = self.session_root / session_id / "book.json"
        if not session_file.exists():
            raise FileNotFoundError(session_id)
        with session_file.open("r", encoding="utf-8") as handle:
            return json.load(handle)
