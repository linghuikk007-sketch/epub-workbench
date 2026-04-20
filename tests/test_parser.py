from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from epub_workbench.exporters import export_markdown
from epub_workbench.parser import parse_epub


class ParserTests(unittest.TestCase):
    def test_parse_epub_preserves_spine_order_and_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            epub_path = Path(tmp_dir) / "sample.epub"
            _build_sample_epub(epub_path)

            book = parse_epub(epub_path)

        self.assertEqual(book["title"], "Sample Book")
        self.assertEqual(book["creator"], "Example Author")
        self.assertEqual(len(book["chapters"]), 2)
        self.assertEqual(book["chapters"][0]["title"], "Chapter One")
        self.assertIn("First paragraph.", book["chapters"][0]["raw_text"])
        self.assertIn("[Image: OPS/images/figure1.jpg]", book["chapters"][0]["raw_text"])
        self.assertEqual(book["chapters"][1]["title"], "Chapter Two")
        markdown = export_markdown(book, "raw")
        self.assertIn("# Sample Book", markdown)
        self.assertIn("## Chapter Two", markdown)


def _build_sample_epub(epub_path: Path) -> None:
    container_xml = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""
    content_opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Sample Book</dc:title>
    <dc:creator>Example Author</dc:creator>
    <dc:language>en</dc:language>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="c1" href="chapter1.xhtml" media-type="application/xhtml+xml"/>
    <item id="c2" href="chapter2.xhtml" media-type="application/xhtml+xml"/>
    <item id="img1" href="images/figure1.jpg" media-type="image/jpeg"/>
  </manifest>
  <spine>
    <itemref idref="c1"/>
    <itemref idref="c2"/>
  </spine>
</package>
"""
    nav_xhtml = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
  <head><title>Contents</title></head>
  <body>
    <nav epub:type="toc">
      <ol>
        <li><a href="chapter1.xhtml">Chapter One</a></li>
        <li><a href="chapter2.xhtml">Chapter Two</a></li>
      </ol>
    </nav>
  </body>
</html>
"""
    chapter1_xhtml = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
  <head><title>Ignored because nav exists</title></head>
  <body>
    <section>
      <h1>Chapter One</h1>
      <p>First paragraph.</p>
      <div>
        <p>Second paragraph with <em>inline emphasis</em>.</p>
      </div>
      <img src="images/figure1.jpg" alt="figure"/>
    </section>
  </body>
</html>
"""
    chapter2_xhtml = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
  <head><title>Chapter Two</title></head>
  <body>
    <section>
      <h1>Chapter Two</h1>
      <p>Third paragraph.</p>
      <ul>
        <li>Bullet A</li>
        <li>Bullet B</li>
      </ul>
    </section>
  </body>
</html>
"""

    with zipfile.ZipFile(epub_path, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        archive.writestr("META-INF/container.xml", container_xml)
        archive.writestr("OPS/content.opf", content_opf)
        archive.writestr("OPS/nav.xhtml", nav_xhtml)
        archive.writestr("OPS/chapter1.xhtml", chapter1_xhtml)
        archive.writestr("OPS/chapter2.xhtml", chapter2_xhtml)
        archive.writestr("OPS/images/figure1.jpg", b"fake-image")


if __name__ == "__main__":
    unittest.main()
