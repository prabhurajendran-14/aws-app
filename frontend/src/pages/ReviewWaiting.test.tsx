/** The Review page while its document is being checked, and when there will be no result. */
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpReview, ready, REPORT } from '../test-api'

const STOPPED = 'The check stopped before it was finished.'
const user = userEvent.setup({ advanceTimers: (time) => vi.advanceTimersByTime(time) })
const state = (name: string, message: string | null = null) => () => Response.json({ state: name, message })
const checking = state('checking')
const failed = state('failed', STOPPED)

/** status: what the API says at that moment. A test changes it. */
function open(status: () => Response, again: () => Response = () => Response.json({ run_id: 'run-1' }, { status: 202 })) {
  const api = { status, again }
  const fetch = apiAnswers({
    '/runs/run-1/status': () => api.status(),
    '/runs/run-1/check': () => api.again(),
    '/runs/run-1/review': () => Response.json(madeUpReview()),
    '/runs/run-1': () => Response.json(REPORT),
  })
  render(<App />)
  return { api, asked: (path: string) => fetch.mock.calls.filter(([address]) => address === `/runs/run-1${path}`).length }
}
const againButton = () => screen.findByRole('button', { name: 'Check again' })
const waiting = () => screen.findByRole('heading', { name: 'Checking your document' })
const noConnection = () => { throw new TypeError('Failed to fetch') }
const seconds = (count: number) => act(() => vi.advanceTimersByTimeAsync(count * 1000))
const NO_ANSWER = 'The server did not answer. Check that it is running, then try again.'
const TRYING = 'Trying to reach the server again…'
const NOTE = 'This can take a few minutes. You can close this page. Keep its link, and open it later to come back.'
const opened = () => screen.findByRole('heading', { name: 'letter.docx' })

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  window.location.hash = '#/review/run-1'
})
afterEach(() => { vi.useRealTimers() })

test('the page waits for the check, and then opens the document', async () => {
  const { api, asked } = open(checking)
  await waiting()
  expect(asked('/review')).toBe(0)
  api.status = ready
  await seconds(2)
  await opened()
})

test('while it waits, the page says that the link can be kept, and shows no percentage', async () => {
  open(checking)
  const heading = await waiting()
  await waitFor(() => expect(document.activeElement).toBe(heading)) // so a screen reader reads it, with the sentences
  expect(screen.getByRole('heading', { description: NOTE })).toBe(heading)
  expect(screen.getByRole('main').textContent).not.toMatch(/%/)
  expect(screen.queryByRole('progressbar')).toBeNull()
})

test('the bar moves only for people who have not switched movement off', async () => {
  open(checking)
  await waiting()
  const bar = document.querySelector('[data-waiting-bar]')!
  expect(bar.className).toMatch(/(^| )bg-primary( |$)/)
  expect(bar.className.split(' ').filter((name) => name.includes('animate'))).toEqual(['motion-safe:animate-waiting'])
  expect(bar.closest('[aria-hidden="true"]')).toBeTruthy()
})

test('nothing on the page changes while the answer stays the same', async () => {
  open(checking)
  await waiting()
  await seconds(1)
  let changes = 0
  const watcher = new MutationObserver((found) => { changes += found.length })
  watcher.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true })
  await seconds(20)
  watcher.disconnect()
  expect(changes).toBe(0)
})

test('the link can be copied with the keyboard, and the page says so for a moment', async () => {
  const writeText = vi.fn(async () => {})
  vi.stubGlobal('navigator', { clipboard: { writeText } })
  open(checking)
  const heading = await waiting()
  await waitFor(() => expect(document.activeElement).toBe(heading))
  await user.tab()
  const button = screen.getByRole('button', { name: 'Copy link' })
  expect(document.activeElement).toBe(button)
  await user.keyboard('{Enter}')
  expect(writeText.mock.calls).toEqual([[window.location.href]])
  await waitFor(() => expect(button.textContent).toBe('Copied'))
  expect(screen.getAllByText('Copied').filter((one) => one.closest('[aria-live]'))).toHaveLength(1) // read out once
  expect(document.activeElement).toBe(button)
  await seconds(4)
  expect(screen.queryByText('Copied')).toBeNull()
  expect(button.textContent).toBe('Copy link')
})

test.each([
  ['refuses', { writeText: async () => { throw new DOMException('no', 'NotAllowedError') } }],
  ['cannot copy at all', undefined], // an address without https
])('when the browser %s, the page says how to keep the link', async (_name, clipboard) => {
  vi.stubGlobal('navigator', { clipboard })
  open(checking)
  await waiting()
  await user.click(screen.getByRole('button', { name: 'Copy link' }))
  expect(await screen.findByText('The link could not be copied. Copy the address of this page in your browser.')).toBeTruthy()
  expect(screen.queryByText('Copied')).toBeNull()
})

