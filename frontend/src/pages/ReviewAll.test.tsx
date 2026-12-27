import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import { madeUpFinding } from '../test-api'
import { date, decided, FONT, highlight, item, open, press, REVIEW, sent, spacing, term, user } from '../test-review'
import type { Review } from '../types/api'

const second = madeUpFinding({ id: 4, quote: 'Next. Then', start: 11, end: 12, highlight_start: 6, highlight_end: 16 })
const MANY = { ...REVIEW, findings: [spacing, second, FONT, date, term] }
const all = () => screen.getByRole('region', { name: 'All fixes' })
const button = (name: string) => within(all()).getByRole<HTMLButtonElement>('button', { name })
const ticks = () => within(all()).getAllByRole<HTMLInputElement>('checkbox')
  .map((tick) => [tick.closest('label')!.textContent, tick.checked])
const everyFix = (review: Review) => [1, 4, 9, 2].reduce((now, id) => decided(now, id, 'accept'), review)

beforeEach(() => {
  window.location.hash = '#/review/run-1'
  localStorage.setItem('docqa.reviewer', 'Asha Example')
})

// --- Accept all ------------------------------------------------------------------------------

test('accept all asks first, with a number for each check and without the flags', async () => {
  const fetch = await open(MANY)
  expect(all().textContent).toContain('4 blue fixes are left in the document.')
  await user.click(button('Accept all fixes'))
  const title = within(all()).getByRole('heading', { name: 'Which fixes should we make?' })
  expect(document.activeElement).toBe(title)
  expect(ticks()).toEqual([['Non-breaking spaces: 1', true], ['Spacing: 2', true], ['Font and size: 1', true]])
  expect(all().textContent).toContain('Red items are not included. Each one needs your decision.')
  expect(sent(fetch)).toEqual([])
})

test('accept all sends one request with every fix of the ticked checks', async () => {
  let finish = (_answer: Response) => {}
  const fetch = await open(MANY, {}, () => new Promise((resolve) => { finish = resolve }))
  await user.click(button('Accept all fixes'))
  await user.click(within(all()).getByRole('checkbox', { name: 'Font and size: 1' }))
  await user.click(button('Accept 3 fixes'))

  expect(button('Accept 3 fixes').disabled).toBe(true)
  expect(within(all()).getByRole('status').textContent).toBe('Saving…')
  expect(sent(fetch)).toEqual([{ action: 'accept', finding_ids: [1, 4, 2], reviewer: 'Asha Example' }])

  finish(Response.json(everyFix(MANY)))
  expect(await within(all()).findByText('Every blue fix has a decision.')).toBeTruthy()
  expect(within(all()).queryByRole('button', { name: 'Accept all fixes' })).toBeNull()
  expect(screen.getByText('4 of 5 decided')).toBeTruthy()
})

test('nothing can be accepted without a ticked check', async () => {
  await open({ ...REVIEW, findings: [spacing] })
  expect(all().textContent).toContain('1 blue fix is left in the document.')
  await user.click(button('Accept all fixes'))
  await user.click(within(all()).getByRole('checkbox'))
  expect(button('Accept 0 fixes').disabled).toBe(true)
})

test('a fix that the API does not offer to accept is not sent', async () => {
  const fetch = await open({ ...REVIEW, findings: [{ ...spacing, actions: ['reject'], conflicts_with: [3] }, date] }, {},
    () => Response.json(REVIEW))
  await user.click(button('Accept all fixes'))
  await user.click(button('Accept 1 fix'))
  expect(sent(fetch)[0].finding_ids).toEqual([2])
})

test.each([
  ['Cancel', () => user.click(button('Cancel'))],
  ['Escape', () => user.keyboard('{Escape}')],
])('%s closes the question, and the focus goes back', async (_name, close) => {
  const fetch = await open(MANY)
  await user.click(button('Accept all fixes'))
  await close()
  expect(document.activeElement).toBe(button('Accept all fixes'))
  expect(sent(fetch)).toEqual([])
})

test('when it is refused, the question stays open and names the check', async () => {
  const detail = 'This paragraph has tracked changes.'
  await open(MANY, {}, () => Response.json({ detail, finding_ids: [4] }, { status: 409 }))
  await user.click(button('Accept all fixes'))
  await user.click(button('Accept 4 fixes'))
  const alert = await within(all()).findByRole('alert')
  expect(alert.textContent).toBe(`${detail} This is about: Spacing. Nothing was saved.`)
  await waitFor(() => expect(button('Accept 4 fixes').disabled).toBe(false))
  expect(ticks()).toHaveLength(3)
})

