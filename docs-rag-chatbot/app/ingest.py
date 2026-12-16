"""Read PDF, DOCX, TXT, and Markdown into short passages with a section or page."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".pdf", ".docx"}


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    section: str
    page: int | None
    text: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> Chunk:
        page = raw.get("page")
        return cls(
            id=str(raw["id"]),
            source=str(raw["source"]),
            section=str(raw["section"]),
            page=None if page is None else int(page),  # type: ignore[arg-type]
            text=str(raw["text"]),
        )


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def split_text(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    """Split a long passage on whitespace, keeping a little overlap for context."""
    cleaned = text.strip()
    if len(cleaned) <= size:
        return [cleaned] if cleaned else []
    parts: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + size)
        if end < len(cleaned):
            break_at = cleaned.rfind(" ", start + size // 2, end)
            if break_at != -1:
                end = break_at
        piece = cleaned[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return parts


def iter_documents(folder: Path) -> list[Path]:
    if not folder.is_dir():
        raise RuntimeError(f"Document folder does not exist: {folder}")
    files = [
        path
        for path in folder.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and not path.name.startswith(".")
        and not any(part.startswith(".") for part in path.relative_to(folder).parts)
    ]
    return sorted(files, key=lambda path: path.as_posix().lower())


def corpus_signature(folder: Path) -> str:
    """Hash of names, sizes, and mtimes. A change means the index should be rebuilt."""
    lines = []
    for path in iter_documents(folder):
        stat = path.stat()
        relative = path.relative_to(folder).as_posix()
        lines.append(f"{relative}:{stat.st_size}:{stat.st_mtime_ns}")
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return digest


def load_documents(folder: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in iter_documents(folder):
        try:
            loaded = _load_file(path, folder)
        except Exception as exc:
            raise RuntimeError(f"Could not read {path.name}: {exc}") from exc
        chunks.extend(loaded)
    if not chunks:
        raise RuntimeError(
            f"No PDF, DOCX, TXT, or Markdown passages found in {folder}. "
            "Add files, then run scripts/reindex.py."
        )
    return chunks


def _load_file(path: Path, root: Path) -> list[Chunk]:
    source = path.relative_to(root).as_posix()
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown"}:
        return _from_sections(source, _markdown_sections(read_text(path)), page=None)
    if suffix == ".txt":
        text = read_text(path).strip()
        title = next((line.strip() for line in text.splitlines() if line.strip()), path.stem)
        return _from_sections(source, [(title, text)], page=None)
    if suffix == ".pdf":
        return _load_pdf(path, source)
    if suffix == ".docx":
        return _load_docx(path, source)
    return []


def _markdown_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    heading = "Document"
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((heading, body))

    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            buffer = []
            heading = line.lstrip("#").strip() or heading
            continue
        buffer.append(line)
    flush()
    return sections


def _from_sections(
    source: str,
    sections: list[tuple[str, str]],
    page: int | None,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, body in sections:
        body_clean = body.strip()
        if body_clean.casefold().startswith(section.casefold()):
            titled = body_clean
        else:
            titled = f"{section}\n{body_clean}".strip()
        for index, part in enumerate(split_text(titled)):
            if len(part) < 20:
                continue
            chunks.append(
                Chunk(
                    id=f"{source}#{section}#{index}",
                    source=source,
                    section=section,
                    page=page,
                    text=part,
                )
            )
    return chunks


def _load_pdf(path: Path, source: str) -> list[Chunk]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    chunks: list[Chunk] = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        first = next((line.strip() for line in text.splitlines() if line.strip()), f"Page {number}")
        # Keep the heading short. A wrapped first line can be the whole page.
        section = first[:80]
        chunks.extend(_from_sections(source, [(section, text)], page=number))
    return chunks


def _load_docx(path: Path, source: str) -> list[Chunk]:
    from docx import Document

    document = Document(str(path))
    sections: list[tuple[str, list[str]]] = []
    current = "Document"
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((current, [body]))

    for paragraph in document.paragraphs:
        style_name = ""
        if paragraph.style is not None and paragraph.style.name:
            style_name = paragraph.style.name
        text = paragraph.text.strip()
        if style_name.startswith("Heading"):
            flush()
            buffer = []
            if text:
                current = text
            continue
        if text:
            buffer.append(text)
    flush()
    flat = [(title, "\n".join(parts)) for title, parts in sections]
    return _from_sections(source, flat, page=None)


_HEADING_RE = re.compile(r"^#{1,6}\s+")


def plain_passage(chunk: Chunk) -> str:
    """Drop a leading heading line when it repeats the section title."""
    lines = chunk.text.splitlines()
    if not lines:
        return ""
    first = _HEADING_RE.sub("", lines[0]).strip()
    if first == chunk.section.strip() or first == chunk.section.strip()[:80]:
        rest = "\n".join(lines[1:]).strip()
        return rest or chunk.text.strip()
    return chunk.text.strip()
