"""Central configuration. Every value can be overridden with an environment variable."""
import os
from pathlib import Path

# --- Project ------------------------------------------------------------------
PROJECT = "CS4106 · Session 13 Class Activity"
TEAM = [("Talha Siddiq", "b04-0923-000038"),
        ("Ajwad Muhammad Waseem", "b04-0923-000004")]

BASE_DIR = Path(__file__).resolve().parent.parent
KB_DIR = Path(os.getenv("KB_DIR", BASE_DIR / "knowledge_base"))
STORE_DIR = Path(os.getenv("STORE_DIR", BASE_DIR / "data" / "vector_store"))

# --- Ollama -----------------------------------------------------------------
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:3b")          # routing + answering
TRANSLATE_MODEL = os.getenv("TRANSLATE_MODEL", CHAT_MODEL)  # Urdu / Roman Urdu <-> English
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "240"))

# --- Chunking -----------------------------------------------------------------
CHUNK_MAX_CHARS = 900       # sections longer than this are split on paragraphs
CHUNK_OVERLAP_PARAS = 1     # paragraphs repeated between consecutive chunks

# --- Retrieval ----------------------------------------------------------------
TOP_K = 4                   # chunks given to each specialist agent
CATEGORY_BOOST = 0.04       # soft score bonus for the agent's own document categories
# Below this the agent answers "not in official documents" without calling the LLM.
# Measured on nomic-embed-text: in-domain questions score 0.65-0.88, but off-topic ones still
# reach 0.60-0.73, so this is only a coarse first gate; the router's out_of_scope label and
# the agents' NOT_FOUND rule do the rest.
MIN_SIMILARITY = 0.45

# --- Generation ---------------------------------------------------------------
TEMPERATURE = 0.1
MAX_OUTPUT_TOKENS = 400     # hard cap per LLM call; keeps CPU-only latency bounded
