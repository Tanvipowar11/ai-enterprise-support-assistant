"""Retrieval-augmented answering pipeline."""
import re

from . import config
from .llm import generate_answer, rewrite_query
from .vectorstore import VectorStore

NO_ANSWER = (
    "I couldn't find anything relevant to that in the uploaded documents. "
    "Try rephrasing, or upload documentation that covers this topic."
)


def answer_question(
    store: VectorStore,
    question: str,
    history: list[dict] | None = None,
    source: str | None = None,
) -> dict:
    history = history or []

    # Search with the question plus a keyword-expanded rewrite of it.
    query = f"{question} {rewrite_query(question, history)}".strip()

    # Step 1: cast a wide net, dropping clearly irrelevant chunks.
    candidates = [
        c
        for c in store.search(query, config.CANDIDATES, source)
        if c.score >= config.MIN_RELEVANCE
    ]
    if not candidates:
        return {"answer": NO_ANSWER, "sources": [], "follow_up_questions": []}

    # Step 2: rerank with a cross-encoder and keep the best few.
    chunks = store.rerank(question, candidates, config.TOP_K)

    result = generate_answer(question, chunks, history)

    cited = {int(n) for n in re.findall(r"\[(\d+)\]", result["answer"])}
    sources = [
        {
            "id": i,
            "source": c.source,
            "page": c.page,
            "score": c.score,
            "snippet": c.text[:400],
        }
        for i, c in enumerate(chunks, start=1)
        if not cited or i in cited
    ]
    return {
        "answer": result["answer"],
        "sources": sources,
        "follow_up_questions": result["follow_up_questions"],
    }