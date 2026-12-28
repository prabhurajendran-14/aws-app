import { expect, test } from 'vitest'
import { madeUpFinding } from '../test-api'
import { by } from '../test-review'
import settings from '../../../backend/config.yaml?raw'
import { CHAPTERS, chapterOf, firstStepOf, STEPS, stepOn, wantedItem } from './tour'

const sentences = (text: string) => text.match(/[.!?](?= |$)/g)?.length ?? 0
const LAST = STEPS.length - 1

test('the tour is short: at most 15 steps, with at most two sentences in each text', () => {
  expect(STEPS.length).toBeLessThanOrEqual(15)
  const texts = STEPS.flatMap(({ title, words, note = '', points = [], plain = [], questions = [] }) =>
    [...words.map(({ text }) => text), note, ...points, ...plain.map(({ text }) => text), ...questions.map(({ answer }) => answer)]
      .map((text) => ({ title, text })))
  for (const { title, text } of texts) {
    expect([title, sentences(text) <= 2]).toEqual([title, true])
    expect(text.split(' ').length).toBeLessThanOrEqual(40)
  }
})

test('every step says something', () => {
  for (const { title, words, points } of STEPS) expect([title, Boolean(words[0].text || points)]).toEqual([title, true])
})

test('there are four chapters, one for each page, between the welcome and the recap', () => {
  expect(CHAPTERS.map(({ name }) => name)).toEqual(['Upload', 'Review', 'Preview', 'Change report'])
  expect(STEPS.map((_step, at) => chapterOf(at))).toEqual([
    undefined, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 3, 3, undefined,
  ])
  expect(CHAPTERS.map((_chapter, chapter) => STEPS[firstStepOf(chapter)].title)).toEqual([
    'Check before it goes out', 'What was checked', 'The new copy is checked', 'Who decided what',
  ])
  expect([STEPS[0].title, STEPS[LAST].title]).toEqual(['Welcome', 'In short'])
  expect(STEPS[LAST].points).toHaveLength(3)
})

test('difficult words are explained where they are first seen', () => {
  const plain = STEPS.flatMap(({ title, plain = [] }) => plain.map(({ term }) => [title, term]))
  expect(plain).toEqual([
    ['What was checked', 'Non-breaking space'], ['What was checked', 'Cross-reference'],
    ['Amber findings are yours', 'Defined term'],
  ])
})

test('the limits in the answers are the ones of the app', () => {
  const setting = (name: string) => Number(new RegExp(`^  ${name}: (\\d+)`, 'm').exec(settings)![1])
  const { note, questions } = STEPS.find(({ targets }) => targets.includes('file'))!
  const answer = (question: string) => questions!.find((one) => one.question === question)!.answer
  // The same sum as longest_document in backend/src/docqa/config.py.
  const forAi = setting('max_paragraphs_per_fetch') * (setting('max_tool_turns') - 1)
  expect(answer('Which files can I use?')).toBe(
    `Word files that end in .docx, with at most ${setting('max_file_mb')} MB and ${setting('max_paragraphs').toLocaleString('en')} paragraphs. `
    + `The three AI checks run up to ${forAi} paragraphs.`)
  expect(answer('How long does a check take?')).toBe( // measured on AWS, see docs/plans/tour-chapters.md
    'In our tests, 20 paragraphs took about 6 seconds and 400 took about 17. '
    + `After ${setting('max_seconds_per_document') / 60} minutes the app asks the AI nothing more and shows what it has.`)
  expect(answer('Where does my text go?')).toContain('goes to the AI provider')
  expect(note).toBe('This is a proof of concept, so please use only made-up documents.')
})

test('it goes through the pages in the order of the work', () => {
  const pages = STEPS.map((step) => step.page)
  expect([...new Set(pages)]).toEqual(['upload', 'review', 'download', 'report'])
  expect(pages).toEqual([...pages].sort((a, b) => pages.indexOf(a) - pages.indexOf(b)))
})

test('it says that Blocked cannot be seen in the sample', () => {
  expect(STEPS.find(({ title }) => title.includes('Blocked'))!.words[0].text)
    .toContain('You cannot see Blocked in this sample, because nothing in it fails.')
})

test('the step follows the page', () => {
  expect(stepOn(6, 'review')).toBe(6)
  expect(stepOn(6, 'download')).toBe(STEPS.findIndex(({ page }) => page === 'download'))
  expect(stepOn(6, 'upload')).toBe(0)
  expect(stepOn(6, 'help')).toBe(-1)
})

test('which finding a step selects', () => {
  const green = (id: number, done = false) => madeUpFinding({ id, decision: done ? by('accept') : null })
  const amber = (id: number, skill: string, done = false) =>
    madeUpFinding({ id, skill, kind: 'flag', decision: done ? by('not_a_problem') : null })
  const id = (...options: Parameters<typeof wantedItem>) => wantedItem(...options)?.id

  expect(id([amber(1, 'party_names'), green(2, true), green(3)], 'fix', 1)).toBe(3)
  expect(id([green(2), green(3)], 'fix', 3)).toBe(3) // the user is at one already
  expect(id([amber(1, 'party_names'), green(2, true)], 'fix', 1)).toBe(2) // decided, with its Undo
  expect(id([green(1), amber(2, 'party_names'), amber(3, 'defined_terms')], 'flag', 2)).toBe(3)
  expect(id([green(1), amber(2, 'party_names'), amber(3, 'defined_terms', true)], 'flag', 3)).toBe(2)
  expect(id([green(1), amber(2, 'party_names', true), amber(3, 'defined_terms', true)], 'flag', 1)).toBe(3)
  expect(id([green(1)], 'flag', 1)).toBeUndefined()
})
