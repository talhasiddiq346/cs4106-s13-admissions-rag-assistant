"""Answer Validation & Source Attribution.

Deterministic checks run on the English answer before it is translated or shown:
  * citation check  - the answer cites at least one source, and only sources it was given
  * number check    - every multi-digit number in the answer appears in the cited context
                      (the most common small-model hallucination is a wrong amount or date)
A separate check after translation confirms the translation kept every number.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_CITATION = re.compile(r"\[(\d+)\]")


def numbers_in(text: str, min_digits: int = 2) -> set[str]:
    """Multi-digit numbers, with thousands separators removed and Urdu digits normalized."""
    text = _CITATION.sub(" ", text.translate(_URDU_DIGITS))
    text = re.sub(r"(?<=\d)[,،٬](?=\d{3})", "", text)
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+(?:\.\d+)?", text)
            if len(n.replace(".", "")) >= min_digits}


@dataclass
class ValidationResult:
    passed: bool
    cited: list[int] = field(default_factory=list)
    invalid_citations: list[int] = field(default_factory=list)
    unsupported_numbers: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def validate_answer(answer: str, sources: dict[int, str], question: str = "") -> ValidationResult:
    """`sources` maps citation number -> chunk text that was given to the agents."""
    cited = sorted({int(n) for n in _CITATION.findall(answer)})
    invalid = [n for n in cited if n not in sources]
    issues = []
    if not cited:
        issues.append("answer cites no source document")
    if invalid:
        issues.append(f"answer cites sources that were not retrieved: {invalid}")

    supported = numbers_in(" ".join(sources.values())) | numbers_in(question)
    unsupported = sorted(numbers_in(answer) - supported)
    if unsupported:
        issues.append(f"numbers not found in the source documents: {unsupported}")

    return ValidationResult(passed=not issues, cited=cited, invalid_citations=invalid,
                            unsupported_numbers=unsupported, issues=issues)


def translation_kept_numbers(english: str, translated: str) -> list[str]:
    """Numbers present in the English answer but missing from its translation."""
    return sorted(numbers_in(english) - numbers_in(translated))
