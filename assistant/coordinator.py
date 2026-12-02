"""Admissions Coordinator Agent: runs the full online flow from the block diagram.

  student query
    -> language detection & query understanding (translate to English for retrieval)
    -> intent classification & routing to 1-2 specialist agents
    -> each specialist: hybrid retrieval -> grounded generation with citations
    -> answer validation & source attribution
    -> pass: multilingual response   |   fail / not found: human escalation
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Callable

from . import config, llm
from .agents import NOT_FOUND, SPECIALISTS, run_specialist
from .escalation import escalate
from .ingest import embed_query, load_or_build
from .language import (EN, LANGUAGE_NAMES, NOT_FOUND_MESSAGES, OUT_OF_SCOPE_MESSAGES,
                       detect_language, from_english, to_english)
from .retrieval import HybridRetriever
from .validation import translation_kept_numbers, validate_answer

OUT_OF_SCOPE = "out_of_scope"
MAX_AGENTS = 2

ESCALATED_MESSAGES = {
    EN: ("I could not verify a reliable answer from the official documents, so your question "
         "has been forwarded to the admissions staff (ticket {ticket}). You can also email "
         "admissions@cut.example."),
    "ur": ("سرکاری دستاویزات سے قابلِ اعتماد جواب کی تصدیق نہیں ہو سکی، اس لیے آپ کا سوال داخلہ "
           "عملے کو بھیج دیا گیا ہے (ٹکٹ {ticket})۔ آپ admissions@cut.example پر ای میل بھی کر سکتے ہیں۔"),
    "roman_ur": ("Official documents se qabil-e-aitmaad jawab ki tasdeeq nahi ho saki, is liye "
                 "aap ka sawal admissions staff ko bhej diya gaya hai (ticket {ticket}). Aap "
                 "admissions@cut.example par email bhi kar sakte hain."),
}


@dataclass
class Source:
    number: int
    title: str
    section: str
    source: str
    text: str
    similarity: float
    agent: str


@dataclass
class AssistantResponse:
    query: str
    language: str
    english_query: str
    agents: list[str]
    route_method: str
    route_reason: str
    status: str                 # answered | not_found | out_of_scope | escalated
    answer: str                 # final text shown to the student (in their language)
    answer_en: str              # validated English answer (before translation)
    sources: list[Source] = field(default_factory=list)       # cited sources shown to the user
    retrieved: list[dict] = field(default_factory=list)       # every retrieved chunk, in rank order
    validation: dict = field(default_factory=dict)
    translation_missing_numbers: list[str] = field(default_factory=list)
    ticket: str | None = None
    timings: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class Coordinator:
    def __init__(self, store=None):
        self.store = store or load_or_build()
        self.retriever = HybridRetriever(self.store)

    # ---- routing -------------------------------------------------------------
    @staticmethod
    def keyword_scores(question: str) -> dict[str, int]:
        q = " " + re.sub(r"[^a-z0-9\- ]", " ", question.lower()) + " "
        return {key: sum(w for phrase, w in spec.keywords.items() if f" {phrase} " in q)
                for key, spec in SPECIALISTS.items()}

    def route(self, question: str) -> tuple[list[str], str, str]:
        """Return (agent keys, method, reason). Clear keyword signals skip the LLM call,
        which matters on CPU-only machines; anything ambiguous goes to the LLM classifier."""
        scores = self.keyword_scores(question)
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        (top, s1), (second, s2) = ranked[0], ranked[1]
        if s1 >= 3 and s1 - s2 >= 1:
            agents = [top] + ([second] if s2 >= 3 else [])
            return agents, "keywords", f"keyword scores {dict(ranked[:3])}"
        return self._llm_route(question, scores)

    def _llm_route(self, question: str, scores: dict[str, int]) -> tuple[list[str], str, str]:
        agent_list = "\n".join(f"- {k}: {s.scope}" for k, s in SPECIALISTS.items())
        system = (
            "You are the coordinator of a university admissions assistant. Classify the "
            "student's question and route it to the specialist agent(s) that can answer it.\n"
            f"Agents:\n{agent_list}\n"
            "in_scope is false ONLY when the question has nothing to do with a university "
            "(weather, sports scores, coding help, jokes, general knowledge). Any question about "
            "programs, admission, fees, tests, dates or campus life is in scope, even if you think "
            "the university may not offer it: the specialist will check the documents.\n"
            "Choose ONE agent normally; two only if the question clearly asks about two "
            "different topics.\n"
            'Reply with JSON only: {"in_scope": true, "agents": ["<agent>"], "reason": "<few words>"}\n'
            "Examples:\n"
            'Q: Is there a medical (MBBS) program? -> {"in_scope": true, "agents": ["undergraduate"], "reason": "program availability"}\n'
            'Q: How much is the hostel? -> {"in_scope": true, "agents": ["fees_scholarships"], "reason": "hostel charges"}\n'
            'Q: Who won the cricket match yesterday? -> {"in_scope": false, "agents": [], "reason": "not admissions"}'
        )
        try:
            raw = llm.chat([{"role": "system", "content": system},
                            {"role": "user", "content": question}], json_mode=True, temperature=0)
            data = json.loads(raw)
            reason = str(data.get("reason", ""))
            listed = data.get("agents", [])
            listed = [listed] if isinstance(listed, str) else list(listed or [])
            if data.get("in_scope") is False or OUT_OF_SCOPE in listed or (
                    not listed and OUT_OF_SCOPE in reason):
                return [OUT_OF_SCOPE], "llm", reason
            agents = [a for a in listed if a in SPECIALISTS]
            if agents:
                return agents[:MAX_AGENTS], "llm", reason
        except (json.JSONDecodeError, llm.OllamaError, AttributeError):
            pass
        best = max(scores, key=scores.get)
        return [best if scores[best] > 0 else "general"], "fallback", "LLM routing failed"

    # ---- main flow -----------------------------------------------------------
    def handle(self, query: str, progress: Callable[[str], None] | None = None,
               allow_escalation: bool = True) -> AssistantResponse:
        step = progress or (lambda _msg: None)
        timings: dict[str, float] = {}

        def timed(name, fn, *args, **kwargs):
            t = time.perf_counter()
            out = fn(*args, **kwargs)
            timings[name] = round(time.perf_counter() - t, 2)
            return out

        start = time.perf_counter()
        lang = detect_language(query)
        step(f"Detected language: {LANGUAGE_NAMES[lang]}")
        english_query = query
        if lang != EN:
            step("Understanding the query (translating to English)…")
            english_query = timed("translate_in", to_english, query, lang)

        step("Coordinator: classifying intent and routing…")
        agents, method, reason = timed("routing", self.route, english_query)

        resp = AssistantResponse(query=query, language=lang, english_query=english_query,
                                 agents=agents, route_method=method, route_reason=reason,
                                 status="", answer="", answer_en="")

        if agents == [OUT_OF_SCOPE]:
            resp.status, resp.answer = "out_of_scope", OUT_OF_SCOPE_MESSAGES[lang]
            resp.answer_en = OUT_OF_SCOPE_MESSAGES[EN]
            resp.timings = {**timings, "total": round(time.perf_counter() - start, 2)}
            return resp

        query_vector = timed("embedding", embed_query, english_query)

        registry: dict[str, int] = {}
        sources: dict[int, Source] = {}

        def register(chunk, agent_key):
            if chunk.id not in registry:
                registry[chunk.id] = len(registry) + 1
            return registry[chunk.id]

        parts = []
        t_agents = time.perf_counter()
        for key in agents:
            spec = SPECIALISTS[key]
            step(f"{spec.name}: retrieving documents and drafting an answer…")
            result = run_specialist(spec, english_query, query_vector, self.retriever,
                                    lambda c, k=key: register(c, k))
            for n, r in zip(result.numbers, result.results):
                sources.setdefault(n, Source(n, r.chunk.title, r.chunk.section, r.chunk.source,
                                             r.chunk.text, round(r.similarity, 3), key))
            resp.retrieved += [{"agent": key, "rank": i + 1, "source": r.chunk.source,
                                "section": r.chunk.section, "similarity": round(r.similarity, 3)}
                               for i, r in enumerate(result.results)]
            if result.found:
                parts.append((spec.name, result.answer))
        timings["agents"] = round(time.perf_counter() - t_agents, 2)

        if not parts:
            resp.status, resp.answer_en = "not_found", NOT_FOUND_MESSAGES[EN]
            resp.answer = NOT_FOUND_MESSAGES[lang]
            resp.sources = sorted(sources.values(), key=lambda s: s.number)
            if allow_escalation:
                resp.ticket = escalate({"query": query, "language": lang,
                                        "english_query": english_query, "agents": agents,
                                        "reason": "not found in official documents",
                                        "draft_answer": ""})
            resp.timings = {**timings, "total": round(time.perf_counter() - start, 2)}
            return resp

        answer_en = parts[0][1] if len(parts) == 1 else "\n\n".join(
            f"**{name}**\n{text}" for name, text in parts)
        resp.answer_en = answer_en

        # only the sources that were actually cited are shown to the student
        step("Validating the answer against the source documents…")
        check = validate_answer(answer_en, {n: s.text for n, s in sources.items()}, english_query)
        resp.validation = asdict(check)
        cited = set(check.cited)
        resp.sources = sorted((s for s in sources.values() if s.number in cited),
                              key=lambda s: s.number) or sorted(sources.values(),
                                                                key=lambda s: s.number)

        if not check.passed:
            resp.status = "escalated"
            if allow_escalation:
                resp.ticket = escalate({"query": query, "language": lang,
                                        "english_query": english_query, "agents": agents,
                                        "reason": "; ".join(check.issues),
                                        "draft_answer": answer_en})
            resp.answer = ESCALATED_MESSAGES[lang].format(ticket=resp.ticket or "-")
            resp.timings = {**timings, "total": round(time.perf_counter() - start, 2)}
            return resp

        resp.status = "answered"
        if lang == EN:
            resp.answer = answer_en
        else:
            step(f"Translating the answer into {LANGUAGE_NAMES[lang]}…")
            translated = timed("translate_out", from_english, answer_en, lang)
            missing = translation_kept_numbers(answer_en, translated)
            resp.translation_missing_numbers = missing
            resp.answer = translated
        resp.timings = {**timings, "total": round(time.perf_counter() - start, 2)}
        return resp