test('when the server does not answer, it does not say that nothing was saved', async () => {
  await open(MANY, {}, () => new Response('', { status: 502 }))
  await user.click(button('Accept all fixes'))
  await user.click(button('Accept 4 fixes'))
  const alert = await within(all()).findByRole('alert')
  expect(alert.textContent).toBe('The server did not answer. Check that it is running, then try again.')
})

test('there is no accept all when there is nothing to accept', async () => {
  await open({ ...REVIEW, findings: [term] })
  expect(screen.queryByRole('region', { name: 'All fixes' })).toBeNull()
})

test('the name comes first', async () => {
  localStorage.clear()
  await open(MANY)
  expect(screen.queryByRole('region', { name: 'All fixes' })).toBeNull()
})

// --- After accepting all --------------------------------------------------------------------------

const heading = (name: string) => within(item()).getByRole('heading', { name })
const DONE = 'Everything is decided. Go to download to get your copy.'
const allDone = () => within(all()).queryByText((_words, element) => element?.tagName === 'P' && element.textContent === DONE)

async function acceptAll(count: string) {
  await user.click(button('Accept all fixes'))
  await user.click(button(`Accept ${count}`))
}

test('after accepting all fixes the next open item is shown', async () => {
  await open(MANY, {}, () => Response.json(everyFix(MANY)))
  vi.mocked(Element.prototype.scrollIntoView).mockClear()
  await acceptAll('4 fixes')
  await within(item()).findByText(term.issue)
  expect(document.activeElement).toBe(heading('Defined terms'))
  expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  expect(allDone()).toBeNull()
})

test('the fixes of a check that was not ticked are next', async () => {
  await open({ ...REVIEW, findings: [spacing, date] }, {},
    () => Response.json(decided({ ...REVIEW, findings: [spacing, date] }, 1, 'accept')))
  await user.click(button('Accept all fixes'))
  await user.click(within(all()).getByRole('checkbox', { name: 'Non-breaking spaces: 1' }))
  await user.click(button('Accept 1 fix'))
  await within(item()).findByText(date.issue)
  expect(document.activeElement).toBe(heading('Non-breaking spaces'))
})

test('an item that is still open itself stays selected', async () => {
  const other = { ...term, id: 5, quote: 'Paid', paragraph_index: 0, start: 0, end: 4, highlight_start: 0, highlight_end: 4, issue: 'Another flag.' }
  const review = { ...REVIEW, findings: [other, spacing, date, term] }
  await open(review, {}, () => Response.json(decided(decided(review, 1, 'accept'), 2, 'accept')))
  await user.click(highlight(/^Defined terms.*the Provider/))
  await acceptAll('2 fixes')
  await within(all()).findByText('Every blue fix has a decision.')
  expect(within(item()).getByText(term.issue)).toBeTruthy()
  expect(document.activeElement).toBe(heading('Defined terms'))
})

test('when nothing is left it says so and points to the download', async () => {
  const review = { ...REVIEW, findings: [spacing] }
  await open(review, {}, () => Response.json(decided(review, 1, 'accept')))
  await acceptAll('1 fix')
  await waitFor(() => expect(allDone()).toBeTruthy())
  expect(document.activeElement).toBe(allDone())
  const link = within(all()).getByRole('link', { name: 'Go to download' })
  expect(link.getAttribute('href')).toBe('#/download/run-1')
})

test('after a single last decision it says the same, and the focus stays on the item', async () => {
  const review = { ...REVIEW, findings: [spacing] }
  await open(review, {}, () => Response.json(decided(review, 1, 'accept')))
  await press('Accept')
  await waitFor(() => expect(allDone()).toBeTruthy())
  expect(document.activeElement).toBe(heading('Spacing'))
})

test('someone who picks another item while all fixes are being saved stays there', async () => {
  let finish = (_answer: Response) => {}
  await open(MANY, {}, () => new Promise((resolve) => { finish = resolve }))
  await acceptAll('4 fixes')
  await user.click(highlight(/^Non-breaking spaces/))
  finish(Response.json(everyFix(MANY)))
  await within(all()).findByText('Every blue fix has a decision.')
  expect(within(item()).getByText(date.issue)).toBeTruthy()
})

// --- Undo everything ---------------------------------------------------------------------------

