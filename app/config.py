"""Central configuration, read from environment variables / .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
CHROMA_DIR = str(DATA_DIR / "chroma")
UPLOAD_DIR = DATA_DIR / "uploads"

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "5"))
# Cosine similarity below which a chunk is considered irrelevant.
MIN_RELEVANCE = float(os.getenv("MIN_RELEVANCE", "0.25"))
CANDIDATES = int(os.getenv("CANDIDATES", "30"))
RERANK_MODEL = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".log", ".conf", ".sh"}

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
