/** The one way home: the button at the top left of every page, also during the tour, and the message after closing it. */
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { apiAnswers } from '../test-api'
import { user } from '../test-review'
import { card, goTo, lit, next, rememberingApi } from '../test-tour'

const CLOSED = 'Tour closed. Carry on here, or go to Home.'
const PAGES = { upload: '#/', review: '#/review/run-1', download: '#/download/run-1', report: '#/report/run-1' }
const NUMBERS = STEPS.map((_step, at) => at + 1)

/** The button of the page, which comes first. The message after the tour has a link with the same name. */
const home = () => screen.getAllByRole<HTMLAnchorElement>('link')[0]
const message = () => document.querySelector('[data-tour-closed]')
const titleOfUpload = () => screen.findByRole('heading', { level: 1, name: 'Check a Word document' })

function looksLikeAButton(link: HTMLElement) {
  expect(link.getAttribute('aria-label')).toBe('Home') // it shows a picture of a house
  expect(link.getAttribute('href')).toBe('#/')
  expect(link.getAttribute('target')).toBeNull() // in this tab, also on the Help page
  expect(link.className).toMatch(/\bbg-white\b/)
  expect(link.className).toMatch(/\bsize-11\b/) // 44 pixels, for a finger
  expect(link.className).not.toMatch(/\bunderline\b/)
  expect(link.querySelector('svg')!.getAttribute('aria-hidden')).toBe('true')
}

/** The whole app at one step, as after a refresh there. */
async function at(number: number, chosen = {}) {
  const { page } = STEPS[number - 1]
  sessionStorage.setItem('docqa.tour', JSON.stringify({ runId: 'run-1', at: number - 1, chosen }))
  window.location.hash = PAGES[page]
  const api = rememberingApi()
  render(<App />)
  await waitFor(() => expect(lit()).not.toEqual([]))
  expect(within(card()!).getByText(`${number} of ${STEPS.length}`)).toBeTruthy()
  return api
}

beforeEach(() => localStorage.setItem('docqa.reviewer', 'Asha Example'))

// --- On every page ---

test.each([
  ['Review', '#/review/run-1', 'Review your document'], ['Preview', '#/download/run-1', 'Preview and download'],
  ['Change report', '#/report/run-1', 'Change report'], ['Help', '#/help', 'Help'],
])('the %s page starts with a Home button', async (_name, address, title) => {
  window.location.hash = address
  rememberingApi()
  render(<App />)
  await screen.findByRole('heading', { level: 1, name: title })
  looksLikeAButton(home())
  expect(screen.queryByRole('link', { name: /^Check a(nother)? document$/ })).toBeNull()
  await user.click(home())
  const heading = await titleOfUpload()
  expect(window.location.hash).toBe('#/')
  expect(document.activeElement).toBe(heading)
  expect(message()).toBeNull()
})

test.each(['#/review/run-1', '#/download/run-1', '#/report/run-1'])('so do the loading and the error page of %s', async (address) => {
  window.location.hash = address
  let fail = () => {}
  const answer = () => new Promise<Response>((resolve) => {
    const before = fail
    fail = () => { before(); resolve(Response.json({ detail: 'Run not found.' }, { status: 404 })) }
  })
  apiAnswers({
    '/runs/run-1/status': answer, '/runs/run-1/review': answer, '/runs/run-1': answer, '/runs/run-1/result': answer,
  })
  render(<App />)
  expect(screen.getByRole('status').textContent).toMatch(/…$/)
  looksLikeAButton(home())
  await act(async () => fail())
  expect((await screen.findByRole('alert')).textContent).toBe('Run not found.')
  looksLikeAButton(home())
  expect(screen.queryByRole('link', { name: 'Check another document' })).toBeNull()
  await user.click(home())
  await titleOfUpload()
})

test('the Upload page is home, so it has no button outside the tour', () => {
  rememberingApi()
  render(<App />)
  expect(screen.queryByRole('link', { name: 'Home' })).toBeNull()
})

test('Back to review and Back to preview are still there', async () => {
  window.location.hash = '#/download/run-1'
  rememberingApi()
  render(<App />)
  expect((await screen.findByRole('link', { name: 'Back to review' })).getAttribute('href')).toBe('#/review/run-1')
  await user.click(screen.getByRole('link', { name: 'View report' }))
  expect((await screen.findByRole('link', { name: 'Back to preview' })).getAttribute('href')).toBe('#/download/run-1')
})

