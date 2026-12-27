import { expect, test } from 'vitest'
import { STEPS, stepOn } from './tour'

const sentences = (text: string) => text.match(/[.!?](?= |$)/g)?.length

test('the tour is short: at most 12 steps, with at most two sentences each', () => {
  expect(STEPS.length).toBeLessThanOrEqual(12)
  for (const { title, text } of STEPS) {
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
  expect(STEPS.find(({ title }) => title.includes('Blocked'))!.text)
    .toContain('You cannot see Blocked in this sample, because nothing in it fails.')
})

test('the step follows the page', () => {
  expect(stepOn(4, 'review')).toBe(4)
  expect(stepOn(4, 'download')).toBe(STEPS.findIndex(({ page }) => page === 'download'))
  expect(stepOn(4, 'upload')).toBe(0)
  expect(stepOn(4, 'help')).toBe(-1)
})
