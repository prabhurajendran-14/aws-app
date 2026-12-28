/** Working through one check: moving on after a decision, the last decision with its Undo, addresses and a phone. */
import { act, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import page from '../../index.html?raw'
import { madeUpFinding } from '../test-api'
import {
  address, at, by, card, decided, highlight, item, itemButtons, list, NB, open, paper, press, REVIEW, sent, spacing, term,
  title, user,
} from '../test-review'
import type { Block, Review } from '../types/api'

const second = madeUpFinding({ id: 4, quote: 'Next. Then', start: 11, end: 12, highlight_start: 6, highlight_end: 16, issue: 'The second one.' })
const third = madeUpFinding({ id: 5, paragraph_index: 1, quote: 'on 5', start: 6, end: 7, highlight_start: 4, highlight_end: 8, issue: 'The third one.' })
/** Three findings of one check, in the wrong order, and one of another check between them. */
const THREE = { ...REVIEW, findings: [third, term, second, spacing] }
const saved = () => screen.queryByRole('region', { name: 'Last decision' })
const pressUndo = () => user.click(within(saved()!).getByRole('button', { name: /^Undo/ }))

beforeEach(() => {
  localStorage.setItem('docqa.reviewer', 'Asha Example')
  at('spacing')
})

test('after a decision the next open finding of the same check is shown, with what was saved', async () => {
  await open(THREE, {}, () => Response.json(decided(THREE, 1, 'accept')))
  expect(saved()).toBeNull()
  expect(title()).toBe(spacing.issue)
  await press('Apply fix')
  await waitFor(() => expect(title()).toBe('The second one.'))
  expect(saved()!.textContent).toBe('Fix applied: “Paid. Next”Undo')
  expect(document.activeElement).toBe(within(item()).getByRole('heading'))
  expect(address()).toBe('#/review/run-1/spacing/4')
})

test.each([
  ['Keep original', 'reject', 'Original kept'], ['Correct in Word', 'correct_in_word', 'To correct in Word'],
  ['Keep as written', 'not_a_problem', 'Kept as written'],
] as const)('%s also moves on', async (button, action, words) => {
  const review = { ...REVIEW, findings: [{ ...spacing, actions: [action] }, second] }
  await open(review, {}, () => Response.json(decided(review, 1, action)))
  await press(button)
  await waitFor(() => expect(saved()?.textContent).toBe(`${words}: “Paid. Next”Undo`))
  expect(title()).toBe('The second one.')
})

test('decided findings are skipped, and after the end the open ones at the start follow', async () => {
  const half = decided(THREE, 4, 'reject')
  let now = decided(half, 1, 'accept')
  await open(half, {}, () => Response.json(now))
  await press('Apply fix')
  await waitFor(() => expect(title()).toBe('The third one.'))
  await press('Previous')
  now = decided(decided(THREE, 1, 'accept'), 5, 'accept') // the second one was undone by someone else
  await press('Next')
  await press('Apply fix')
  await waitFor(() => expect(title()).toBe('The second one.'))
})

test('after the last decision of the check the finding stays, and other checks do not open', async () => {
  await open(REVIEW, {}, () => Response.json(decided(REVIEW, 1, 'accept')))
  await press('Apply fix')
  await within(item()).findByText('Fix applied')
  expect(itemButtons()).toEqual(['Undo'])
  expect(saved()).toBeNull()
  expect(address()).toBe('#/review/run-1/spacing/1')
  expect(screen.getByText('Done')).toBeTruthy()
  expect(within(item()).getByText('This check is done')).toBeTruthy()
  expect(within(item()).getByRole('link', { name: 'Back to checks' }).getAttribute('href')).toBe('#/review/run-1')
})

test('Undo beside the last decision goes back to that finding and stays there', async () => {
  let now: Review = decided(THREE, 1, 'accept')
  const fetch = await open(THREE, {}, () => Response.json(now))
  await press('Apply fix')
  await waitFor(() => expect(title()).toBe('The second one.'))
  now = THREE
  await pressUndo()
  await waitFor(() => expect(title()).toBe(spacing.issue))
  expect(sent(fetch)[1]).toEqual({ action: 'undo', finding_ids: [1], reviewer: 'Asha Example' })
  expect(saved()).toBeNull()
  expect(document.activeElement).toBe(within(item()).getByRole('heading'))
  expect(itemButtons()).toContain('Apply fix')
})

test('a refused undo says so and keeps the last decision', async () => {
  let answer = () => Response.json(decided(THREE, 1, 'accept'))
  await open(THREE, {}, () => answer())
  await press('Apply fix')
  await waitFor(() => expect(saved()).toBeTruthy())
  answer = () => Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 })
  await pressUndo()
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  expect(saved()).toBeTruthy()
})

test('someone who picks another finding while it is being saved stays there', async () => {
  let answer = (_answer: Response) => {}
  await open(THREE, {}, () => new Promise<Response>((resolve) => { answer = resolve }))
  await press('Apply fix')
  await user.click(highlight(/^Spacing.*on 5$/))
  answer(Response.json(decided(THREE, 1, 'accept')))
  await waitFor(() => expect(saved()).toBeTruthy())
  expect(title()).toBe('The third one.')
})

test('a typed wording stays, so that the new text can be read', async () => {
  const other = { ...term, id: 6, quote: 'pays', start: 30, end: 34, highlight_start: 30, highlight_end: 34 }
  const review = { ...REVIEW, findings: [term, other] }
  at('defined_terms')
  await open(review, {}, () => Response.json(decided(review, 3, 'replace', { decision: { ...by('replace'), text: 'the Supplier' } })),
    () => Response.json({ final_text: 'the Supplier' }))
  await press('Replace wording')
  await press('Show the final text')
  await user.click(await within(item()).findByRole('button', { name: 'Save this wording' }))
  await within(item()).findByText('Replaced with “the Supplier”')
  expect(saved()).toBeNull()
})

