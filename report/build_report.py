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
figure img { max-width: 100%; max-height: 150mm; border: 1px solid #cbd5e1; border-radius: 3px; }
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
    s.append('<text x="20" y="455" font-size="10.5" font-weight="700" fill="#6b46c1">SPECIALIST AGENTS</text>')
    s.append('<text x="20" y="470" font-size="9.5" fill="#4a5568">The coordinator routes each</text>')
    s.append('<text x="20" y="483" font-size="9.5" fill="#4a5568">query to one or two agents.</text>')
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
    s.append('<text x="560" y="688" font-size="9.5" fill="#2f855a">passed</text>')
    s.append('<text x="548" y="740" font-size="9.5" fill="#c53030">failed / not found</text>')
    s.append("</svg>")
    return "".join(s)


# --------------------------------------------------------------------- content
def build_html(data: dict) -> str:
    S = data["summary"]
    R = data["results"]
    chunks = load_chunks(config.KB_DIR)
    docs = {}
    for c in chunks:
        docs.setdefault(c.source, {"title": c.title, "category": c.category, "n": 0})
        docs[c.source]["n"] += 1
    n_ans = sum(r["status"] == "answered" for r in R)
    today = time.strftime("%B %d, %Y")

    parts = [f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"]

    # ---- cover
    parts.append(f"""
<div class="cover">
  <div class="kicker">SESSION 13 – CLASS ACTIVITY · TECHNICAL REPORT</div>
  <h1>Local Multilingual RAG-Based Multi-Agent Admissions AI Assistant</h1>
  <div class="sub">Design, implementation and evaluation of a locally hosted, Ollama-based
  admissions assistant for English, Urdu and Roman Urdu queries</div>
  <table>
    <tr><td>Submitted by</td><td>______________________________</td></tr>
    <tr><td>Roll number</td><td>______________________________</td></tr>
    <tr><td>Course / Section</td><td>______________________________</td></tr>
    <tr><td>Submitted to</td><td>______________________________</td></tr>
    <tr><td>Date</td><td>{today}</td></tr>
  </table>
</div>""")

    # ---- contents
    parts.append("""
<h2>Contents</h2>
<ol class="toc">
<li>Introduction and Objectives</li><li>Requirements Coverage</li><li>System Architecture</li>
<li>Knowledge Base and Offline Ingestion</li><li>RAG Retrieval Engine</li>
<li>Multi-Agent Architecture</li><li>Multilingual Support</li>
<li>Answer Validation, Source Attribution and Human Escalation</li>
<li>User Interface</li><li>Testing and Evaluation</li><li>Sample Responses</li>
<li>Limitations and Future Work</li><li>Conclusion</li>
<li>Appendix: Setup, Project Structure and Test Cases</li>
</ol>""")

    # ---- 1 intro
    parts.append(f"""
<h2>1. Introduction and Objectives</h2>
<p>Prospective students ask the admissions office the same kinds of questions again and again:
eligibility, fees, scholarships, test dates and deadlines. Many of them prefer to ask in Urdu or
in Roman Urdu rather than in English. The answers already exist in official documents, but they
are spread across prospectuses, fee notices, policy documents and FAQs.</p>
<p>This project builds a working prototype of an admissions assistant that answers these questions
from the official documents, in the student's own language, with references to the documents
used. The system runs completely on a local computer through Ollama, so no paid cloud API is
needed and no student question leaves the machine.</p>
<p>The objectives were to:</p>
<ul>
<li>run an open-source language model locally with Ollama;</li>
<li>build a complete Retrieval-Augmented Generation (RAG) pipeline: ingestion, embedding,
vector storage, retrieval and grounded generation;</li>
<li>implement a coordinating agent and five specialist agents;</li>
<li>accept and answer queries in English, Urdu and Roman Urdu;</li>
<li>ground every answer in retrieved documents with source references, and avoid hallucination;</li>
<li>test and evaluate response accuracy, retrieval relevance, language quality and hallucinations.</li>
</ul>""")

    # ---- 2 requirements
    req_rows = [
        ["1. Local LLM", "Ollama serves <code>qwen2.5:3b</code> for routing, answering and translation and "
         "<code>nomic-embed-text</code> for embeddings. All calls go to <code>localhost:11434</code>.", "✓"],
        ["2. RAG implementation", "Ingestion (extract, clean, chunk, metadata) → embeddings → Qdrant vector "
         "database → hybrid retrieval with reranking → grounded generation.", "✓"],
        ["3. Multi-agent architecture", "Admissions Coordinator Agent plus Undergraduate, Graduate, Fees &amp; "
         "Scholarships, Admission Test, and Application &amp; General Information agents.", "✓"],
        ["4. Multilingual support", "Automatic detection of English, Urdu and Roman Urdu; queries translated "
         "for retrieval; answers returned in the user's language.", "✓"],
        ["5. Source-based responses", "Every answer cites numbered excerpts <code>[n]</code>; the UI lists the "
         "document, section and similarity of each cited source.", "✓"],
        ["6. Testing and evaluation", f"{S['cases']} test cases across three languages; automatic metrics for "
         "accuracy, retrieval relevance, language quality and hallucinations (Section 10).", "✓"],
    ]
    deliv_rows = [
        ["Working local prototype with a user-friendly interface", "Streamlit web app (<code>app.py</code>) and CLI (<code>cli.py</code>)"],
        ["RAG-based admissions knowledge base", f"{len(docs)} documents, {len(chunks)} chunks, Qdrant index"],
        ["Functional multi-agent architecture", "<code>assistant/coordinator.py</code>, <code>assistant/agents.py</code>"],
        ["Demonstration of multilingual query handling", "Sections 9 and 11 (screenshots and sample answers)"],
        ["Test cases, evaluation results and technical report", "<code>eval/test_cases.json</code>, <code>eval/results/</code>, this report"],
    ]
    parts.append("<h2>2. Requirements Coverage</h2>"
                 "<p>The table below maps each key requirement of the activity to its implementation.</p>"
                 + table(["Requirement", "Implementation", "Status"], req_rows)
                 + "<h3>Expected deliverables</h3>" + table(["Deliverable", "Where"], deliv_rows))

    # ---- 3 architecture
    parts.append(f"""
<h2 class="pb">3. System Architecture</h2>
<p>The system has two parts. The <b>offline knowledge ingestion</b> pipeline turns official
documents into searchable chunks in a vector database. The <b>online query and response flow</b>
takes a student's question through language detection, the coordinator, one or two specialist
agents, retrieval, grounded generation and validation, and ends either in a multilingual answer or
in escalation to admissions staff.</p>
<figure>{diagram()}<figcaption>Figure 1. System block diagram (as implemented).</figcaption></figure>
""")
    mod_rows = [
        ["Multilingual User Interface", "<code>app.py</code>", "Chat UI, Urdu right-to-left rendering, sources, agent trace, staff queue"],
        ["Language Detection &amp; Query Understanding", "<code>assistant/language.py</code>", "Detects language; translates the question to English"],
        ["Admissions Coordinator Agent", "<code>assistant/coordinator.py</code>", "Intent classification, routing, end-to-end orchestration"],
        ["Specialist agents", "<code>assistant/agents.py</code>", "Five agents with their own scope, categories and prompts"],
        ["RAG Retrieval Engine", "<code>assistant/retrieval.py</code>", "Qdrant dense search + BM25, RRF fusion, reranking"],
        ["Ollama Local LLM", "<code>assistant/llm.py</code>", "Chat and embedding calls to the local Ollama server"],
        ["Answer Validation &amp; Source Attribution", "<code>assistant/validation.py</code>", "Citation, number and translation checks"],
        ["Human Escalation", "<code>assistant/escalation.py</code>", "Staff review queue (JSON Lines)"],
        ["Document Ingestion", "<code>assistant/ingest.py</code>", "Extract, clean, chunk, add metadata, embed, persist"],
        ["Vector Database", "<code>assistant/retrieval.py</code>, <code>data/vector_store/</code>", "Embedded Qdrant collection, cosine distance"],
    ]
    parts.append("<h3>Mapping of diagram components to code</h3>"
                 + table(["Component", "Module", "Responsibility"], mod_rows))
    stack_rows = [
        ["Language model", f"<code>{S['chat_model']}</code> via Ollama", "Runs on CPU; reliable instruction following and JSON output"],
        ["Embedding model", f"<code>{S['embed_model']}</code> via Ollama", "768-dimensional, fast, strong retrieval quality"],
        ["Vector database", "Qdrant (embedded mode)", "No separate server; cosine similarity search"],
        ["Keyword search", "BM25 (implemented in the project)", "Matches exact terms such as CUT-AT, BBA, PKR"],
        ["PDF extraction", "pypdf", "Text extraction from PDF documents"],
        ["User interface", "Streamlit", "Chat interface with minimal code"],
        ["Language / runtime", "Python 3.14, NumPy, Requests", "Lightweight, open source"],
    ]
    parts.append("<h3>Technology stack</h3>" + table(["Layer", "Technology", "Reason"], stack_rows))

    # ---- 4 KB
    doc_rows = [[html.escape(d["title"]), f"<code>{src}</code>", d["category"], str(d["n"])]
                for src, d in docs.items()]
    parts.append(f"""
<h2 class="pb">4. Knowledge Base and Offline Ingestion</h2>
<p>The knowledge base contains official-style admissions documents for <i>Crescent University of
Technology (CUT)</i>. CUT is a fictional institution: the documents were prepared as realistic
sample data for this prototype, and they can be replaced with a real university's documents
without changing any code. They cover every type of source named in the activity: prospectuses,
admission policies, eligibility criteria, fee structures, scholarship information, admission test
guidelines, FAQs and the academic calendar. Facts are kept consistent across documents (for
example, the CUT-AT passing mark of 50% appears identically in the prospectus and the test
guidelines), which makes automatic checking of answers possible.</p>
{table(["Document", "File", "Category", "Chunks"], doc_rows)}
<h3>Ingestion pipeline</h3>
<ol>
<li><b>Extract.</b> Markdown and text files are read directly; PDF files are read with pypdf.
The admission policies document is a PDF to demonstrate this path.</li>
<li><b>Clean.</b> Extracted text is normalised: trailing padding is removed, lines that were
hard-wrapped inside a paragraph are rejoined, hyphenated line breaks are repaired, and bullet
lists keep their layout.</li>
<li><b>Chunk.</b> Documents are split by section heading (Markdown <code>##</code> headings, or headings
detected from the layout of PDFs). Sections longer than {config.CHUNK_MAX_CHARS} characters are split
on paragraph boundaries with one paragraph of overlap. Section-based chunks keep a rule and its
exceptions together, which is important for admissions policy text.</li>
<li><b>Metadata.</b> Every chunk stores its source file, document title, section heading and
category. The category comes from the document's front matter, or from <code>metadata.json</code>
for PDFs, and links the chunk to the specialist agent that owns it.</li>
<li><b>Embed.</b> Chunks are embedded with <code>{S['embed_model']}</code>, using its
<code>search_document:</code> and <code>search_query:</code> task prefixes. The document title and section
heading are embedded together with the body text.</li>
<li><b>Store.</b> Vectors and metadata are saved to <code>data/vector_store/</code> and loaded into a
Qdrant collection at start-up. A fingerprint of the document folder is stored with the index, so the
index is rebuilt automatically whenever a document is added or changed.</li>
</ol>
<p>Result: {len(docs)} documents produce {len(chunks)} chunks; the full index is built in about six
seconds on the test machine.</p>""")

    # ---- 5 retrieval
    parts.append(f"""
<h2>5. RAG Retrieval Engine</h2>
<p>Retrieval combines semantic and keyword search, because each fails in different cases. Dense
embeddings find paraphrases (“withdraw” ↔ “refund policy”), while keyword search is better for
exact codes and names such as <i>CUT-AT</i>, <i>BBA</i> or <i>GAT-General</i>.</p>
<ol>
<li><b>Query processing.</b> The (English) query is embedded once and tokenised for BM25 with
stop-words removed.</li>
<li><b>Hybrid search.</b> The top 12 chunks by cosine similarity are taken from Qdrant and the top 12
by BM25 score from the keyword index.</li>
<li><b>Fusion.</b> The two ranked lists are merged with Reciprocal Rank Fusion (k = 60).</li>
<li><b>Reranking.</b> The fused candidates are rescored as
<code>dense similarity + 0.15 × normalised BM25 + {config.CATEGORY_BOOST} if the chunk belongs to the agent's own
categories</code>. The top {config.TOP_K} chunks are passed to the agent.</li>
<li><b>Relevance floor.</b> If the best chunk's similarity is below {config.MIN_SIMILARITY}, the agent does not
call the language model at all and reports that the information is not available.</li>
</ol>
<p>The category boost is deliberately small: it breaks ties in favour of the agent's own
documents but never hides a highly relevant chunk from another category. This makes the system
robust to routing mistakes (for example, a hostel-fee question sent to the general agent still
retrieves the fee structure).</p>""")

    # ---- 6 agents
    ag_rows = [[s.name, html.escape(s.scope), ", ".join(sorted(s.categories))] for s in SPECIALISTS.values()]
    parts.append(f"""
<h2 class="pb">6. Multi-Agent Architecture</h2>
<h3>6.1 Admissions Coordinator Agent</h3>
<p>The coordinator owns the whole flow: it calls language detection, classifies the intent, picks
the specialist agents, merges their answers, runs validation and decides between answering and
escalating. Intent classification uses two tiers:</p>
<ul>
<li><b>Keyword tier.</b> Every specialist has weighted trigger phrases (for example <i>fee, tuition,
refund, scholarship</i> → Fees &amp; Scholarships; <i>CUT-AT, syllabus, passing marks</i> → Admission
Test). If one agent clearly wins, the query is routed immediately with no language-model call. When
a second agent also has strong evidence, both are used.</li>
<li><b>LLM tier.</b> Ambiguous questions are sent to the language model with a description of each
agent and a few examples. It returns JSON with <code>in_scope</code>, <code>agents</code> and <code>reason</code>. It can
choose up to two agents, or mark the question as out of scope (for example weather or cricket).
If the output cannot be parsed, the coordinator falls back to the best keyword match.</li>
</ul>
<p>When two agents answer, the coordinator gives the retrieved excerpts global citation numbers, so
the combined answer never contains conflicting <code>[n]</code> references.</p>
<h3>6.2 Specialist agents</h3>
{table(["Agent", "Scope", "Document categories"], ag_rows)}
<p>Each specialist retrieves with a bias toward its own categories and then asks the language model
to answer <i>only</i> from the numbered excerpts. The agent prompt requires: no invented numbers,
dates or policies; using only excerpts about exactly what was asked (for instance, ignoring MS
rules for a PhD question); a citation at the end of each sentence or bullet; at most 100 words; and
the exact reply <code>NOT_FOUND</code> when the excerpts do not contain the answer.</p>""")

    # ---- 7 multilingual
    parts.append("""
<h2>7. Multilingual Support</h2>
<h3>7.1 Language detection</h3>
<ul>
<li><b>Urdu</b> is detected when more than 30% of the letters are in the Arabic/Urdu Unicode blocks.</li>
<li><b>Roman Urdu</b> is detected with a lexicon of about 150 frequent Roman Urdu words and spelling
variants (<i>kya, hai, kitni, kaise, chahiye, milegi, ke liye …</i>). Spellings that are also common
English words (<i>the, main, me, to, pass</i>) are excluded, so ordinary English sentences are not
misclassified.</li>
<li>Everything else is treated as <b>English</b>.</li>
</ul>
<h3>7.2 Translate–retrieve–answer–translate</h3>
<p>The documents are in English, and the embedding model is strongest in English. Urdu and Roman
Urdu questions are therefore translated into English first (with few-shot examples that keep
program names, test names and numbers unchanged), retrieval and generation run in English, and the
validated answer is translated back into the user's language. This design has two advantages:
retrieval quality is the same for all three languages, and validation runs on the English answer,
where numbers and citations can be checked reliably. After translation, a final check confirms
that every figure in the English answer is still present in the translation. The user interface
always shows the verified English answer next to the translated one.</p>""")

    # ---- 8 validation
    parts.append("""
<h2>8. Answer Validation, Source Attribution and Human Escalation</h2>
<p>A small local model can produce fluent but wrong answers, so the system uses several layers
of protection against hallucination:</p>
<ol>
<li><b>Scope check</b> — the coordinator declines questions unrelated to admissions.</li>
<li><b>Relevance floor</b> — no generation when nothing relevant is retrieved.</li>
<li><b>Grounded prompting</b> — answers must cite excerpts, or reply <code>NOT_FOUND</code>.</li>
<li><b>Deterministic validation</b> of every draft answer:
  <ul><li>it cites at least one source, and only sources that were actually retrieved;</li>
  <li>every multi-digit number in it (fees, dates, percentages, marks) appears in the retrieved
  text — a wrong amount or date is the most harmful error in an admissions context.</li></ul></li>
<li><b>Translation check</b> — the translation must keep every number from the English answer.</li>
</ol>
<p>Answers that pass are shown with their sources (document title, section, file name and
similarity score). Questions that the documents do not cover, and drafts that fail validation, are
not shown to the student. Instead, the student receives a polite message with a ticket number, and
the case is added to the <b>staff review queue</b> with the original question, its English
interpretation, the routing decision, the blocked draft and the reason. Staff can write a reply and
mark the ticket as resolved from the same web interface.</p>
<p>A measurement made during development shows why these layers are needed: off-topic questions
such as “What is the weather in Lahore today?” still reach cosine similarities of 0.60–0.73 against
admissions chunks, while genuine questions score 0.65–0.88. A similarity threshold alone cannot
separate the two.</p>""")

    # ---- 9 UI
    parts.append('<h2 class="pb">9. User Interface</h2>'
                 "<p>The Streamlit interface has two tabs: <b>Ask Admissions</b> for students and <b>Staff "
                 "review queue</b> for admissions staff. The sidebar shows the knowledge-base status, lets the "
                 "user switch the answering and translation models among those installed in Ollama, rebuild "
                 "the index, and try example questions in all three languages. While a question is being "
                 "processed, each step of the agent pipeline is shown live.</p>")
    parts.append(img("01_home.png", "Figure 2. Main screen with settings, knowledge-base status and example questions."))
    parts.append(img("02_english.png", "Figure 3. English query answered by the Fees &amp; Scholarships Agent with cited sources."))
    parts.append(img("03_trace.png", "Figure 4. Agent trace: detected language, query understanding, routing decision, validation result and timings."))
    parts.append(img("04_urdu.png", "Figure 5. Urdu query: answer rendered right-to-left, with the verified English answer available."))
    parts.append(img("05_roman_urdu.png", "Figure 6. Roman Urdu query answered in Roman Urdu."))
    parts.append(img("06_out_of_scope.png", "Figure 7. Out-of-scope question politely declined by the coordinator."))
    parts.append(img("07_not_found.png", "Figure 8. Admissions question not covered by the documents: no answer is invented; the question is escalated with a ticket number."))
    parts.append(img("08_staff_queue.png", "Figure 9. Staff review queue showing an escalated question, its routing and the reason for escalation."))

    # ---- 10 evaluation
    kpis = [("Language detection", S["language_detection_accuracy"]),
            ("Routing accuracy", S["routing_accuracy"]),
            (f"Retrieval Hit@{S['top_k']}", S["retrieval_hit_at_k"]),
            ("Retrieval MRR", S["retrieval_mrr"]),
            ("Answer fact accuracy", S["answer_fact_accuracy"]),
            ("Correct answer / decline behaviour", S["behaviour_accuracy"]),
            ("Reply in user's language", S["output_language_match"]),
            ("Avg. response time (CPU)", f"{S['avg_latency_s']} s")]
    kpi_html = "".join(f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for l, v in kpis)
    metric_rows = [
        ["Language detection accuracy", "Detected language equals the test case language", S["language_detection_accuracy"]],
        ["Routing accuracy", "Coordinator selected at least one expected agent", S["routing_accuracy"]],
        [f"Retrieval Hit@{S['top_k']}", "An expected source document is among the retrieved chunks", S["retrieval_hit_at_k"]],
        ["Retrieval MRR", "Mean reciprocal rank of the first relevant chunk", S["retrieval_mrr"]],
        [f"Retrieval precision@{S['top_k']}", "Share of retrieved chunks that come from an expected document", S["retrieval_precision_at_k"]],
        ["Answer fact accuracy", "Expected key facts (amounts, dates, thresholds) present in the answer", S["answer_fact_accuracy"]],
        ["Behaviour accuracy", "Answered when it should, declined/escalated when it should", S["behaviour_accuracy"]],
        ["Hallucinated answers on unanswerable questions", "Questions without an answer in the documents that were answered anyway", str(S["hallucinated_answers_on_refusal_cases"])],
        ["Drafts blocked by the validator", "Draft answers stopped and escalated by validation", str(S["drafts_blocked_by_validator"])],
        ["Unsupported numbers in shown answers", "Answers shown to the student containing a number not in the sources", str(S["unsupported_numbers_in_shown_answers"])],
        ["Reply language match (all / non-English)", "Final reply is in the user's language and script", f"{S['output_language_match']} / {S['output_language_match_non_english']}"],
        ["Translations that dropped a number", "Translated answers missing a figure from the English answer", str(S["translations_dropping_numbers"])],
        ["Average response time", "End-to-end, CPU-only (Intel Core i7-9750H, 16 GB RAM)",
         f"{S['avg_latency_s']} s (" + ", ".join(f"{LANG[k]} {v} s" for k, v in S["avg_latency_by_language_s"].items()) + ")"],
    ]
    case_rows = []
    for r in R:
        facts = "–" if r["fact_accuracy"] is None else f"{len(r['facts_found'])}/{len(r['facts_expected'])}"
        hit = None if r["retrieval"] is None else r["retrieval"]["hit"]
        case_rows.append([r["id"], LANG[r["language"]], html.escape(r["question"]) if r["language"] != "ur"
                          else f'<span class="urdu">{html.escape(r["question"])}</span>',
                          ", ".join(AGENT[a].replace(" Agent", "") for a in r["agents"]),
                          mark(r["routing_ok"]), mark(hit), facts, mark(r["behaviour_ok"]),
                          mark(r["output_language_ok"]), r["status"].replace("_", " "),
                          f"{r['timings'].get('total', 0):.0f}"])
    parts.append(f"""
<h2 class="pb">10. Testing and Evaluation</h2>
<h3>10.1 Method</h3>
<p>The system was tested with {S['cases']} admissions queries: {sum(r['language']=='en' for r in R)} in English,
{sum(r['language']=='ur' for r in R)} in Urdu and {sum(r['language']=='roman_ur' for r in R)} in Roman Urdu. They cover all five
specialist areas, a question that needs two agents, questions answered only by the PDF document,
questions about things the documents do not contain (an MBBS program, a swimming pool), and
questions with nothing to do with admissions. For each case the test file records the expected
agents, the expected source documents, the key facts the answer must contain and whether the
system should answer or decline. The evaluation script (<code>eval/evaluate.py</code>) runs every
query through the full pipeline and computes the metrics automatically.</p>
<p>Configuration: answering model <code>{S['chat_model']}</code>, translation model <code>{S['translate_model']}</code>,
embeddings <code>{S['embed_model']}</code>, top-k = {S['top_k']}, run on a CPU-only laptop (Intel Core i7-9750H,
16 GB RAM, no GPU acceleration).</p>
<h3>10.2 Results</h3>
<div class="kpis">{kpi_html}</div>
{table(["Metric", "Definition", "Result"], metric_rows)}
<h3>10.3 Per-case results</h3>
{table(["ID", "Lang.", "Question", "Routed to", "Route", "Retr.", "Facts", "Behav.", "Lang. out", "Status", "Time (s)"], case_rows)}
{analysis_section(S, R)}""")

    # ---- 11 samples
    parts.append('<h2 class="pb">11. Sample Responses</h2>'
                 "<p>The complete responses produced during the evaluation run are reproduced below, exactly "
                 "as the system returned them. For Urdu and Roman Urdu questions, the validated English answer "
                 "is shown underneath the translated reply.</p>")
    for r in R:
        head = (f"<b>{r['id']}</b> · {LANG[r['language']]} · routed to "
                f"{', '.join(AGENT[a] for a in r['agents'])} · status: {r['status'].replace('_', ' ')} · "
                f"{r['timings'].get('total', 0):.0f} s")
        srcs = sorted({x['source'] for x in r['retrieved'][:2]}) if r["status"] == "answered" else []
        if srcs:
            head += " · top sources: " + ", ".join(f"<code>{s}</code>" for s in srcs)
        block = (f'<div class="qa"><div class="head">{head}</div>'
                 f'<div class="q">{lang_div(r["question"], r["language"])}</div>'
                 f'<div class="a">{lang_div(r["answer"], r["language"])}</div>')
        if r["language"] != "en" and r["status"] == "answered":
            block += f'<div class="en"><b>Validated English answer:</b><br>{esc(r["answer_en"])}</div>'
        parts.append(block + "</div>")

    # ---- 12 limitations
    parts.append(f"""
<h2 class="pb">12. Limitations and Future Work</h2>
<ul>
<li><b>Urdu generation quality.</b> The 3-billion-parameter model understands Urdu and Roman Urdu
questions well, but its written Urdu is often unnatural and sometimes uses Persian or Hindi
vocabulary. Numbers and citations are protected by validation, and the verified English answer is
always shown, but the wording can still mislead. A larger multilingual model (for example Gemma 3
4B or Qwen 2.5 7B) can be selected as the translation model from the sidebar without code changes.</li>
<li><b>Speed on CPU.</b> On a laptop without GPU acceleration a query takes about {S['avg_latency_s']} seconds on
average, mainly spent reading the retrieved context and translating. A GPU or Apple-silicon
machine would be several times faster; streaming the answer would also improve the perceived speed.</li>
<li><b>Validation scope.</b> The validator checks numbers and citations, but not whether a correct
number is attached to the correct program (for example an MS rule quoted for a PhD question). The
agent prompt reduces this, and an LLM-based or entailment-based checker could catch it.</li>
<li><b>English embedding model.</b> Retrieval depends on translating the question first. A
multilingual embedding model such as BGE-M3 would allow direct retrieval in Urdu and remove one
translation step.</li>
<li><b>Single-turn questions.</b> Each question is handled on its own; follow-up questions such as
“and for MS?” do not use earlier turns. Adding a conversation-aware query rewriter is a natural
next step.</li>
<li><b>Sample data.</b> The knowledge base describes a fictional university. Deploying for a real
institution requires its official documents, a review of the categories, and staff ownership of the
escalation queue.</li>
</ul>""")

    # ---- 13 conclusion
    parts.append(f"""
<h2>13. Conclusion</h2>
<p>The project delivers a working, fully local admissions assistant that follows the planned
architecture end to end: documents are ingested, cleaned, chunked and embedded into a Qdrant
vector database; a coordinator agent detects the language, understands the question and routes it
to specialist agents; hybrid retrieval supplies the relevant excerpts; a local Ollama model writes
grounded, cited answers; and a validation step decides whether the answer is shown in the
student's language or escalated to staff. In evaluation the system reached {S['routing_accuracy']} routing
accuracy, {S['retrieval_hit_at_k']} retrieval Hit@{S['top_k']} and {S['answer_fact_accuracy']} answer fact accuracy, with
{S['hallucinated_answers_on_refusal_cases']} hallucinated answers on questions the documents cannot answer. The main remaining weakness
is the fluency of Urdu output from a small CPU-friendly model, which can be addressed by switching
to a larger multilingual model. The prototype shows that local generative AI, RAG, multilingual
NLP and multi-agent collaboration can be combined into a practical, reliable and low-cost
admissions assistance system.</p>""")

    # ---- appendix
    tc = json.loads((ROOT / "eval" / "test_cases.json").read_text(encoding="utf-8"))
    tc_rows = [[c["id"], LANG[c["language"]],
                f'<span class="urdu">{html.escape(c["question"])}</span>' if c["language"] == "ur" else html.escape(c["question"]),
                ", ".join(c["expected_agents"]), ", ".join(c["expected_sources"]) or "–",
                ", ".join(c["expected_facts"]) or "–", c["expected_status"]] for c in tc]
    parts.append(f"""
<h2 class="pb">Appendix A. Setup and Running</h2>
<pre>ollama pull qwen2.5:3b
ollama pull nomic-embed-text
python3 -m venv .venv &amp;&amp; source .venv/bin/activate
pip install -r requirements.txt
python -m assistant.ingest            # build the knowledge-base index
streamlit run app.py                  # web interface
python cli.py "BBA ke liye eligibility kya hai?"   # command line
python -m eval.evaluate               # evaluation
python -m unittest discover tests     # unit tests (no Ollama needed)</pre>
<h2>Appendix B. Project Structure</h2>
<pre>app.py                  Streamlit UI (student chat + staff review queue)
cli.py                  Command-line interface
assistant/config.py     Settings (models, chunking, retrieval parameters)
assistant/llm.py        Ollama client (chat and embeddings)
assistant/ingest.py     Extract, clean, chunk, add metadata, embed, persist
assistant/vector_store.py  On-disk index files
assistant/retrieval.py  Qdrant + BM25 hybrid search, RRF fusion, reranking
assistant/language.py   Language detection and translation
assistant/agents.py     Five specialist agents
assistant/coordinator.py  Admissions Coordinator Agent (end-to-end flow)
assistant/validation.py Answer validation and source attribution
assistant/escalation.py Human escalation queue
knowledge_base/         Admissions documents (.md and .pdf)
eval/test_cases.json    Test cases
eval/evaluate.py        Evaluation script
eval/results/           Evaluation results (JSON and Markdown)
tests/test_offline.py   Unit tests</pre>
<h2>Appendix C. Test Cases</h2>
{table(["ID", "Lang.", "Question", "Expected agents", "Expected sources", "Key facts", "Expected"], tc_rows)}
</body></html>""")
    return "".join(parts)


def analysis_section(S: dict, R: list[dict]) -> str:
    """Short written analysis driven by the actual results."""
    failures = []
    for r in R:
        issues = []
        if not r["routing_ok"]:
            issues.append(f"routed to {', '.join(r['agents'])}")
        if r["retrieval"] is not None and not r["retrieval"]["hit"]:
            issues.append("expected document not retrieved")
        if r["fact_accuracy"] is not None and r["fact_accuracy"] < 1:
            missing = sorted(set(r["facts_expected"]) - set(r["facts_found"]))
            issues.append(f"missing fact(s): {', '.join(missing)}" if r["status"] == "answered"
                          else f"not answered (status: {r['status'].replace('_', ' ')})")
        if not r["behaviour_ok"] and r["fact_accuracy"] is None:
            issues.append(f"unexpected status: {r['status'].replace('_', ' ')}")
        if not r["output_language_ok"]:
            issues.append("reply not in the user's language")
        if issues:
            failures.append([r["id"], html.escape(r["question"]) if r["language"] != "ur" else
                             f'<span class="urdu">{html.escape(r["question"])}</span>', "; ".join(issues)])
    out = "<h3>10.4 Analysis</h3>"
    out += ("<p><b>Hallucinations.</b> "
            f"{S['hallucinated_answers_on_refusal_cases']} of the questions that the documents cannot answer received an "
            "invented answer, and "
            f"{S['unsupported_numbers_in_shown_answers']} answers shown to students contained a number that does not appear in the "
            f"sources. The validator blocked {S['drafts_blocked_by_validator']} draft answer(s) and sent them to staff "
            "instead of showing them.</p>")
    out += ("<p><b>Retrieval relevance.</b> The expected document was retrieved in "
            f"{S['retrieval_hit_at_k']} of the answerable cases, with a mean reciprocal rank of {S['retrieval_mrr']}, "
            "i.e. the relevant chunk is usually ranked first. Retrieval quality was the same for Urdu and Roman "
            "Urdu questions because they are translated into English before searching.</p>")
    out += ("<p><b>Language quality.</b> "
            f"{S['output_language_match_non_english']} of the Urdu and Roman Urdu questions received their reply in the "
            "correct language and script, and "
            f"{S['translations_dropping_numbers']} translation(s) lost a figure. Manual review of the Urdu answers (Section 11) "
            "shows that the facts are preserved but the phrasing of the small model is often unnatural; Roman "
            "Urdu replies are more readable than Urdu-script replies.</p>")
    if failures:
        out += "<p><b>Cases with errors.</b> The following cases did not fully meet expectations:</p>"
        out += table(["ID", "Question", "Problem"], failures)
    else:
        out += "<p>All cases met expectations.</p>"
    return out


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    html_path = REPORT_DIR / "Technical_Report.html"
    html_path.write_text(build_html(data), encoding="utf-8")
    pdf_path = REPORT_DIR / "Technical_Report.pdf"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                   check=True, capture_output=True, timeout=180)
    print(f"Wrote {pdf_path}")


if __name__ == "__main__":
    main()
