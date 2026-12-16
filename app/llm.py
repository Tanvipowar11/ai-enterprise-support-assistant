"""Prompting and generation with Gemini."""
import json
import os
import time

from google import genai
from google.genai import types
from google.genai import errors

from . import config
from .vectorstore import RetrievedChunk

SYSTEM_PROMPT = """You are an expert technical support assistant helping colleagues
find answers in their company's documentation.

RULES
1. Answer ONLY from the numbered CONTEXT passages. If they do not contain the
   answer, say so plainly and do not guess.
2. Cite every factual claim with the passage number in square brackets, e.g. [1] or [2][3].
3. Match the answer to the question. For how-to or troubleshooting questions,
   give concrete, ordered steps. For factual or explanatory questions, answer
   directly in short paragraphs or a brief list.
4. If the context contains shell commands, include the exact command for the
   relevant step. Put each command in its own fenced block: a line with three
   backticks, the command, then a line with three backticks. Never nest or
   leave empty code blocks. Do not invent commands that are not in the context.
5. Flag destructive commands (rm -rf, mkfs, dd, kill -9, etc.) with a warning.
6. Be complete: cover every relevant point found in the context. For
   troubleshooting, include how to verify the fix afterwards.
7. Suggest 3 short follow-up questions a reader would logically ask next,
   grounded in the context.

Respond with JSON only, matching this schema:
{"answer": "<markdown string with [n] citations>",
 "follow_up_questions": ["...", "...", "..."]}"""


_client_instance: genai.Client | None = None


def _client() -> genai.Client:
    global _client_instance
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    if _client_instance is None:  # keep one client alive for the app's lifetime
        _client_instance = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client_instance


def build_prompt(
    question: str, chunks: list[RetrievedChunk], history: list[dict]
) -> str:
    context = "\n\n".join(
        f"[{i}] (source: {c.source}"
        + (f", page {c.page}" if c.page else "")
        + f")\n{c.text}"
        for i, c in enumerate(chunks, start=1)
    )
    convo = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-6:])
    return (
        f"CONTEXT:\n{context}\n\n"
        + (f"CONVERSATION SO FAR:\n{convo}\n\n" if convo else "")
        + f"QUESTION: {question}"
    )


RETRYABLE = {429, 500, 503, 504}  # overloaded, rate-limited or temporary server errors


def _generate_with_retry(prompt: str):
    models = [config.GEMINI_MODEL]
    fallback = os.getenv("GEMINI_FALLBACK_MODEL", "")
    if fallback and fallback != config.GEMINI_MODEL:
        models.append(fallback)

    last_exc = None
    for model in models:
        for attempt in range(3):
            try:
                return _client().models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
            except errors.APIError as exc:
                last_exc = exc
                if getattr(exc, "code", None) not in RETRYABLE:
                    raise  # real errors (bad key, bad model name) fail immediately
                time.sleep(2 ** (attempt + 1))  # wait 2s, 4s, then 8s
    raise last_exc


def generate_answer(
    question: str, chunks: list[RetrievedChunk], history: list[dict]
) -> dict:
    response = _generate_with_retry(build_prompt(question, chunks, history))
    try:
        data = json.loads(response.text)
        return {
            "answer": str(data.get("answer", "")).strip(),
            "follow_up_questions": [str(q) for q in data.get("follow_up_questions", [])][:3],
        }
    except (json.JSONDecodeError, TypeError):
        return {"answer": (response.text or "").strip(), "follow_up_questions": []}


def rewrite_query(question: str, history: list[dict]) -> str:
    """Expand the question with synonyms so wording differences don't hurt retrieval."""
    convo = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-4:])
    prompt = (
        "Rewrite the user's question as a keyword-rich search query for a document "
        "search engine. Add synonyms and alternative phrasings (for example "
        "'weights' -> 'weight percentage contribute'). Resolve references like "
        "'it' or 'that' using the conversation. Output only the query on one line.\n\n"
        + (f"CONVERSATION:\n{convo}\n\n" if convo else "")
        + f"QUESTION: {question}"
    )
    try:
        response = _client().models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        return (response.text or "").strip().splitlines()[0]
    except Exception:
        return ""  # fall back to the original question    