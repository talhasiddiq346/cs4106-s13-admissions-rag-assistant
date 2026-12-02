"""Specialist agents. Each one owns a slice of the knowledge base, retrieves with a bias toward
its own document categories, and writes a grounded, cited answer from the retrieved chunks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config, llm
from .retrieval import HybridRetriever, SearchResult

NOT_FOUND = "NOT_FOUND"


@dataclass
class AgentSpec:
    key: str
    name: str
    scope: str                      # shown to the coordinator's router
    categories: set[str]
    keywords: dict[str, int] = field(default_factory=dict)   # phrase -> routing weight


SPECIALISTS: dict[str, AgentSpec] = {a.key: a for a in [
    AgentSpec(
        "undergraduate", "Undergraduate Admissions Agent",
        "BS / bachelor / BBA programs, undergraduate eligibility, merit formula, FSc/ICS/A-level "
        "requirements, result-awaiting candidates, required documents, program preferences",
        {"undergraduate"},
        {"bs": 2, "bachelor": 2, "bachelors": 2, "bba": 2, "undergraduate": 2, "fsc": 2, "ics": 2,
         "intermediate": 2, "a-level": 2, "a-levels": 2, "o-level": 2, "matric": 2,
         "pre-medical": 2, "pre-engineering": 2, "result awaiting": 3, "merit formula": 2,
         "aggregate": 2, "eligibility": 1, "eligible": 1, "criteria": 1, "requirements": 1,
         "documents": 1}),
    AgentSpec(
        "graduate", "Graduate Admissions Agent",
        "MS, MBA, PhD programs, graduate eligibility, GAT/GRE requirements, research proposal, "
        "interviews, thesis and supervision",
        {"graduate"},
        {"ms": 2, "mphil": 2, "mba": 2, "phd": 2, "master": 2, "masters": 2, "doctorate": 2,
         "graduate": 2, "postgraduate": 2, "gre": 2, "research proposal": 3, "thesis": 3,
         "supervisor": 3, "cgpa": 1, "eligibility": 1, "eligible": 1, "criteria": 1,
         "requirements": 1}),
    AgentSpec(
        "fees_scholarships", "Fees & Scholarships Agent",
        "tuition fees, admission fee, hostel/transport charges, installments, late fines, refunds, "
        "merit and need-based scholarships, financial aid, assistantships, stipends, discounts",
        {"fees_scholarships"},
        {"fee": 3, "fees": 3, "tuition": 3, "cost": 3, "charges": 3, "price": 3, "pay": 2,
         "payment": 3, "installment": 3, "installments": 3, "refund": 3, "refundable": 3,
         "fine": 3, "scholarship": 3, "scholarships": 3, "financial aid": 3, "need-based": 3,
         "waiver": 3, "stipend": 3, "assistantship": 3, "discount": 3, "concession": 3,
         "afford": 3, "money": 3}),
    AgentSpec(
        "admission_tests", "Admission Test Agent",
        "the CUT-AT and CUT-GAT entry tests: pattern, syllabus, number of questions, duration, "
        "passing marks, test dates, attempts, SAT alternative, admit card and test-day rules",
        {"admission_tests"},
        {"test": 3, "cut-at": 3, "cut-gat": 3, "entry test": 3, "exam": 2, "sat": 3,
         "syllabus": 3, "mcq": 3, "mcqs": 3, "questions": 2, "negative marking": 3,
         "passing marks": 3, "admit card": 3, "calculator": 3, "test center": 3}),
    AgentSpec(
        "general", "Application & General Information Agent",
        "how to apply, deadlines, academic calendar, merit list dates, orientation, class start, "
        "hostel and transport facilities, contact details, transfers, reserved seats, change of "
        "program, HEC recognition, any other admissions question",
        {"general"},
        {"apply": 2, "application": 2, "deadline": 3, "last date": 3, "calendar": 3,
         "merit list": 3, "orientation": 3, "classes begin": 3, "classes start": 3,
         "semester start": 3, "hostel": 3, "transport": 3, "bus": 3, "contact": 3, "email": 3,
         "phone": 3, "office": 2, "address": 3, "location": 3, "transfer": 3, "overseas": 3,
         "quota": 3, "reserved": 3, "disability": 3, "change program": 3, "hec": 2,
         "recognized": 3, "spring": 2, "when": 1}),
]}


@dataclass
class AgentAnswer:
    agent: str
    answer: str
    found: bool
    results: list[SearchResult]
    numbers: list[int]       # global source numbers this agent was given


def _system_prompt(spec: AgentSpec) -> str:
    return (
        f"You are the {spec.name} of Crescent University of Technology (CUT). "
        f"Your area: {spec.scope}.\n"
        "Answer the student's question using ONLY the numbered official document excerpts "
        "provided. Rules:\n"
        "1. Every fact must come from the excerpts. Never invent numbers, dates, amounts, "
        "programs or policies.\n"
        "2. Use only excerpts about exactly what was asked. If the student asks about PhD, "
        "ignore excerpts about MS or MBA; if they ask about one program, ignore the others.\n"
        "3. Put the excerpt number in square brackets at the END of each sentence or bullet, "
        "e.g. 'The minimum CGPA is 3.00 out of 4.00 [1].'\n"
        "4. If the excerpts do not contain the answer, reply with exactly NOT_FOUND and nothing "
        "else. If they answer only part of the question, answer that part and say the rest is "
        "not covered by the official documents.\n"
        "5. Answer only what was asked. Do not add related facts the student did not ask about.\n"
        "6. Be concise: at most 100 words. Use short bullet points for lists. Answer in English.\n\n"
        "Example answer format:\n"
        "- Tuition fee for BS Data Science is PKR 145,000 per semester [2].\n"
        "- A one-time admission fee of PKR 30,000 is also charged [3]."
    )


def run_specialist(spec: AgentSpec, question: str, query_vector: list[float],
                   retriever: HybridRetriever, register) -> AgentAnswer:
    """`register(chunk) -> int` assigns a global citation number shared across agents."""
    results = retriever.search(question, query_vector, boost_categories=spec.categories)
    if not results or max(r.similarity for r in results) < config.MIN_SIMILARITY:
        return AgentAnswer(spec.key, NOT_FOUND, False, results, [])

    numbers = [register(r.chunk) for r in results]
    context = "\n\n".join(
        f"[{n}] ({r.chunk.title} › {r.chunk.section})\n{r.chunk.text}"
        for n, r in zip(numbers, results))
    answer = llm.chat([
        {"role": "system", "content": _system_prompt(spec)},
        {"role": "user", "content": f"Official document excerpts:\n\n{context}\n\n"
                                    f"Student question: {question}"},
    ])
    found = not is_not_found(answer)
    return AgentAnswer(spec.key, answer if found else NOT_FOUND, found, results, numbers)


def is_not_found(answer: str) -> bool:
    """True only when the reply is essentially just NOT_FOUND. A real answer that merely
    mentions that part of the question is 'not found' must not be discarded."""
    core = re.sub(r"[^A-Z_ ]", "", answer.upper()).strip().replace(" ", "_")
    return core.startswith(NOT_FOUND) and len(core) <= len(NOT_FOUND) + 15
