# 0004: The corrected file changes text in place

Status: Accepted
Date: 2026-12-26

## Why this came up

The app now corrects Word documents. A fix can cross text with different formatting, a link or a tracked change, and none of that may get lost. The user must also be able to undo any fix, in any order, and trust that nothing else changed.

## What we chose

- **Only characters change.** A fix changes the characters inside text elements that are already in the file. It never adds, removes or rebuilds formatting, links or tracked changes. Of all the parts in the `.docx`, only `word/document.xml` is written again.
- **Always from the original.** The app saves the original file and the list of decisions. It builds the corrected file from those two each time, so an undo only leaves a decision out.
- **Checked before the download.** Everything except the accepted changes is compared with the original. If anything else differs, there is no download.

## Other options

- **Write each paragraph again with python-docx.** Less code, but it loses formatting inside the paragraph.
- **Edit the last corrected copy.** Quicker, but every undo would need an exact reverse edit, and one mistake would stay in the file.
- **Add the fixes as tracked changes.** The user could then review them in Word, but they already did that in the app, and check 11 reports tracked changes as a problem.

## What it costs us

- **Some text cannot be corrected:** text that Word fills in itself, such as automatic cross-references, and text in text boxes, content controls and moved text. The app says so, and the person corrects it in Word.
- A corrected file does not show what was changed. The history in the app does.
- The file is built and checked again for every result and download. That took 4.6 seconds for 400 paragraphs with 2,800 fixes.
- A digital signature in the original is not valid in the corrected copy.
