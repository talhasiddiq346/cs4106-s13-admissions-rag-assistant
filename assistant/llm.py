"""Thin client for the local Ollama HTTP API (no cloud LLM calls anywhere)."""
from __future__ import annotations

import requests

from . import config


class OllamaError(RuntimeError):
    pass


def _post(path: str, payload: dict) -> dict:
    url = f"{config.OLLAMA_URL}{path}"
    try:
        resp = requests.post(url, json=payload, timeout=config.REQUEST_TIMEOUT)
    except requests.ConnectionError as exc:
        raise OllamaError(
            f"Cannot reach Ollama at {config.OLLAMA_URL}. Start it with `ollama serve`."
        ) from exc
    if resp.status_code != 200:
        raise OllamaError(f"Ollama {path} returned {resp.status_code}: {resp.text[:300]}")
    return resp.json()


def embed(texts: list[str], model: str | None = None, batch_size: int = 32) -> list[list[float]]:
    """Embed a list of texts, batching requests."""
    vectors: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        data = _post("/api/embed", {"model": model or config.EMBED_MODEL,
                                    "input": texts[i:i + batch_size]})
        vectors.extend(data["embeddings"])
    return vectors


def chat(messages: list[dict], model: str | None = None,
         temperature: float | None = None, json_mode: bool = False) -> str:
    model = model or config.CHAT_MODEL
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": config.TEMPERATURE if temperature is None else temperature,
                    "num_predict": config.MAX_OUTPUT_TOKENS},
    }
    if json_mode:
        payload["format"] = "json"
    if model.startswith("qwen3"):
        payload["think"] = False  # skip hidden reasoning tokens: faster, same answers here
    data = _post("/api/chat", payload)
    return data["message"]["content"].strip()


def list_models() -> list[str]:
    try:
        resp = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        return sorted(m["name"] for m in resp.json().get("models", []))
    except requests.RequestException:
        return []
