"""Streamlit UI for the CUT Admissions AI Assistant.

Run:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from assistant import config, llm
from assistant.agents import SPECIALISTS
from assistant.coordinator import OUT_OF_SCOPE, Coordinator
from assistant.escalation import list_tickets, resolve
from assistant.ingest import build_index
from assistant.language import EN, LANGUAGE_NAMES, UR

st.set_page_config(page_title="CUT Admissions Assistant", page_icon="🎓", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu&display=swap');
.urdu { direction: rtl; text-align: right; font-family: 'Noto Nastaliq Urdu', 'Jameel Noori Nastaleeq', serif;
        font-size: 1.15rem; line-height: 2.3; }
.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:0.78rem; margin-right:4px;
         border:1px solid rgba(128,128,128,.4); }
</style>
""", unsafe_allow_html=True)

AGENT_NAMES = {k: s.name for k, s in SPECIALISTS.items()} | {OUT_OF_SCOPE: "Out of scope"}
STATUS_LABEL = {"answered": "✅ Answered and validated", "not_found": "🔎 Not in documents → escalated",
                "escalated": "⚠️ Failed validation → escalated", "out_of_scope": "🚫 Out of scope"}

EXAMPLES = {
    "English": ["What is the tuition fee for BS Computer Science?",
                "What are the eligibility requirements for PhD?",
                "When is the CUT-AT held and what are the passing marks?",
                "Can I get a refund if I withdraw in the second week?"],
    "اردو": ["بی ایس کمپیوٹر سائنس کی فیس کتنی ہے؟",
             "داخلہ ٹیسٹ میں کتنے سوالات ہوتے ہیں؟",
             "ہاسٹل کی سہولت کے بارے میں بتائیں"],
    "Roman Urdu": ["BBA ke liye eligibility kya hai?",
                   "mujhe need based scholarship kaise milegi?",
                   "undergraduate apply karne ki last date kya hai?"],
}


@st.cache_resource(show_spinner="Loading knowledge base into Qdrant…")
def get_coordinator() -> Coordinator:
    return Coordinator()


# ---------------- sidebar ----------------
with st.sidebar:
    st.markdown("#### 👥 Group members")
    for name, sid in config.TEAM:
        st.markdown(f"**{name}**  \n`{sid}`")
    st.divider()
    st.header("⚙️ Settings")
    models = llm.list_models()
    if not models:
        st.error(f"Ollama is not reachable at {config.OLLAMA_URL}. Run `ollama serve`.")
        st.stop()
    chat_models = [m for m in models if "embed" not in m]
    config.CHAT_MODEL = st.selectbox(
        "Answering / routing model", chat_models,
        index=chat_models.index(config.CHAT_MODEL) if config.CHAT_MODEL in chat_models else 0)
    config.TRANSLATE_MODEL = st.selectbox(
        "Translation model (Urdu / Roman Urdu)", chat_models,
        index=chat_models.index(config.TRANSLATE_MODEL) if config.TRANSLATE_MODEL in chat_models else 0)
    show_trace = st.toggle("Show agent trace", value=True)

    coord = get_coordinator()
    meta = coord.store.meta
    st.caption(f"📚 {meta.get('documents')} documents · {meta.get('chunks')} chunks · "
               f"{meta.get('embed_model')} · built {meta.get('built_at')}")
    if st.button("Rebuild knowledge base index"):
        with st.spinner("Re-ingesting documents…"):
            build_index(verbose=False)
            get_coordinator.clear()
        st.rerun()

    st.divider()
    st.subheader("Try an example")
    for group, qs in EXAMPLES.items():
        st.caption(group)
        for q in qs:
            if st.button(q, key=f"ex-{q}", use_container_width=True):
                st.session_state.pending = q


def render_text(text: str, lang: str) -> None:
    if lang == UR:
        st.markdown(f'<div class="urdu">{text}</div>', unsafe_allow_html=True)
    else:
        st.markdown(text)


