# Run E on test (10 documents)

Date 2026-12-21T08:11:34+00:00 · commit `7fc364a` · model `claude-haiku-5-5` · prompts {'defined_terms': 'v3', 'cross_references': 'v3', 'party_names': 'v3'} · threshold 0.7 · discard below 0.2

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 1 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | 0 | 1 | 1 | 0.00 | 0.00 | 0.00 |
| cross_references | LLM | 2 | 1 | 0 | 0.67 | 1.00 | 0.80 |
| party_names | LLM | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| **Overall (surfaced)** | | 13 | 2 | 1 | 0.87 | 0.93 | 0.90 |
| Overall (report only) | | 13 | 0 | 1 | 1.00 | 0.93 | 0.96 |

- False alarms per clean document: 0.00
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.13
- Findings blocked by the evidence check: 0
- Findings dismissed (confidence below the floor): 7
- Skill runs that failed: 0
- Average time per document: 5.22 s
- Average cost per document: $0.0017 (total $0.0167, 143846 tokens in, 4683 out)
