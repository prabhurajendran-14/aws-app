import { expect, test } from 'vitest'
import { madeUpFinding } from '../test-api'
import type { ReviewFinding } from '../types/api'
import { segments } from './segments'

const at = (id: number, highlight_start: number, highlight_end: number, more: Partial<ReviewFinding> = {}) =>
  madeUpFinding({ id, highlight_start, highlight_end, start: highlight_start, end: highlight_end, ...more })
const shape = (text: string, findings: ReviewFinding[]) =>
  segments(text, findings).map((piece) => [piece.text, piece.findings.map((finding) => finding.id)])

test('text without findings is one piece', () => {
  expect(shape('All is well.', [])).toEqual([['All is well.', []]])
  expect(shape('', [])).toEqual([])
})

test('a finding inside another gives three pieces, the shortest finding first', () => {
  expect(shape('abcdef', [at(1, 0, 6), at(2, 2, 4)])).toEqual([['ab', [1]], ['cd', [2, 1]], ['ef', [1]]])
})

test('two findings that partly overlap', () => {
  expect(shape('abcdef', [at(1, 0, 3), at(2, 2, 6)])).toEqual([['ab', [1]], ['c', [1, 2]], ['def', [2]]])
})

test('of two findings on the same words, the undecided one comes first', () => {
  const decision = { action: 'reject', text: null, reviewer: 'Asha Example', at: '' } as const
  expect(shape('abc', [at(1, 0, 3, { decision }), at(2, 0, 3)])).toEqual([['abc', [2, 1]]])
})

test('the spaces of a finding are a piece of their own', () => {
  expect(shape('of 5 January.', [at(1, 3, 12, { start: 4, end: 5 })])).toEqual([
    ['of ', []], ['5', [1]], [' ', [1]], ['January', [1]], ['.', []]])
})

test('a finding without any text gives no piece', () => {
  expect(shape('abc', [at(1, 0, 0)])).toEqual([['abc', []]])
  expect(shape('', [at(1, 0, 0)])).toEqual([])
})

test('the pieces always join back to the text, also with an emoji', () => {
  const text = '🙂 See Section 4 and 😀 the Provider'
  const found = [at(1, 7, 16, { start: 14, end: 15 }), at(2, 0, text.length), at(3, 10, 22), at(4, 24, 36)]
  expect(segments(text, found).map((piece) => piece.text).join('')).toBe(text)
})
