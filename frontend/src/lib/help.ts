/**
 * The fixed text of the Help page. The checks, the known limits and the size limits come from the API,
 * because tests there compare them with the checklist and with docs/known-limits.md.
 */

export type Entry = { term: string; text: string }

export const JOURNEY: Entry[] = [
  { term: 'Upload', text: 'Give your name, choose the document type and the font, and choose a Word document.' },
  { term: 'Review', text: 'See the text with every problem marked, and decide on each one. This page is saved as you go, and its address opens the same document again until it is deleted.' },
  { term: 'Download', text: 'Get a new Word file with the changes you approved. It is checked again first.' },
  { term: 'Change report', text: 'See every decision with the person and the time, and print it or save it as a PDF.' },
  { term: 'Take the tour', text: 'It shows all of this with a sample document, and you can try every button. It has four chapters, and you can go to any of them from the card. You need no name: without one, the sample is reviewed as Tour guest. While the tour is on the Upload page it shows US and Arial 10, and your own choices come back when it ends. After a refresh it goes on at the same step.' },
  { term: 'Leaving the tour', text: 'The X or the Escape key closes it, and you stay on the same page. Home closes it too, and goes to the Upload page. The left and right arrow keys go back and forward.' },
]

/** Every action, and what it does to the Word file. */
export const ACTIONS: { title: string; entries: Entry[] }[] = [
  { title: 'Before the check', entries: [
    { term: 'Access code', text: 'One code for everyone who may use the app. The page asks for it only when it is needed, and then you are in for 12 hours in this browser. The page does not keep the code.' },
    { term: 'Continue', text: 'It sends the access code on a page that you opened directly, or that was open when the 12 hours ended. The page then opens at the same address. Saved decisions are still there.' },
    { term: 'Your name', text: 'It is saved with every decision and shown in the change report. It is remembered in this browser. It is not written in the Word file. Your own documents always need it.' },
    { term: 'Document type', text: 'It sets the spaces after a sentence: two for a US document, one for a European, financial or marketing document.' },
    { term: 'Body font', text: 'Body text in any other font or size is reported.' },
    { term: 'Check document', text: 'It uploads the document and opens its Review page, which waits for the check. Your original file is never changed.' },
    { term: 'Copy link', text: 'It copies the address of the Review page while the document is being checked. Anyone who has it can open the document until it is deleted.' },
    { term: 'Check again', text: 'It is there only when a check stopped before it was finished. The document is checked again with the same choices, without an upload.' },
    { term: 'Save name', text: 'It is shown on the Review page when someone opens a link without having given a name. The decision buttons appear after that.' },
  ] },
  { title: 'Choosing an item', entries: [
    { term: 'A line of the checklist', text: 'It opens the first item of that check that still needs a decision. Nothing in the file changes.' },
    { term: 'A mark in the text', text: 'Choose a highlight, an underlined place or a blue line to see what it is about.' },
    { term: 'Previous and Next', text: 'They go through all items, also the ones you have decided.' },
  ] },
  { title: 'Deciding on one item', entries: [
    { term: 'Accept', text: 'The new file gets the change. A fix for spaces changes only spaces. A font fix changes only the font and size of the wrong text in that paragraph. Then the next open item is shown.' },
    { term: 'Reject', text: 'The text stays as it is in your original.' },
    { term: 'Change text', text: 'For the three AI checks. Type other words and press Change text. The app sets the right spaces and shows what the document will say.' },
    { term: 'Confirm', text: 'The new file gets the words you typed, in the look of the words they replace. Nothing is saved before you press it.' },
    { term: 'Correct in Word', text: 'It is a real problem and you will correct it yourself. The file does not change, and the item is listed on the Download page.' },
    { term: 'Not a problem', text: 'The text is right as it is. The file does not change.' },
    { term: 'Undo', text: 'It takes back one decision, in any order, and leaves the others. It is in the item and beside the last decision, which stays in view above the item. A file you have already downloaded does not change.' },
  ] },
  { title: 'Deciding on many items', entries: [
    { term: 'Accept all fixes', text: 'It shows how many fixes each check has. Untick a check to leave its fixes out, then confirm. Red items are never included. Cancel or the Escape key closes it without a change.' },
    { term: 'Undo everything', text: 'It asks in the same way, and takes back every decision of the checks you leave ticked. Then the new file has none of those changes.' },
  ] },
  { title: 'Finishing', entries: [
    { term: 'Go to download', text: 'It opens the Download page. You can come back with Back to review.' },
    { term: 'Download Word file or Download draft', text: 'It saves a new file with “(corrected)” in its name. It says draft while something is open.' },
    { term: 'Undo this fix and check again', text: 'It is there only when a safety check failed because of one of your changes.' },
    { term: 'Change report', text: 'It lists what was changed, what is still open and what was not checked. The report is not saved. It is made again each time, so it is gone when the document is deleted.' },
    { term: 'Print or save as PDF', text: 'It opens the print window of your browser. Save the report before the document is deleted if you want to keep it.' },
    { term: 'Delete now', text: 'At the bottom of the Download page. It asks first. Files that you have downloaded stay on your computer.' },
    { term: 'Yes, delete it and Keep it', text: 'Yes deletes the document, its name, the quotes and the text you typed. This cannot be undone. Keep it or the Escape key closes the question without a change.' },
    { term: 'Check another document', text: 'It is there after a document has been deleted, and goes to the Upload page.' },
    { term: 'Home', text: 'The button with the house, at the top left of every page except the Upload page. It goes to the Upload page, where you can check another document. Your decisions are saved. Use the address of the Review page to open this document again, until it is deleted.' },
  ] },
  { title: 'How a decision is written', entries: [
    { term: 'Accepted and Rejected', text: 'You pressed Accept or Reject.' },
    { term: 'Changed to, or Text changed', text: 'You typed other words.' },
    { term: 'To correct in Word', text: 'You pressed Correct in Word.' },
    { term: 'Not a problem', text: 'You pressed Not a problem.' },
    { term: 'Not changed', text: 'In the change report: the text is still what your original says.' },
  ] },
]