test('undo everything asks first and sends every decision, also on flags', async () => {
  const review = decided(decided(decided(MANY, 1, 'accept'), 2, 'reject'), 3, 'not_a_problem')
  const fetch = await open(review, {}, () => Response.json(MANY))
  await user.click(button('Undo everything'))
  expect(within(all()).getByRole('heading', { name: 'Which decisions should we undo?' })).toBeTruthy()
  expect(ticks()).toEqual([['Non-breaking spaces: 1', true], ['Spacing: 1', true], ['Defined terms: 1', true]])
  expect(sent(fetch)).toEqual([])

  await user.click(within(all()).getByRole('checkbox', { name: 'Spacing: 1' }))
  await user.click(button('Undo 2 decisions'))
  expect(sent(fetch)).toEqual([{ action: 'undo', finding_ids: [2, 3], reviewer: 'Asha Example' }])
  const words = await within(all()).findByText('4 blue fixes are left in the document.')
  expect(document.activeElement).toBe(words)
  expect(within(item()).getByText(FONT.issue)).toBeTruthy() // the item that was selected before
  expect(within(all()).queryByRole('button', { name: 'Undo everything' })).toBeNull()
})

test('ticks start again each time the question is opened', async () => {
  await open(MANY)
  await user.click(button('Accept all fixes'))
  await user.click(within(all()).getByRole('checkbox', { name: 'Spacing: 2' }))
  await user.click(button('Cancel'))
  await user.click(button('Accept all fixes'))
  expect(ticks().every(([, checked]) => checked)).toBe(true)
})

// --- Typing a replacement ------------------------------------------------------------------------

const ONE_TERM = { ...REVIEW, findings: [term] }
const box = () => within(item()).getByRole<HTMLInputElement>('textbox', { name: 'Change it to' })
const confirm = () => within(item()).queryByRole('button', { name: 'Confirm' })
const final = (final_text: string) => () => Response.json({ final_text })

test('the box starts with the words in the document, and only where the API offers it', async () => {
  await open({ ...REVIEW, findings: [term, spacing] })
  expect(within(item()).queryByRole('textbox')).toBeNull() // a spacing fix comes first
  await press('Next')
  expect(box().value).toBe('the Provider')
})

test('the final text is shown before it can be confirmed', async () => {
  const review = decided(ONE_TERM, 3, 'replace', {
    changes: [{ start: 17, end: 29, text: 'the Supplier in clause\u00a07' }],
    decision: { action: 'replace', text: 'the Supplier in clause\u00a07', reviewer: 'Asha Example', at: '' } })
  const fetch = await open(ONE_TERM, {}, () => Response.json(review), final('the Supplier in clause\u00a07'))
  await user.clear(box())
  await user.type(box(), 'the Supplier in clause 7')
  expect(confirm()).toBeNull()
  await press('Change text')

  expect(await within(item()).findByText(/The document will say/)).toBeTruthy()
  expect(item().textContent).toContain('the·Supplier·in·clause°7')
  expect(sent(fetch)).toEqual([])
  await press('Confirm')
  expect(sent(fetch)).toEqual([
    { action: 'replace', finding_ids: [3], reviewer: 'Asha Example', text: 'the Supplier in clause 7' }])
  await waitFor(() => expect(item().textContent).toContain('Changed to “the Supplier in clause\u00a07”'))
})

test('Enter in the box shows the final text and never confirms', async () => {
  const fetch = await open(ONE_TERM, {}, undefined, final('Supplier'))
  await user.clear(box())
  await user.type(box(), 'Supplier{Enter}')
  await waitFor(() => expect(confirm()).toBeTruthy())
  await user.type(box(), '{Enter}')
  expect(sent(fetch)).toEqual([])
})

test('changing the text again takes the final text and Confirm away', async () => {
  await open(ONE_TERM, {}, undefined, final('Supplier'))
  await press('Change text')
  await waitFor(() => expect(confirm()).toBeTruthy())
  await user.type(box(), 's')
  expect(confirm()).toBeNull()
  expect(item().textContent).not.toContain('The document will say')
})

test('a late answer for older text is ignored', async () => {
  let finish = (_answer: Response) => {}
  await open(ONE_TERM, {}, undefined, () => new Promise((resolve) => { finish = resolve }))
  await press('Change text')
  await user.type(box(), ' Ltd')
  finish(Response.json({ final_text: 'the Provider' }))
  await new Promise((resolve) => setTimeout(resolve, 20))
  expect(confirm()).toBeNull()
})

test('text that is not allowed gives the message under the box', async () => {
  const detail = 'The new text cannot be empty.'
  await open(ONE_TERM, {}, undefined, () => Response.json({ detail }, { status: 422 }))
  await user.clear(box())
  await press('Change text')
  expect((await within(item()).findByRole('alert')).textContent).toBe(detail)
  expect(confirm()).toBeNull()
  await user.type(box(), 'S')
  expect(within(item()).queryByRole('alert')).toBeNull()
})
