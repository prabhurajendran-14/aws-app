import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpCheck, madeUpResult } from '../test-api'
import { by, date, decided, FONT, NB, REVIEW, spacing, term } from '../test-review'
import type { Decision, Result, Review } from '../types/api'

const user = userEvent.setup()
const at = (action: Decision['action'], time: string, text: string | null = null): Decision =>
  ({ ...by(action), at: time, text })

/** One of each decision, in another order than they were made. */
const ALL: Review = {
  ...REVIEW,
  checks: [...REVIEW.checks, madeUpCheck({ skill: 'party_names', name: 'Party names', by_ai: true })],
  findings: [
    { ...term, decision: at('replace', '2026-12-27T10:05:00+00:00', 'the Supplier'), actions: ['undo'] },
    { ...date, decision: { ...at('reject', '2026-12-27T10:04:00+00:00'), reviewer: 'Sam Example' }, actions: ['undo'] },
    { ...spacing, decision: at('accept', '2026-12-27T10:03:00+00:00'), actions: ['undo'] },
    { ...FONT, decision: at('accept', '2026-12-27T10:02:00+00:00'), actions: ['undo'] },
    { ...term, id: 5, skill: 'party_names', quote: 'pays', start: 30, end: 34, highlight_start: 30, highlight_end: 34,
      decision: at('correct_in_word', '2026-12-27T10:06:00+00:00'), actions: ['undo'] },
  ],
}

async function open(review: Review, result: Partial<Result> = {}) {
  apiAnswers({
    '/runs/run-1/review': () => Response.json(review),
    '/runs/run-1/result': () => Response.json(madeUpResult(result)),
  })
  render(<App />)
  return screen.findByRole('heading', { level: 1, name: 'Change report' })
}

const facts = () => Object.fromEntries(within(screen.getByRole('region', { name: 'Summary' })).getAllByRole('term')
  .map((name) => [name.textContent, name.nextElementSibling!.textContent]))
const rows = (table: string) => within(screen.getByRole('table', { name: table })).getAllByRole('row').slice(1)
  .map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))

beforeEach(() => {
  vi.stubEnv('TZ', 'UTC')
  window.location.hash = '#/report/run-1'
})

test('the report starts with the document and the result', async () => {
  const title = await open(ALL)
  await waitFor(() => expect(document.activeElement).toBe(title))
  expect(facts()).toEqual({
    Document: 'letter.docx', 'Document type': 'US document', Font: 'Times New Roman 12', Checked: '27 Dec 2026, 09:30 UTC',
    Result: 'Ready', 'Fixes applied': '2', 'Wording replaced': '1',
  })
  expect(document.title).toBe('Change report - letter.docx') // the name that the browser suggests for the PDF
})

test('each decision has its check, before, after, action, person and time, in the order of the document', async () => {
  await open(ALL)
  expect(rows('Decisions')).toEqual([
    ['Font and size', 'Paid. Next. Then rest.Calibri 11 pt', 'Paid. Next. Then rest.Times New Roman 12 pt',
      'Fix applied', 'Asha Example', '27 Dec 2026, 10:02'],
    ['Spacing', 'Paid.·Next', 'Paid.··Next', 'Fix applied', 'Asha Example', '27 Dec 2026, 10:03'],
    ['Non-breaking spaces', '5·January', 'Not changed', 'Original kept', 'Sam Example', '27 Dec 2026, 10:04'],
    ['Defined terms', 'the·Provider', 'the·Supplier', 'Wording replaced', 'Asha Example', '27 Dec 2026, 10:05'],
    ['Party names', 'pays', 'Not changed', 'To correct in Word', 'Asha Example', '27 Dec 2026, 10:06'],
  ])
  expect(screen.getByText(/Times are in UTC\./)).toBeTruthy()
})

test('what is open and what was not checked comes after the decisions', async () => {
  const review = decided(REVIEW, 1, 'accept', { decision: at('accept', '2026-12-27T10:03:00+00:00') })
  await open(review, { result: 'draft', undecided: [2, 3], not_checked: ['Tables are not checked.'] })
  expect(rows('Still open')).toEqual([
    ['Non-breaking spaces', '5·January', date.issue], ['Defined terms', 'the·Provider', term.issue]])
  expect(rows('Decisions').length).toBe(1) // an undone or missing decision has no line
  expect(facts().Result).toBe('Draft')
  expect(within(screen.getByRole('region', { name: 'Not checked' })).getByText('Tables are not checked.')).toBeTruthy()
  expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual([
    'Summary', 'Decisions', 'Still open', 'Not checked'])
})

test('a report without decisions or open items says so', async () => {
  await open({ ...REVIEW, findings: [] })
  expect(screen.getByText('No decisions have been made.')).toBeTruthy()
  expect(screen.getByText('Nothing is open.')).toBeTruthy()
})

test('a blocked copy is named in the report', async () => {
  await open(ALL, { result: 'blocked' })
  expect(facts().Result).toBe('Blocked')
  expect(screen.getByText('A safety check failed, so you cannot download this copy yet.')).toBeTruthy()
})

test('text from the document is shown as text', async () => {
  const quote = '<img src=x onerror=alert(1)>'
  await open({ ...REVIEW, findings: [{ ...term, quote, decision: at('not_a_problem', '2026-12-27T10:03:00+00:00') }] })
  expect(rows('Decisions')[0][1]).toBe('<img·src=x·onerror=alert(1)>')
  expect(document.querySelector('img')).toBeNull()
})

test('it opens the print window of the browser, and the buttons are not printed', async () => {
  const print = vi.fn()
  vi.stubGlobal('print', print)
  await open(ALL)
  const button = screen.getByRole('button', { name: 'Print or save as PDF' })
  await user.click(button)
  expect(print).toHaveBeenCalledOnce()
  expect(button.closest('header')!.className).toContain('print:hidden')
  expect(screen.getByRole('link', { name: 'Back to preview' }).getAttribute('href')).toBe('#/download/run-1')
})

test('spaces are explained once', async () => {
  await open({ ...REVIEW, findings: [{ ...date, decision: at('accept', '2026-12-27T10:03:00+00:00') }] })
  expect(rows('Decisions')[0][2]).toBe('5°January')
  expect(date.after).toBe(`5${NB}January`)
  expect(screen.getAllByText(/· is a space and ° is a non-breaking space\./).length).toBe(1)
})

test('the Preview page leads here, also when it is blocked', async () => {
  window.location.hash = '#/download/run-1'
  apiAnswers({
    '/runs/run-1/review': () => Response.json(ALL),
    '/runs/run-1/result': () => Response.json(madeUpResult({ result: 'blocked' })),
  })
  render(<App />)
  expect((await screen.findByRole('link', { name: 'View report' })).getAttribute('href')).toBe('#/report/run-1')
})
