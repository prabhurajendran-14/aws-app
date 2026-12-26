# Run B on dev (30 documents)

Date 2026-12-20T19:54:01+00:00 · commit `4a54e21` · model `claude-haiku-5-5` · prompts {'defined_terms': 'v1', 'cross_references': 'v1', 'party_names': 'v1'} · threshold 0.7

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | 6 | 33 | 1 | 0.15 | 0.86 | 0.26 |
| cross_references | LLM | 7 | 37 | 0 | 0.16 | 1.00 | 0.27 |
| party_names | LLM | 6 | 8 | 0 | 0.43 | 1.00 | 0.60 |
| **Overall (surfaced)** | | 51 | 78 | 1 | 0.40 | 0.98 | 0.56 |
| Overall (report only) | | 49 | 2 | 3 | 0.96 | 0.94 | 0.95 |

- False alarms per clean document: 1.86
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.61
- Findings blocked by the evidence check: 1
- Skill runs that failed: 0
- Average time per document: 7.12 s
- Average cost per document: $0.0017 (total $0.0514, 407526 tokens in, 21338 out)
