# Run D on dev (30 documents)

Date 2026-12-20T20:12:45+00:00 · commit `89e3a52` · model `claude-haiku-5-5` · prompts {'defined_terms': 'v3', 'cross_references': 'v3', 'party_names': 'v3'} · threshold 0.7

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | 7 | 20 | 0 | 0.26 | 1.00 | 0.41 |
| cross_references | LLM | 7 | 30 | 0 | 0.19 | 1.00 | 0.32 |
| party_names | LLM | 6 | 3 | 0 | 0.67 | 1.00 | 0.80 |
| **Overall (surfaced)** | | 52 | 53 | 0 | 0.49 | 1.00 | 0.66 |
| Overall (report only) | | 50 | 0 | 2 | 1.00 | 0.96 | 0.98 |

- False alarms per clean document: 1.71
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.52
- Findings blocked by the evidence check: 1
- Skill runs that failed: 0
- Average time per document: 6.65 s
- Average cost per document: $0.0017 (total $0.0521, 430386 tokens in, 18163 out)
