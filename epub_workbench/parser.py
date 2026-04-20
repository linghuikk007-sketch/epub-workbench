from __future__ import annotations

import posixpath
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

CONTAINER_NS = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
OPF_NS = {"opf": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/"}
NCX_NS = {"ncx": "http://www.daisy.org/z3986/2005/ncx/"}
XHTML_NS = "{http://www.w3.org/1999/xhtml}"
BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "div",
    "figcaption",
    "figure",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "li",
    "p",
    "pre",
    "section",
    "table",
    "tr",
}
LEAF_BLOCK_TAGS = {
    "blockquote",
    "figcaption",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "li",
    "p",
    "pre",
    "tr",
}


class EpubParseError(ValueError):
    """Raised when an EPUB cannot be parsed."""


def parse_epub(epub_path: str | Path) -> dict[str, Any]:
    epub_path = Path(epub_path)
    if epub_path.suffix.lower() != ".epub":
        raise EpubParseError("Only .epub files are supported.")

    with zipfile.ZipFile(epub_path) as archive:
        opf_path = _find_opf_path(archive)
        opf_dir = posixpath.dirname(opf_path)
        opf_root = ET.fromstring(archive.read(opf_path))
        metadata = _parse_metadata(opf_root)
        manifest = _parse_manifest(opf_root, opf_dir)
        spine = _parse_spine(opf_root)
        toc_map = _build_toc_map(archive, manifest, opf_dir)

        chapters: list[dict[str, Any]] = []
        for index, item_id in enumerate(spine):
            item = manifest.get(item_id)
            if not item:
                continue
            media_type = item["media_type"]
            if "html" not in media_type and "xhtml" not in media_type:
                continue
            chapter = _parse_chapter(
                archive=archive,
                item=item,
                index=index,
                toc_map=toc_map,
            )
            chapters.append(chapter)

    if not chapters:
        raise EpubParseError("No readable chapter documents were found in this EPUB.")

    return {
        "title": metadata.get("title") or epub_path.stem,
        "creator": metadata.get("creator"),
        "language": metadata.get("language"),
        "chapters": chapters,
    }


def _find_opf_path(archive: zipfile.ZipFile) -> str:
    try:
        container_data = archive.read("META-INF/container.xml")
    except KeyError as exc:
        raise EpubParseError("EPUB is missing META-INF/container.xml.") from exc

    root = ET.fromstring(container_data)
    rootfile = root.find(".//c:rootfile", CONTAINER_NS)
    if rootfile is None:
        raise EpubParseError("EPUB container.xml does not point to a package document.")
    full_path = rootfile.attrib.get("full-path")
    if not full_path:
        raise EpubParseError("EPUB package document path is empty.")
    return full_path


def _parse_metadata(opf_root: ET.Element) -> dict[str, str | None]:
    metadata_node = opf_root.find("opf:metadata", OPF_NS)
    if metadata_node is None:
        return {"title": None, "creator": None, "language": None}
    return {
        "title": _first_text(metadata_node.findall("dc:title", OPF_NS)),
        "creator": _first_text(metadata_node.findall("dc:creator", OPF_NS)),
        "language": _first_text(metadata_node.findall("dc:language", OPF_NS)),
    }


def _parse_manifest(opf_root: ET.Element, opf_dir: str) -> dict[str, dict[str, str]]:
    manifest_node = opf_root.find("opf:manifest", OPF_NS)
    if manifest_node is None:
        raise EpubParseError("EPUB package document is missing a manifest.")

    manifest: dict[str, dict[str, str]] = {}
    for item in manifest_node.findall("opf:item", OPF_NS):
        item_id = item.attrib.get("id")
        href = item.attrib.get("href")
        media_type = item.attrib.get("media-type", "")
        if not item_id or not href:
            continue
        manifest[item_id] = {
            "id": item_id,
            "href": href,
            "path": posixpath.normpath(posixpath.join(opf_dir, href)),
            "media_type": media_type,
            "properties": item.attrib.get("properties", ""),
        }
    return manifest


def _parse_spine(opf_root: ET.Element) -> list[str]:
    spine_node = opf_root.find("opf:spine", OPF_NS)
    if spine_node is None:
        raise EpubParseError("EPUB package document is missing a spine.")
    return [item.attrib["idref"] for item in spine_node.findall("opf:itemref", OPF_NS) if item.attrib.get("idref")]