test('without an answer the page says that it is trying, and stops saying so when there is one', async () => {
  const { api } = open(checking)
  await waiting()
  api.status = noConnection
  await seconds(5)
  expect(screen.queryByText(TRYING)).toBeNull()
  await seconds(4)
  const trying = screen.getByText(TRYING)
  expect(trying.closest('[aria-live]')).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Checking your document' })).toBeTruthy() // the rest stays
  api.status = checking
  await seconds(3)
  expect(screen.queryByText(TRYING)).toBeNull()
})

test('when the page gives up, Try again goes on waiting', async () => {
  const { api, asked } = open(checking)
  await waiting()
  api.status = noConnection
  await seconds(64)
  expect(screen.getByRole('alert').textContent).toBe(NO_ANSWER)
  expect(screen.queryByText(TRYING)).toBeNull()
  const before = asked('/status')
  await seconds(10)
  expect(asked('/status')).toBe(before)

  api.status = checking
  await user.tab()
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Try again' }))
  await user.keyboard('{Enter}')
  const heading = await waiting()
  await waitFor(() => expect(document.activeElement).toBe(heading)) // the button is gone
  expect(screen.queryByRole('alert')).toBeNull()
  expect(asked('/check')).toBe(0) // it waits for the same check
  api.status = ready
  await seconds(2)
  await opened()
})

test('a document that is ready but could not be opened has Try again too', async () => {
  let works = false
  const answer = (body: object) => () => works ? Response.json(body) : new Response('', { status: 502 })
  apiAnswers({ '/runs/run-1/review': answer(madeUpReview()), '/runs/run-1': answer(REPORT) })
  render(<App />)
  const button = await screen.findByRole('button', { name: 'Try again' })
  works = true
  await user.click(button)
  await opened()
})

test('an unknown document has nothing to press', async () => {
  open(() => Response.json({ detail: 'Run not found.' }, { status: 404 }))
  expect((await screen.findByRole('alert')).textContent).toBe('Run not found.')
  expect(screen.queryByRole('button')).toBeNull()
})

test.each([
  ['the waiting', checking, 'Copy link'], ['a check that stopped', failed, 'Check again'],
])('%s is in the same white card on the pale background', async (_name, status, button) => {
  open(status)
  const card = (await screen.findByRole('button', { name: button })).closest('[data-card]')!
  expect(card.className).toMatch(/\bbg-white\b/)
  expect(card.parentElement).toBe(screen.getByRole('main'))
  expect(card.parentElement!.className).toMatch(/\bbg-desk\b/)
})

test('someone who comes back with the link finds the document', async () => {
  open(ready)
  await opened()
})

test('a check that stopped says so, and can be done again', async () => {
  const { api, asked } = open(failed)
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(STOPPED)
  await waitFor(() => expect(document.activeElement).toBe(alert)) // just after it is drawn

  api.status = checking
  await user.click(await againButton())
  await waiting()
  expect(asked('/check')).toBe(1)
  expect(screen.queryByRole('button', { name: 'Check again' })).toBeNull() // it cannot be pressed twice
  expect(screen.queryByRole('alert')).toBeNull()

  api.status = ready
  await seconds(2)
  await opened()
})

test('when someone else was first, the page waits for their check', async () => {
  const { api } = open(failed, () => Response.json({ detail: 'This document is still being checked.' }, { status: 409 }))
  const button = await againButton()
  api.status = checking
  await user.click(button)
  await waiting()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('when checking again does not work, the message is shown and the button stays', async () => {
  const { api } = open(failed, () => Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }))
  await user.click(await againButton())
  expect((await screen.findByText('Something went wrong on the server. Try again.')).getAttribute('role')).toBe('alert')
  api.again = () => Response.json({ run_id: 'run-1' }, { status: 202 })
  api.status = ready
  await user.click(await againButton())
  await opened()
})

test('when too many documents are being checked, the message is shown and the button stays', async () => {
  const words = 'Too many documents are being checked. Try again in a minute.'
  const { api } = open(failed, () => Response.json({ detail: words }, { status: 429 }))
  await user.click(await againButton())
  expect((await screen.findByText(words)).getAttribute('role')).toBe('alert')
  api.again = () => Response.json({ run_id: 'run-1' }, { status: 202 })
  api.status = ready
  await user.click(await againButton())
  await opened()
})

test('a refused document gives the reason, and nothing to press', async () => {
  open(state('refused', 'Document has 2001 paragraphs; the limit is 2000.'))
  expect((await screen.findByRole('alert')).textContent).toBe('Document has 2001 paragraphs; the limit is 2000.')
  expect(screen.queryByRole('button', { name: 'Check again' })).toBeNull()
})

test('a deleted document says so, and nothing to press', async () => {
  const { asked } = open(state('gone', 'This document has been deleted.'))
  expect((await screen.findByRole('alert')).textContent).toBe('This document has been deleted.')
  expect(screen.queryByRole('button')).toBeNull()
  expect(asked('/review')).toBe(0)
})

test('leaving the page ends the waiting', async () => {
  const { asked } = open(checking)
  await waiting()
  window.location.hash = '#/'
  await screen.findByRole('button', { name: 'Check document' })
  const before = asked('/status')
  await seconds(10)
  expect(asked('/status')).toBe(before)
})
