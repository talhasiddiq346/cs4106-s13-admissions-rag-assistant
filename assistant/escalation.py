"""Human Escalation: questions the assistant could not answer safely are queued for
admissions staff review in a local JSON Lines file."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from . import config

QUEUE_FILE = Path(config.STORE_DIR).parent / "escalations.jsonl"


def escalate(record: dict) -> str:
    ticket = {"id": uuid.uuid4().hex[:8], "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
              "status": "open", "staff_reply": "", **record}
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with QUEUE_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ticket, ensure_ascii=False) + "\n")
    return ticket["id"]


def list_tickets() -> list[dict]:
    if not QUEUE_FILE.exists():
        return []
    lines = QUEUE_FILE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def resolve(ticket_id: str, reply: str) -> None:
    tickets = list_tickets()
    for t in tickets:
        if t["id"] == ticket_id:
            t["status"], t["staff_reply"] = "resolved", reply
    QUEUE_FILE.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tickets),
                          encoding="utf-8")
