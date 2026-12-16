"""Extract raw text from uploaded documents."""
from pathlib import Path

from docx import Document
from pypdf import PdfReader

# Each document becomes a list of (page_number | None, text) tuples.
Pages = list[tuple[int | None, str]]


def load_document(path: Path) -> Pages:
    ext = path.suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(str(path))
        return [
            (i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)
        ]
    if ext == ".docx":
        doc = Document(str(path))
        text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
        return [(None, text)]
    # Plain-text family: .txt .md .log .conf .sh
    return [(None, path.read_text(encoding="utf-8", errors="ignore"))]
