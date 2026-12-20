"""Doc Copilot web app.

Run:  streamlit run src/app.py   ->  http://localhost:8501 (your machine only)
"""
import re
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ask import ask  # noqa: E402
from common import DOCS_DIR  # noqa: E402

st.set_page_config(page_title="Doc Copilot", layout="centered")
st.title("Doc Copilot")
st.caption("Answers come only from your organisation's documents, with sources. "
           "A person checks important answers before acting on them.")

with st.sidebar:
    st.subheader("Documents in this demo")
    for f in sorted(p for p in DOCS_DIR.rglob("*") if p.is_file()):
        st.write(f"• {f.name}")
    st.caption("Add or change files in data/docs, then run `python src/ingest.py`.")

question = st.text_input("Ask a question", "How many days of carer's leave do I get?")
if st.button("Ask", type="primary") and question.strip():
    with st.spinner("Searching the documents..."):
        answer, sources = ask(question)
    st.markdown(answer)
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 0 < int(n) <= len(sources)})
    if cited:
        st.markdown("**Sources**")
        for n in cited:
            s = sources[n - 1]
            with st.expander(f"[{n}] {s['source']}, {s['location']}"):
                st.write(s["content"])
