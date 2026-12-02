# Evaluation results

Run: 2026-12-02 16:19 · chat model `qwen2.5:3b` · translation model `qwen2.5:3b` · embeddings `nomic-embed-text` · top-k 4

## Summary

| Metric | Value |
|---|---|
| cases | 2 |
| language detection accuracy | 100% |
| routing accuracy | 100% |
| retrieval hit at k | 100% |
| retrieval mrr | 1.00 |
| retrieval precision at k | 100% |
| answer fact accuracy | 100% |
| behaviour accuracy | 100% |
| hallucinated answers on refusal cases | 0 |
| drafts blocked by validator | 0 |
| unsupported numbers in shown answers | 0 |
| output language match | 50% |
| output language match non english | 50% |
| translations dropping numbers | 1 |
| avg latency s | 54.3 |
| avg latency by language s | {'ur': 51.9, 'roman_ur': 56.8} |

## Per-case results

| ID | Lang ok | Route | Routing | Retrieval hit | Facts | Behaviour | Output lang | Status | Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| UR-04 | ✅ | graduate | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 51.9 |
| RU-03 | ✅ | admission_tests | ✅ | ✅ | 1/1 | ✅ | ❌ | answered | 56.78 |

## Answers

### UR-04 — ایم ایس میں داخلے کے لیے کم از کم سی جی پی اے کتنا ہونا چاہیے؟

*Understood as:* What is the minimum CGPA required for MS admissions?  
*Status:* answered

```text
MS وقف کے لیے مینمکم GPA حداوت فارم 4.00 سے 2.50 تک ہوں نے [1]۔
```
English (validated):

```text
The minimum CGPA required for MS admissions is 2.50 out of 4.00 [1].
```

### RU-03 — CUT-AT kab hoga?

*Understood as:* When will CUT-AT be held?  
*Status:* answered

```text
Your reply contains Urdu/Arabic script. Rewrite the whole translation using ONLY English (Latin) letters, as Roman Urdu. Keep every number, date and [n] marker.
```
English (validated):

```text
The CUT-AT for Fall 2027 is held in two sessions:
- Session 1 on June 14, 2027
- Session 2 on July 12, 2027 [1]
```
