"""Plain-text extraction from uploaded CV/JD files (runs in workers, off the event loop)."""

import asyncio
import io
import re

from app.core.errors import Unprocessable

ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "text/plain": "txt",
    "text/markdown": "txt",
}
_EXT = {"pdf": "pdf", "docx": "docx", "txt": "txt", "md": "txt"}
MAX_CHARS = 30_000  # keeps prompts bounded; CVs/JDs above this are almost always noise


def detect_format(filename: str, content_type: str) -> str:
    if content_type in ALLOWED_TYPES:
        return ALLOWED_TYPES[content_type]
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in _EXT:
        return _EXT[ext]
    raise Unprocessable("Only PDF, DOCX, TXT or MD files are supported")


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _docx(data: bytes) -> str:
    import docx

    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts)


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_CHARS]


async def extract_text(data: bytes, fmt: str) -> str:
    def _run() -> str:
        if fmt == "pdf":
            return _pdf(data)
        if fmt == "docx":
            return _docx(data)
        return data.decode("utf-8", errors="replace")

    text = _clean(await asyncio.to_thread(_run))
    if len(text) < 30:
        # Likely a scanned PDF → route to OCR (e.g. Textract / Document AI) in a later phase.
        raise Unprocessable("Could not read text from the file (scanned PDF?)")
    return text


_SCRIPTS = [
    ("ja", re.compile(r"[぀-ヿ]")),
    ("ko", re.compile(r"[가-힯]")),
    ("zh", re.compile(r"[一-鿿]")),
    ("vi", re.compile(r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)),
]


def detect_language(text: str) -> str:
    """Cheap script-based guess; good enough to pick prompt language. Default: en."""
    sample = text[:4000]
    counts = {code: len(rx.findall(sample)) for code, rx in _SCRIPTS}
    # Kana is decisive for Japanese even when kanji dominates.
    if counts["ja"] > 5:
        return "ja"
    best = max(counts, key=counts.get)
    return best if counts[best] > 5 else "en"