def _build_toc_map(
    archive: zipfile.ZipFile,
    manifest: dict[str, dict[str, str]],
    opf_dir: str,
) -> dict[str, str]:
    toc_map: dict[str, str] = {}
    for item in manifest.values():
        if "nav" in item["properties"]:
            toc_map.update(_parse_nav_document(archive, item["path"]))
    for item in manifest.values():
        if item["media_type"] == "application/x-dtbncx+xml":
            toc_map.update(_parse_ncx_document(archive, item["path"], opf_dir))
    return toc_map


def _parse_nav_document(archive: zipfile.ZipFile, path: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    try:
        root = ET.fromstring(archive.read(path))
    except (KeyError, ET.ParseError):
        return mapping

    for anchor in root.findall(f".//{XHTML_NS}a"):
        href = anchor.attrib.get("href", "").strip()
        title = _normalize_spaces("".join(anchor.itertext()))
        if not href or not title:
            continue
        normalized = _normalize_href(path, href)
        mapping.setdefault(normalized, title)
    return mapping


def _parse_ncx_document(archive: zipfile.ZipFile, path: str, opf_dir: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    try:
        root = ET.fromstring(archive.read(path))
    except (KeyError, ET.ParseError):
        return mapping

    ncx_dir = posixpath.dirname(path or opf_dir)
    for point in root.findall(".//ncx:navPoint", NCX_NS):
        content = point.find("ncx:content", NCX_NS)
        text = point.find(".//ncx:text", NCX_NS)
        if content is None or text is None:
            continue
        src = content.attrib.get("src", "").strip()
        title = _normalize_spaces("".join(text.itertext()))
        if not src or not title:
            continue
        normalized = _normalize_href(ncx_dir, src)
        mapping.setdefault(normalized, title)
    return mapping


def _parse_chapter(
    archive: zipfile.ZipFile,
    item: dict[str, str],
    index: int,
    toc_map: dict[str, str],
) -> dict[str, Any]:
    try:
        raw = archive.read(item["path"])
    except KeyError as exc:
        raise EpubParseError(f"Missing chapter file inside EPUB: {item['path']}") from exc

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise EpubParseError(f"Failed to parse XHTML chapter: {item['path']}") from exc

    body = root.find(f".//{XHTML_NS}body")
    title = _resolve_chapter_title(root, item, toc_map)
    content_root = body if body is not None else root
    raw_blocks, stats = _extract_blocks(content_root, item["path"])
    raw_text = "\n\n".join(block for block in raw_blocks if block).strip()
    clean_text = _light_cleanup(raw_blocks, item, title)
    clean_stats = _build_text_stats(clean_text)

    return {
        "index": index,
        "title": title,
        "source_path": item["path"],
        "is_nav": "nav" in item["properties"],
        "raw_text": raw_text,
        "clean_text": clean_text,
        "raw_word_count": stats["word_count"],
        "raw_paragraph_count": stats["paragraph_count"],
        "raw_image_count": stats["image_count"],
        "clean_word_count": clean_stats["word_count"],
        "clean_paragraph_count": clean_stats["paragraph_count"],
        "clean_image_count": stats["image_count"],
    }


def _resolve_chapter_title(
    root: ET.Element,
    item: dict[str, str],
    toc_map: dict[str, str],
) -> str:
    path = item["path"]
    title = toc_map.get(path)
    if title:
        return title

    document_title = root.find(f".//{XHTML_NS}title")
    if document_title is not None:
        title_text = _normalize_spaces("".join(document_title.itertext()))
        if title_text:
            return title_text

    for tag in ("h1", "h2", "h3"):
        heading = root.find(f".//{XHTML_NS}{tag}")
        if heading is not None:
            heading_text = _normalize_spaces("".join(heading.itertext()))
            if heading_text:
                return heading_text

    filename = posixpath.basename(path)
    return filename.rsplit(".", 1)[0]


def _extract_blocks(node: ET.Element, chapter_path: str) -> tuple[list[str], dict[str, int]]:
    blocks: list[str] = []
    image_count = 0

    def walk(element: ET.Element) -> None:
        nonlocal image_count
        tag = _local_name(element.tag)
        if tag == "img":
            src = element.attrib.get("src", "").strip()
            image_count += 1
            blocks.append(f"[Image: {_normalize_image_src(chapter_path, src)}]")
            return

        if tag == "table":
            for child in list(element):
                walk(child)
            return

        if tag in LEAF_BLOCK_TAGS:
            text = _block_text(element)
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and text:
                level = int(tag[1])
                blocks.append(f"{'#' * level} {text}")
            elif tag == "li" and text:
                blocks.append(f"- {text}")
            elif tag == "tr":
                row = [_normalize_spaces("".join(child.itertext())) for child in element if _local_name(child.tag) in {"th", "td"}]
                row = [cell for cell in row if cell]
                if row:
                    blocks.append(" | ".join(row))
            elif text:
                blocks.append(text)
            return

        if tag in BLOCK_TAGS:
            direct_text = _direct_text(element)
            if direct_text and not _has_block_children(element):
                blocks.append(direct_text)
                return
        for child in list(element):
            walk(child)

    walk(node)
    filtered: list[str] = []
    previous = None
    for block in blocks:
        if not block:
            continue
        if previous == block:
            continue
        filtered.append(block)
        previous = block
    text = "\n\n".join(filtered).strip()
    stats = _build_text_stats(text)
    stats["image_count"] = image_count
    return filtered, stats


def _block_text(element: ET.Element) -> str:
    text = "".join(element.itertext())
    return _normalize_spaces(text)


def _light_cleanup(blocks: list[str], item: dict[str, str], title: str) -> str:
    cleaned: list[str] = []
    block_counter = Counter(blocks)
    for position, block in enumerate(blocks):
        if not block:
            continue
        if "nav" in item["properties"] and len(blocks) > 8:
            continue
        if block_counter[block] > 4 and len(block) < 80:
            continue
        if position == 0 and _looks_like_duplicate_title(block, title):
            continue
        if _looks_like_navigation_noise(block):
            continue
        cleaned.append(block)

    text = "\n\n".join(cleaned).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def _looks_like_duplicate_title(block: str, title: str) -> bool:
    normalized_block = re.sub(r"^[#\-\s]+", "", block).strip().casefold()
    normalized_title = title.strip().casefold()
    return normalized_block == normalized_title


def _looks_like_navigation_noise(block: str) -> bool:
    compact = block.strip().casefold()
    if compact in {"table of contents", "contents", "cover", "title page"}:
        return True
    if compact.startswith("page ") and len(compact) < 16:
        return True
    if len(compact) < 4:
        return False
    words = compact.split()
    if len(words) >= 6 and len(set(words)) <= 3:
        return True
    return False


def _normalize_href(base_path: str, href: str) -> str:
    if "#" in href:
        href = href.split("#", 1)[0]
    if not href:
        return base_path
    if base_path.endswith((".xhtml", ".html", ".ncx")):
        base_dir = posixpath.dirname(base_path)
    else:
        base_dir = base_path
    return posixpath.normpath(posixpath.join(base_dir, href))


def _normalize_image_src(chapter_path: str, src: str) -> str:
    if not src:
        return "embedded-image"
    return _normalize_href(chapter_path, src)


def _build_text_stats(text: str) -> dict[str, int]:
    paragraphs = [chunk for chunk in text.split("\n\n") if chunk.strip()]
    words = re.findall(r"\S+", text, flags=re.UNICODE)
    return {
        "word_count": len(words),
        "paragraph_count": len(paragraphs),
    }


def _first_text(nodes: list[ET.Element]) -> str | None:
    for node in nodes:
        text = _normalize_spaces("".join(node.itertext()))
        if text:
            return text
    return None


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _direct_text(element: ET.Element) -> str:
    parts: list[str] = []
    if element.text:
        parts.append(element.text)
    for child in list(element):
        if child.tail:
            parts.append(child.tail)
    return _normalize_spaces(" ".join(parts))


def _has_block_children(element: ET.Element) -> bool:
    return any(_local_name(child.tag) in BLOCK_TAGS or _local_name(child.tag) == "img" for child in list(element))
