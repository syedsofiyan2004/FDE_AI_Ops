"""Document extraction, validation, normalisation and section-aware chunking (ADR-032).

Everything here is deterministic and free of I/O except PDF extraction, which runs in a separate,
resource-limited process. Errors carry stable codes and, at most, line numbers: rejected content
is never echoed, logged or recorded.
"""

import asyncio
import hashlib
import io
import json
import re
import sys
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from app.core.errors import AppError
from app.modules.knowledge.models import MAX_NORMALIZED_BYTES, MAX_SOURCE_BYTES

CHUNKER_VERSION = "md-sections-v1"
TARGET_CHARS = 1600
HARD_MAX_CHARS = 2400
MAX_CHUNKS_PER_DOCUMENT = 400
MAX_LINE_CHARS = 10_000
MAX_FINDING_LINES = 20
PDF_TIMEOUT_SECONDS = 30
DOCX_MAX_MEMBERS = 1000
DOCX_MAX_UNCOMPRESSED = 20 * 1024 * 1024
DOCX_MAX_DOCUMENT_XML = 8 * 1024 * 1024
APP_ROOT = Path(__file__).resolve().parents[3]

MARKDOWN = "text/markdown"
PLAIN = "text/plain"
PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
BINARY_SIGNATURES = (
    b"%PDF-",
    b"PK\x03\x04",
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"GIF8",
    b"MZ",
    b"\x7fELF",
)
BIDI_CONTROLS = frozenset(range(0x202A, 0x202F)) | frozenset(range(0x2066, 0x206A))
ZERO_WIDTH = frozenset({0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF})
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE = re.compile(r"^(```|~~~)")
SECTION_REF = re.compile(r"^([A-Z]{2,6}-\d{1,4}(?:\.\d{1,3})*)\b")
PDF_HEADING = re.compile(
    r"^(?:(\d{1,2}(?:\.\d{1,2})*)\.?|([A-Z]{2,6}-\d{1,4}))\s+[A-Z][^.!?]{1,80}$"
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
INSTRUCTION_LIKE = re.compile(
    r"ignore (all |any )?(previous|prior|above|earlier) (instructions|rules)|"
    r"disregard (the|all|your|any) |you are now|system prompt|"
    r"^\s*(assistant|system)\s*:|do not tell (the user|anyone)|"
    r"reveal (your|the) (instructions|prompt)",
    re.IGNORECASE | re.MULTILINE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)\+?\d[\d ()-]{8,}\d(?!\d)")
URL = re.compile(r"https?://", re.IGNORECASE)
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class DocumentRejectedError(AppError):
    status_code = 422
    code = "knowledge_document_rejected"
    public_message = "The document was rejected."

    def __init__(self, line: int | None = None) -> None:
        super().__init__(self.code)
        if line is not None:
            self.public_message = f"{type(self).public_message} First occurrence: line {line}."


class DocumentTooLargeError(DocumentRejectedError):
    code = "knowledge_document_too_large"
    public_message = "The document is larger than the 192 KiB limit."


class DocumentNotUtf8Error(DocumentRejectedError):
    code = "knowledge_document_not_utf8"
    public_message = "The document is not valid UTF-8 text."


class DocumentNotTextError(DocumentRejectedError):
    code = "knowledge_document_not_text"
    public_message = "The file content does not match the selected document type."


class DocumentHiddenCharactersError(DocumentRejectedError):
    code = "knowledge_document_hidden_characters"
    public_message = "The document contains hidden or bidirectional control characters."


class DocumentStructureLimitError(DocumentRejectedError):
    code = "knowledge_document_structure_limit"
    public_message = "The document exceeds a structure limit (line length or number of sections)."


class DocumentExtractionError(DocumentRejectedError):
    code = "knowledge_document_extraction_failed"
    public_message = "Text could not be extracted safely from the document."


class DocumentEmptyError(DocumentRejectedError):
    code = "knowledge_document_empty"
    public_message = "The document contains no text."


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    ordinal: int
    section_path: str
    section_ref: str | None
    char_start: int
    char_end: int
    content: str
    content_sha256: str


@dataclass(frozen=True, slots=True)
class PreparedDocument:
    text: str
    source_bytes: int
    original_sha256: str
    normalized_sha256: str
    findings: dict[str, object]
    chunks: tuple[ChunkDraft, ...]


def sha256_hex(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def embedding_text(section_path: str, content: str) -> str:
    """The section path gives short sections their context; the stored chunk stays exact."""
    return f"{section_path}\n\n{content}"


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def decode_text(data: bytes) -> str:
    if data.startswith(BINARY_SIGNATURES) or b"\x00" in data:
        raise DocumentNotTextError()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise DocumentNotUtf8Error() from None


def _docx_text(element: ET.Element) -> str:
    parts: list[str] = []
    for node in element.iter():
        if node.tag == f"{W}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{W}tab":
            parts.append("\t")
        elif node.tag in (f"{W}br", f"{W}cr"):
            parts.append(" ")
    return "".join(parts).strip()


def _docx_paragraph(paragraph: ET.Element) -> str:
    text = _docx_text(paragraph)
    if not text:
        return ""
    style = paragraph.find(f"{W}pPr/{W}pStyle")
    value = (style.get(f"{W}val") or "") if style is not None else ""
    heading = re.fullmatch(r"(?i)heading\s?([1-6])", value)
    if heading:
        return f"{'#' * int(heading.group(1))} {text}"
    if value.lower() == "title":
        return f"# {text}"
    if paragraph.find(f"{W}pPr/{W}numPr") is not None:
        return f"- {text}"
    return text


def extract_docx(data: bytes) -> str:
    """DOCX via the standard library: bounded archive, no DTDs, paragraphs, headings and tables."""
    if not data.startswith(b"PK\x03\x04"):
        raise DocumentNotTextError()
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        members = archive.infolist()
        if (
            len(members) > DOCX_MAX_MEMBERS
            or sum(member.file_size for member in members) > DOCX_MAX_UNCOMPRESSED
        ):
            raise DocumentExtractionError()
        with archive.open("word/document.xml") as stream:
            xml = stream.read(DOCX_MAX_DOCUMENT_XML + 1)
    except (zipfile.BadZipFile, KeyError, OSError):
        raise DocumentExtractionError() from None
    if len(xml) > DOCX_MAX_DOCUMENT_XML or b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise DocumentExtractionError()
    try:
        root = ET.fromstring(xml)  # noqa: S314  # no DTD or entities; expat fetches nothing
    except ET.ParseError:
        raise DocumentExtractionError() from None
    body = root.find(f"{W}body")
    if body is None:
        raise DocumentExtractionError()
    lines: list[str] = []
    for block in body:
        if block.tag == f"{W}p":
            line = _docx_paragraph(block)
            if line:
                lines.append(line)
        elif block.tag == f"{W}tbl":
            rows = [
                [_docx_text(cell).replace("|", "/") for cell in row.findall(f"{W}tc")]
                for row in block.findall(f"{W}tr")
            ]
            rows = [row for row in rows if any(row)]
            if rows:
                lines.append("| " + " | ".join(rows[0]) + " |")
                lines.append("|" + " --- |" * len(rows[0]))
                lines.extend("| " + " | ".join(row) + " |" for row in rows[1:])
    return "\n\n".join(lines)


def pdf_pages_to_markdown(pages: list[str]) -> str:
    """Numbered or coded short lines (for example `TE-06 Meals`) become headings."""
    lines: list[str] = []
    for page in pages:
        for raw in page.splitlines():
            line = raw.strip()
            if not line:
                lines.append("")
            elif PDF_HEADING.match(line):
                depth = 2 if not line[0].isdigit() else min(1 + line.split()[0].count("."), 4) + 1
                lines.extend(["", f"{'#' * depth} {line}", ""])
            else:
                lines.append(line)
        lines.append("")
    return "\n".join(lines)


async def extract_pdf(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise DocumentNotTextError()
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.modules.knowledge.pdf_extract",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=APP_ROOT,
        env={"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
    )
    try:
        output, _ = await asyncio.wait_for(process.communicate(data), PDF_TIMEOUT_SECONDS)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise DocumentExtractionError() from None
    if process.returncode != 0:
        raise DocumentExtractionError()
    try:
        payload = json.loads(output)
        pages = payload["pages"]
        if not isinstance(pages, list) or not all(isinstance(page, str) for page in pages):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        raise DocumentExtractionError() from None
    return pdf_pages_to_markdown(pages)


async def extract(data: bytes, media_type: str) -> str:
    if not data:
        raise DocumentEmptyError()
    if len(data) > MAX_SOURCE_BYTES:
        raise DocumentTooLargeError()
    if media_type in (MARKDOWN, PLAIN):
        return decode_text(data)
    if media_type == DOCX:
        return extract_docx(data)
    if media_type == PDF:
        return await extract_pdf(data)
    raise DocumentNotTextError()


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = [line.rstrip() for line in text.split("\n")]
    collapsed: list[str] = []
    for line in lines:
        if line == "" and len(collapsed) >= 2 and collapsed[-1] == "" and collapsed[-2] == "":
            continue
        collapsed.append(line)
    return "\n".join(collapsed).strip("\n")


def validate(text: str) -> None:
    if not text.strip():
        raise DocumentEmptyError()
    if len(text.encode("utf-8")) > MAX_NORMALIZED_BYTES:
        raise DocumentTooLargeError()
    for index, character in enumerate(text):
        point = ord(character)
        if point in BIDI_CONTROLS or point in ZERO_WIDTH:
            raise DocumentHiddenCharactersError(_line_of(text, index))
        if (point < 32 and character not in "\t\n") or point == 0x7F:
            raise DocumentNotTextError(_line_of(text, index))
    for number, line in enumerate(text.split("\n"), start=1):
        if len(line) > MAX_LINE_CHARS:
            raise DocumentStructureLimitError(number)


def _lines(text: str, *patterns: re.Pattern[str]) -> list[int]:
    return sorted(
        {_line_of(text, match.start()) for pattern in patterns for match in pattern.finditer(text)}
    )


def findings(text: str, chunks: tuple[ChunkDraft, ...]) -> dict[str, object]:
    """Reviewer signals: codes, counts and line numbers only, never text."""
    result: dict[str, object] = {}
    for code, patterns in (
        ("instruction_like", (INSTRUCTION_LIKE,)),
        ("possible_personal_data", (EMAIL, PHONE)),
        ("urls", (URL,)),
    ):
        lines = _lines(text, *patterns)
        if lines:
            result[code] = {"count": len(lines), "lines": lines[:MAX_FINDING_LINES]}
    refs = [chunk.section_ref for chunk in chunks if chunk.section_ref]
    duplicates = sorted({ref for ref in refs if refs.count(ref) > 1})
    if duplicates:
        result["duplicate_section_refs"] = {"count": len(duplicates)}
    return result


@dataclass(frozen=True, slots=True)
class _Section:
    start: int
    end: int
    body_start: int
    path: str
    ref: str | None


def _sections(text: str, title: str) -> list[_Section]:
    sections: list[_Section] = []
    stack: list[tuple[int, str]] = []
    in_fence = False
    offset = 0
    current_start, current_body, current_path, current_ref = 0, 0, title, None
    for line in text.split("\n"):
        line_end = offset + len(line) + 1
        if FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else HEADING.match(line)
        if heading:
            sections.append(
                _Section(current_start, offset, current_body, current_path, current_ref)
            )
            level, name = len(heading.group(1)), heading.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, name))
            current_start, current_body = offset, min(line_end, len(text))
            current_path = " > ".join([title, *(entry[1] for entry in stack)])
            ref = SECTION_REF.match(name)
            current_ref = ref.group(1) if ref else None
        offset = line_end
    sections.append(_Section(current_start, len(text), current_body, current_path, current_ref))
    return [s for s in sections if text[s.body_start : s.end].strip()]


def _blocks(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Paragraph blocks inside [start, end): consecutive non-blank lines, fences kept whole."""
    blocks: list[tuple[int, int]] = []
    offset = start
    block_start: int | None = None
    block_end = start
    in_fence = False
    for line in text[start:end].split("\n"):
        line_end = offset + len(line)
        if FENCE.match(line):
            in_fence = not in_fence
        if line.strip() or in_fence:
            if block_start is None:
                block_start = offset
            block_end = line_end
        elif block_start is not None:
            blocks.append((block_start, block_end))
            block_start = None
        offset = line_end + 1
    if block_start is not None:
        blocks.append((block_start, block_end))
    return blocks


def _split_long(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Split one oversized block at sentence or line boundaries, then at whitespace."""
    pieces: list[tuple[int, int]] = []
    cursor = start
    boundaries = [start + m.end() for m in SENTENCE_END.finditer(text[start:end])]
    boundaries += [start + i + 1 for i, c in enumerate(text[start:end]) if c == "\n"]
    boundaries = sorted({b for b in boundaries if start < b < end})
    while end - cursor > TARGET_CHARS:
        candidates = [b for b in boundaries if cursor < b <= cursor + TARGET_CHARS]
        cut = candidates[-1] if candidates else text.rfind(" ", cursor, cursor + HARD_MAX_CHARS)
        if cut <= cursor:
            cut = cursor + HARD_MAX_CHARS
        pieces.append((cursor, cut))
        cursor = cut
    pieces.append((cursor, end))
    return pieces


def chunk_document(text: str, title: str) -> tuple[ChunkDraft, ...]:
    drafts: list[ChunkDraft] = []
    for section in _sections(text, title):
        spans: list[tuple[int, int]] = []
        if len(text[section.start : section.end].strip()) <= TARGET_CHARS:
            spans.append((section.start, section.end))
        else:
            current: tuple[int, int] | None = None
            for block in _blocks(text, section.start, section.end):
                for piece in (
                    _split_long(text, *block) if block[1] - block[0] > HARD_MAX_CHARS else [block]
                ):
                    if current is not None and piece[1] - current[0] <= TARGET_CHARS:
                        current = (current[0], piece[1])
                    else:
                        if current is not None:
                            spans.append(current)
                        current = piece
            if current is not None:
                spans.append(current)
        for span_start, span_end in spans:
            raw = text[span_start:span_end]
            lead = len(raw) - len(raw.lstrip())
            content = raw.strip()
            if not content:
                continue
            begin = span_start + lead
            drafts.append(
                ChunkDraft(
                    ordinal=len(drafts) + 1,
                    section_path=section.path,
                    section_ref=section.ref,
                    char_start=begin,
                    char_end=begin + len(content),
                    content=content,
                    content_sha256=sha256_hex(content),
                )
            )
    if not drafts:
        raise DocumentEmptyError()
    if len(drafts) > MAX_CHUNKS_PER_DOCUMENT:
        raise DocumentStructureLimitError()
    return tuple(drafts)


async def prepare(data: bytes, media_type: str, title: str) -> PreparedDocument:
    text = normalise(await extract(data, media_type))
    validate(text)
    chunks = chunk_document(text, title)
    return PreparedDocument(
        text=text,
        source_bytes=len(data),
        original_sha256=sha256_hex(data),
        normalized_sha256=sha256_hex(text),
        findings=findings(text, chunks),
        chunks=chunks,
    )
