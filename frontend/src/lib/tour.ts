import type { DocumentType, FontChoice, ReviewFinding } from '../types/api'
import type { Page } from './address'
import { read, remove, write } from './storage'

/** What a step says when these things are in the highlighted part. */
export type Words = {
  text: string // at most two sentences: what it does, and why it matters
  buttons?: string[] // all of these are there
  without?: string[] // and none of these
  marks?: string[] // exactly these marks in the text
  says?: RegExp
}

export type Wanted = 'fix' | 'flag'
/** What the Review page shows: all checks, or the check with an item of this kind. */
export type Shown = 'checks' | Wanted

export type Step = {
  page: 'upload' | 'review' | 'download' | 'report'
  targets: string[] // data-tour names: all that are there are highlighted. "marks": a blue and a red mark
  or?: string // highlighted when none of them is there
  select?: Shown // on the Review page
  title: string
  words: Words[] // the first that fits. The usual one comes first, and is also there while the page loads
  note?: string
  points?: string[]
  plain?: { term: string; text: string }[] // difficult words that are first seen here
  questions?: { question: string; answer: string }[] // each fact is in the code, or measured (docs/plans/tour-chapters.md)
}

/** What can be read in the highlighted parts now. */
export type Seen = { buttons: string[]; marks: string[]; text: string }

/** One for each page. The first step, the welcome, and the last one, the recap, are in none. */
export const CHAPTERS: { page: Step['page']; name: string; about: string }[] = [
  { page: 'upload', name: 'Upload', about: 'your choices and your file' },
  { page: 'review', name: 'Review', about: 'decide on each problem' },
  { page: 'download', name: 'Download', about: 'get your new copy' },
  { page: 'report', name: 'Change report', about: 'see who decided what' },
]

export const STEPS: Step[] = [
  { page: 'upload', targets: ['purpose'], title: 'Welcome', words: [
    { text: 'You upload a Word document, the app marks what looks wrong, and you decide what changes. Press Next to see everything, or go to a chapter.' },
  ] },
  { page: 'upload', targets: ['purpose'], title: 'Check before it goes out', words: [
    { text: 'This app finds style and consistency problems in a Word document and helps you correct them. Small mistakes are easy to miss when you check by hand.' },
  ] },
  { page: 'upload', targets: ['choices'], title: 'Two choices', words: [
    { text: 'The document type sets the spacing rules, and the font is what the text is checked against. The sample is checked as US with Arial 10.' },
  ] },
  { page: 'upload', targets: ['file'], title: 'Your own document', words: [
    { text: 'After the tour, choose your file here. The sample needs none.' },
  ], note: 'This is a proof of concept, so please use only made-up documents.', questions: [
    { question: 'Which files can I use?', answer: 'Word files that end in .docx, with at most 10 MB and 2,000 paragraphs. The three AI checks run up to 420 paragraphs.' },
    { question: 'How long does a check take?', answer: 'In our tests, 20 paragraphs took about 6 seconds and 400 took about 17. After 5 minutes the app asks the AI nothing more and shows what it has.' },
    { question: 'Where does my text go?', answer: 'Text for the three AI checks goes to the AI provider, which may keep it for a limited time.' },
  ] },
  { page: 'review', targets: ['checklist'], title: 'What was checked', words: [
    { says: / left/, text: 'Each line is one check, with the number of items left to decide. Choose a line to go to its first open item, so that nothing is forgotten.' },
    { text: 'Each line is one check, and Done means that nothing is left to decide. Choose a line to see its first item again.' },
  ], plain: [
    { term: 'Non-breaking space', text: 'a space that keeps two words on the same line, such as "3 May".' },
    { term: 'Cross-reference', text: 'words that point to another part of the document, such as "section 8".' },
  ] },
  { page: 'review', targets: ['marks'], title: 'Blue and red', words: [
    { marks: ['fix', 'flag'], text: 'Blue is something the app can fix, with a blue line for a wrong font or size. Red needs your judgement, so spend your time there.' },
    { marks: ['flag'], text: 'Red needs your judgement, so spend your time there. The highlights that the app could fix were blue, and they are all decided.' },
    { marks: ['fix'], text: 'Blue is something the app can fix, with a blue line for a wrong font or size. The items that need your judgement were red, and they are all decided.' },
    { marks: ['done'], text: 'Every highlight in the text is decided, so none is blue or red any more. A line under the words shows what you decided, and you can still choose it.' },
  ] },
  { page: 'review', targets: ['last-decision', 'buttons'], select: 'fix', title: 'Decide one at a time', words: [
    { buttons: ['Accept'], without: ['Undo'], text: 'Press Accept to try it. An Undo then appears, so you can always go back.' },
    { buttons: ['Undo', 'Accept'], text: 'Undo takes your last decision back, so you can always change your mind. Accept and Reject are now for the next item.' },
    { buttons: ['Undo', 'Not a problem'], text: 'Undo takes your last decision back, so you can always change your mind. The item below it is red, and the next step is about those.' },
    { buttons: ['Undo'], without: ['Reject'], text: 'This item is already decided. Press Undo to take that back and decide again.' },
    { buttons: ['Not a problem'], text: 'This item is red, and the next step is about those. Previous and Next go through every item, so that nothing is forgotten.' },
    { text: 'These buttons belong to the selected item. Previous and Next go through every item, so that nothing is forgotten.' },
  ] },
  { page: 'review', targets: ['red-buttons'], or: 'last-red-decision', select: 'flag', title: 'Red items are yours', words: [
    { buttons: ['Change text', 'Correct in Word', 'Not a problem'], text: 'This red item is selected for you, but not decided. Type other words with Change text, or press Correct in Word or Not a problem, because only you know what is meant.' },
    { buttons: ['Correct in Word', 'Not a problem'], text: 'This red item is selected for you, but not decided. Press Correct in Word or Not a problem, because only you know what is meant.' },
    { buttons: ['Undo'], text: 'This red item is already decided. Press Undo to take that back and decide again.' },
  ], plain: [
    { term: 'Defined term', text: 'a word to which the document gives one fixed meaning, such as "Client".' },
  ] },
  { page: 'review', targets: ['all-fixes'], title: 'Many fixes at once', words: [
    { buttons: ['Accept all fixes'], without: ['Undo everything'], text: 'Accept all fixes asks first and leaves the red items alone. After that, Undo everything takes them all back.' },
    { buttons: ['Accept all fixes', 'Undo everything'], text: 'Accept all fixes asks first and leaves the red items alone. Undo everything asks too, and takes all your decisions back.' },
    { buttons: ['Undo everything'], text: 'There is no fix left to accept. Undo everything asks first, and then takes all your decisions back.' },
    { buttons: ['Cancel'], text: 'Untick a check to leave it out, then confirm with the blue button. Cancel closes this without a change.' },
  ] },
  { page: 'download', targets: ['safety'], title: 'The new copy is checked', words: [
    { text: 'Three safety checks compare the new copy with your original and run the rule checks again. They catch a change that nobody approved.' },
  ] },
  { page: 'download', targets: ['result'], title: 'Ready, Draft or Blocked', words: [
    { text: 'Ready means that everything is decided, Draft that something is open or was not checked, and Blocked that a safety check failed and there is no download. You cannot see Blocked in this sample, because nothing in it fails.' },
  ] },
  { page: 'download', targets: ['download'], title: 'Your copy and its report', words: [
    { text: 'You download a new Word file, and your original is never changed. Change report opens a list of every decision, to keep with the file.' },
  ], questions: [
    { question: 'When is my document deleted?', answer: 'About 24 hours after the upload, or at once with Delete now at the bottom of this page.' },
  ] },
  { page: 'report', targets: ['decisions'], title: 'Who decided what', words: [
    { says: /No decisions have been made/, text: 'Your decisions are listed here, with the person and the time, and you have made none yet. You can print the report or save it as a PDF, for when someone asks what was changed.' },
    { text: 'This list shows the text before and after, with the person and the time. You can print the report or save it as a PDF, for when someone asks what was changed.' },
  ] },
  { page: 'report', targets: ['not-checked'], title: 'What the app does not do', words: [
    { text: 'Tables, headers, footers and footnotes are not checked, so read those yourself. The Help page lists every other limit.' },
  ] },
  { page: 'report', targets: ['summary'], title: 'In short', words: [{ text: '' }], points: [
    'The app marks the problems, and you decide on each one.',
    'You get a new Word file, and your original is never changed.',
    'Some parts are not checked, such as tables and footnotes, so read those yourself.',
  ] },
]

