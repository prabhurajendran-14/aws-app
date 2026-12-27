import { expect, test } from 'vitest'
import { madeUpFinding } from '../test-api'
import { by } from '../test-review'
import { STEPS, stepOn, wantedItem } from './tour'

const sentences = (text: string) => text.match(/[.!?](?= |$)/g)?.length

test('the tour is short: at most 12 steps, with at most two sentences each', () => {
  expect(STEPS.length).toBeLessThanOrEqual(12)
  for (const { title, text } of STEPS.flatMap(({ title, words }) => words.map(({ text }) => ({ title, text })))) {
    expect([title, sentences(text)! <= 2]).toEqual([title, true])
    expect(text.split(' ').length).toBeLessThanOrEqual(40)
  }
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
  expect(stepOn(4, 'review')).toBe(4)
  expect(stepOn(4, 'download')).toBe(STEPS.findIndex(({ page }) => page === 'download'))
  expect(stepOn(4, 'upload')).toBe(0)
  expect(stepOn(4, 'help')).toBe(-1)
})

test('which item a step selects', () => {
  const blue = (id: number, done = false) => madeUpFinding({ id, decision: done ? by('accept') : null })
  const red = (id: number, skill: string, done = false) =>
    madeUpFinding({ id, skill, kind: 'flag', decision: done ? by('not_a_problem') : null })
  const id = (...options: Parameters<typeof wantedItem>) => wantedItem(...options)?.id

  expect(id([red(1, 'party_names'), blue(2, true), blue(3)], 'fix', 1)).toBe(3)
  expect(id([blue(2), blue(3)], 'fix', 3)).toBe(3) // the user is at one already
  expect(id([red(1, 'party_names'), blue(2, true)], 'fix', 1)).toBe(2) // decided, with its Undo
  expect(id([blue(1), red(2, 'party_names'), red(3, 'defined_terms')], 'flag', 2)).toBe(3)
  expect(id([blue(1), red(2, 'party_names'), red(3, 'defined_terms', true)], 'flag', 3)).toBe(2)
  expect(id([blue(1), red(2, 'party_names', true), red(3, 'defined_terms', true)], 'flag', 1)).toBe(3)
  expect(id([blue(1)], 'flag', 1)).toBeUndefined()
})
