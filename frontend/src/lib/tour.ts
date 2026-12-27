import type { Page } from './address'

/** An open item: any that the app can fix, or one of this check. */
export type Wanted = 'fix' | 'defined_terms'

export type Step = {
  page: 'upload' | 'review' | 'download' | 'report'
  target: string // the data-tour name of the part it is about, or "marks" for a blue and a red mark
  select?: Wanted // the item that the Review page shows for it
  title: string
  text: string // at most two sentences: what it does, and why it matters
}

export const STEPS: Step[] = [
  { page: 'upload', target: 'purpose', title: 'Check before it goes out',
    text: 'This app finds style and consistency problems in a Word document and helps you correct them. Small mistakes are easy to miss when you check by hand.' },
  { page: 'upload', target: 'choices', title: 'Two choices, and your name',
    text: 'The document type sets the spacing rules and the font is what the text is checked against, here US and Arial 10. Enter your name above them to try the buttons, because it is saved with each decision.' },
  { page: 'review', target: 'checklist', title: 'What was checked',
    text: 'Each line is one check, with the number of items left to decide. Choose a line to go to its first open item, so that nothing is forgotten.' },
  { page: 'review', target: 'marks', title: 'Blue and red',
    text: 'Blue is something the app can fix, with a blue line for a wrong font or size. Red needs your judgement, so spend your time there.' },
  { page: 'review', target: 'buttons', select: 'fix', title: 'Decide one at a time',
    text: 'Accept makes the change, Reject keeps the text, and Undo takes a decision back. Previous and Next go through every item, and nothing changes without your yes.' },
  { page: 'review', target: 'red-buttons', select: 'defined_terms', title: 'Red items are yours',
    text: 'This Defined terms item is selected for you, but not decided. Type other words with Change text, or press Correct in Word or Not a problem, because only you know what is meant.' },
  { page: 'review', target: 'all-fixes', title: 'Many fixes at once',
    text: 'Accept all fixes asks first and leaves the red items alone. Undo everything takes decisions back, so you can try it safely.' },
  { page: 'download', target: 'safety', title: 'The new copy is checked',
    text: 'Three safety checks compare the new copy with your original and run the rule checks again. They catch a change that nobody approved.' },
  { page: 'download', target: 'result', title: 'Ready, Draft or Blocked',
    text: 'Ready means that everything is decided, Draft that something is open or was not checked, and Blocked that a safety check failed and there is no download. You cannot see Blocked in this sample, because nothing in it fails.' },
  { page: 'download', target: 'download', title: 'Your copy and its report',
    text: 'You download a new Word file, and your original is never changed. Change report opens a list of every decision, to keep with the file.' },
  { page: 'report', target: 'decisions', title: 'Who decided what',
    text: 'The report shows the text before and after, with the person and the time. Print it or save it as a PDF, for when someone asks what was changed.' },
  { page: 'report', target: 'not-checked', title: 'What the app does not do',
    text: 'Tables, headers, footers and footnotes are not checked, so read those yourself. The Help page lists every other limit.' },
]

/** The step to show on a page: the one the tour is at, or the first one of this page. -1: none. */
export function stepOn(at: number, page: Page['name']): number {
  return STEPS[at].page === page ? at : STEPS.findIndex((step) => step.page === page)
}
