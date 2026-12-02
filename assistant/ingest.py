"""Document ingestion: load Markdown documents, chunk by section, embed, and persist.

Run:  python -m assistant.ingest
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from . import config, llm
from .vector_store import Chunk, VectorStore

DOC_PREFIX = "search_document: "   # nomic-embed-text task prefixes
QUERY_PREFIX = "search_query: "


SUPPORTED = (".md", ".txt", ".pdf")
METADATA_FILE = "metadata.json"   # optional {"file.pdf": {"category": "..."}} for PDFs


def extract_pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def clean_text(raw: str) -> str:
    """Normalize extracted text: strip padding, repair hyphenated line breaks,
    and rejoin lines that were hard-wrapped inside a paragraph."""
    lines = [ln.rstrip() for ln in raw.replace("\r", "").replace(" ", " ").split("\n")]
    blocks, current = [], []
    for ln in lines:
        if not ln.strip():
            if current:
                blocks.append(current)
                current = []
        else:
            current.append(ln.strip())
    if current:
        blocks.append(current)
    out = []
    for block in blocks:
        if all(re.match(r"^([-•*]|\d+[.)])\s", ln) for ln in block[1:]) and len(block) > 1:
            out.append("\n".join(block))      # keep list layout
            continue
        text = " ".join(block)
        text = re.sub(r"(\w)- (\w)", r"\1\2", text)   # "admis- sion" -> "admission"
        out.append(re.sub(r"\s{2,}", " ", text))
    return "\n\n".join(out)


def _looks_like_heading(block: str) -> bool:
    return ("\n" not in block and len(block) <= 70 and not block.endswith((".", ":", ";", ","))
            and block[:1].isupper())


def sections_from_plain_text(text: str, fallback_title: str) -> tuple[str, list[tuple[str, str]]]:
    blocks = [b for b in text.split("\n\n") if b.strip()]
    title = blocks.pop(0) if blocks and _looks_like_heading(blocks[0]) else fallback_title
    sections: list[tuple[str, list[str]]] = [("Overview", [])]
    for block in blocks:
        if _looks_like_heading(block):
            sections.append((block, []))
        else:
            sections[-1][1].append(block)
    return title, [(h, "\n\n".join(b)) for h, b in sections if b]


def _sidecar_meta(path: Path) -> dict:
    meta_file = path.parent / METADATA_FILE
    if meta_file.exists():
        return json.loads(meta_file.read_text(encoding="utf-8")).get(path.name, {})
    return {}


def parse_document(path: Path) -> tuple[dict, str, list[tuple[str, str]]]:
    """Return (metadata, title, [(section_heading, section_body), ...]) for .md, .txt or .pdf."""
    if path.suffix.lower() == ".pdf":
        title, sections = sections_from_plain_text(clean_text(extract_pdf_text(path)), path.stem)
        return _sidecar_meta(path), title, sections
    text = path.read_text(encoding="utf-8")
    meta: dict = _sidecar_meta(path)
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if fm:
        for line in fm.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
        text = text[fm.end():]

    if path.suffix.lower() == ".txt":
        title, sections = sections_from_plain_text(clean_text(text), path.stem)
        return meta, title, sections

    title_match = re.search(r"^# (.+)$", text, re.M)
    title = title_match.group(1).strip() if title_match else path.stem

    sections: list[tuple[str, str]] = []
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    intro = re.sub(r"^# .+$", "", parts[0], flags=re.M).strip()
    if intro:
        sections.append(("Overview", intro))
    for heading, body in zip(parts[1::2], parts[2::2]):
        if body.strip():
            sections.append((heading.strip(), body.strip()))
    return meta, title, sections


def split_section(body: str, max_chars: int, overlap_paras: int) -> list[str]:
    """Keep a section whole if it fits; otherwise group paragraphs with a small overlap."""
    if len(body) <= max_chars:
        return [body]
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    pieces: list[str] = []
    current: list[str] = []
    for para in paras:
        if current and len("\n\n".join(current + [para])) > max_chars:
            pieces.append("\n\n".join(current))
            current = current[-overlap_paras:] if overlap_paras else []
        current.append(para)
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def load_chunks(kb_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in _documents(kb_dir):
        meta, title, sections = parse_document(path)
        category = meta.get("category", "general")
        for s_idx, (heading, body) in enumerate(sections):
            if heading == "Overview" and "fictional institution" in body and len(body) < 200:
                continue  # skip the one-line disclaimer intros; they carry no admissions facts
            for p_idx, piece in enumerate(split_section(body, config.CHUNK_MAX_CHARS,
                                                        config.CHUNK_OVERLAP_PARAS)):
                chunks.append(Chunk(id=f"{path.stem}-{s_idx}-{p_idx}", text=piece,
                                    source=path.name, title=title, section=heading,
                                    category=category))
    return chunks


def _documents(kb_dir: Path) -> list[Path]:
    return sorted(p for p in kb_dir.iterdir() if p.suffix.lower() in SUPPORTED)


def kb_fingerprint(kb_dir: Path) -> str:
    h = hashlib.sha256()
    for path in _documents(kb_dir) + [kb_dir / METADATA_FILE]:
        if not path.exists():
            continue
        h.update(path.name.encode())
        h.update(path.read_bytes())
    return h.hexdigest()[:16]


def embedding_text(chunk: Chunk) -> str:
    # Title and section heading are embedded with the body so short sections stay findable.
    return f"{DOC_PREFIX}{chunk.title}\n{chunk.section}\n\n{chunk.text}"


def build_index(kb_dir: Path = config.KB_DIR, store_dir: Path = config.STORE_DIR,
                verbose: bool = True) -> VectorStore:
    t0 = time.time()
    chunks = load_chunks(kb_dir)
    if not chunks:
        raise RuntimeError(f"No .md, .txt or .pdf documents found in {kb_dir}")
    vectors = llm.embed([embedding_text(c) for c in chunks])
    store = VectorStore(chunks, vectors, meta={
        "embed_model": config.EMBED_MODEL,
        "kb_fingerprint": kb_fingerprint(kb_dir),
        "documents": len({c.source for c in chunks}),
        "chunks": len(chunks),
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    store.save(store_dir)
    if verbose:
        print(f"Indexed {len(chunks)} chunks from {store.meta['documents']} documents "
              f"with {config.EMBED_MODEL} in {time.time() - t0:.1f}s -> {store_dir}")
    return store


def load_or_build(kb_dir: Path = config.KB_DIR, store_dir: Path = config.STORE_DIR) -> VectorStore:
    """Load the saved index, rebuilding it if the documents or embedding model changed."""
    if VectorStore.exists(store_dir):
        store = VectorStore.load(store_dir)
        if (store.meta.get("kb_fingerprint") == kb_fingerprint(kb_dir)
                and store.meta.get("embed_model") == config.EMBED_MODEL):
            return store
    return build_index(kb_dir, store_dir, verbose=False)


def embed_query(text: str) -> list[float]:
    return llm.embed([QUERY_PREFIX + text])[0]


if __name__ == "__main__":
    build_index()
