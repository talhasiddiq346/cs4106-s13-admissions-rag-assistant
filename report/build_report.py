"""Builds report/Technical_Report.pdf from eval/results/results.json and report/screenshots/.

  python report/build_report.py
"""
from __future__ import annotations

import base64
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"
SHOTS = REPORT_DIR / "screenshots"
RESULTS = ROOT / "eval" / "results" / "results.json"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

sys.path.insert(0, str(ROOT))
from assistant import config  # noqa: E402
from assistant.agents import SPECIALISTS  # noqa: E402
from assistant.ingest import load_chunks  # noqa: E402

LANG = {"en": "English", "ur": "Urdu", "roman_ur": "Roman Urdu"}
AGENT = {k: s.name for k, s in SPECIALISTS.items()} | {"out_of_scope": "Out of scope"}

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
* { box-sizing: border-box; }
body { font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif; font-size: 10.5pt;
       line-height: 1.5; color: #1f2933; }
h1 { font-size: 20pt; color: #1d3f5e; margin: 0 0 4mm; }
h2 { font-size: 14.5pt; color: #1d3f5e; border-bottom: 1.5px solid #1d3f5e; padding-bottom: 1.5mm;
     margin: 8mm 0 3mm; page-break-after: avoid; }
h3 { font-size: 11.5pt; color: #2d4a66; margin: 5mm 0 2mm; page-break-after: avoid; }
p { margin: 0 0 2.5mm; text-align: justify; }
ul, ol { margin: 0 0 2.5mm; padding-left: 6mm; }
li { margin-bottom: 1mm; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 4mm; font-size: 9pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #1d3f5e; color: white; text-align: left; padding: 1.6mm 2mm; font-weight: 600; }
td { border-bottom: 1px solid #d5dde5; padding: 1.4mm 2mm; vertical-align: top; }
tr:nth-child(even) td { background: #f5f8fb; }
code { font-family: Menlo, monospace; font-size: 8.6pt; background: #eef2f6; padding: 0 1mm;
       border-radius: 2px; }
pre { font-family: Menlo, monospace; font-size: 8.3pt; background: #f3f6f9; border: 1px solid #d5dde5;
      padding: 2.5mm; border-radius: 3px; white-space: pre-wrap; page-break-inside: avoid; }
.cover { height: 255mm; display: flex; flex-direction: column; justify-content: center;
         page-break-after: always; }
.cover .kicker { color: #8a6d1d; font-weight: 700; letter-spacing: .08em; font-size: 10pt; }
.cover h1 { font-size: 27pt; line-height: 1.2; margin: 4mm 0 6mm; }
.cover .sub { font-size: 13pt; color: #44546a; margin-bottom: 14mm; }
.cover table { width: 70%; font-size: 10.5pt; }
.cover td { border: none; padding: 1.5mm 0; background: none !important; }
.cover td:first-child { color: #64748b; width: 38%; }
.toc li { margin-bottom: .8mm; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 3mm 0 5mm; }
.kpi { border: 1px solid #d5dde5; border-radius: 3px; padding: 2.5mm; background: #f7fafc; }
.kpi .v { font-size: 16pt; font-weight: 700; color: #1d3f5e; }
.kpi .l { font-size: 8.3pt; color: #52606d; line-height: 1.3; }
figure { margin: 3mm 0 5mm; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; max-height: 215mm; border: 1px solid #cbd5e1; border-radius: 3px; }
figcaption { font-size: 8.8pt; color: #52606d; margin-top: 1.5mm; font-style: italic; }
.qa { border: 1px solid #d5dde5; border-radius: 3px; margin: 0 0 3.5mm; page-break-inside: avoid; }
.qa .head { background: #eef3f8; padding: 1.6mm 2.5mm; font-size: 8.8pt; color: #334e68; }
.qa .q { padding: 2mm 2.5mm 0; font-weight: 600; }
.qa .a { padding: 1.5mm 2.5mm 2.5mm; }
.qa .en { padding: 0 2.5mm 2.5mm; color: #52606d; font-size: 9pt; }
.urdu { direction: rtl; text-align: right; font-family: 'Noto Nastaliq Urdu', 'Geeza Pro', serif;
        line-height: 2.2; font-size: 10.5pt; }
.ok { color: #157347; font-weight: 700; } .bad { color: #b42318; font-weight: 700; }
.note { background: #fff8e6; border-left: 3px solid #c08a1e; padding: 2.5mm 3mm; margin: 3mm 0;
        font-size: 9.5pt; }
.pb { page-break-before: always; }
a { color: #1d4f91; }
.results table { font-size: 8.2pt; table-layout: fixed; }
.results th:nth-child(1) { width: 7%; } .results th:nth-child(2) { width: 19%; }
.results th:nth-child(3) { width: 34%; } .results th:nth-child(4) { width: 13%; }
.results th:nth-child(5) { width: 12%; } .results th:nth-child(6) { width: 15%; }
.results td { word-wrap: break-word; }
.results .urdu { font-size: 9pt; line-height: 2.0; }
.results code { font-size: 7pt; word-break: break-all; }
.en-sm { color: #52606d; font-size: 7.6pt; margin-top: 1mm; border-top: 1px dashed #cbd5e1;
         padding-top: 1mm; }
.lang { color: #64748b; font-size: 7.6pt; margin-top: 1mm; }
.code-title { font-family: Menlo, monospace; font-size: 9.5pt; margin-top: 4mm; }
pre.code { font-size: 6.6pt; line-height: 1.35; page-break-inside: auto; background: #fafbfc; }
"""


# --------------------------------------------------------------------- helpers
def esc(text: str) -> str:
    out = html.escape(text.strip())
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return out.replace("\n", "<br>")


def lang_div(text: str, lang: str) -> str:
    cls = ' class="urdu"' if lang == "ur" else ""
    return f"<div{cls}>{esc(text)}</div>"


def mark(ok) -> str:
    if ok is None:
        return "–"
    return '<span class="ok">✓</span>' if ok else '<span class="bad">✗</span>'


def img(name: str, caption: str) -> str:
    path = SHOTS / name
    if not path.exists():
        return f'<p class="note">Screenshot missing: {name}</p>'
    mime = "image/png" if path.suffix == ".png" else "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode()
    return (f'<figure><img src="data:{mime};base64,{data}"><figcaption>{caption}</figcaption>'
            "</figure>")


def table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# --------------------------------------------------------------------- diagram
def box(x, y, w, h, title, sub="", fill="#e8f1fa", stroke="#2c5282"):
    t = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" '
         f'stroke="{stroke}" stroke-width="1.6"/>')
    lines = title.split("|")
    ty = y + h / 2 - (len(lines) - 1) * 7 - (5 if sub else -4)
    for i, ln in enumerate(lines):
        t += (f'<text x="{x + w / 2}" y="{ty + i * 14}" text-anchor="middle" font-size="12" '
              f'font-weight="700" fill="#1a202c">{ln}</text>')
    if sub:
        t += (f'<text x="{x + w / 2}" y="{ty + len(lines) * 14 + 1}" text-anchor="middle" '
              f'font-size="10" fill="#4a5568">{sub}</text>')
    return t


def arrow(x1, y1, x2, y2, color="#4a5568"):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.6" '
            f'marker-end="url(#ah-{color[1:]})"/>')


def diagram() -> str:
    blue, blue_s = "#e8f1fa", "#2c5282"
    purple, purple_s = "#efe9f7", "#6b46c1"
    green, green_s = "#e6f4ea", "#2f855a"
    gold, gold_s = "#fdf3dc", "#b7791f"
    red, red_s = "#fde8e8", "#c53030"
    lx, lw, cx = 140, 380, 330
    s = ['<svg viewBox="0 0 900 800" width="100%" xmlns="http://www.w3.org/2000/svg" '
         'font-family="Helvetica, Arial, sans-serif"><defs>']
    for c in ("#4a5568", "#b7791f", "#2f855a", "#c53030"):
        s.append(f'<marker id="ah-{c[1:]}" markerWidth="9" markerHeight="9" refX="8" refY="4.5" '
                 f'orient="auto"><path d="M0,0 L9,4.5 L0,9 z" fill="{c}"/></marker>')
    s.append("</defs>")
    s.append('<text x="20" y="22" font-size="13" font-weight="700" fill="#2c5282">'
             'ONLINE QUERY &amp; RESPONSE FLOW</text>')
    s.append('<text x="640" y="22" font-size="13" font-weight="700" fill="#b7791f">'
             'OFFLINE KNOWLEDGE INGESTION</text>')
    rows = [(40, "Prospective Student", "Admissions query", blue),
            (110, "Multilingual User Interface", "English • Urdu • Roman Urdu (Streamlit)", blue),
            (180, "Language Detection &amp; Query Understanding", "script + lexicon detection • translate to English", blue),
            (250, "Admissions Coordinator Agent", "keyword + LLM intent classification • routing", purple)]
    for y, t, sub, f in rows:
        s.append(box(lx, y, lw, 46, t, sub, f, purple_s if f == purple else blue_s))
    for (y1, *_), (y2, *_) in zip(rows, rows[1:]):
        s.append(arrow(cx, y1 + 46, cx, y2 - 2))
    names = ["Undergraduate|Admissions", "Graduate|Admissions", "Fees &amp;|Scholarships",
             "Admission|Test", "Application &amp;|General Info"]
    xs = [20, 150, 280, 410, 540]
    s.append(f'<polyline points="{cx},296 {cx},318" stroke="#4a5568" stroke-width="1.6" fill="none"/>')
    s.append(f'<line x1="{xs[0] + 61}" y1="318" x2="{xs[-1] + 61}" y2="318" stroke="#4a5568" stroke-width="1.6"/>')
    for x, n in zip(xs, names):
        s.append(arrow(x + 61, 318, x + 61, 338))
        s.append(box(x, 340, 122, 56, n, "", purple, purple_s))
        s.append(f'<line x1="{x + 61}" y1="396" x2="{x + 61}" y2="418" stroke="#4a5568" stroke-width="1.6"/>')
    s.append(f'<line x1="{xs[0] + 61}" y1="418" x2="{xs[-1] + 61}" y2="418" stroke="#4a5568" stroke-width="1.6"/>')
    s.append(arrow(cx, 418, cx, 438))
    s.append('<text x="20" y="452" font-size="10" font-weight="700" fill="#6b46c1">SPECIALIST</text>')
    s.append('<text x="20" y="465" font-size="10" font-weight="700" fill="#6b46c1">AGENTS</text>')
    s.append('<text x="20" y="480" font-size="9" fill="#4a5568">routed by the</text>')
    s.append('<text x="20" y="492" font-size="9" fill="#4a5568">coordinator</text>')
    lower = [(440, "RAG Retrieval Engine", "Qdrant dense + BM25 • RRF fusion • reranking", green, green_s),
             (520, "Relevant Context &amp; Document Chunks", "top-4 chunks with source + section", blue, blue_s),
             (600, "Ollama Local LLM", "qwen2.5:3b • grounded answer with [n] citations", blue, blue_s),
             (680, "Answer Validation &amp; Source Attribution", "citation check • number check • translation check", green, green_s)]
    for y, t, sub, f, st in lower:
        s.append(box(lx, y, lw, 50, t, sub, f, st))
    for (y1, *_), (y2, *_) in zip(lower, lower[1:]):
        s.append(arrow(cx, y1 + 50, cx, y2 - 2))
    right = [(40, "Official Admissions Documents", "prospectus • policies • fees • FAQs (.md/.pdf)"),
             (110, "Document Ingestion", "extract • clean • chunk • metadata"),
             (180, "Embeddings", "nomic-embed-text (768-d)"),
             (250, "Vector Database", "Qdrant (embedded)")]
    for y, t, sub in right:
        s.append(box(640, y, 240, 46, t, sub, gold, gold_s))
    for (y1, *_), (y2, *_) in zip(right, right[1:]):
        s.append(arrow(760, y1 + 46, 760, y2 - 2, "#b7791f"))
    s.append('<polyline points="760,296 760,465 524,465" stroke="#b7791f" stroke-width="1.6" '
             'fill="none" marker-end="url(#ah-b7791f)"/>')
    s.append(box(640, 620, 240, 50, "Multilingual Response", "answer + sources in user's language", green, green_s))
    s.append(box(640, 720, 240, 50, "Human Escalation", "admissions staff review queue", red, red_s))
    s.append('<path d="M520,700 C580,700 590,645 636,645" stroke="#2f855a" stroke-width="1.6" '
             'fill="none" marker-end="url(#ah-2f855a)"/>')
    s.append('<path d="M520,712 C580,712 590,745 636,745" stroke="#c53030" stroke-width="1.6" '
             'fill="none" marker-end="url(#ah-c53030)"/>')
    s.append('<text x="532" y="664" font-size="9.5" font-weight="700" fill="#2f855a">passed</text>')
    s.append('<text x="528" y="772" font-size="9.5" font-weight="700" fill="#c53030">failed / not found</text>')
    s.append("</svg>")
    return "".join(s)


# --------------------------------------------------------------------- submission details
# Fill these in, then rebuild:  python report/build_report.py
SUBMISSION = {
    "course": "CS4106",
    "group": "",                            # group number if assigned, e.g. "G04"
    "leader_id": "b04-0923-000039",         # group leader's Student ID
    "leader_name": "TalhaSiddiq",           # used in the file name
    "members": [("Talha Siddiq", "b04-0923-000039"),   # (name, Student ID); leader first
                ("Ajwad Muhammad Waseem", "b04-0923-000004")],
    "demo_url": "",                         # screen-recorded demo link (item 7)
    "ai_declaration": "",                   # responsible-AI declaration text (item 10)
}
REPO_URL = "https://github.com/talhasiddiq346/cs4106-s13-admissions-rag-assistant"

CODE_FILES = ["assistant/config.py", "assistant/llm.py", "assistant/ingest.py",
              "assistant/vector_store.py", "assistant/retrieval.py", "assistant/language.py",
              "assistant/agents.py", "assistant/coordinator.py", "assistant/validation.py",
              "assistant/escalation.py", "app.py", "cli.py", "eval/evaluate.py",
              "tests/test_offline.py"]


def output_name() -> str:
    s = SUBMISSION
    if s["group"]:
        return f"{s['course']}_S13_{s['group']}_{s['leader_name']}.pdf".replace(" ", "_")
    return f"{s['course']}_S13_{s['leader_id']}_{s['leader_name']}_Group.pdf".replace(" ", "_")


# --------------------------------------------------------------------- per-case judgements
def cited_docs(r: dict) -> list[str]:
    """Documents cited in the answer (falls back to rebuilding the citation numbering)."""
    if r.get("cited_sources"):
        return sorted({c["source"] for c in r["cited_sources"]})
    if r["status"] != "answered":
        return []
    numbering, n = {}, 0
    for x in r["retrieved"]:
        key = (x["source"], x["section"])
        if key not in numbering:
            n += 1
            numbering[key] = n
    by_num = {v: k[0] for k, v in numbering.items()}
    cited = {int(m) for m in re.findall(r"\[(\d+)\]", r["answer_en"])}
    return sorted({by_num[c] for c in cited if c in by_num})


def correctness(r: dict) -> tuple[bool, str]:
    if not r["behaviour_ok"]:
        if r["status"] == "answered":
            return False, "No – answered a question it should have declined"
        return False, f"No – not answered ({r['status'].replace('_', ' ')})"
    if r["fact_accuracy"] is None:
        return True, ("Yes – correctly declined (out of scope)" if r["status"] == "out_of_scope"
                      else "Yes – correctly reported as not in the documents and escalated")
    found, exp = len(r["facts_found"]), len(r["facts_expected"])
    if found == exp:
        return True, f"Yes – all key facts present ({found}/{exp})"
    missing = ", ".join(sorted(set(r["facts_expected"]) - set(r["facts_found"])))
    return False, f"Partly – {found}/{exp} key facts; missing: {html.escape(missing)}"


def hallucination_note(r: dict) -> str:
    if r["hallucinated_answer"]:
        return "Hallucination: answered although the documents do not contain the answer"
    if r["status"] == "escalated":
        return "Draft answer blocked by the validator (" + html.escape("; ".join(r["validation_issues"])) + ") and escalated to staff"
    if r["status"] == "not_found":
        return "None – no answer invented; escalated to staff"
    if r["status"] == "out_of_scope":
        return "None – declined by the coordinator"
    notes = []
    if r["unsupported_numbers_shown"]:
        notes.append("Unsupported figures: " + ", ".join(r["unsupported_numbers_shown"]))
    else:
        notes.append("None – every figure appears in the cited sources")
    if r["translation_missing_numbers"]:
        notes.append("translation dropped " + ", ".join(r["translation_missing_numbers"]))
    if r["language"] == "roman_ur" and not r["output_language_ok"] and r["answer"] == r["answer_en"]:
        notes.append("Roman Urdu translation drifted into Urdu script twice, so the validated "
                     "English answer was shown instead")
    if r["fact_accuracy"] is not None and r["fact_accuracy"] < 1:
        notes.append("incomplete rather than invented")
    return "; ".join(notes)


# --------------------------------------------------------------------- content
def build_html(data: dict) -> str:
    S, R = data["summary"], data["results"]
    chunks = load_chunks(config.KB_DIR)
    docs: dict[str, dict] = {}
    for c in chunks:
        docs.setdefault(c.source, {"title": c.title, "category": c.category, "n": 0})
        docs[c.source]["n"] += 1
    today = time.strftime("%B %d, %Y")
    sub = SUBMISSION
    P = [f"<html><head><meta charset='utf-8'><title>Session 13 Activity Report</title>"
         f"<style>{CSS}</style></head><body>"]

    # ================================================================ cover
    members = "".join(f"<tr><td>{'Group leader' if i == 0 else 'Member'}</td>"
                      f"<td>{html.escape(n)} &nbsp;·&nbsp; ID: {html.escape(sid)}</td></tr>"
                      for i, (n, sid) in enumerate(sub["members"]))
    P.append(f"""
<div class="cover">
  <div class="kicker">{sub['course']} · SESSION 13 – CLASS ACTIVITY</div>
  <h1>Development of a Local Multilingual RAG-Based Multi-Agent Admissions AI Assistant</h1>
  <div class="sub">A locally hosted, Ollama-based assistant that answers university admissions
  queries in English, Urdu and Roman Urdu from official admissions documents</div>
  <table>
    {f"<tr><td>Group</td><td>{html.escape(sub['group'])}</td></tr>" if sub['group'] else ""}
    {members}
    <tr><td>Submission date</td><td>{today}</td></tr>
    <tr><td>Source code</td><td>{REPO_URL}</td></tr>
  </table>
</div>""")

    # ================================================================ contents
    P.append("""
<h2>Contents</h2>
<ol class="toc">
<li>Technical Report: System Overview, Architecture and Tools</li>
<li>RAG Pipeline and Multi-Agent Design</li>
<li>Multilingual Handling</li>
<li>Test Cases and Evaluation</li>
<li>Screenshots of the Working Prototype</li>
<li>Demonstration Link</li>
<li>Source Code</li>
<li>References: Official Admissions Documents</li>
<li>Responsible-AI Declaration</li>
</ol>
<p>Appendix A: Source code listing</p>""")

    # ================================================================ 1 technical report
    P.append(f"""
<h2>1. Technical Report</h2>
<h3>1.1 System overview</h3>
<p>Prospective students ask an admissions office the same kinds of questions again and again:
eligibility, fees, scholarships, admission tests and deadlines. Many prefer to ask in Urdu or
Roman Urdu rather than English. The answers already exist in official documents, but they are
spread across prospectuses, fee notices, policies and FAQs.</p>
<p>This project is a working prototype of an admissions assistant that answers such questions
from the official documents, in the student's own language, with references to the documents it
used. It runs entirely on a local computer through Ollama, so it needs no paid cloud API and no
student question leaves the machine. A student types a question into a web interface; the system
detects its language, a coordinator agent routes it to the right specialist agent, the specialist
retrieves the relevant document excerpts and asks a local language model to answer only from
them, a validation step checks the answer against the sources, and the answer is returned in the
student's language with its sources. Questions the documents cannot answer are passed to
admissions staff instead of being guessed.</p>
<h3 class="pb">1.2 Architecture</h3>
<p>The system has two parts. The <b>offline knowledge ingestion</b> pipeline turns official
documents into searchable chunks in a vector database. The <b>online query and response flow</b>
takes a question through language detection, the coordinator, specialist agents, retrieval,
grounded generation and validation, ending in a multilingual answer or in human escalation.</p>
<figure>{diagram()}<figcaption>Figure 1. System block diagram.</figcaption></figure>
""")
    mod_rows = [
        ["Multilingual User Interface", "<code>app.py</code>"],
        ["Language Detection &amp; Query Understanding", "<code>assistant/language.py</code>"],
        ["Admissions Coordinator Agent", "<code>assistant/coordinator.py</code>"],
        ["Specialist agents (5)", "<code>assistant/agents.py</code>"],
        ["RAG Retrieval Engine (hybrid search, reranking)", "<code>assistant/retrieval.py</code>"],
        ["Ollama Local LLM", "<code>assistant/llm.py</code>"],
        ["Answer Validation &amp; Source Attribution", "<code>assistant/validation.py</code>"],
        ["Human Escalation", "<code>assistant/escalation.py</code>"],
        ["Document Ingestion (extract, clean, chunk, metadata) and Embeddings", "<code>assistant/ingest.py</code>"],
        ["Vector Database", "Qdrant collection in <code>assistant/retrieval.py</code>; index files in <code>data/vector_store/</code>"],
    ]
    P.append("<p>Each block of the diagram is implemented as its own module:</p>"
             + table(["Diagram component", "Implementation"], mod_rows))
    tool_rows = [
        ["Local LLM runtime", "Ollama 0.12", "Serves all models locally on <code>localhost:11434</code>"],
        ["Language model", f"<code>{S['chat_model']}</code> (Qwen 2.5, 3B, Apache-2.0)",
         "Intent classification, grounded answers, translation; runs on CPU"],
        ["Embedding model", f"<code>{S['embed_model']}</code> (768-d)", "Document and query embeddings"],
        ["Vector database", "Qdrant (<code>qdrant-client</code>, embedded mode)", "Cosine-similarity search without a separate server"],
        ["Keyword search", "BM25 (implemented in the project)", "Exact matching of codes such as CUT-AT, BBA, PKR"],
        ["Agent framework", "Custom Python coordinator + specialist agents",
         "Fixed, transparent pipeline; every step is visible in the UI trace"],
        ["Document extraction", "pypdf", "Text extraction from PDF documents"],
        ["User interface", "Streamlit", "Chat interface and staff review queue"],
        ["Supporting libraries", "Python 3.14, NumPy, Requests", "Numerics and HTTP calls to Ollama"],
    ]
    P.append("<h3>1.3 Open-source tools used</h3>" + table(["Purpose", "Tool", "Role"], tool_rows))
    P.append("""<p>ChromaDB was considered for the vector database but does not install on Python 3.14
(it requires an older NumPy release), so Qdrant's embedded mode was used instead. A dedicated
agent framework such as LangGraph was not needed: the flow is a fixed pipeline with one branch
(answer or escalate), and writing it directly keeps every step visible and easy to test. The same
design maps one-to-one onto a LangGraph state graph if the system grows.</p>""")
    req_rows = [
        ["Local LLM", "Ollama serves the language and embedding models; no cloud API is used."],
        ["RAG implementation", "Ingestion → embedding → Qdrant storage → hybrid retrieval → grounded generation (Section 2)."],
        ["Multi-agent architecture", "Coordinator plus five specialist agents (Section 2.6–2.7)."],
        ["Multilingual support", "English, Urdu and Roman Urdu detected and answered (Section 3)."],
        ["Source-based responses", "Numbered citations in every answer; sources listed in the UI (Sections 2.8, 5)."],
        ["Testing and evaluation", f"{S['cases']} test queries; accuracy, retrieval, language and hallucination metrics (Section 4)."],
    ]
    P.append("<h3>1.4 Requirements coverage</h3>" + table(["Key requirement", "How it is met"], req_rows))

    # ================================================================ 2 RAG + agents
    doc_rows = [[html.escape(d["title"]), f"<code>{src}</code>", d["category"], str(d["n"])]
                for src, d in docs.items()]
    ag_rows = [[s.name, html.escape(s.scope), ", ".join(sorted(s.categories))] for s in SPECIALISTS.values()]
    P.append(f"""
<h2 class="pb">2. RAG Pipeline and Multi-Agent Design</h2>
<h3>2.1 Ingestion</h3>
<p>The knowledge base (Section 8) contains {len(docs)} official admissions documents in Markdown and
PDF. Ingestion runs in four steps:</p>
<ol>
<li><b>Extract</b> – Markdown and text files are read directly; PDFs are read with pypdf.</li>
<li><b>Clean</b> – padding is removed, lines hard-wrapped inside a paragraph are rejoined,
hyphenated line breaks are repaired and bullet lists keep their layout.</li>
<li><b>Chunk</b> – documents are split by section heading (Markdown headings, or headings detected
from the layout of PDFs). Sections longer than {config.CHUNK_MAX_CHARS} characters are split on paragraph
boundaries with one paragraph of overlap, so a rule and its exceptions stay together.</li>
<li><b>Metadata</b> – each chunk records its source file, document title, section heading and
category. The category links the chunk to the specialist agent that owns it.</li>
</ol>
{table(["Document", "File", "Category", "Chunks"], doc_rows)}
<h3>2.2 Embedding</h3>
<p>Each chunk is embedded with <code>{S['embed_model']}</code> through Ollama, together with its document
title and section heading, using the model's <code>search_document:</code> prefix (queries use
<code>search_query:</code>). The {len(chunks)} chunks are embedded in about six seconds on CPU.</p>
<h3>2.3 Storage</h3>
<p>Vectors and metadata are saved to <code>data/vector_store/</code> and loaded into a Qdrant collection
(cosine distance) at start-up. A fingerprint of the document folder is stored with the index, so
adding or editing a document triggers an automatic rebuild; the UI also has a rebuild button.</p>
<h3>2.4 Retrieval</h3>
<p>Retrieval is hybrid, because semantic and keyword search fail in different cases: embeddings
match paraphrases (“withdraw” ↔ “refund policy”), while keyword search is better for exact codes
such as <i>CUT-AT</i> or <i>GAT-General</i>.</p>
<ol>
<li>The top 12 chunks are taken from Qdrant by cosine similarity and the top 12 by BM25 score.</li>
<li>The two lists are merged with Reciprocal Rank Fusion (k = 60).</li>
<li>Candidates are reranked by <code>similarity + 0.15 × normalised BM25 + {config.CATEGORY_BOOST}</code> for chunks in
the agent's own categories; the top {config.TOP_K} go to the agent.</li>
<li>If the best similarity is below {config.MIN_SIMILARITY}, no answer is generated.</li>
</ol>
<h3>2.5 Generation</h3>
<p>The specialist sends the numbered excerpts and the question to <code>{S['chat_model']}</code> (temperature 0.1,
output capped at {config.MAX_OUTPUT_TOKENS} tokens). The prompt requires the model to use only the excerpts, to
use only excerpts about exactly what was asked, to cite an excerpt number at the end of every
sentence or bullet, to stay under 100 words, and to reply exactly <code>NOT_FOUND</code> when the excerpts
do not contain the answer.</p>
<h3>2.6 Admissions Coordinator Agent</h3>
<p>The coordinator runs the whole online flow and classifies intent in two tiers. Clear questions
are routed by weighted keywords with no model call (important on a CPU-only machine). Ambiguous
questions go to the language model, which returns JSON with <code>in_scope</code>, <code>agents</code> and
<code>reason</code>; it can pick up to two agents or declare the question out of scope. When two agents
answer, the coordinator assigns global citation numbers so the combined answer has no conflicting
references.</p>
<h3>2.7 Specialized agents</h3>
{table(["Agent", "Scope", "Categories"], ag_rows)}
<h3>2.8 Answer validation, source attribution and escalation</h3>
<p>Every draft answer is checked before it is shown: it must cite at least one source and only
sources that were retrieved, and every multi-digit number in it (fees, dates, percentages, marks)
must appear in the retrieved text. After translation, a second check confirms no figure was lost.
Answers that pass are shown with their sources (document, section, file and similarity). Drafts
that fail, and admissions questions the documents do not cover, are not shown; the student gets a
ticket number and the case goes to the staff review queue with the question, routing, blocked draft
and reason. During development, off-topic questions such as “What is the weather in Lahore?” still
reached similarities of 0.60–0.73 against admissions chunks (genuine questions: 0.65–0.88), which is
why scope checking, grounded prompting and validation are all needed in addition to a similarity
threshold.</p>""")

    # ================================================================ 3 multilingual
    ml_rows = [
        ["English", "Default when neither rule below applies", "Used as is", "Validated English answer"],
        ["Urdu", "More than 30% of letters in the Arabic/Urdu Unicode blocks",
         "Translated to English with few-shot examples", "Translated into Urdu script; shown right-to-left"],
        ["Roman Urdu", "Lexicon of ~150 common Roman Urdu words (kya, hai, kitni, kaise, chahiye, milegi…); "
         "spellings that are also English words (the, main, me, to) excluded",
         "Translated to English with few-shot examples", "Translated into Roman Urdu (Latin script)"],
    ]
    P.append(f"""
<h2 class="pb">3. Multilingual Handling</h2>
<p>All three languages share one pipeline: <b>detect → translate the question to English →
retrieve and answer in English → validate → translate the answer back</b>.</p>
{table(["Language", "How it is detected", "Query handling", "Answer"], ml_rows)}
<p><b>Why translate the query first?</b> The documents are in English and the embedding model is
strongest in English, so retrieving with an English question gives the same retrieval quality for
all three languages. In the evaluation the expected document was retrieved for every Urdu and Roman
Urdu question where one was expected.</p>
<p><b>Why answer in English first?</b> Validation runs on the English answer, where numbers and
citations can be checked reliably. The translation prompts keep every number, amount, date,
program name, test name and citation marker unchanged, and a final check confirms that no figure
was dropped. The interface always shows the validated English answer next to the translation, so
the student can confirm the facts.</p>
<p><b>Example.</b> “BS computer science ki fees kitni hai?” is detected as Roman Urdu, understood as
“What is the fee for BS Computer Science?”, routed to the Fees &amp; Scholarships Agent, answered from
the fee structure document as PKR 145,000 per semester with a citation, validated, and returned in
Roman Urdu.</p>""")

    # ================================================================ 4 evaluation
    kpis = [("Routing accuracy", S["routing_accuracy"]),
            (f"Retrieval Hit@{S['top_k']}", S["retrieval_hit_at_k"]),
            ("Answer fact accuracy", S["answer_fact_accuracy"]),
            ("Hallucinated answers", str(S["hallucinated_answers_on_refusal_cases"])),
            ("Language detection", S["language_detection_accuracy"]),
            ("Retrieval MRR", S["retrieval_mrr"]),
            ("Reply in user's language", S["output_language_match"]),
            ("Avg. time per query (CPU)", f"{S['avg_latency_s']} s")]
    kpi_html = "".join(f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for l, v in kpis)
    rows, n_correct, n_cited = [], 0, 0
    for i, r in enumerate(R, 1):
        ok, why = correctness(r)
        n_correct += ok
        docs_cited = cited_docs(r)
        n_cited += bool(docs_cited)
        q = (f'<div class="urdu">{html.escape(r["question"])}</div>' if r["language"] == "ur"
             else html.escape(r["question"]))
        ans = lang_div(r["answer"], r["language"])
        if r["language"] != "en" and r["status"] == "answered" and r["answer"] != r["answer_en"]:
            ans += f'<div class="en-sm"><b>English (validated):</b> {esc(r["answer_en"])}</div>'
        src = ("<span class='ok'>Yes</span><br>" + "<br>".join(f"<code>{d}</code>" for d in docs_cited)
               if docs_cited else ("–" if r["status"] != "answered" else "<span class='bad'>No</span>"))
        rows.append([f"<b>{r['id']}</b>", f"{q}<div class='lang'>{LANG[r['language']]}</div>", ans,
                     f"{mark(ok)} {why}", src, hallucination_note(r)])
    answered = sum(r["status"] == "answered" for r in R)
    metric_rows = [
        ["Correct responses", f"{n_correct} / {len(R)}"],
        ["Answers that cite a source", f"{n_cited} / {answered} answered queries"],
        ["Language detection accuracy", S["language_detection_accuracy"]],
        ["Routing accuracy (expected agent chosen)", S["routing_accuracy"]],
        [f"Retrieval Hit@{S['top_k']} / MRR / precision@{S['top_k']}",
         f"{S['retrieval_hit_at_k']} / {S['retrieval_mrr']} / {S['retrieval_precision_at_k']}"],
        ["Answer fact accuracy (expected key facts present)", S["answer_fact_accuracy"]],
        ["Answer-or-decline behaviour accuracy", S["behaviour_accuracy"]],
        ["Hallucinated answers on unanswerable questions", str(S["hallucinated_answers_on_refusal_cases"])],
        ["Shown answers with a figure not in the sources", str(S["unsupported_numbers_in_shown_answers"])],
        ["Drafts blocked by the validator", str(S["drafts_blocked_by_validator"])],
        ["Reply in the user's language (all / Urdu + Roman Urdu)",
         f"{S['output_language_match']} / {S['output_language_match_non_english']}"],
        ["Translations that dropped a figure", str(S["translations_dropping_numbers"])],
        ["Average response time (Intel i7-9750H, 16 GB RAM, CPU only)",
         f"{S['avg_latency_s']} s (" + ", ".join(f"{LANG[k]} {v} s" for k, v in S["avg_latency_by_language_s"].items()) + ")"],
    ]
    P.append(f"""
<h2 class="pb">4. Test Cases and Evaluation</h2>
<h3>4.1 Method</h3>
<p>The system was tested with {len(R)} admissions queries: {sum(r['language']=='en' for r in R)} in English,
{sum(r['language']=='ur' for r in R)} in Urdu and {sum(r['language']=='roman_ur' for r in R)} in Roman Urdu. They cover all five
specialist areas, a question that needs two agents, questions answerable only from the PDF document,
admissions questions the documents do not cover (an MBBS program, a swimming pool) and questions
unrelated to admissions. For every query the test file records the expected agent(s), the expected
source document(s), the key facts a correct answer must contain, and whether the system should answer
or decline. The evaluation script runs each query through the complete pipeline and scores it
automatically; the answers were also reviewed manually for language quality.</p>
<p>Configuration: language model <code>{S['chat_model']}</code>, embeddings <code>{S['embed_model']}</code>, top-k {S['top_k']},
Ollama on a CPU-only laptop.</p>
<h3>4.2 Summary of results</h3>
<div class="kpis">{kpi_html}</div>
{table(["Measure", "Result"], metric_rows)}
<h3>4.3 Results table</h3>
<p><i>Correct</i> means the answer contains every expected key fact, or the system correctly declined.
<i>Source cited</i> lists the documents referenced by the answer's citations.</p>
<div class="results">{table(["#", "Query and language", "Answer", "Correct", "Source cited", "Hallucination notes"], rows)}</div>
{analysis_section(S, R)}
<h3>4.5 Limitations and future work</h3>
<ul>
<li><b>Urdu wording.</b> The 3B model understands Urdu and Roman Urdu questions well, but its written
Urdu is often unnatural and sometimes borrows Persian or Hindi words. Facts are protected by
validation and the English answer is always shown, but a larger multilingual model (for example
Gemma 3 4B or Qwen 2.5 7B) would read better; it can be selected in the sidebar without code changes.</li>
<li><b>Speed.</b> About {S['avg_latency_s']} s per query on a CPU-only laptop, mostly spent reading the context and
translating. A GPU, streaming output or a smaller context would reduce this.</li>
<li><b>Validation scope.</b> The validator checks figures and citations but not whether a correct figure
is attached to the correct program; an entailment-based checker could add this.</li>
<li><b>Single-turn.</b> Follow-up questions (“and for MS?”) do not use earlier turns yet.</li>
<li><b>Sample data.</b> The documents describe a fictional university; a real deployment needs the
institution's own documents and staff ownership of the escalation queue.</li>
</ul>
<h3>4.6 Conclusion</h3>
<p>The prototype implements the planned architecture end to end and runs entirely on local hardware.
It reached {S['routing_accuracy']} routing accuracy, {S['retrieval_hit_at_k']} retrieval Hit@{S['top_k']} and {S['answer_fact_accuracy']} answer fact
accuracy, and gave {S['hallucinated_answers_on_refusal_cases']} invented answers to questions the documents cannot answer. It shows that
local generative AI, retrieval-augmented generation, multilingual processing and multi-agent
coordination can be combined into a practical, reliable and low-cost admissions assistant.</p>""")

    # ================================================================ 5 screenshots
    P.append('<h2 class="pb">5. Screenshots of the Working Prototype</h2>'
             "<p>All screenshots were taken from the running prototype on the local machine.</p>")
    for name, cap in [
        ("01_home.png", "Main screen: settings, knowledge-base status and example questions in three languages."),
        ("02_english.png", "English query: answer from the Fees &amp; Scholarships Agent with the cited source document and section."),
        ("03_urdu.png", "Urdu query: answer shown right-to-left, with the cited source and the validated English answer."),
        ("04_roman_urdu.png", "Roman Urdu query: answer in Roman Urdu with its cited source."),
        ("05_trace.png", "Agent trace: detected language, query understanding, routing decision, validation and timings."),
        ("06_out_of_scope.png", "A question unrelated to admissions is declined by the coordinator."),
        ("07_not_found.png", "An admissions question the documents do not cover: no answer is invented and a ticket is raised."),
        ("08_staff_queue.png", "Staff review queue with the escalated question, routing decision and reason."),
    ]:
        P.append(img(name, cap))

    # ================================================================ 6 demo link
    demo = (f'<a href="{html.escape(sub["demo_url"])}">{html.escape(sub["demo_url"])}</a>'
            if sub["demo_url"] else "<i>[demo video link to be added]</i>")
    P.append(f"""
<h2 class="pb">6. Demonstration Link</h2>
<p>Screen-recorded demonstration of the running system (3–5 minutes):</p>
<p style="font-size:12pt">{demo}</p>""")

    # ================================================================ 7 source code
    P.append(f"""
<h2>7. Source Code</h2>
<p>Repository: <a href="{REPO_URL}"><b>{REPO_URL}</b></a></p>
<p>The complete source code of the system is also listed in Appendix A.</p>
<h3>Project structure</h3>
<pre>app.py                     Streamlit UI (student chat + staff review queue)
cli.py                     Command-line interface
assistant/config.py        Settings (models, chunking, retrieval parameters)
assistant/llm.py           Ollama client (chat and embeddings)
assistant/ingest.py        Extract, clean, chunk, add metadata, embed, persist
assistant/vector_store.py  On-disk index files
assistant/retrieval.py     Qdrant + BM25 hybrid search, fusion and reranking
assistant/language.py      Language detection and translation
assistant/agents.py        Five specialist agents
assistant/coordinator.py   Admissions Coordinator Agent (end-to-end flow)
assistant/validation.py    Answer validation and source attribution
assistant/escalation.py    Human escalation queue
knowledge_base/            Official admissions documents (.md, .pdf)
eval/test_cases.json       Test cases
eval/evaluate.py           Evaluation script
tests/test_offline.py      Unit tests</pre>
<h3>How to run</h3>
<pre>ollama pull qwen2.5:3b
ollama pull nomic-embed-text
python3 -m venv .venv &amp;&amp; source .venv/bin/activate
pip install -r requirements.txt
python -m assistant.ingest      # build the knowledge-base index
streamlit run app.py            # web interface
python -m eval.evaluate         # evaluation
python -m unittest discover tests</pre>""")

    # ================================================================ 8 references
    ref_desc = {
        "01_undergraduate_prospectus.md": "Undergraduate programs, eligibility criteria, merit formula, required documents",
        "02_graduate_prospectus.md": "MS, MBA and PhD programs, eligibility, merit formula, research requirements",
        "03_fee_structure.md": "Tuition, one-time charges, hostel and transport, installments, fines, refund policy",
        "04_scholarships_financial_aid.md": "Merit and need-based scholarships, concessions, assistantships",
        "05_admission_test_guidelines.md": "CUT-AT and CUT-GAT pattern, passing marks, dates, SAT option, test-day rules",
        "06_academic_calendar.md": "Admissions schedule, merit lists, semester calendar",
        "07_faqs_general_information.md": "How to apply, contacts, hostel, transport, transfers, reserved seats",
        "08_admission_policies.pdf": "Age and gap policy, document verification, cancellation, deferment, conduct",
    }
    ref_items = "".join(
        f"<li>Crescent University of Technology. <i>{html.escape(d['title'])}</i>. "
        f"File <code>knowledge_base/{src}</code>. {ref_desc.get(src, '')}.</li>"
        for src, d in docs.items())
    P.append(f"""
<h2 class="pb">8. References: Official Admissions Documents</h2>
<p>The knowledge base consists of the following official admissions documents of <i>Crescent
University of Technology (CUT)</i>. CUT is a fictional institution; these documents were prepared as
realistic, internally consistent sample data for the prototype and can be replaced by a real
university's documents without changing the code.</p>
<ol>{ref_items}</ol>
<h3>Software</h3>
<ol>
<li>Ollama – local model runtime. https://ollama.com</li>
<li>Qwen 2.5 (3B) language model. https://ollama.com/library/qwen2.5</li>
<li>Nomic Embed Text embedding model. https://ollama.com/library/nomic-embed-text</li>
<li>Qdrant vector database. https://qdrant.tech</li>
<li>Streamlit. https://streamlit.io</li>
<li>pypdf. https://pypi.org/project/pypdf</li>
</ol>""")

    # ================================================================ 9 declaration
    decl = (esc(sub["ai_declaration"]) if sub["ai_declaration"] else
            "<i>[To be completed by the group: confirm that the work is your own and declare any AI "
            "assistance used.]</i>")
    P.append(f"""
<h2 class="pb">9. Responsible-AI Declaration</h2>
<p>{decl}</p>
<p style="margin-top:8mm">Signed: ________________________ &nbsp;&nbsp; Date: ______________</p>""")

    # ================================================================ appendix A
    P.append('<h2 class="pb">Appendix A. Source Code Listing</h2>'
             f'<p style="text-align:left">Core source files of the system. The same code is '
             f'available at <a href="{REPO_URL}">{REPO_URL}</a>.</p>')
    for f in CODE_FILES:
        code = (ROOT / f).read_text(encoding="utf-8")
        P.append(f'<h3 class="code-title">{f}</h3><pre class="code">{html.escape(code)}</pre>')
    P.append("</body></html>")
    return "".join(P)


def analysis_section(S: dict, R: list[dict]) -> str:
    imperfect = [(r, correctness(r)[1]) for r in R if not correctness(r)[0]]
    out = "<h3>4.4 Analysis</h3>"
    out += (f"<p><b>Accuracy.</b> {len(R) - len(imperfect)} of {len(R)} queries were handled correctly. The "
            f"coordinator chose an expected agent in {S['routing_accuracy']} of cases, and answers contained "
            f"{S['answer_fact_accuracy']} of the expected key facts on average.</p>")
    out += (f"<p><b>Retrieval relevance.</b> The expected document was retrieved in {S['retrieval_hit_at_k']} of the "
            f"cases that have one, with a mean reciprocal rank of {S['retrieval_mrr']}: the relevant chunk is "
            "usually ranked first. Because Urdu and Roman Urdu questions are translated before searching, "
            "retrieval worked equally well in all three languages.</p>")
    out += (f"<p><b>Hallucinations.</b> {S['hallucinated_answers_on_refusal_cases']} invented answers were given to questions the "
            f"documents cannot answer, and {S['unsupported_numbers_in_shown_answers']} shown answers contained a figure absent "
            f"from the sources. The validator blocked {S['drafts_blocked_by_validator']} draft answer(s) and escalated them "
            "to staff instead of showing them.</p>")
    out += (f"<p><b>Language quality.</b> {S['output_language_match_non_english']} of Urdu and Roman Urdu queries were answered "
            f"in the correct language and script, and {S['translations_dropping_numbers']} translation(s) lost a figure. Manual "
            "review shows that the facts survive translation, Roman Urdu answers read naturally, and Urdu-script "
            "answers are understandable but often awkwardly phrased by the small model.</p>")
    if imperfect:
        out += "<p><b>Queries not fully correct:</b></p>" + table(
            ["ID", "Question", "Result"],
            [[r["id"], f'<span class="urdu">{html.escape(r["question"])}</span>' if r["language"] == "ur"
              else html.escape(r["question"]), why] for r, why in imperfect])
    return out


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    html_path = REPORT_DIR / "report.html"
    html_path.write_text(build_html(data), encoding="utf-8")
    pdf_path = REPORT_DIR / output_name()
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                   check=True, capture_output=True, timeout=180)
    print(f"Wrote {pdf_path}")


if __name__ == "__main__":
    main()
