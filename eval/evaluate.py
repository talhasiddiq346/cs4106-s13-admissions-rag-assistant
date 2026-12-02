"""Evaluation harness.

  python -m eval.evaluate                 # all test cases
  python -m eval.evaluate EN-01 UR-03     # selected cases

Metrics (per the assignment: accuracy, retrieval relevance, language quality, hallucinations):
  * language detection accuracy
  * routing accuracy               - coordinator picked at least one expected agent
  * retrieval Hit@k / MRR / P@k    - expected source document among retrieved chunks
  * answer accuracy                - expected key facts present in the validated English answer
  * behaviour accuracy             - answered when it should, declined when it should
  * hallucination checks           - refusal cases answered anyway; draft answers blocked by
                                     the validator; unsupported numbers in shown answers
  * language quality               - reply is in the user's language/script; translation kept
                                     every number
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from statistics import mean

from assistant import config
from assistant.coordinator import Coordinator
from assistant.language import EN, ROMAN_UR, UR, detect_language
from assistant.validation import numbers_in

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
_URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def norm(text: str) -> str:
    text = text.translate(_URDU_DIGITS).lower()
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def output_language_ok(text: str, lang: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    urdu_ratio = sum("؀" <= c <= "ۿ" for c in letters) / len(letters)
    if lang == UR:
        return urdu_ratio >= 0.5
    if lang == ROMAN_UR:
        return urdu_ratio < 0.05 and detect_language(text) == ROMAN_UR
    return urdu_ratio < 0.05 and detect_language(text) == EN


def evaluate_case(coord: Coordinator, case: dict) -> dict:
    r = coord.handle(case["question"], allow_escalation=False)
    answered = r.status == "answered"
    should_answer = case["expected_status"] == "answered"

    retrieved = [x["source"] for x in r.retrieved]
    exp_src = set(case["expected_sources"])
    ranks = [x["rank"] for x in r.retrieved if x["source"] in exp_src]
    retrieval = None
    if exp_src and retrieved:
        retrieval = {"hit": bool(ranks), "rr": 1 / min(ranks) if ranks else 0.0,
                     "precision": sum(s in exp_src for s in retrieved) / len(retrieved)}

    facts = case["expected_facts"]
    fact_hits = [f for f in facts if norm(f) in norm(r.answer_en)] if answered else []

    shown_unsupported = []
    if answered:
        ctx = " ".join(s.text for s in r.sources) + " " + r.english_query
        shown_unsupported = sorted(numbers_in(r.answer_en) - numbers_in(ctx))

    return {
        "id": case["id"], "language": case["language"], "question": case["question"],
        "detected_language": r.language, "english_query": r.english_query,
        "agents": r.agents, "route_method": r.route_method, "status": r.status,
        "language_ok": r.language == case["language"],
        "routing_ok": bool(set(r.agents) & set(case["expected_agents"])),
        "behaviour_ok": answered == should_answer,
        "retrieval": retrieval,
        "facts_expected": facts, "facts_found": fact_hits,
        "fact_accuracy": (len(fact_hits) / len(facts)) if facts and should_answer else None,
        "hallucinated_answer": answered and not should_answer,
        "validator_blocked": r.status == "escalated",
        "validation_issues": r.validation.get("issues", []),
        "unsupported_numbers_shown": shown_unsupported,
        "output_language_ok": output_language_ok(r.answer, case["language"]),
        "translation_missing_numbers": r.translation_missing_numbers,
        "answer": r.answer, "answer_en": r.answer_en,
        "cited_sources": [{"number": s.number, "source": s.source, "section": s.section}
                          for s in r.sources] if answered else [],
        "retrieved": r.retrieved, "timings": r.timings,
    }


def pct(values) -> str:
    values = [v for v in values if v is not None]
    return f"{100 * mean(values):.0f}%" if values else "n/a"


def summarize(results: list[dict]) -> dict:
    ret = [r["retrieval"] for r in results if r["retrieval"]]
    answered = [r for r in results if r["status"] == "answered"]
    non_en = [r for r in results if r["language"] != EN]
    return {
        "cases": len(results),
        "chat_model": config.CHAT_MODEL, "translate_model": config.TRANSLATE_MODEL,
        "embed_model": config.EMBED_MODEL, "top_k": config.TOP_K,
        "language_detection_accuracy": pct([r["language_ok"] for r in results]),
        "routing_accuracy": pct([r["routing_ok"] for r in results]),
        "retrieval_hit_at_k": pct([x["hit"] for x in ret]),
        "retrieval_mrr": f"{mean(x['rr'] for x in ret):.2f}" if ret else "n/a",
        "retrieval_precision_at_k": pct([x["precision"] for x in ret]),
        "answer_fact_accuracy": pct([r["fact_accuracy"] for r in results]),
        "behaviour_accuracy": pct([r["behaviour_ok"] for r in results]),
        "hallucinated_answers_on_refusal_cases": sum(r["hallucinated_answer"] for r in results),
        "drafts_blocked_by_validator": sum(r["validator_blocked"] for r in results),
        "unsupported_numbers_in_shown_answers": sum(bool(r["unsupported_numbers_shown"]) for r in results),
        "output_language_match": pct([r["output_language_ok"] for r in results]),
        "output_language_match_non_english": pct([r["output_language_ok"] for r in non_en]),
        "translations_dropping_numbers": sum(bool(r["translation_missing_numbers"]) for r in answered),
        "avg_latency_s": round(mean(r["timings"].get("total", 0) for r in results), 1),
        "avg_latency_by_language_s": {
            lang: round(mean(r["timings"].get("total", 0) for r in results if r["language"] == lang), 1)
            for lang in (EN, UR, ROMAN_UR) if any(r["language"] == lang for r in results)},
    }


def write_markdown(summary: dict, results: list[dict], path: Path) -> None:
    yn = lambda b: "✅" if b else "❌"
    lines = ["# Evaluation results", "",
             f"Run: {time.strftime('%Y-%m-%d %H:%M')} · chat model `{summary['chat_model']}` · "
             f"translation model `{summary['translate_model']}` · embeddings `{summary['embed_model']}` "
             f"· top-k {summary['top_k']}", "", "## Summary", "", "| Metric | Value |", "|---|---|"]
    for k, v in summary.items():
        if k not in ("chat_model", "translate_model", "embed_model", "top_k"):
            lines.append(f"| {k.replace('_', ' ')} | {v} |")
    lines += ["", "## Per-case results", "",
              "| ID | Lang ok | Route | Routing | Retrieval hit | Facts | Behaviour | Output lang | Status | Time (s) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        hit = "–" if r["retrieval"] is None else yn(r["retrieval"]["hit"])
        facts = "–" if r["fact_accuracy"] is None else f"{len(r['facts_found'])}/{len(r['facts_expected'])}"
        lines.append(f"| {r['id']} | {yn(r['language_ok'])} | {', '.join(r['agents'])} | "
                     f"{yn(r['routing_ok'])} | {hit} | {facts} | {yn(r['behaviour_ok'])} | "
                     f"{yn(r['output_language_ok'])} | {r['status']} | {r['timings'].get('total')} |")
    lines += ["", "## Answers", ""]
    for r in results:
        lines += [f"### {r['id']} — {r['question']}", "",
                  f"*Understood as:* {r['english_query']}  ", f"*Status:* {r['status']}"
                  + (f" · validator issues: {r['validation_issues']}" if r["validation_issues"] else ""),
                  "", "```text", r["answer"].strip(), "```"]
        if r["language"] != EN and r["status"] == "answered":
            lines += ["English (validated):", "", "```text", r["answer_en"].strip(), "```"]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main(selected: list[str]) -> None:
    cases = json.loads((EVAL_DIR / "test_cases.json").read_text(encoding="utf-8"))
    if selected:
        cases = [c for c in cases if c["id"] in selected]
    coord = Coordinator()
    results = []
    for i, case in enumerate(cases, 1):
        res = evaluate_case(coord, case)
        results.append(res)
        print(f"[{i}/{len(cases)}] {case['id']}: {res['status']:<12} route={res['agents']} "
              f"facts={len(res['facts_found'])}/{len(res['facts_expected'])} "
              f"lang_out={'ok' if res['output_language_ok'] else 'BAD'} {res['timings'].get('total')}s",
              flush=True)
    summary = summarize(results)
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "results.json").write_text(
        json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    write_markdown(summary, results, RESULTS_DIR / "results.md")
    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
