# 0008: The tour uses one sample with saved AI answers

Status: Accepted
Date: 2026-12-27

> **Note of 29 December 2026:** the tour can now be taken without the access code, so there are limits for it: [decision 0013](0013-tour-without-the-code.md).

## Why this came up

The guided tour needs a checked document that is the same every time. It must cost nothing and work without an API key. It must also never mix up saved AI answers with an uploaded document.

## What we chose

- **One sample, with its own address.** `POST /sample` takes no input. The server knows the document, the document type and the font.
- **Only the AI's answers are saved ones,** recorded in evaluation run E. The rules, the guardrails and the review run for real.
- **`/check` does not know the saved answers.** A test uploads the same file under the same name, and it gets the ordinary check.
- **The page says so.** Each run records whether its AI answers were saved ones, and the Review page, the Download page and the change report show it.
- **Each start makes a new document,** so nobody sees the decisions of the visitor before them.

## Other options

- **Call the AI each time.** Real, but it costs money, needs a key and can give another result each time.
- **Choose the answers by file name, as replay mode does for the Streamlit app.** Then an uploaded file with the same name would get answers that are not about it.
- **Build the sample's result into the page.** Then the buttons could not really work.

## What it costs us

- **The saved answers do not change** when the prompts or the model do.
- **The Docker image needs two data files:** the sample and the saved answers.
- **Each start keeps one more small file and run,** until documents are deleted automatically.