export const RESULTS_HELP = {
  ready: 'Every item has a decision, every check ran and all three safety checks passed. Items to correct in Word are listed beside it.',
  draft: 'The safety checks passed, but an item still needs a decision or a check did not run. You can download it, and the page lists what is left.',
  blocked: 'A safety check failed, so there is no download. The page shows what went wrong and, when one of your changes caused it, a button to undo that change. This is rare.',
}

export const SAFETY_HELP = {
  same_words: 'The text is the same as in your original, except for the changes you approved.',
  same_document: 'The new file opens, has the same paragraphs and tables, and keeps bold, links and all other formatting. Only the fonts you approved are different.',
  checklist_again: 'The checks that do not use AI run on the new copy. Every accepted fix must have worked, and there must be no new problem.',
}

/** What the page can say, and what to do. The words are the first ones of the message. */
export const MESSAGES: { title: string; entries: Entry[] }[] = [
  { title: 'About the access code', entries: [
    { term: 'Enter the access code first.', text: 'This browser has not sent the code yet, or the 12 hours are over. Type it in the field Access code.' },
    { term: 'Enter the access code.', text: 'The field is empty.' },
    { term: 'This access code is not right.', text: 'Type it again. If it was changed, ask the person who gave it to you for the new one.' },
    { term: 'Too many wrong codes.', text: 'There were ten wrong tries from your address in 10 minutes. Wait 10 minutes. Until then the right code is refused too.' },
    { term: 'This app is not set up correctly.', text: 'Nobody can get in at the moment. Tell the person who runs the app.' },
  ] },
  { title: 'When you upload, and during the check', entries: [
    { term: 'Choose a Word document to upload.', text: 'No file has been chosen yet.' },
    { term: 'Enter your name.', text: 'The field for your name is empty. If a choice is missing, your browser says so in its own words.' },
    { term: 'Choose a type and font to see the difference', text: 'The example beside the form follows your choices. It is made up and is not your document.' },
    { term: 'Only .docx files are accepted', text: 'Open the file in Word and save it as a Word document (.docx).' },
    { term: 'File is … MB; the limit is … MB.', text: 'Make the file smaller, for example by compressing its pictures in Word.' },
    { term: 'This file unpacks to more than … MB, which is the limit.', text: 'A Word file is packed, so it can be small and still hold very much. Take out large pictures, or split the document and check each part.' },
    { term: 'Too many documents are being checked.', text: 'Only a few documents can be checked at the same time. Nothing was saved. Wait a minute and press the button again.' },
    { term: 'All … checks for today have been used.', text: 'There is a limit for each day, for everyone together. A new day begins at midnight UTC, which is 1:00 in the UK in summer. Nothing of your document was saved. You can still take the tour, and open the documents that are already checked.' },
    { term: 'Document has … paragraphs; the limit is …', text: 'Split the document and check each part.' },
    { term: 'This document has too much text for this app.', text: 'The result is too large to save. Split the document and check each part.' },
    { term: 'This is not a valid .docx file.', text: 'The file has the right ending but is something else. Save it again from Word.' },
    { term: 'The .docx file could not be read.', text: 'The file may be damaged. Open it in Word, save it under a new name and try again.' },
    { term: 'Uploading your document… Keep this page open.', text: 'The file is being sent. The Review page opens as soon as it has arrived.' },
    { term: 'Checking your document', text: 'The check is running, and the document opens by itself when it is ready. The moving bar does not say how far it is. You can close the page. Keep its link, and open it later to come back.' },
    { term: 'The check stopped before it was finished.', text: 'The server stopped or something went wrong. Press Check again. You do not have to upload the document again.' },
    { term: 'This document is still being checked.', text: 'Open its Review page, which waits until the check has finished.' },
  ] },
  { title: 'When something does not answer', entries: [
    { term: 'Trying to reach the server again…', text: 'There has been no answer for a few seconds. The page keeps asking for a minute, so you can wait.' },
    { term: 'The server did not answer.', text: 'The app is not running or cannot be reached. Try again. While a document is being opened, the button Try again goes on waiting for it. Your saved decisions are safe.' },
    { term: 'This is taking too long.', text: 'The page has stopped waiting. Try again later.' },
    { term: 'Something went wrong on the server.', text: 'Try again. If it stays, tell the person who runs the app what you did.' },
    { term: 'Run not found.', text: 'The address is wrong, or the document was uploaded more than 30 days ago. Upload it again.' },
    { term: 'This document cannot be reviewed', text: 'The file was refused, or was checked with an older version of the app. Upload it again.' },
    { term: 'The request could not be read, or a value is missing or not valid', text: 'Refresh the page and try again.' },
    { term: 'The link could not be copied.', text: 'Your browser does not allow it. Copy the address at the top of the browser instead.' },
    { term: 'Opening your document…, Making the new copy…, Making the report…, Saving…', text: 'Wait a moment. The buttons are off until it is done.' },
  ] },
  { title: 'When a decision is not saved', entries: [
    { term: 'Someone else changed this document at the same moment.', text: 'The page now shows the newest decisions. Look at the item and try again.' },
    { term: 'This has already been decided.', text: 'Undo the decision first, then make another one.' },
    { term: 'There is no decision to undo.', text: 'Someone has already undone it.' },
    { term: 'Another accepted change covers the same text.', text: 'Undo that change first. On the item it says: You accepted another change to the same text.' },
    { term: 'This action is not possible, or This finding is not part of this document', text: 'Refresh the page and look at the item again.' },
    { term: 'This is about: … Nothing was saved.', text: 'One fix stopped Accept all fixes. Untick the check it names, or reject that fix, and try again.' },
  ] },
  { title: 'When you type other words', entries: [
    { term: 'The new text cannot be empty.', text: 'Type at least one word. To delete text, use Word.' },
    { term: 'The new text can have at most 500 characters.', text: 'Make longer changes in Word.' },
    { term: 'The new text must be one line of ordinary text.', text: 'Leave out line breaks, tabs and special characters.' },
    { term: 'This is the same text as before.', text: 'If the text is right, press Not a problem.' },
    { term: 'This text contains a placeholder', text: 'Type the real value instead of words such as TBC or [INSERT DATE].' },
    { term: 'With this text, a space outside the highlighted words would be wrong.', text: 'The app may change only the highlighted words. Correct this one in Word.' },
    { term: 'This would remove all the text of a link.', text: 'Correct this one in Word.' },
  ] },
  { title: 'About an item', entries: [
    { term: 'We can fix this', text: 'The item is blue. You can accept or reject the fix.' },
    { term: 'You decide', text: 'The item is red. The app has no safe fix for it.' },
    { term: 'Found by AI, so please check it.', text: 'The AI can be wrong. When it says that the AI was not sure, look twice.' },
    { term: 'Other paragraphs have the same problem.', text: 'The same wrong font is in more places. Accept all fixes can correct them together.' },
    { term: 'This text has no real font name', text: 'It was probably pasted from a web page. The app can still set the font you chose.' },
    { term: 'The exact words were not found, so the whole paragraph is highlighted.', text: 'Read the whole paragraph to find the place.' },
    { term: 'These words are not in the text in one piece, or appear more than once in the paragraph', text: 'The app cannot be sure of the place, so it does not let you type there. Correct it in Word.' },
    { term: 'This paragraph has tracked changes.', text: 'Accept or reject the tracked changes in Word, then set the font there.' },
    { term: 'Word fills in this text itself', text: 'It is an automatic text, such as a cross-reference. Correct it in Word, or Word would undo the change.' },
    { term: 'This text is in a text box, in a content control, or in a part that the app cannot change', text: 'Correct it in Word. The same goes for text that was moved with tracked changes.' },
    { term: 'This text contains a tab or line break, or a special hyphen.', text: 'The app cannot change it safely. Correct it in Word.' },
    { term: 'The app has no exact correction, the text is no longer where it was found, or the change is not what was expected', text: 'The app tried the fix on a copy and it was not safe, so it is not offered. This is very rare. Correct it in Word.' },
  ] },
  { title: 'About the whole document', entries: [
    { term: 'No problems found', text: 'The checks that ran found nothing. Read what was not checked as well.' },
    { term: 'Some checks did not run', text: 'There may be more problems. The checklist names the checks and the reason, and the result stays Draft.' },
    { term: 'The AI checks were not checked, because …', text: 'The AI service is not connected, did not answer, did not accept the key or gave an answer that could not be used, or the document needs more AI requests than the limit allows. The other checks still ran.' },
    { term: '… because the document is too long for the AI checks.', text: 'The other checks still ran. To get the AI checks too, split the document and check each part. What is not checked, on this page, says how long a document can be for them.' },
    { term: '… because the AI checks took too long.', text: 'The AI service was slow, so the app stopped waiting. The other checks still ran. Upload the document again later.' },
    { term: 'Blue fixes are left in the document', text: 'So many fixes still need a decision.' },
    { term: 'Every blue fix has a decision.', text: 'Only red items are left.' },
    { term: 'The blue fixes that are left overlap a change you accepted.', text: 'Reject them, or undo the change that they overlap.' },
    { term: 'Everything is decided.', text: 'Go to download.' },
    { term: 'The font of … paragraphs could not be read.', text: 'The document does not say which font they have. Check them in Word.' },
    { term: 'The table of contents was not checked.', text: 'The app does not read an automatic table of contents. Update it in Word and check it there.' },
    { term: '… form fields were not checked.', text: 'The document has form fields that the app does not read. Check them in Word.' },
    { term: 'Table: not checked', text: 'The document has a table here. Check it yourself.' },
    { term: 'Part of the document: not shown', text: 'The app cannot read this part, for example a content control. Check it in Word.' },
    { term: 'This view shows the text, not the exact page layout.', text: 'Open the file in Word to see the pages.' },
    { term: 'This is the sample document.', text: 'It is the document of the tour, with saved AI results. Your own documents never use them.' },
    { term: 'Tour closed. Carry on here, or go to Home.', text: 'You closed the tour early. The sample stays open and works as before. On the Upload page it only says that the tour is closed. The message goes away at your next click.' },
  ] },
  { title: 'When the download is blocked', entries: [
    { term: 'The file could not be built, or the corrected file does not open', text: 'Undo the last changes one by one and look at the Download page again.' },
    { term: 'This fix changed more than spaces, or the text is not what the accepted changes give', text: 'Undo the fix that is shown and check again. The page shows the original and the new text.' },
    { term: 'The formatting of this paragraph, a table or another part of the file has changed', text: 'Undo the fix that is shown and check again.' },
    { term: 'The number of paragraphs or tables has changed.', text: 'Undo the last changes one by one and look at the Download page again.' },
    { term: 'The fix is still needed, or there is a new problem', text: 'The fix did not work, or caused something else. Undo it and correct the text in Word.' },
    { term: 'No accepted change explains this.', text: 'The app cannot name the cause. Tell the person who runs the app, and correct your original in Word.' },
  ] },
  { title: 'When a document is deleted', entries: [
    { term: 'This document has been deleted.', text: 'It was uploaded more than 24 hours ago, or someone chose Delete now. Upload it again to check it again.' },
    { term: 'Delete the document and all its results?', text: 'Choose Yes, delete it only when you have downloaded what you need.' },
    { term: 'Deleting…', text: 'Wait a moment. The buttons are off until it is done.' },
    { term: 'Deleted. Your document and any text taken from it are gone from this app.', text: 'There is nothing more to do. The AI provider may keep the text it was sent for a limited time.' },
    { term: 'Nobody can open this document any more.', text: 'A part of it could not be deleted yet. The app tries again about every ten minutes, so you can close the page.' },
  ] },
  { title: 'In the change report', entries: [
    { term: 'No decisions have been made.', text: 'Nothing has been accepted, rejected or marked yet, so the new file says what your original says.' },
    { term: 'Nothing is open.', text: 'Every item has a decision.' },
    { term: 'Times are in …', text: 'The report uses the time zone of the computer that makes it.' },
  ] },
]
