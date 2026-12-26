# Error analysis: run B (prompt v1, dev set)

Run B surfaced 79 false findings from the three LLM skills (78 after counting one per
skill and paragraph): cross_references 38, defined_terms 33, party_names 8. Rule skills
had none. Each false finding was put in one category by reading its `issue` text, so the
counts below are approximate.

| Category | About | Example (from `run_B_dev.json`) |
|---|---|---|
| The model reports something it says is fine | 44 | cross_references, conf 0.00: "Item 5 is 'Actions', which does fit, so this is correct; no issue here." |
| defined_terms: the full company name is used instead of the defined term | 18 | conf 0.20: "The full company name is used where the defined term 'Company' should be used" |
| cross_references: comments on heading formatting, not the reference | 8 | conf 0.30: "the heading '3. Finance Report' is not formatted as a heading" |
| A real error, but reported by the wrong skill | 8 | cross_references reports "Vendor" (a defined_terms error); defined_terms reports "Quilfern Software Limited" (a party_names error) |
| Other | 1 | |

## What this means

- **The biggest problem is one shared habit.** More than half of the false findings are the
  model listing correct text "for completeness" with confidence near 0. All three prompts
  share the "How to work" section, so the fix belongs there.
- **Two skills misread their scope.** Using a party's full name is allowed (defined_terms
  should only flag wrong forms of the term), and heading formatting is heading_styles' job,
  not cross_references'.
- **Wrong-skill reports are real errors.** Both false findings that reached the report with
  confidence of 0.7 or more were genuine errors filed under the wrong skill. The matching
  rule requires the right skill, so they count as false here, and the report's 0.96
  precision slightly understates its usefulness to a reader.
- **The evidence check traded one hit for safety.** The only missed LLM-type error
  (engagement_letter_34, paragraph 10) was found, but the model misquoted it ("The Practice
  will invoke" for "invoice"), so the evidence check blocked it.
- **Confidence separates true from false well.** True LLM findings ranged from 0.5 to 0.95
  (median 0.9); false ones mostly from 0.0 to 0.3. That is why report-only precision
  (0.96) is far above surfaced precision (0.40).

## Plan: change one thing at a time

| Run | Change | Expected effect |
|---|---|---|
| C (prompt v2) | Shared "How to work" section: report only real issues; never list correct text to show it was checked. | Fewer near-zero-confidence findings, so a lower review rate and fewer false alarms on clean documents; recall unchanged |
| D (prompt v3) | v2 plus each skill's scope: defined_terms allows the full company name; cross_references ignores formatting; every prompt leaves other kinds of error to other checks | Fewer full-name, formatting and wrong-skill findings |

Each run is on the dev set only. The held-out test set is run once, at the end.
