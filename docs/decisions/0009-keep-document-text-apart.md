# 0009: Document text is kept apart from what stays

Status: Accepted
Date: 2026-12-27

## Why this came up

On AWS a run is kept in DynamoDB. Its text must be gone after 24 hours, but the status, the counts and the decisions stay for 30 days. One record holds at most 400 KB, and a long document can have thousands of findings.

## What we chose

- **Text has its own records.** Everything that is or could quote text of the document, so the file name, the findings' words and typed replacements, is in records whose name begins with `TEXT#`. They expire after 24 hours, the others after 30 days. Deleting the text never has to change a record that stays.
- **Findings are compressed and cut into pieces** of 300,000 bytes. 16,000 made-up findings were 8.3 MB as plain records and 238 KB compressed.
- **A result is saved in one transaction,** and so is a decision. Everything is saved or nothing.
- **The report is worked out in one place,** `review/report.py`, for SQLite and DynamoDB alike. The storage tests run on both.

## Other options

- **One record for each finding.** Easier to read in the AWS console, but thousands of writes for one check, and a half-saved result after a crash.
- **The findings as a file in S3.** No size limit, but then one result is in two services that can disagree.
- **Text and facts in one record, and empty the text later.** Then AWS's own expiry could not delete the text.

## What it costs us

- **The findings cannot be searched** in DynamoDB. The app always reads a whole run.
- **A result can be at most about 4 MB compressed,** the limit of one transaction. If one were larger, the check would end with an error and no result would be saved. The 16,000 findings above are far below it, but a document of 10 MB that is almost only text was not tried.
- **SQLite still keeps text and facts together.** It is only used on a laptop.
- **`moto` stands in for AWS in the tests.** Whether S3 and DynamoDB behave the same is only known after a test on AWS.
