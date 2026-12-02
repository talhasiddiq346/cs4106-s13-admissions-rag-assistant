# CUT Admissions AI Assistant

**CS4106 · Session 13 Class Activity**

| Group member | Student ID |
|---|---|
| Talha Siddiq (group leader) | b04-0923-000038 |
| Ajwad Muhammad Waseem | b04-0923-000004 |

A locally hosted, multilingual (English · اردو · Roman Urdu), RAG-based multi-agent assistant that
answers university admissions questions from official admissions documents. Everything runs on
your own computer through [Ollama](https://ollama.com): no paid or cloud LLM APIs.

> **Sample data:** *Crescent University of Technology (CUT)* is a fictional institution. The
> documents in `knowledge_base/` were written for this prototype. Replace them with a real
> university's prospectus, fee structure and so on to use the system for real.

## Architecture

The code follows the project block diagram one module per box:

```
 ONLINE QUERY & RESPONSE FLOW                          OFFLINE KNOWLEDGE INGESTION
 Prospective student                                   Official documents (.md / .txt / .pdf)
   → Multilingual UI .................. app.py           → Extract · clean · chunk · metadata ... assistant/ingest.py
   → Language detection & query                          → Embeddings (nomic-embed-text) ....... assistant/llm.py
     understanding ..................... assistant/language.py
   → Admissions Coordinator Agent ..... assistant/coordinator.py
       (intent classification + routing)                 → Vector database (Qdrant, embedded) . assistant/retrieval.py
   → Specialist agents ................ assistant/agents.py      + data/vector_store/
       Undergraduate · Graduate · Fees & Scholarships ·
       Admission Test · Application & General Information
   → RAG retrieval engine ............. assistant/retrieval.py
       (dense + BM25 hybrid search, RRF fusion, reranking)
   → Relevant context & document chunks
   → Ollama local LLM (grounded answer with [n] citations)
   → Answer validation & source attribution ........... assistant/validation.py
       ├─ passed → multilingual response (translated back to the user's language)
       └─ failed / not in documents → human escalation .. assistant/escalation.py
                                         (staff review queue tab in the UI)
```

| Component | Choice | Why |
|---|---|---|
| LLM | `qwen2.5:3b` via Ollama | Runs on CPU; good instruction following and JSON output |
| Embeddings | `nomic-embed-text` via Ollama | Fast, 768-d, strong English retrieval |
| Vector DB | Qdrant (embedded, in-process) | Named in the brief; ChromaDB does not install on Python 3.14 |
| Keyword search | BM25 (built in) | Catches exact terms like `CUT-AT`, `BBA`, `PKR` |
| Agents | Plain Python coordinator + 5 specialists | Transparent and dependency-free (LangGraph optional) |
| UI | Streamlit | Chat interface, sources, agent trace, staff queue |

## Setup

Requirements: Python 3.10+ and Ollama.

```bash
ollama pull qwen2.5:3b
```

```bash
ollama pull nomic-embed-text
```

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

Build the knowledge-base index (it is also rebuilt automatically when documents change):

```bash
python -m assistant.ingest
```

## Run

Web UI:

```bash
streamlit run app.py
```

Command line:

```bash
python cli.py "BS computer science ki fees kitni hai?"
```

Evaluation (24 test cases, writes `eval/results/results.md` and `results.json`):

```bash
python -m eval.evaluate
```

## Configuration

All settings live in `assistant/config.py` and can be overridden with environment variables,
e.g. `CHAT_MODEL`, `TRANSLATE_MODEL`, `EMBED_MODEL`, `OLLAMA_URL`. The chat and translation
models can also be switched from the UI sidebar. For better Urdu output, pull a stronger
multilingual model (for example `ollama pull gemma3:4b`) and select it as the translation model.

## Adding documents

Drop `.md`, `.txt` or `.pdf` files into `knowledge_base/`.

* Markdown: start with front matter `category: <undergraduate|graduate|fees_scholarships|admission_tests|general>`
  and use `##` headings for sections.
* PDF / TXT: section headings are detected from the layout; set the category in
  `knowledge_base/metadata.json`.

Then click **Rebuild knowledge base index** in the sidebar or run `python -m assistant.ingest`.

## Project layout

```
app.py                    Streamlit UI (chat + staff review queue)
cli.py                    Command-line interface
assistant/
  config.py               Settings
  llm.py                  Ollama client (chat, embeddings)
  ingest.py               Extract, clean, chunk, embed, persist
  vector_store.py         On-disk index files
  retrieval.py            Qdrant + BM25 hybrid search and reranking
  language.py             Language detection and translation
  agents.py               Specialist agents
  coordinator.py          Coordinator agent / end-to-end flow
  validation.py           Answer validation and source attribution
  escalation.py           Human escalation queue
knowledge_base/           Official admissions documents (sample data)
eval/                     Test cases, evaluation script and results
tests/                    Unit tests (no Ollama needed): python -m unittest discover tests
report/                   Report generator and UI screenshots
```
