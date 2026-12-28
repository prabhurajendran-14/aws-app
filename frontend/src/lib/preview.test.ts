import { expect, test } from 'vitest'
import { madeUpFinding, madeUpResult, madeUpReview } from '../test-api'
import { by } from '../test-review'
import type { Block, Mark, ReviewFinding } from '../types/api'
import { drawnInCopy, drawnInOriginal, legend, type Drawn } from './preview'

const NB = '\u00a0'
const text = (words: string): Block => ({ type: 'paragraph', index: 0, text: words, heading_level: null, fonts: [] })
const DONE = { decision: by('accept'), actions: ['undo'] } satisfies Partial<ReviewFinding>

/** An approved fix for the spaces from start to end. The highlight has the words around them. */
const spaces = (id: number, [start, end]: [number, number], around: [number, number], now: string) => madeUpFinding({
  ...DONE, id, start, end, highlight_start: around[0], highlight_end: around[1], changes: [{ start, end, text: now }],
})
/** Other words, typed for the quote from start to end. The API can send only the part that is different. */
const wording = (id: number, [start, end]: [number, number], changes: ReviewFinding['changes']) => madeUpFinding({
  id, kind: 'flag', start, end, highlight_start: start, highlight_end: end, changes, decision: by('replace'),
})
const FONT = madeUpFinding({
  ...DONE, id: 9, skill: 'font_and_size', start: 0, end: 5, highlight_start: 0, highlight_end: 5,
  font_before: { font: 'Calibri', size: 11 }, font_after: { font: 'Arial', size: 10 },
})

/** The marked words and the drawn spaces, in both texts. The spaces are written as in the text. */
function shown(before: string, after: string, findings: ReviewFinding[], marks: Mark[] = []) {
  const review = madeUpReview({ findings })
  const cut = (words: string, drawn: Drawn | undefined) => ({
    marks: drawn?.marks.map(({ start, end }) => words.slice(start, end)) ?? [],
    spaces: drawn?.spaces.map(({ start, end }) => words.slice(start, end)) ?? [], line: drawn?.line,
  })
  return {
    copy: cut(after, drawnInCopy(review, madeUpResult({ marks })).get(0)), original: cut(before, drawnInOriginal(review).get(0)),
  }
}

test('a space fix is marked with the words around it, and only its space is drawn', () => {
  expect(shown('Due on 5 January at noon.', `Due on 5${NB}January at noon.`, [spaces(1, [8, 9], [7, 16], NB)])).toEqual({
    copy: { marks: [`5${NB}January`], spaces: [NB], line: undefined },
    original: { marks: ['5 January'], spaces: [' '], line: undefined },
  })
})

test('several spaces that became one are all drawn in the original', () => {
  const { copy, original } = shown('Paid.   Next. Then rest.', 'Paid. Next. Then rest.', [spaces(1, [5, 8], [0, 12], ' ')])
  expect([copy.marks, copy.spaces]).toEqual([['Paid. Next'], [' ']])
  expect([original.marks, original.spaces]).toEqual([['Paid.   Next'], ['   ']])
})

test('replaced wording: the new words and the old ones, without any drawn space', () => {
  const { copy, original } = shown('Then the Provider pays.', 'Then the Supplier Ltd pays.',
    [wording(1, [5, 17], [{ start: 9, end: 17, text: 'Supplier Ltd' }])])
  expect([copy.marks, copy.spaces]).toEqual([['the Supplier Ltd'], []])
  expect([original.marks, original.spaces]).toEqual([['the Provider'], []])
})

test('text added at the edge of the quote belongs to it, on both sides', () => {
  expect(shown('Then Provider pays.', 'Then the Provider pays.', [wording(1, [5, 13], [{ start: 5, end: 5, text: 'the ' }])]).copy.marks)
    .toEqual(['the Provider'])
  expect(shown('The Firm pays.', 'The Firm Ltd pays.', [wording(1, [4, 8], [{ start: 8, end: 8, text: ' Ltd' }])]).copy.marks)
    .toEqual(['Firm Ltd'])
})

test.each([
  ['longer', 'Purchaser Limited'], ['shorter', 'B'],
])('two changes in one paragraph, when the earlier one made the text %s', (_name, words) => {
  const buyer = wording(1, [4, 9], [{ start: 4, end: 9, text: words }])
  const date = spaces(2, [16, 17], [15, 24], NB)
  for (const findings of [[buyer, date], [date, buyer]]) { // the order of the findings does not matter
    const { copy, original } = shown('The Buyer pays 5 January.', `The ${words} pays 5${NB}January.`, findings)
    expect(new Set(copy.marks)).toEqual(new Set([words, `5${NB}January`]))
    expect(copy.spaces).toEqual([NB])
    expect(new Set(original.marks)).toEqual(new Set(['Buyer', '5 January']))
    expect(original.spaces).toEqual([' '])
  }
})