// --- During the tour ---

test.each(NUMBERS)('step %i: Home is above the dimmed page, and ends the tour', async (number) => {
  await at(number, { documentType: 'european' })
  looksLikeAButton(home())
  expect(home().className).toMatch(/\bfixed\b.*\bz-20\b/) // it stays when the page scrolls. The dimming has z-10
  await user.click(home())
  const heading = await titleOfUpload()
  expect(window.location.hash).toBe('#/')
  expect(document.activeElement).toBe(heading)
  await new Promise((resolve) => setTimeout(resolve, 50))
  expect(card()).toBeNull() // it does not start again
  expect(document.querySelector('[data-tour-spotlight]')).toBeNull()
  expect(sessionStorage.getItem('docqa.tour')).toBeNull()
  expect(screen.queryByText(/^Tour (closed|finished)/)).toBeNull()
  const chosen = screen.getAllByRole<HTMLSelectElement>('combobox').map(({ value }) => value)
  expect(chosen).toEqual(['european', ''])
})

test('after Home, the Back button of the browser does not bring the tour back', async () => {
  await at(7)
  await user.click(home())
  await titleOfUpload()
  act(() => { window.location.hash = PAGES.review })
  await screen.findByRole('heading', { level: 1, name: 'Review your document' })
  expect(card()).toBeNull()
})

test('Home in another tab leaves the tour here alone', async () => {
  await at(7)
  fireEvent.click(home(), { ctrlKey: true })
  expect(card()).toBeTruthy()
  fireEvent.click(home(), { metaKey: true })
  expect(card()).toBeTruthy()
})

// --- Closing the tour early ---

test.each(NUMBERS)('step %i: closing stays on the page and says how to go on', async (number) => {
  await at(number)
  const address = window.location.hash
  const live = [...document.querySelectorAll('[aria-live="polite"]')].filter((region) => region.textContent === '')
  if (number % 2) await next('Close tour')
  else await user.keyboard('{Escape}')
  expect(card()).toBeNull()
  expect(window.location.hash).toBe(address)
  const isHome = STEPS[number - 1].page === 'upload'
  expect(message()!.textContent).toBe(isHome ? 'Tour closed.' : CLOSED)
  expect(live.some((region) => region.contains(message()))).toBe(true) // it was there before, or it would not be read out
  if (isHome) { // no way home is needed here
    expect(within(message() as HTMLElement).queryByRole('link')).toBeNull()
    await user.click(screen.getByRole('heading', { level: 1 }))
    await waitFor(() => expect(message()).toBeNull())
    return
  }
  const link = within(message() as HTMLElement).getByRole('link', { name: 'Home' })
  expect(link.className).toMatch(/\bunderline\b/)
  await user.click(link)
  const heading = await titleOfUpload()
  expect(window.location.hash).toBe('#/')
  expect(document.activeElement).toBe(heading)
  await waitFor(() => expect(message()).toBeNull())
  expect(card()).toBeNull()
})

test('the message goes away at the next click, which still does its work', async () => {
  await at(8)
  await next('Close tour')
  expect(message()).toBeTruthy()
  await user.keyboard('{Tab}') // not a click
  expect(message()).toBeTruthy()
  await user.click(screen.getByRole('button', { name: 'Apply fix' }))
  await waitFor(() => expect(message()).toBeNull())
  expect(await screen.findByText(/findings left to review/)).toBeTruthy()
})

test('it also goes away when the page changes without a click', async () => {
  await at(11)
  await user.keyboard('{Escape}')
  expect(message()).toBeTruthy()
  act(() => { window.location.hash = PAGES.review }) // the Back button of the browser
  await screen.findByRole('heading', { level: 1, name: 'Review your document' })
  expect(message()).toBeNull()
})

test('Finish has its own message, and a new tour starts without the old one', async () => {
  await at(1)
  await next('Close tour')
  await user.click(screen.getByRole('button', { name: /^Take the guided tour/ }))
  await waitFor(() => expect(card()).toBeTruthy())
  expect(message()).toBeNull()
  await goTo(STEPS.length)
  await next('Finish')
  expect(screen.getByText('Tour finished. Now try your own document.')).toBeTruthy()
  expect(message()).toBeNull()
})

test('the message is not printed', async () => {
  await at(13)
  await next('Close tour')
  expect(message()!.className).toContain('print:hidden')
})
