from app.chunking import chunk_text


def test_short_text_single_chunk():
    assert chunk_text("hello world", 900, 150) == ["hello world"]


def test_respects_size_and_keeps_all_content():
    text = "\n\n".join(f"Step {i}: run command_{i} and check output." for i in range(100))
    chunks = chunk_text(text, 300, 50)
    assert len(chunks) > 1
    assert all(len(c) <= 300 + 50 + 2 for c in chunks)
    assert "command_99" in chunks[-1]


def test_oversized_paragraph_is_split():
    assert len(chunk_text("x" * 2500, 900, 100)) >= 3


def test_empty_text():
    assert chunk_text("   \n\n  ") == []
