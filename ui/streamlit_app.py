"""Streamlit front end for the support assistant."""
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Support Assistant", page_icon="🛠️", layout="wide")
st.title("🛠️ Enterprise Support Assistant")
st.caption("Ask questions about your uploaded documentation.")

if "messages" not in st.session_state:
    st.session_state.messages = []  # {role, content, sources, follow_ups}
if "pending" not in st.session_state:
    st.session_state.pending = None


def api(method: str, path: str, **kwargs):
    try:
        r = requests.request(method, f"{API_URL}{path}", timeout=120, **kwargs)
        r.raise_for_status()
        return r.json()
    except requests.HTTPError as e:
        try:
            detail = e.response.json().get("detail", str(e))
        except ValueError:
            detail = f"Server error {e.response.status_code}: {e.response.text[:300]}"
        st.error(detail)
    except requests.ConnectionError:
        st.error(f"Cannot reach the API at {API_URL}. Is it running?")
    return None


# ---------- Sidebar: document management ----------
with st.sidebar:
    st.header("Documents")
    uploads = st.file_uploader(
        "Upload troubleshooting docs",
        type=["pdf", "docx", "txt", "md", "log", "conf", "sh"],
        accept_multiple_files=True,
    )
    if uploads and st.button("Index documents", type="primary"):
        with st.spinner("Extracting, chunking and embedding…"):
            files = [("files", (u.name, u.getvalue())) for u in uploads]
            res = api("POST", "/documents", files=files)
        if res:
            for d in res["ingested"]:
                st.success(f"{d['name']}: {d['chunks']} chunks")

    docs = (api("GET", "/documents") or {}).get("documents", [])
    scope = st.selectbox("Search in", ["All documents"] + [d["name"] for d in docs])
    for d in docs:
        c1, c2 = st.columns([4, 1])
        c1.write(f"📄 {d['name']} · {d['chunks']} chunks")
        if c2.button("🗑", key=f"del-{d['name']}"):
            api("DELETE", f"/documents/{d['name']}")
            st.rerun()
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()


# ---------- Chat ----------
def render_assistant(msg: dict, idx: int):
    st.markdown(msg["content"])
    if msg.get("sources"):
        with st.expander(f"Sources ({len(msg['sources'])})"):
            for s in msg["sources"]:
                page = f", page {s['page']}" if s["page"] else ""
                st.markdown(f"**[{s['id']}] {s['source']}{page}** · relevance {s['score']:.2f}")
                st.code(s["snippet"], language=None)
    for j, q in enumerate(msg.get("follow_ups", [])):
        if st.button(f"↪ {q}", key=f"fu-{idx}-{j}"):
            st.session_state.pending = q
            st.rerun()


for i, m in enumerate(st.session_state.messages):
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            render_assistant(m, i)
        else:
            st.markdown(m["content"])

typed = st.chat_input("e.g. Why is my disk full but df shows free inodes?")
question = st.session_state.pending or typed
st.session_state.pending = None

if question:
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"), st.spinner("Searching documentation…"):
        res = api(
            "POST",
            "/ask",
            json={
                "question": question,
                "history": history,
                "source": None if scope == "All documents" else scope,
            },
        )
    if res:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": res["answer"],
                "sources": res["sources"],
                "follow_ups": res["follow_up_questions"],
            }
        )
        st.rerun()
