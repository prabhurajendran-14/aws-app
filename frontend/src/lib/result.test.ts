import { expect, test } from 'vitest'
import { madeUpFinding, madeUpPiece } from '../test-api'
import type { ParagraphBlock } from '../types/api'
import { changedPlaces } from './result'

const text = (words: string): ParagraphBlock =>
  ({ type: 'paragraph', index: 0, text: words, heading_level: null, fonts: [madeUpPiece(0, words.length, 'Arial', 10)] })
const at = (start: number, end: number, now: string, more: object = {}) => madeUpFinding({
  id: start, highlight_start: start, highlight_end: end, changes: [{ start, end, text: now }], ...more,
})
/** The words that would be marked. */
const marked = (block: ParagraphBlock, ...findings: ReturnType<typeof at>[]) =>
  changedPlaces(block, findings).map(({ start, end }) => block.text.slice(start, end))

test('a changed place is found again when an earlier change made the text longer or shorter', () => {
  // Before: "The Buyer pays the Seller today."
  expect(marked(text('The Purchaser pays the Seller Ltd today.'), at(4, 9, 'Purchaser'), at(19, 25, 'Seller Ltd')))
    .toEqual(['Purchaser', 'Seller Ltd'])
  expect(marked(text('The B pays the Seller Ltd today.'), at(19, 25, 'Seller Ltd'), at(4, 9, 'B'))).toEqual(['Seller Ltd', 'B'])
})

test('a fix for spaces is marked with the words around it', () => {
  // Before: "Paid. Next. Then", with one space too few after each sentence.
  const spaces = [at(5, 6, '  ', { highlight_start: 0, highlight_end: 10 }), at(11, 12, '  ', { highlight_start: 6, highlight_end: 16 })]
  expect(marked(text('Paid.  Next.  Then'), ...spaces)).toEqual(['Paid.  Next', 'Next.  Then'])
})

test('other paragraphs and findings without a change are left out', () => {
  expect(marked(text('Paid.'), at(0, 4, 'Paid', { paragraph_index: 1 }), madeUpFinding({ changes: [] }))).toEqual([])
})
