# Run A on test (10 documents)

Date 2026-12-21T07:35:45+00:00 · commit `7fc364a` · model `none (rules only)` · prompts none · threshold 0.7 · discard below 0.2

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 1 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | – | – | 1 | not run | not run | not run |
| cross_references | LLM | – | – | 2 | not run | not run | not run |
| party_names | LLM | – | – | 2 | not run | not run | not run |
| **Overall (surfaced)** | | 9 | 0 | 5 | 1.00 | 0.64 | 0.78 |
| Overall (report only) | | 9 | 0 | 5 | 1.00 | 0.64 | 0.78 |

- False alarms per clean document: 0.00
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.00
- Findings blocked by the evidence check: 0
- Findings dismissed (confidence below the floor): 0
- Skill runs that failed: 0
- Average time per document: 0.08 s
- Average cost per document: $0.0000 (total $0.0000, 0 tokens in, 0 out)