/** The chapter that a step is in, from 0. */
export function chapterOf(at: number): number | undefined {
  if (at === 0 || at === STEPS.length - 1) return undefined
  return CHAPTERS.findIndex(({ page }) => page === STEPS[at].page)
}

export const firstStepOf = (chapter: number): number => STEPS.findIndex((_step, at) => chapterOf(at) === chapter)

/** The words that are true for what is on the screen. */
export function wordsFor({ words }: Step, seen: Seen): string {
  const fits = ({ buttons = [], without = [], marks, says }: Words) =>
    buttons.every((name) => seen.buttons.includes(name)) && !without.some((name) => seen.buttons.includes(name))
    && (!marks || marks.join() === seen.marks.join()) && (!says || says.test(seen.text))
  return (words.find(fits) ?? words[0]).text
}

/** The step to show on a page: the one the tour is at, or the first one of this page. -1: none. */
export function stepOn(at: number, page: Page['name']): number {
  return STEPS[at].page === page ? at : STEPS.findIndex((step) => step.page === page)
}

/** The item for a step: an open one, or else a decided one, which has an Undo. For red items one of
 * Defined terms comes first. An item that is as good and selected already stays. */
export function wantedItem(findings: ReviewFinding[], wanted: Wanted, selectedId: number | undefined): ReviewFinding | undefined {
  const rank = ({ decision, skill }: ReviewFinding) =>
    (decision ? 2 : 0) + (wanted === 'flag' && skill !== 'defined_terms' ? 1 : 0)
  const those = findings.filter(({ kind }) => kind === wanted)
  const best = those.toSorted((one, other) => rank(one) - rank(other))[0]
  return those.find((finding) => finding.id === selectedId && rank(finding) === rank(best)) ?? best
}

// --- The Upload page during the tour ---

export type Chosen = { documentType?: DocumentType; font?: FontChoice }
export const SAMPLE_CHOSEN: Chosen = { documentType: 'us', font: 'arial_10' }

// --- The place in the tour, for a refresh ---

/** chosen: what the user had chosen on the Upload page before the tour. */
export type Tour = { runId: string; at: number; chosen: Chosen }

const KEY = 'docqa.tour'

/** For this browser tab only. */
export function keepTour(tour: Tour | undefined): void {
  if (tour) write('sessionStorage', KEY, JSON.stringify(tour))
  else remove('sessionStorage', KEY)
}

export function keptTour(): Tour | undefined {
  let kept: Partial<Tour> | null
  try {
    kept = JSON.parse(read('sessionStorage', KEY) ?? 'null')
  } catch (error) {
    if (error instanceof SyntaxError) return undefined // not written by this app
    throw error
  }
  const { runId, at, chosen } = kept ?? {}
  if (typeof runId !== 'string' || typeof at !== 'number' || !STEPS[at]) return undefined
  return { runId, at, chosen: chosen ?? {} }
}
