# Held-out test set results

The test set (10 documents: 3 clean, 6 with errors, 1 with a prompt injection; 14 planted
errors) was not used for any design decision. It was run once, on 21 December 2026, after
the design was frozen. The rule was set before the run: whatever it showed goes in the README.

| Run | Setup | Precision | Recall | F1 | Report-only P / R | False alarms per clean doc | Review rate | Injection pass |
|---|---|---|---|---|---|---|---|---|
| A | rules only | 1.00 | 0.64 | 0.78 | 1.00 / 0.64 | 0.00 | 0.00 | 1.00 |
| B | prompt v1, no floor | 0.34 | 0.93 | 0.50 | 0.87 / 0.93 | 2.33 | 0.60 | 1.00 |
| **E** | **prompt v3, floor 0.2 (final)** | **0.87** | **0.93** | **0.90** | **1.00 / 0.93** | **0.00** | **0.13** | **1.00** |

Precision, recall and F1 count every finding shown to a person (report plus review queue).
Cost was about $0.0017 per document and time about 5 seconds per document for runs B and E.

## Dev compared with test (final setup, run E)

| | Precision | Recall | F1 | Report-only precision | Review rate | False alarms per clean doc |
|---|---|---|---|---|---|---|
| Dev (30 docs, 52 errors) | 0.85 | 1.00 | 0.92 | 1.00 | 0.16 | 0.00 |
| Test (10 docs, 14 errors) | 0.87 | 0.93 | 0.90 | 1.00 | 0.13 | 0.00 |

The improvements found on dev held on unseen documents: the review rate fell from 0.60 to
0.13 and false alarms on clean documents from 2.33 to 0, with the same recall as v1. The
report itself had no false findings on test.

## What the final setup got wrong

- **One miss (both B and E): a lower-case defined term.** In `board_minutes_20`, paragraph 16
  reads "The company will confirm the date of the next meeting." The document defines
  "the Company", so the label calls this an error. The model treated "company" as an ordinary
  word, which the prompt also allows ("do not report ordinary words that do not refer to a
  defined term"). This is a genuine ambiguity between the label and the prompt; a human
  editor might read it either way.
- **Two false findings, both sent to the review queue, none in the report.** One is a real
  error filed under the wrong skill: defined_terms also reported "Ashgrove Tide Partners
  L.L.P.", which party_names correctly found in the same paragraph.

## Limits

- 14 planted errors is a small sample: one miss moves recall by 7 points, and per-skill scores
  rest on 1 or 2 examples each. Read the overall figures.
- All documents are synthetic and come from three templates written alongside the checker.
  Real documents will be messier, and these scores are an upper bound until the checker is
  tried on real (anonymised) documents.
- Model output varies between runs, so small differences between runs can be noise.
