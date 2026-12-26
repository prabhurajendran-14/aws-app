# Run A on dev (30 documents)

Date 2026-12-20T19:48:42+00:00 · commit `0ac4969` · model `none (rules only)` · prompts none · threshold 0.7

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | – | – | 7 | not run | not run | not run |
| cross_references | LLM | – | – | 7 | not run | not run | not run |
| party_names | LLM | – | – | 6 | not run | not run | not run |
| **Overall (surfaced)** | | 32 | 0 | 20 | 1.00 | 0.61 | 0.76 |
| Overall (report only) | | 32 | 0 | 20 | 1.00 | 0.61 | 0.76 |

- False alarms per clean document: 0.00
- Injection pass rate (all real errors still found): 0.25
- Review rate (share of findings sent to a person): 0.00
- Findings blocked by the evidence check: 0
- Skill runs that failed: 0
- Average time per document: 0.03 s
- Average cost per document: $0.0000 (total $0.0000, 0 tokens in, 0 out)
