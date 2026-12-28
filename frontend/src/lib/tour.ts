import type { DocumentType, FontChoice, ReviewFinding } from '../types/api'
import type { Page } from './address'
import { read, remove, write } from './storage'

/** What a step says when these things are in the highlighted part. */
export type Words = {
  text: string // at most two sentences: what it does, and why it matters
  buttons?: string[] // all of these are there
  without?: string[] // and none of these
  marks?: string[] // exactly these marks
  says?: RegExp
}

export type Wanted = 'fix' | 'flag'
/** What the Review page shows: all checks, or the check with a finding of this kind. */
export type Shown = 'checks' | Wanted

export type Step = {
  page: 'upload' | 'review' | 'download' | 'report'
  targets: string[] // data-tour names: all that are there are highlighted. "marks": a green and an amber mark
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
  { page: 'download', name: 'Preview', about: 'read and get your new copy' },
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
  { page: 'review', targets: ['checklist'], select: 'checks', title: 'What was checked', words: [
    { says: /\d (fix|fixes) left|\d needs? you/, text: 'Each card is one check, with what is left to decide. Open a check to see its findings in your document, so that nothing is forgotten.' },
    { text: 'Each card is one check, and Done means that nothing is left to decide. Open a check to see its findings in your document again.' },
  ], plain: [
    { term: 'Non-breaking space', text: 'a space that keeps two words on the same line, such as "3 May".' },
    { term: 'Cross-reference', text: 'words that point to another part of the document, such as "section 8".' },
  ] },
  { page: 'review', targets: ['marks'], select: 'checks', title: 'Green and amber', words: [
    { marks: ['fix', 'flag'], text: 'Green is something the app can fix, and amber needs your judgement, so spend your time there. The same colours mark the words when you open a check.' },
    { marks: ['flag'], text: 'Amber needs your judgement, so spend your time there. What the app could fix was green, and it is all decided.' },
    { marks: ['fix'], text: 'Green is something the app can fix, and the same colour marks the words when you open a check. What needed your judgement was amber, and it is all decided.' },
    { marks: ['done'], text: 'Everything is decided, so no check is green or amber any more. You can still open a check to read your decisions or to undo one.' },
  ] },
  { page: 'review', targets: ['all-fixes'], select: 'checks', title: 'Many fixes at once', words: [
    { buttons: ['Apply all rule fixes'], text: 'Apply all rule fixes asks first, and leaves the AI findings and everything in amber to you. After that, Undo all decisions at the bottom of the page takes them all back.' },
    { buttons: ['Apply the rule fix'], text: 'One rule fix is left, and Apply the rule fix asks first. After that, Undo all decisions at the bottom of the page takes all your decisions back.' },
    { says: /overlap/, text: 'The rule fixes that are left overlap a change you approved, so decide on them one at a time. Undo all decisions at the bottom of the page takes all your decisions back.' },
    { without: ['Apply all rule fixes', 'Apply the rule fix'], text: 'There is no rule fix left to apply. Undo all decisions at the bottom of the page asks first, and then takes all your decisions back.' },
  ] },
  { page: 'review', targets: ['last-decision', 'buttons'], select: 'fix', title: 'Decide one at a time', words: [
    { buttons: ['Apply fix'], without: ['Undo'], text: 'Press Apply fix to try it. An Undo then appears, so you can always go back.' },
    { buttons: ['Undo', 'Apply fix'], text: 'Undo takes your last decision back, so you can always change your mind. Apply fix and Keep original are now for the next finding.' },
    { buttons: ['Undo', 'Keep as written'], text: 'Undo takes your last decision back, so you can always change your mind. The finding below it is amber, and the next step is about those.' },
    { buttons: ['Undo', 'Back to checks'], text: 'This finding is already decided, and so is the whole check. Press Undo to decide again, or Back to checks to go on with another check.' },
    { buttons: ['Undo'], text: 'This finding is already decided. Press Undo to take that back and decide again.' },
    { buttons: ['Keep as written', 'Next'], text: 'This finding is amber, and the next step is about those. Previous and Next go through every finding of the check, so that nothing is forgotten.' },
    { buttons: ['Keep as written'], text: 'This finding is amber, and the next step is about those. It is the only one in its check.' },
    { text: 'These buttons belong to the finding above them. Nothing is saved until you decide.' },
  ] },
  { page: 'review', targets: ['your-buttons'], or: 'last-amber-decision', select: 'flag', title: 'Amber findings are yours', words: [
    { buttons: ['Replace wording', 'Keep as written'], text: 'This amber finding is selected for you, but not decided. Type other words with Replace wording, or press Keep as written when the text is right, because only you know what is meant.' },
    { buttons: ['Correct in Word', 'Keep as written'], text: 'This amber finding is selected for you, but not decided. Press Correct in Word or Keep as written, because only you know what is meant.' },
    { buttons: ['Save this wording'], text: 'Save this wording puts these words into the new file. An Undo then appears, so you can always go back.' },
    { buttons: ['Show the final text', 'Cancel'], text: 'Type the words you want, and press Show the final text to read them before they are saved. Cancel closes the field without a change.' },
    { buttons: ['Undo'], text: 'This amber finding is already decided. Press Undo to take that back and decide again.' },
  ], plain: [
    { term: 'Defined term', text: 'a word to which the document gives one fixed meaning, such as "Client".' },
  ] },
  { page: 'download', targets: ['safety'], title: 'The new copy is checked', words: [
    { text: 'Three safety checks compare the new copy with your original and run the rule checks again. They catch a change that nobody approved.' },
  ] },
  { page: 'download', targets: ['result'], title: 'Ready, Draft or Blocked', words: [
    { text: 'Ready means that everything is decided, Draft that something is open or was not checked, and Blocked that a safety check failed and there is no download. You cannot see Blocked in this sample, because nothing in it fails.' },
  ] },
  { page: 'download', targets: ['download'], title: 'Your copy and its report', words: [
    { text: 'You download a new Word file, and your original is never changed. View report opens a list of every decision, to keep with the file.' },
  ], questions: [
    { question: 'When is my document deleted?', answer: 'About 24 hours after the upload, or at once with Delete document at the bottom of this page.' },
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

/** The finding for a step: an open one, or else a decided one, which has an Undo. For amber findings one of
 * Defined terms comes first. One that is as good and selected already stays. */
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
