"""FastAPI service exposing document ingestion and question answering."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import config
from .loaders import load_document
from .rag import answer_question
from .vectorstore import VectorStore

state: dict[str, VectorStore] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["store"] = VectorStore()  # loads the embedding model once at startup
    yield


app = FastAPI(title="Enterprise Support Assistant", version="1.0.0", lifespan=lifespan)


class Message(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    history: list[Message] = []
    source: str | None = None  # optionally restrict to one document


@app.get("/health")
def health():
    return {"status": "ok", "chunks": state["store"].collection.count()}


@app.post("/documents")
def upload_documents(files: list[UploadFile] = File(...)):
    store, ingested = state["store"], []
    for f in files:
        name = Path(f.filename or "").name
        if Path(name).suffix.lower() not in config.ALLOWED_EXTENSIONS:
            raise HTTPException(400, f"Unsupported file type: {name}")
        path = config.UPLOAD_DIR / name
        path.write_bytes(f.file.read())
        try:
            chunks = store.add_document(name, load_document(path))
        except Exception as exc:  # corrupt PDF, etc.
            raise HTTPException(422, f"Could not process {name}: {exc}") from exc
        ingested.append({"name": name, "chunks": chunks})
    return {"ingested": ingested}


@app.get("/documents")
def list_documents():
    return {"documents": state["store"].list_documents()}


@app.delete("/documents/{name}")
def delete_document(name: str):
    state["store"].delete_document(name)
    (config.UPLOAD_DIR / Path(name).name).unlink(missing_ok=True)
    return {"deleted": name}


@app.post("/ask")
def ask(req: AskRequest):
    try:
        return answer_question(
            state["store"],
            req.question,
            [m.model_dump() for m in req.history],
            req.source,
        )
    except RuntimeError as exc:  # e.g. missing API key
        raise HTTPException(503, str(exc)) from exc
       
    except Exception as exc:  # Gemini errors: quota, overload, bad model
        raise HTTPException(502, f"Gemini request failed: {exc}") from exc
