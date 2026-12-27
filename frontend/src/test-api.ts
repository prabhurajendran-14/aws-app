/** Stands in for the API in tests. Each address gets one answer, or a promise of one.
 *  A document has been checked unless the test says something else about its status.
 *  No access code is needed unless the test says so. That question is not among the calls of the mock. */
import { vi } from 'vitest'
import type { CheckState, FontPiece, Report, Result, Review, ReviewFinding } from './types/api'

export const ready = () => Response.json({ state: 'ready', message: null })

export type Answers = Record<string, (options?: RequestInit) => Response | Promise<Response>>

export function apiAnswers(answers: Answers) {
  const fetch = vi.fn<typeof globalThis.fetch>(async (address, options) => {
    const answer = answers[String(address)] ?? (/^\/runs\/[^/]+\/status$/.test(String(address)) ? ready : undefined)
    if (!answer) throw new Error(`The test has no answer for ${String(address)}`)
    return answer(options)
  })
  const open: typeof globalThis.fetch = async (address, options) => (
    address === '/access' && !answers['/access'] ? Response.json({ needed: false }) : fetch(address, options))
  vi.stubGlobal('fetch', open)
  return fetch
}

/** A blue fix on the first paragraph. A test gives only the parts that it is about. */
export function madeUpFinding(parts: Partial<ReviewFinding> = {}): ReviewFinding {
  return {
    id: 1, skill: 'spacing', severity: 'low', quote: 'Paid. Next', issue: 'One space after a sentence.',
    suggested_fix: 'Use two spaces.', uncertain: false, paragraph_index: 0, start: 5, end: 6, exact: true,
    highlight_start: 0, highlight_end: 10, kind: 'fix', after: 'Paid.  Next', font_before: null, font_after: null,
    changes: [], reason: null,
    actions: ['accept', 'reject'], conflicts_with: [], decision: null, ...parts,
  }
}

export function madeUpPiece(start: number, end: number, font: string, size: number, more: Partial<FontPiece> = {}): FontPiece {
  return { start, end, font, size, colour: null, bold: false, italic: false, ...more }
}

export function madeUpCheck(parts: Partial<CheckState> = {}): CheckState {
  return { skill: 'spacing', name: 'Spacing', by_ai: false, status: 'to_fix', total: 1, left: 1, ...parts }
}

export function madeUpReview(parts: Partial<Review> = {}): Review {
  return {
    run_id: 'run-1', checked_at: '2026-12-27T09:30:00+00:00', document: 'letter.docx', document_type: 'us', font: 'times_new_roman_12',
    saved_ai_answers: false, checks: [], blocks: [], findings: [], ...parts,
  }
}

export function madeUpResult(parts: Partial<Result> = {}): Result {
  return {
    result: 'ready', problems: [], undecided: [], correct_in_word: [], checks_not_run: {}, not_checked: [],
    safety_checks: [
      { check: 'same_words', status: 'passed' }, { check: 'same_document', status: 'passed' },
      { check: 'checklist_again', status: 'passed' },
    ],
    blocks: [], marks: [], ...parts,
  }
}

export const REPORT: Report = {
  partial: false, not_checked: ['Headers, footers and footnotes are not checked.'], font_groups: [],
}