test('spaces are visible in what was saved only where the document has them', async () => {
  const review = { ...REVIEW, findings: [{ ...spacing, quote: `5${NB}  January` }, second] }
  await open(review, {}, () => Response.json(decided(review, 1, 'reject')))
  await press('Keep original')
  await waitFor(() => expect(saved()?.textContent).toContain(`“5${NB}  January”`))
})

// --- Previous, Next and the address ---

test('Next and Previous go round the findings of this check, in the order of the document', async () => {
  await open(THREE)
  const seen = [title()]
  for (let i = 0; i < 3; i++) {
    await press('Next')
    seen.push(title())
  }
  expect(seen).toEqual([spacing.issue, 'The second one.', 'The third one.', spacing.issue])
  expect(document.activeElement).toBe(within(item()).getByRole('button', { name: 'Next' }))
  await press('Previous')
  expect(title()).toBe('The third one.')
  expect(item().textContent).toContain('Finding 3 of 3')
})

test('a finding without any text can be reached too', async () => {
  const empty = madeUpFinding({ id: 6, paragraph_index: 2, quote: '', start: 0, end: 0, highlight_start: 0, highlight_end: 0, issue: 'An empty one.' })
  const blocks: Block[] = [...REVIEW.blocks, { type: 'paragraph', index: 2, text: '', heading_level: null, fonts: [] }]
  await open({ ...REVIEW, blocks, findings: [spacing, empty] })
  await press('Next')
  expect(title()).toBe('An empty one.')
  expect(vi.mocked(Element.prototype.scrollIntoView).mock.contexts.at(-1)).toBe(paper().children[2])
})

test('a check opens at its first open finding, and the address names it', async () => {
  await open(decided(THREE, 1, 'reject'))
  expect(title()).toBe('The second one.')
  await waitFor(() => expect(address()).toBe('#/review/run-1/spacing/4'))
  expect(document.activeElement).toBe(within(item()).getByRole('heading'))
})

test('a link to one finding opens it', async () => {
  at('spacing', 5)
  await open(THREE)
  expect(title()).toBe('The third one.')
})

test('a link to a finding of another check opens the first one of this check', async () => {
  at('spacing', 3)
  await open(THREE)
  expect(title()).toBe(spacing.issue)
  await waitFor(() => expect(address()).toBe('#/review/run-1/spacing/1'))
  act(() => at('spacing', 3)) // also when the check is open already
  await waitFor(() => expect(address()).toBe('#/review/run-1/spacing/1'))
})

test.each(['nothing', 'placeholders', '%2F'])('a link to the check %s shows all checks', async (check) => {
  window.location.hash = `#/review/run-1/${check}`
  await open(REVIEW)
  expect(screen.getByRole('heading', { name: 'Checks with findings' })).toBeTruthy()
  expect(card('Spacing')).toBeTruthy()
})

test('Back to checks puts the focus on the card of that check', async () => {
  await open(REVIEW)
  await user.click(screen.getByRole('link', { name: 'Back to checks' }))
  const link = await screen.findByRole('link', { name: 'Open Spacing' })
  await waitFor(() => expect(document.activeElement).toBe(link))
  expect(screen.queryByRole('article')).toBeNull()
})

test('moving between findings adds nothing to the Back button of the browser', async () => {
  await open(THREE)
  const before = window.history.length
  await press('Next')
  await press('Next')
  expect(window.history.length).toBe(before)
  act(() => at('spacing', 1)) // a link, or Back and Forward
  await waitFor(() => expect(title()).toBe(spacing.issue))
})

test('moving on scrolls to the finding', async () => {
  await open(THREE)
  const scroll = vi.mocked(Element.prototype.scrollIntoView)
  scroll.mockClear()
  await press('Next')
  expect(scroll.mock.contexts).toEqual([highlight(/^Spacing.*Next. Then$/)])
})

// --- A phone ---

test('on a phone the panel is right under the marked paragraph, and moves with it', async () => {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('max-width') }))
  await open(THREE)
  expect(paper().children[1].contains(item())).toBe(true)
  await user.click(screen.getByText('Show the list of findings'))
  expect(list()).toBeTruthy()
  await press('Next')
  await press('Next')
  expect(title()).toBe('The third one.')
  expect(paper().children[2].contains(item())).toBe(true)
  expect(document.activeElement).toBe(within(item()).getByRole('heading')) // the old button is gone
  expect(within(item()).queryByText('This check is done')).toBeNull()
})

test('a check that is done says so on a phone too, and Undo does not break inside the word', async () => {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('max-width') }))
  await open(decided(REVIEW, 1, 'accept'))
  expect(within(item()).getByRole('link', { name: 'Back to checks' })).toBeTruthy()
  // Inside the document long words may break anywhere, so a button has to say that it does not.
  expect(paper().className).toContain('wrap-anywhere')
  expect(within(item()).getByRole('button', { name: 'Undo' }).className).toContain('wrap-normal')
})

test('a table does not come between', async () => {
  await open({ ...REVIEW, blocks: [REVIEW.blocks[0], { type: 'table', rows: 1, columns: 1 }, REVIEW.blocks[1]] })
  expect(paper().children).toHaveLength(3)
})

test('the browser tab has an icon of our own', () => {
  expect(page).toContain('<link rel="icon" type="image/svg+xml" href="/favicon.svg" />')
})
