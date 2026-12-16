"""ChromaDB wrapper: embeds with Sentence Transformers, stores and searches chunks."""
import hashlib
from dataclasses import dataclass

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer

from . import config
from .chunking import chunk_text
from .loaders import Pages


@dataclass
class RetrievedChunk:
    text: str
    source: str
    page: int | None
    score: float  # cosine similarity, higher = more relevant


class VectorStore:
    def __init__(self) -> None:
        self.client = chromadb.PersistentClient(path=config.CHROMA_DIR)
        self.collection = self.client.get_or_create_collection(
            "linux_docs", metadata={"hnsw:space": "cosine"}
        )
        self.model = SentenceTransformer(config.EMBED_MODEL)
        self.reranker = CrossEncoder(config.RERANK_MODEL)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()

    def add_document(self, filename: str, pages: Pages) -> int:
        """Chunk, embed and store a document. Re-uploading replaces the old version."""
        self.delete_document(filename)
        prefix = hashlib.md5(filename.encode()).hexdigest()[:10]

        ids, docs, metas = [], [], []
        for page_no, text in pages:
            for chunk in chunk_text(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                ids.append(f"{prefix}-{len(ids)}")
                docs.append(chunk)
                # Chroma metadata cannot hold None, so -1 means "no page".
                metas.append({"source": filename, "page": page_no or -1})

        for i in range(0, len(docs), 100):  # batch to keep memory bounded
            batch = slice(i, i + 100)
            self.collection.add(
                ids=ids[batch],
                documents=docs[batch],
                embeddings=self._embed(docs[batch]),
                metadatas=metas[batch],
            )
        return len(docs)

    def search(
        self, query: str, k: int = config.TOP_K, source: str | None = None
    ) -> list[RetrievedChunk]:
        if self.collection.count() == 0:
            return []
        res = self.collection.query(
            query_embeddings=self._embed([query]),
            n_results=k,
            where={"source": source} if source else None,
        )
        results = []
        for text, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            results.append(
                RetrievedChunk(
                    text=text,
                    source=meta["source"],
                    page=meta["page"] if meta["page"] != -1 else None,
                    score=round(1 - dist, 4),
                )
            )
        return results

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        """Re-score candidates by reading query and passage together."""
        if not chunks:
            return []
        scores = self.reranker.predict([(query, c.text) for c in chunks])
        ranked = sorted(zip(chunks, scores), key=lambda p: p[1], reverse=True)
        return [c for c, _ in ranked[:top_k]]

    def list_documents(self) -> list[dict]:
        metas = self.collection.get(include=["metadatas"])["metadatas"]
        counts: dict[str, int] = {}
        for m in metas:
            counts[m["source"]] = counts.get(m["source"], 0) + 1
        return [{"name": n, "chunks": c} for n, c in sorted(counts.items())]

    def delete_document(self, filename: str) -> None:
        self.collection.delete(where={"source": filename})
