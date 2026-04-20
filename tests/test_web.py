from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from epub_workbench.web import create_app
from tests.test_parser import _build_sample_epub


class WebTests(unittest.TestCase):
    def test_upload_preview_and_download(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            runtime_root = Path(tmp_dir) / "runtime"
            sample_epub = Path(tmp_dir) / "sample.epub"
            _build_sample_epub(sample_epub)

            app = create_app(runtime_root=runtime_root)
            app.testing = True
            client = app.test_client()

            with sample_epub.open("rb") as handle:
                response = client.post(
                    "/api/books",
                    data={"file": (handle, "sample.epub")},
                    content_type="multipart/form-data",
                )
            self.assertEqual(response.status_code, 200)
            payload = response.get_json()
            assert payload is not None
            session_id = payload["session_id"]

            chapter_response = client.get(f"/api/books/{session_id}/chapters/0?mode=light")
            self.assertEqual(chapter_response.status_code, 200)
            chapter_payload = chapter_response.get_json()
            assert chapter_payload is not None
            self.assertEqual(chapter_payload["mode"], "light")
            self.assertIn("First paragraph.", chapter_payload["text"])

            download = client.get(f"/download/{session_id}.json?mode=light")
            self.assertEqual(download.status_code, 200)
            self.assertEqual(download.mimetype, "application/json")
            self.assertIn(b"Sample Book", download.data)


if __name__ == "__main__":
    unittest.main()
