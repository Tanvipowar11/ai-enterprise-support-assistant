"""Paragraph-aware text chunking with overlap.

Splitting on blank lines keeps command blocks and numbered fix steps together,
which matters for troubleshooting docs far more than fixed-width splitting.
"""
import re


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        # Hard-split paragraphs that are bigger than a whole chunk.
        pieces = [para[i : i + size] for i in range(0, len(para), size)]
        for piece in pieces:
            if current and len(current) + len(piece) + 2 > size:
                chunks.append(current)
                current = _tail(current, overlap)
            current = f"{current}\n\n{piece}" if current else piece

    if current.strip():
        chunks.append(current)
    return chunks


def _tail(text: str, overlap: int) -> str:
    """Last `overlap` characters, trimmed to a word boundary."""
    tail = text[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if space != -1 else tail
