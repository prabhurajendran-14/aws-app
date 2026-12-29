# Known limits

What the app does not do yet, why we chose that, and what we would do next. Collected from the spec, the plans, the backend audit and the decision records. Points marked "tested" were tried again on 27 December 2026.

The first part is for people who check documents. The Help page shows the same titles and the same first paragraph, and a test compares them. The second part is for people who run the app, and is not on the Help page.

## For people who check documents

### Some parts of a document are not read

Tables, headers, footers and footnotes are not checked. An automatic table of contents and the text in some Word form fields, called content controls, are not read either. The page shows "Part of the document: not shown" in their place, and "Not checked" names the table of contents and says how many form fields there are.

- **Why:** the checks were built for body paragraphs, and the owner accepted a clear "not checked" note for a proof of concept. Only a form field around whole paragraphs is left out and counted, and one with others inside it counts once. A form field inside a paragraph is read like other text (tested). The table of contents is recognised by the mark Word gives the ones from its gallery, not by its text. One without that mark is read and checked like normal text, so its lines can get font flags (seen in a real Word file).
- **Next:** tables, the most useful part to add. Then recognise a table of contents by its field and styles.

### Headings get fewer checks

Font and spacing are not checked in headings.

- **Why:** they often have a different font or size, and the user picks one font.
- **Next:** decide which fonts headings may have, then check them.

### Only main clause numbers are checked

The app checks 1, 2, 3 at the start of main headings. It does not check numbers such as 1.1, or numbers that Word adds automatically, so a correct cross-reference to an automatic number may be reported as wrong.

- **Why:** the app reads the text, and Word does not store automatic numbers in the text. That such a cross-reference is reported as wrong is likely, but was not tested.
- **Next:** work out the automatic numbers the way Word does, then check every level.

### Some checks are not built yet

The app does not check curly or straight quotes, justification, page breaks, headings left alone at the end of a page, page numbers, margins, section breaks, the table of contents or the order of definitions.

- **Why:** the owner moved these to keep the proof of concept small.
- **Next:** quotes, justification, page breaks and headings, now that the app is live. The rest later.

### Spacing follows fixed rules

The spacing checks follow a list of rules and do not understand the sentence. They can miss a space, or suggest a wrong one after an abbreviation they do not know, such as "Capt.".

- **Why:** where a US sentence can be read both ways, such as "Schedule B. The fee", the app accepts one space or two, because a miss is safer than a wrong suggestion. "10 minutes" and "the 5th day" are not on the list, and numbers in words do not count. The step 1 plan has every case.
- **Next:** add abbreviations and units when real use shows that they are needed.

### Extra non-breaking spaces stay

The app adds non-breaking spaces but does not remove ones that are already there, such as those pasted from a web page.

- **Why:** the app cannot tell whether someone put them there on purpose.
- **Next:** a separate check that shows them and lets a person decide.

### One font for all body text

All body text is checked against the one font you choose. Text in a symbol font is left alone, and the font of Arabic, Chinese and similar text is not checked.

- **Why:** legal documents nearly always use one font. A symbol in another font would turn into a letter.
- **Next:** allow more fonts if real documents need them.

### A font fix does not change the styles

The fix is made on the text itself. New text typed in Word later can still get the old font, and automatic list numbers and bullets keep theirs.

- **Why:** one style can also cover headings and tables, so changing it would change text that nobody approved ([decision 0006](decisions/0006-set-fonts-on-the-text.md)).
- **Next:** offer to correct the style as a separate, clearly described fix.

### Some text must be corrected in Word

The app cannot change automatic cross-references, text boxes, content controls or moved text, or the font of a paragraph with tracked changes. These stay amber, with the reason.

- **Why:** Word would undo some of these changes, and others could damage the file ([decision 0004](decisions/0004-change-text-in-place.md)).
- **Next:** nothing planned. The reason tells the person what to do.

### Only part of the text can be typed over

You can type new words for defined terms, cross-references and party names, and only for the highlighted words. Correct everything else in Word.

- **Why:** the app is a checker, not an editor, and a small change is easy to check.
- **Next:** typing over placeholders is the most useful addition.

### Tracked changes are only reported

Text that was inserted, deleted, moved or reformatted with tracked changes is reported, but you accept or reject the changes in Word. Tracked changes in tables and to the page setup are not reported.

- **Why:** accepting or rejecting a change is a decision about the text, and Word already does it well. Tables are not read, and a change to the page setup is not in any text (tested). Word sometimes marks a moved sentence only at its old place, so only that place is flagged (seen in a real Word file).
- **Next:** nothing planned.

