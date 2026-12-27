/** The Review page while its document is being checked, and when there will be no result. */
import { render, screen, waitFor } from '@testing-library/react'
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
const waiting = () => screen.findByText('Checking your document…')
const opened = () => screen.findByRole('heading', { name: 'letter.docx' })

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  window.location.hash = '#/review/run-1'
})
afterEach(() => { vi.useRealTimers() })

test('the page waits for the check, and then opens the document', async () => {
  const { api, asked } = open(checking)
  await waiting()
  expect(screen.getByRole('status').textContent).toContain('Checking your document…')
  expect(asked('/review')).toBe(0)
  api.status = ready
  await vi.advanceTimersByTimeAsync(2000)
  await opened()
})

test('while it waits, the page says that the link can be kept', async () => {
  open(checking)
  await waiting()
  expect(screen.getByRole('status').textContent).toContain('You can close this page. Keep its link, and open it later to come back.')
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
  await vi.advanceTimersByTimeAsync(2000)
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

test('a refused document gives the reason, and nothing to press', async () => {
  open(state('refused', 'Document has 2001 paragraphs; the limit is 2000.'))
  expect((await screen.findByRole('alert')).textContent).toBe('Document has 2001 paragraphs; the limit is 2000.')
  expect(screen.queryByRole('button', { name: 'Check again' })).toBeNull()
})

test('leaving the page ends the waiting', async () => {
  const { asked } = open(checking)
  await waiting()
  window.location.hash = '#/'
  await screen.findByRole('button', { name: 'Check document' })
  const before = asked('/status')
  await vi.advanceTimersByTimeAsync(10_000)
  expect(asked('/status')).toBe(before)
})
