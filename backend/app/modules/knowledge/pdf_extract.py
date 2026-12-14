"""Isolated PDF text extraction: `python -m app.modules.knowledge.pdf_extract`.

Reads one PDF from standard input and writes `{"pages": [...]}` to standard output. It runs in a
separate process with memory and CPU limits (where the platform supports them) and a wall-clock
timeout enforced by the caller, so a hostile file cannot stall or exhaust the API process.
"""

import io
import json
import sys

MAX_INPUT_BYTES = 196_608
MAX_PAGES = 60
MAX_OUTPUT_CHARS = 1_000_000
MEMORY_LIMIT_BYTES = 768 * 1024 * 1024
CPU_LIMIT_SECONDS = 20


def _limit_resources() -> None:
    if sys.platform == "win32":  # `resource` is POSIX only; the API container is Linux
        return
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_SECONDS, CPU_LIMIT_SECONDS))


def extract_pages(data: bytes) -> list[str]:
    """Return the text of each page. Raises ValueError for encrypted or oversized documents."""
    from pypdf import PdfReader  # imported only inside the isolated process

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("encrypted")
    if len(reader.pages) > MAX_PAGES:
        raise ValueError("too many pages")
    pages = [page.extract_text() or "" for page in reader.pages]
    if sum(len(page) for page in pages) > MAX_OUTPUT_CHARS:
        raise ValueError("too much text")
    return pages


def main() -> int:
    _limit_resources()
    data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        return 2
    try:
        pages = extract_pages(data)
    except Exception:  # any parser failure is reported only by exit status
        return 3
    sys.stdout.write(json.dumps({"pages": pages}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
