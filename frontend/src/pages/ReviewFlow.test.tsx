/** Working through the findings: moving on after a decision, the last decision with its Undo, and progress. */
import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import page from '../../index.html?raw'
import { madeUpCheck } from '../test-api'
import {
  by, date, decided, highlight, item, itemButtons, NB, open, press, REVIEW, sent, spacing, term, user,
} from '../test-review'
import type { Review } from '../types/api'

const saved = () => screen.queryByRole('region', { name: 'Last decision' })
const quoteShown = (words: string) => within(item()).getByText(words)
const pressUndo = () => user.click(within(saved()!).getByRole('button', { name: /^Undo/ }))

beforeEach(() => {
  localStorage.setItem('docqa.reviewer', 'Asha Example')
  window.location.hash = '#/review/run-1'
})

test('after a fix is accepted the next open item is shown, with what was saved', async () => {
  await open(REVIEW, {}, () => Response.json(decided(REVIEW, 1, 'accept')))
  expect(saved()).toBeNull()
  await press('Accept')
  await within(item()).findByText(date.issue)
  expect(saved()!.textContent).toBe(`Accepted: Spacing, “Paid. Next”Undo`)
  expect(document.activeElement).toBe(within(item()).getByRole('heading', { name: 'Non-breaking spaces' }))
  expect(itemButtons()).toContain('Accept')
})

test.each([
  ['Reject', 'reject', 1, 'Rejected: Spacing, “Paid. Next”Undo'],
  ['Correct in Word', 'correct_in_word', 3, 'To correct in Word: Defined terms, “the Provider”Undo'],
  ['Not a problem', 'not_a_problem', 3, 'Not a problem: Defined terms, “the Provider”Undo'],
] as const)('%s also moves on', async (button, action, id, words) => {
  await open(REVIEW, {}, () => Response.json(decided(REVIEW, id, action)))
  if (id === 3) await user.click(highlight(/^Defined terms/))
  await press(button)
  await waitFor(() => expect(saved()?.textContent).toBe(words))
  expect(within(item()).getByText(id === 3 ? spacing.issue : date.issue)).toBeTruthy() // after the last, the first
})

test('decided items are skipped', async () => {
  const half = decided(REVIEW, 2, 'reject')
  await open(half, {}, () => Response.json(decided(half, 1, 'accept')))
  await press('Accept')
  await within(item()).findByText(term.issue)
})

test('after the last decision the item stays, with its own Undo', async () => {
  const almost = decided(decided(REVIEW, 2, 'reject'), 3, 'not_a_problem')
  await open(almost, {}, () => Response.json(decided(almost, 1, 'accept')))
  await press('Accept')
  await within(item()).findByText('Accepted')
  expect(itemButtons()).toContain('Undo')
  expect(saved()).toBeNull()
  expect(screen.getByText('Everything is decided')).toBeTruthy()
})

test('Undo beside the last decision goes back to that item and stays there', async () => {
  let now: Review = decided(REVIEW, 1, 'accept')
  const fetch = await open(REVIEW, {}, () => Response.json(now))
  await press('Accept')
  await within(item()).findByText(date.issue)
  now = REVIEW
  await pressUndo()
  await within(item()).findByText(spacing.issue)
  expect(sent(fetch)[1]).toEqual({ action: 'undo', finding_ids: [1], reviewer: 'Asha Example' })
  expect(saved()).toBeNull()
  expect(document.activeElement).toBe(within(item()).getByRole('heading', { name: 'Spacing' }))
  expect(itemButtons()).toContain('Accept')
})

test('Undo in the item itself stays there too', async () => {
  const accepted = decided(REVIEW, 1, 'accept')
  await open(accepted, {}, () => Response.json(REVIEW))
  await user.click(highlight(/^Spacing/))
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Accept' })
  expect(quoteShown(spacing.issue)).toBeTruthy()
})

test('a refused undo says so and keeps the last decision', async () => {
  let answer = () => Response.json(decided(REVIEW, 1, 'accept'))
  await open(REVIEW, {}, () => answer())
  await press('Accept')
  await within(item()).findByText(date.issue)
  answer = () => Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 })
  await pressUndo()
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  expect(saved()).toBeTruthy()
})

test('someone who picks another item while it is being saved stays there', async () => {
  let answer = (_answer: Response) => {}
  await open(REVIEW, {}, () => new Promise<Response>((resolve) => { answer = resolve }))
  await press('Accept')
  await user.click(highlight(/^Defined terms/))
  answer(Response.json(decided(REVIEW, 1, 'accept')))
  await waitFor(() => expect(saved()).toBeTruthy())
  expect(within(item()).getByText(term.issue)).toBeTruthy()
})

test('a typed replacement stays, so that the new text can be read', async () => {
  const replaced = decided(REVIEW, 3, 'replace', { decision: { ...by('replace'), text: 'the Supplier' } })
  await open(REVIEW, {}, () => Response.json(replaced), () => Response.json({ final_text: 'the Supplier' }))
  await user.click(highlight(/^Defined terms/))
  await press('Change text')
  await user.click(await within(item()).findByRole('button', { name: 'Confirm' }))
  await within(item()).findByText('Changed to “the Supplier”')
  expect(saved()).toBeNull()
})

test('spaces are visible in what was saved only where the document has them', async () => {
  const review = { ...REVIEW, findings: [{ ...date, quote: `5${NB}  January` }, term] }
  await open(review, {}, () => Response.json(decided(review, 2, 'reject')))
  await press('Reject')
  await waitFor(() => expect(saved()?.textContent).toContain(`“5${NB}  January”`))
})

// --- Header, colours and icon ---

test('the progress bar shows how much is decided, and the words say it', async () => {
  await open(decided(REVIEW, 1, 'accept'))
  expect(screen.getByText('1 of 3 decided')).toBeTruthy()
  const bar = document.querySelector<HTMLElement>('[data-progress]')!
  expect(parseFloat(bar.style.width)).toBeCloseTo(100 / 3)
  expect(bar.className).toContain('bg-done')
  expect(bar.closest('[aria-hidden="true"]')).toBeTruthy()
})

test('there is no progress bar without findings', async () => {
  await open({ ...REVIEW, findings: [] })
  expect(document.querySelector('[data-progress]')).toBeNull()
})

test('another document can be checked from here', async () => {
  await open(REVIEW)
  expect(screen.getByRole('link', { name: 'Check another document' }).getAttribute('href')).toBe('#/')
})

test('finished things are teal, and accepting everything is the main blue', async () => {
  const checks = REVIEW.checks.map((check) => (check.skill === 'spacing' ? madeUpCheck({ left: 0 }) : check))
  await open({ ...decided(REVIEW, 1, 'accept'), checks })
  expect(screen.getByText('Done').className).toContain('text-done')
  expect(highlight(/^Spacing, fix, fixed/).className).toContain('decoration-done')
  expect(screen.getByRole('button', { name: 'Accept all fixes' }).className).toContain('bg-primary')
})

test('the browser tab has an icon of our own', () => {
  expect(page).toContain('<link rel="icon" type="image/svg+xml" href="/favicon.svg" />')
})