### The AI can be wrong

The three AI checks can miss a problem or report one that is not there. They do not run again on the corrected copy, so nobody checks the meaning of text you type.

- **Why:** these checks need judgement. The app drops a finding whose quote is not in the document, marks the ones the AI was not sure about, and leaves every decision to a person.
- **Next:** offer to run the AI checks again after typed changes, with the cost shown first.

### Long documents

A document can have 2,000 paragraphs, but the three AI checks run only up to 420. For a longer one the page says that it is too long for the AI checks. Long documents with many fixes also take several seconds at each step. When the app runs online, it refuses a document with so much text that the result cannot be saved, and asks you to split it.

- **Why:** a limit on AI requests keeps the cost of one document low. With the text read in blocks of 60, all three AI checks can finish at 420 paragraphs and none at 421 (tested with a fake AI). A longer document is not sent to the AI at all, so it costs nothing. The AI checks also stop starting new requests after 5 minutes, and the page then says that they took too long. DynamoDB saves at most 4 MB in one step, so the app refuses a compressed result of more than 3.5 MB instead of saving half of it ([decision 0009](decisions/0009-keep-document-text-apart.md)). This is known only after the check, so the AI checks have already been paid for. It was tested with random text and a stand-in for AWS. Normal text compresses much better.
- **Next:** raise the limit after trying real long documents, and make reading the file faster.

### The page is not the exact layout

The page shows the text, not the layout. It leaves out table contents, automatic numbers and the document's own underlines, uses another font if yours is not on this computer, and shows very pale text in the normal colour.

- **Why:** the page is for reading and deciding. An underline has another meaning here.
- **Next:** nothing planned. Word shows the exact layout.

### The Word file does not show what changed

The corrected file does not mark the app's changes as tracked changes. The change report lists them instead. A digital signature in your original is not valid in the new copy.

- **Why:** the changes were already approved in the app, and tracked changes left in a document are something the app reports ([decision 0004](decisions/0004-change-text-in-place.md)).
- **Next:** a choice at download, with or without tracked changes.

### There is no sign-in

There is one shared access code and no accounts. A name is whatever someone types, and anyone with the code and the link can open the document. Only the guided tour needs no code, and it opens nothing but its own sample document.

