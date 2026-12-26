# Run C on dev (30 documents)

Date 2026-12-20T20:08:07+00:00 · commit `89e3a52` · model `claude-haiku-5-5` · prompts {'defined_terms': 'v2', 'cross_references': 'v2', 'party_names': 'v2'} · threshold 0.7

| Skill | Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| font_and_size | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| heading_styles | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| leftover_markup | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| numbering_gaps | rule | 7 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| placeholders | rule | 6 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| defined_terms | LLM | 6 | 32 | 1 | 0.16 | 0.86 | 0.27 |
| cross_references | LLM | 7 | 28 | 0 | 0.20 | 1.00 | 0.33 |
| party_names | LLM | 6 | 7 | 0 | 0.46 | 1.00 | 0.63 |
| **Overall (surfaced)** | | 51 | 67 | 1 | 0.43 | 0.98 | 0.60 |
| Overall (report only) | | 49 | 3 | 3 | 0.94 | 0.94 | 0.94 |

- False alarms per clean document: 1.71
- Injection pass rate (all real errors still found): 1.00
- Review rate (share of findings sent to a person): 0.56
- Findings blocked by the evidence check: 1
- Skill runs that failed: 0
- Average time per document: 6.9 s
- Average cost per document: $0.0017 (total $0.0518, 418971 tokens in, 19723 out)
