# 0006: A font fix is set on the text, not in the styles

Status: Accepted
Date: 2026-12-26

## Why this came up

The app can now correct text in the wrong font or size. In Word, a font can come from formatting by hand, a character style, the paragraph style or the document defaults. We had to choose where the correction goes.

## What we chose

- **On the text itself.** A fix sets the font and size on the wrong pieces of text in one paragraph. That wins over every style, so it works whatever the cause is.
- **One exception to [0004](0004-change-text-in-place.md).** That note says a fix changes only characters. A font fix also changes the font name and size, on exactly the pieces of text that were accepted. The safety checks still compare everything else with the original, such as bold, links and other text.
- **All or nothing for a paragraph.** If any of the wrong text cannot be changed, the whole paragraph stays a flag with the reason. A paragraph is never half corrected.

## Other options

- **Change the style.** Cleaner in Word, but one style can cover headings and tables, which the app does not check. Accepting one paragraph would change others, and undoing one paragraph would not be possible.
- **Clear the formatting done by hand.** It only helps when the style is right, and in many documents it is not.

## What it costs us

- **The styles stay wrong.** New text typed in Word later can still get the old font.
- **Automatic list numbers and bullets keep their old font.** Word does not take it from the text.
- **Some paragraphs stay a flag:** those with tracked changes, and those with wrong text in an automatic cross-reference, a text box or a content control.
