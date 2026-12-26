import { expect, test } from 'vitest'
import { madeUpFinding } from '../test-api'
import type { ReviewFinding } from '../types/api'
import { segments } from './segments'

const at = (id: number, highlight_start: number, highlight_end: number, more: Partial<ReviewFinding> = {}) =>
  madeUpFinding({ id, highlight_start, highlight_end, start: highlight_start, end: highlight_end, ...more })
const shape = (text: string, findings: ReviewFinding[]) =>
  segments(text, findings).map((piece) => [piece.text, piece.findings.map((finding) => finding.id)])

const accepted = { action: 'accept', text: null, reviewer: 'Asha Example', at: '' } as const
const replaced = { ...accepted, action: 'replace' } as const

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

test('the text is also cut where the font changes', () => {
  const fonts = [{ start: 0, end: 3, font: 'Arial', size: 10 }, { start: 3, end: 6, font: 'Georgia', size: 12 }]
  const pieces = segments('abcdef', [at(1, 2, 4)], fonts)
  expect(pieces.map((piece) => [piece.text, piece.look?.font, piece.findings.length])).toEqual([
    ['ab', 'Arial', 0], ['c', 'Arial', 1], ['d', 'Georgia', 1], ['ef', 'Georgia', 0]])
})

test('new words have the font of the words they replace, and added words that of the words before', () => {
  const fonts = [{ start: 0, end: 3, font: 'Arial', size: 10 }, { start: 3, end: 6, font: 'Georgia', size: 12 }]
  const typed = at(1, 0, 6, { decision: replaced, changes: [
    { start: 3, end: 3, text: '+' }, { start: 4, end: 6, text: 'new' }] })
  expect(segments('abcdef', [typed], fonts).map((piece) => [piece.text, piece.look?.font])).toEqual([
    ['abc', 'Arial'], ['+', 'Arial'], ['d', 'Georgia'], ['new', 'Georgia']])
})

test('the pieces always join back to the text, also with an emoji', () => {
  const text = '🙂 See Section 4 and 😀 the Provider'
  const found = [at(1, 7, 16, { start: 14, end: 15 }), at(2, 0, text.length), at(3, 10, 22), at(4, 24, 36)]
  expect(segments(text, found).map((piece) => piece.text).join('')).toBe(text)
})

test('an accepted change is shown in place of the original text', () => {
  const fix = at(1, 3, 12, { start: 4, end: 5, decision: accepted, changes: [{ start: 4, end: 5, text: '\u00a0' }] })
  const pieces = segments('of 5 January.', [fix])
  expect(pieces.map((piece) => piece.text)).toEqual(['of ', '5', '\u00a0', 'January', '.'])
  expect(pieces.map((piece) => piece.change?.id)).toEqual([undefined, undefined, 1, undefined, undefined])
})

test('typed text that changes some of the words, and adds some at either end', () => {
  const typed = at(1, 4, 16, { decision: replaced, changes: [
    { start: 4, end: 4, text: 'by ' }, { start: 8, end: 14, text: 'Suppli' }, { start: 16, end: 16, text: ' in full' }] })
  const pieces = segments('pay the Provider.', [typed])
  expect(pieces.map((piece) => piece.text).join('')).toBe('pay by the Supplier in full.')
  expect(pieces.filter((piece) => piece.findings.length).map((piece) => piece.text).join('')).toBe(
    'by the Supplier in full')
})

test('a finding that starts inside changed words does not show them twice', () => {
  const typed = at(1, 0, 6, { decision: replaced, changes: [{ start: 0, end: 6, text: 'new' }] })
  expect(shape('abcdef.', [typed, at(2, 2, 4)])).toEqual([['new', [1]], ['.', []]])
})