def render_response(r: dict) -> None:
    render_text(r["answer"], r["language"])
    if r["language"] != EN and r["status"] == "answered":
        with st.expander("Verified English answer (source of truth)"):
            st.markdown(r["answer_en"])
            if r["translation_missing_numbers"]:
                st.warning(f"The translation dropped these figures: {r['translation_missing_numbers']}. "
                           "Rely on the English answer.")
    if r["sources"] and r["status"] == "answered":
        with st.expander(f"📄 Sources ({len(r['sources'])})"):
            for s in r["sources"]:
                st.markdown(f"**[{s['number']}] {s['title']} › {s['section']}**  \n"
                            f"`{s['source']}` · similarity {s['similarity']:.2f}")
                st.caption(s["text"][:400] + ("…" if len(s["text"]) > 400 else ""))
    if show_trace:
        with st.expander("🧭 Agent trace"):
            st.markdown(
                f"<span class='badge'>Language: {LANGUAGE_NAMES[r['language']]}</span>"
                f"<span class='badge'>{STATUS_LABEL.get(r['status'], r['status'])}</span>"
                f"<span class='badge'>Total {r['timings'].get('total', 0)} s</span>",
                unsafe_allow_html=True)
            st.markdown(f"**Query understood as:** {r['english_query']}")
            st.markdown(f"**Coordinator routed to:** {', '.join(AGENT_NAMES[a] for a in r['agents'])} "
                        f"(via {r['route_method']}: {r['route_reason']})")
            if r["validation"]:
                v = r["validation"]
                st.markdown(f"**Validation:** {'passed' if v['passed'] else 'failed'} · cited {v['cited']}"
                            + (f" · issues: {v['issues']}" if v["issues"] else ""))
            if r["ticket"]:
                st.markdown(f"**Escalation ticket:** `{r['ticket']}`")
            st.json(r["timings"], expanded=False)


# ---------------- main ----------------
tab_chat, tab_staff = st.tabs(["🎓 Ask Admissions", "🧑‍💼 Staff review queue"])

with tab_chat:
    st.title("CUT Admissions AI Assistant")
    st.markdown(f"**{config.PROJECT}** &nbsp;·&nbsp; Developed by "
                + " &nbsp;&&nbsp; ".join(f"**{n}** ({sid})" for n, sid in config.TEAM))
    st.caption("Ask in **English**, **اردو** or **Roman Urdu**. Answers come only from the official "
               "admissions documents and run fully on this computer through Ollama. "
               "_Crescent University of Technology is a fictional institution used as sample data._")

    st.session_state.setdefault("history", [])
    for turn in st.session_state.history:
        with st.chat_message("user"):
            render_text(turn["query"], turn["response"]["language"])
        with st.chat_message("assistant"):
            render_response(turn["response"])

    query = st.chat_input("Type your admissions question…")
    query = query or st.session_state.pop("pending", None)
    if query:
        with st.chat_message("user"):
            st.markdown(query)
        with st.chat_message("assistant"):
            with st.status("Working…", expanded=True) as status:
                try:
                    resp = coord.handle(query, progress=status.write).to_dict()
                    status.update(label=f"Done in {resp['timings'].get('total', 0)} s",
                                  state="complete", expanded=False)
                except llm.OllamaError as exc:
                    status.update(label="Ollama error", state="error")
                    st.error(str(exc))
                    st.stop()
            render_response(resp)
        st.session_state.history.append({"query": query, "response": resp})

with tab_staff:
    st.header("Human escalation queue")
    st.caption("Questions the assistant could not answer from the documents, or whose draft answer "
               "failed validation, wait here for admissions staff.")
    tickets = list_tickets()
    if not tickets:
        st.info("No escalated questions yet.")
    for t in reversed(tickets):
        icon = "🟢" if t["status"] == "resolved" else "🟠"
        with st.expander(f"{icon} [{t['id']}] {t['query']}  ·  {t['created_at']}"):
            st.markdown(f"**Language:** {LANGUAGE_NAMES.get(t['language'], t['language'])} · "
                        f"**Understood as:** {t['english_query']}")
            st.markdown(f"**Routed to:** {', '.join(AGENT_NAMES.get(a, a) for a in t['agents'])}")
            st.markdown(f"**Reason:** {t['reason']}")
            if t.get("draft_answer"):
                st.markdown("**Draft answer (blocked):**")
                st.code(t["draft_answer"], language=None)
            if t["status"] == "resolved":
                st.success(f"Staff reply: {t['staff_reply']}")
            else:
                reply = st.text_area("Staff reply", key=f"reply-{t['id']}")
                if st.button("Mark resolved", key=f"resolve-{t['id']}") and reply.strip():
                    resolve(t["id"], reply.strip())
                    st.rerun()