test('two space fixes that share a word are both in the right place', () => {
  const both = [spaces(1, [5, 6], [0, 11], '  '), spaces(2, [11, 12], [6, 16], '  ')]
  const { copy } = shown('Paid. Next. Then', 'Paid.  Next.  Then', both)
  expect(copy).toEqual({ marks: ['Paid.  Next.', 'Next.  Then'], spaces: ['  ', '  '], line: undefined })
})

test('a space beside words that were replaced as a whole is still found', () => {
  const { copy } = shown('In 30 days pay.', `Within 14${NB}days pay.`,
    [wording(1, [0, 5], [{ start: 0, end: 5, text: 'Within 14' }]), spaces(2, [5, 6], [3, 10], NB)])
  expect(copy.spaces).toEqual([NB])
  expect(copy.marks).toEqual(['Within 14', `Within 14${NB}days`]) // the 30 is gone, so its new words count
})

test('an open space finding is drawn in the copy, after a change that moved it, and not marked in the original', () => {
  const open = madeUpFinding({ id: 2, start: 16, end: 17, highlight_start: 15, highlight_end: 24 })
  const { copy, original } = shown('The Buyer pays 5 January.', 'The B pays 5 January.',
    [wording(1, [4, 9], [{ start: 4, end: 9, text: 'B' }]), open], [{ finding_id: 2, paragraph_index: 0, start: 11, end: 20 }])
  expect([copy.marks, copy.spaces]).toEqual([['5 January', 'B'], [' ']])
  expect([original.marks, original.spaces]).toEqual([['Buyer'], []])
})

test('an approved font has a line in both, and one that is open only in the copy', () => {
  const [fixed, open] = [shown('Paid.', 'Paid.', [FONT]), shown('Paid.', 'Paid.', [{ ...FONT, decision: null }],
    [{ finding_id: 9, paragraph_index: 0, start: 0, end: 5 }])]
  expect([fixed.copy, fixed.original]).toEqual([{ marks: [], spaces: [], line: 'fixed' }, { marks: [], spaces: [], line: 'fixed' }])
  expect([open.copy.line, open.copy.marks, open.original.line]).toEqual(['open', [], undefined])
  expect(shown('Paid.', 'Paid.', [{ ...FONT, decision: by('reject') }]).copy.line).toBeUndefined()
})

test('without decisions nothing is marked in the original', () => {
  const review = madeUpReview({ findings: [madeUpFinding(), { ...FONT, decision: null }] })
  expect(drawnInOriginal(review).size).toBe(0)
  expect(legend('original', [text('Paid. Next')], new Map())).toBe('Your document as you uploaded it. It is never changed.')
})

test('a blocked copy shows only what failed', () => {
  const review = madeUpReview({ findings: [spaces(1, [5, 6], [0, 10], '  '), FONT] })
  const marks = [{ finding_id: 1, paragraph_index: 0, start: 5, end: 7 }]
  const drawn = drawnInCopy(review, madeUpResult({ result: 'blocked', marks }))
  expect([...drawn]).toEqual([[0, { marks: [{ start: 5, end: 7, look: 'failed' }], spaces: [] }]])
})

test('the sentence above the text explains only what is there', () => {
  const words = (...drawn: Drawn[]) => legend('corrected', [text(`a b${NB}c`)], new Map(drawn.map((one, at) => [at, one])))
  const [ordinary, hard] = [{ start: 1, end: 2, kind: 'fix' as const }, { start: 3, end: 4, kind: 'fix' as const }]
  expect(words()).toBe('')
  expect(words({ marks: [{ start: 0, end: 3, look: 'changed' }], spaces: [ordinary, hard] })).toBe(
    'Thin green underline: a change you approved. '
    + '° is a non-breaking space and · is an ordinary space. These signs are not in the Word file.')
  expect(words({ marks: [{ start: 0, end: 3, look: 'fix' }], spaces: [ordinary] }))
    .toBe('Green: still open. · is an ordinary space. This sign is not in the Word file.')
  expect(words({ marks: [{ start: 0, end: 1, look: 'flag' }, { start: 2, end: 3, look: 'fix' }], spaces: [], line: 'open' },
    { marks: [{ start: 0, end: 1, look: 'word' }], spaces: [], line: 'fixed' }))
    .toBe('Pale green line at the side: a font you approved. Green, amber or a green line at the side: still open. '
      + 'Thick amber underline: to correct in Word.')
  expect(legend('original', [text(`a b${NB}c`)], new Map([[0, { marks: [{ start: 0, end: 3, look: 'changed' }], spaces: [ordinary] }]])))
    .toBe('Your document as you uploaded it. It is never changed. Thin green underline: a change you approved. '
      + 'The marked places are different in the corrected copy. · is an ordinary space. This sign is not in the Word file.')
})