- **Why:** one code is quick to build and easy to hand out, and it is enough for a demo with made-up documents ([comparison](architecture/comparison.md#who-can-get-in)). On a laptop the code is off unless it is set.
- **Next:** real accounts, only if the app is used after the demo.

### Documents are kept for a day

After 24 hours nobody can open a document here, and it is deleted with its name, the quotes and your typed text. Delete document on the Review or the Preview page does this at once. Text for the AI checks goes to the AI provider, which may keep it for a limited time.

- **Why:** the owner chose 24 hours, so that fixes can be undone and the copy downloaded again. While the app runs, it deletes within about 10 minutes after the 24 hours. When it is off, it deletes at the next start, and AWS's own deletion can take days. The decisions, with the names of the people who made them, and the counts stay for 30 days, without text of the document.
- **Next:** nothing planned.

### A check can be lost

If the server stops during a check, the page says so after at most 10 minutes. Press Check again. You do not have to upload the document again.

- **Why:** the check runs in the background of the same server, without a queue, which is the simplest way for one container ([Option 2](architecture/02-ecs-fargate.md)). A normal stop waits for a running check. After a crash nobody can report the loss, so a check without a result counts as lost ten minutes after it started (both tested). AI requests that were already made are paid for again.
- **Next:** a queue that gives a lost check to another worker, if checks are lost often.

### Online, only some documents a day

When the app runs online, at most 2 documents are checked at once and 50 a day, for everyone together. The page says when you can try again, and a refused upload is not saved. Check again counts too. The tour does not.

- **Why:** the container is small, and each check costs money for the AI. Both numbers are the owner's choice and are in `config.yaml`. A day begins at midnight UTC. The checks at once are counted in memory, so during a release, when two versions run for a short time, there can be twice as many. The checks of the day are counted in the table, so a restart changes nothing. A check that fails has still used up one.
- **Next:** change the numbers after the demo has shown what is needed.

### The tour without the access code has limits

Without the access code, 10 tours can be started in an hour from one network, and 200 in a day by everyone together. A tour ends after 2 hours, or when a new version of the app starts. One tour can have 200 decisions and typed wording of 500 characters. With the code there are none of these limits.

- **Why:** everyone can reach the tour, so it must not keep the small container busy ([decision 0013](decisions/0013-tour-without-the-code.md)). The numbers are the owner's choice and are in `config.yaml`. The tours of an hour are counted in memory, so a restart forgets them.
- **Next:** change the numbers if real visitors reach them.

### The sample's AI results are saved ones

The tour's sample document shows AI results from an earlier check. The rest of it is checked for real, and your own documents always get a new check.

- **Why:** the tour costs nothing, works without an API key and is the same every time ([decision 0008](decisions/0008-tour-uses-saved-ai-answers.md)).
- **Next:** save the answers again when the prompts change.

## For people who run the app

The app has been live on AWS since 28 December 2026. The [README](../README.md#what-was-tested-on-aws) lists what was tested there. **Use made-up documents only.** The limits of the hosting, such as cost, rollback and traffic inside AWS that is not encrypted, are in [decision 0005](decisions/0005-host-on-ecs-fargate.md).

| Limit | Why | Next |
|---|---|---|
| On AWS, nobody has seen yet that a document is deleted after 24 hours, or that the limits of 2 checks at once and 50 a day refuse an upload | Only the automatic tests cover them, with a stand-in for AWS | Look in S3 and DynamoDB a day after an upload |
| The check at the start does not notice a role that may not write to the table or the bucket | It only looks for a record and a file that do not exist, so that it changes nothing | Nothing planned. Uploads on AWS work with today's roles |
| One visitor cannot be signed out alone. A new access code signs everyone out | The cookie is only signed, not kept on the server ([0010](decisions/0010-access-code-and-cookie.md)) | Real accounts, if they are ever needed |
| Wrong access codes are counted in memory, so a restart forgets them, and two containers would count apart | One container runs at a time ([0010](decisions/0010-access-code-and-cookie.md)) | Count them in the table, if there are ever more containers |
| Deleting empties the app's own files. It does not reach backups, copies made by other programs, or parts of the disk that a file has given back | The app cannot see them | Already done on AWS: the storage is encrypted, and there are no backups |
| On a computer with Langfuse keys and `capture_content` on, the AI requests with document text are also in Langfuse, and the app does not delete them there | Both are off unless someone sets them. The AWS setup has no Langfuse | Leave it off for real documents |
| No evaluation score covers the two checks on spaces, only tests with made-up text | The labels of the samples do not include them ([0003](decisions/0003-new-checks-stay-out-of-the-evaluation.md)) | Label the samples again if the checks change much |
| `check_one.py` leaves those two checks out, unless it gets both `--type` and `--font` | Without them it checks as the evaluation does | Nothing planned |
| A fix to a check may be needed in two repositories | The original stays as it was shown ([0002](decisions/0002-separate-repository-for-aws.md)) | Fix serious bugs in both. New features go only into this one |
| On a laptop, the database and files are on the local disk | Simple, and enough for one computer | Done for AWS, with DynamoDB and S3, because a container's disk is erased with it |
| A laptop has no limit on how many checks run at once or per day | One person uses it there | Nothing planned |
| A file made on purpose can still use too much memory. With 48 MB of very many tiny pieces of text, reading it took more than 1 GB, and it was not done after six minutes (tried on a busy laptop). The same size with ordinary text took about 220 MB | The unpacked size is limited to 50 MB, and the count of paragraphs does not see tiny pieces inside them. Online, only people with the access code can upload | Lower `max_unpacked_mb`, or count the pieces before the file is read |
| The paragraph limit is applied after the file is read, so a small file with very many paragraphs keeps the server busy | The limit was added to the finished reader | Count the paragraphs first |
| Headings and the file name are sent to the AI without the protection that paragraphs have, so they could hold false instructions. The effect was not tested | Found in the audit, not fixed yet | Protect them in the same way |
| For an unexpected error the server logs only its type, its place in the code and the address, not its words | The words of an error can quote the document | Nothing planned |
| On a laptop, `/health` answers "ok" without an AI key, and only a second field shows it | The app works without a key, with fewer checks. Online it does not start without one | Nothing planned |
| `/health` stays "ok" when S3, DynamoDB or the AI does not answer | A short failure elsewhere must not restart a healthy container | Nothing planned |
| The server's log does not show which page someone opened | The page address comes after the `#` ([0007](decisions/0007-page-addresses-after-the-hash.md)) | Nothing planned |
| The page does not show undone decisions. The API has the full history | The report shows what counts now | A history page, if someone asks |
| A pull request from somebody else's copy of the repository shows no `terraform plan` | It gets no access to AWS | Nothing planned |
