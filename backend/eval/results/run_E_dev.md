# Run E on dev (30 documents)

Date 2026-12-20T20:20:30+00:00 · commit `9d80832` · model `claude-haiku-5-5` · prompts {'defined_terms': 'v3', 'cross_references': 'v3', 'party_names': 'v3'} · threshold 0.7 · discard below 0.2

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | 7 | 5 | 0 | 0.58 | 1.00 | 0.74 |
| cross_references | LLM | 7 | 3 | 0 | 0.70 | 1.00 | 0.82 |
| party_names | LLM | 6 | 1 | 0 | 0.86 | 1.00 | 0.92 |
| **Overall (surfaced)** | | 52 | 9 | 0 | 0.85 | 1.00 | 0.92 |
| Overall (report only) | | 51 | 0 | 1 | 1.00 | 0.98 | 0.99 |

- False alarms per clean document: 0.00
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.16
- Findings blocked by the evidence check: 0
- Findings dismissed (confidence below the floor): 43
- Skill runs that failed: 0
- Average time per document: 6.66 s
- Average cost per document: $0.0017 (total $0.0518, 430386 tokens in, 17614 out)
