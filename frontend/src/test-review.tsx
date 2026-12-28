/** A made-up review with one fix of each kind of space and one AI flag, opened in the whole page. */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from './App'
import { reviewAddress } from './lib/address'
import { apiAnswers, madeUpCheck, madeUpFinding, madeUpReview, REPORT } from './test-api'
import type { Decision, Report, Review, ReviewFinding, TextChange } from './types/api'

export const NB = '\u00a0'
export const user = userEvent.setup()
export const FLAG = { kind: 'flag', after: null, actions: ['correct_in_word', 'not_a_problem'] } as const

export const spacing = madeUpFinding()
export const date = madeUpFinding({
  id: 2, skill: 'non_breaking_spaces', paragraph_index: 1, quote: '5 January', after: `5${NB}January`,
  issue: 'These words can be split over two lines.', suggested_fix: 'Use a non-breaking space.',
  start: 8, end: 9, highlight_start: 7, highlight_end: 16,
})
export const term = madeUpFinding({
  id: 3, skill: 'defined_terms', paragraph_index: 1, quote: 'the Provider', issue: 'This term is not defined.',
  suggested_fix: 'Use Supplier.', start: 17, end: 29, highlight_start: 17, highlight_end: 29, ...FLAG,
  actions: ['replace', 'correct_in_word', 'not_a_problem'],
})
/** Covers the whole first paragraph and changes no words. */
export const FONT = madeUpFinding({
  id: 9, skill: 'font_and_size', quote: 'Paid. Next. Then rest.', after: 'Paid. Next. Then rest.',
  start: 0, end: 22, highlight_start: 0, highlight_end: 22,
  font_before: { font: 'Calibri', size: 11 }, font_after: { font: 'Times New Roman', size: 12 },
})
export const REVIEW = madeUpReview({
  blocks: [
    { type: 'paragraph', index: 0, text: 'Paid. Next. Then rest.', heading_level: null, fonts: [] },
    { type: 'paragraph', index: 1, text: 'Due on 5 January the Provider pays.', heading_level: null, fonts: [] },
  ],
  checks: [
    madeUpCheck({ skill: 'non_breaking_spaces', name: 'Non-breaking spaces' }),
    madeUpCheck(),
    madeUpCheck({ skill: 'placeholders', name: 'Placeholders', status: 'passed', total: 0, left: 0 }),
    madeUpCheck({ skill: 'font_and_size', name: 'Font and size', status: 'passed', total: 0, left: 0 }),
    madeUpCheck({ skill: 'defined_terms', name: 'Defined terms', by_ai: true, status: 'needs_you' }),
  ],
  findings: [spacing, date, term],
})
export const by = (action: Decision['action']): Decision => ({ action, text: null, reviewer: 'Asha Example', at: '' })

/** What the API says is in the text after accepting. */
export const CHANGES: Record<number, TextChange[]> = {
  1: [{ start: 5, end: 6, text: '  ' }],
  2: [{ start: 8, end: 9, text: NB }],
}

/** The same review after a decision on one finding, as the API would send it. */
export function decided(review: Review, id: number, action: Decision['action'], more: Partial<ReviewFinding> = {}): Review {
  const changes = action === 'accept' ? CHANGES[id] ?? [] : []
  return { ...review, findings: review.findings.map((finding) =>
    finding.id === id ? { ...finding, actions: ['undo'], decision: by(action), changes, ...more } : finding) }
}

export function start(
  review: Review, report: Partial<Report> = {}, decisions?: () => Response | Promise<Response>,
  preview?: () => Response | Promise<Response>,
) {
  const fetch = apiAnswers({
    '/runs/run-1/review': () => Response.json(review),
    '/runs/run-1': () => Response.json({ ...REPORT, ...report }),
    ...(decisions && { '/runs/run-1/decisions': decisions }),
    ...(preview && { '/runs/run-1/preview': preview }),
  })
  render(<App />)
  return fetch
}

/** The page of the address in the test: all checks, or one opened check. */
export async function open(...options: Parameters<typeof start>) {
  const fetch = start(...options)
  await screen.findByRole('heading', { name: 'Review your document' })
  return fetch
}

/** Goes to all checks, one check or one finding, before the page is opened. */
export function at(check?: string, findingId?: number) {
  window.location.hash = reviewAddress('run-1', check, findingId)
}
export const address = () => window.location.hash

export const paper = () => screen.getByRole('article')
export const highlight = (name: string | RegExp) => within(paper()).getByRole('button', { name })
export const item = () => screen.getByRole('region', { name: 'Selected finding' })
export const itemButtons = () => within(item()).getAllByRole('button').map((button) => button.textContent)
export const title = () => within(item()).getByRole('heading').textContent
export const list = () => screen.getByRole('region', { name: 'All findings in this check' })
export const card = (name: string) => screen.getByRole('group', { name })
export const dialog = () => screen.getByRole('dialog')
export const inDialog = (name: string | RegExp) => within(dialog()).getByRole<HTMLButtonElement>('button', { name })
export const press = (name: string) => user.click(within(item()).getByRole('button', { name }))
export const sent = (fetch: Awaited<ReturnType<typeof open>>) => fetch.mock.calls
  .filter(([address]) => address === '/runs/run-1/decisions').map(([, options]) => JSON.parse(options?.body as string))
