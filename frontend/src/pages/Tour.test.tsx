/** The guided tour, in the whole app with a replaced API. */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { apiAnswers, madeUpResult, REPORT } from '../test-api'
import { decided, highlight, item, press, REVIEW, user } from '../test-review'

const SAMPLE = { ...REVIEW, saved_ai_answers: true }
const OWN = { ...REVIEW, run_id: 'run-2', document: 'own.docx' }
const NOT_HERE = 'You cannot see this part right now.'
const NOTE = /^This is the sample document/

const card = () => screen.queryByRole('region', { name: 'Tour' })
const inCard = (name: string) => within(card()!).queryByRole('button', { name })
const next = (name = 'Next') => user.click(inCard(name)!)
const title = () => within(card()!).getByRole('heading').textContent
const outlined = () => {
  const target = /data-tour~="([\w-]+)"/.exec(document.querySelector('style[data-tour-outline]')?.textContent ?? '')?.[1]
  return target ? document.querySelector(`[data-tour~="${target}"]`) : null
}

type Answers = Parameters<typeof apiAnswers>[0]

function answers(more: Answers = {}): Answers {
  const result = madeUpResult({ result: 'draft', undecided: [1, 2, 3], not_checked: REPORT.not_checked })
  return {
    '/sample': () => Response.json({ run_id: 'run-1' }),
    '/runs/run-1/review': () => Response.json(SAMPLE),
    '/runs/run-1': () => Response.json(REPORT),
    '/runs/run-1/result': () => Response.json(result),
    '/runs/run-1/decisions': () => Response.json(decided(SAMPLE, 1, 'accept')),
    '/check': () => Response.json({ run_id: 'run-2' }),
    '/runs/run-2/review': () => Response.json(OWN),
    '/runs/run-2': () => Response.json(REPORT),
    '/help': () => Response.json({ checks: [], known_limits: [], max_file_mb: 10, max_paragraphs: 2000 }),
    ...more,
  }
}

async function take(more: Answers = {}) {
  const fetch = apiAnswers(answers(more))
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  return fetch
}

/** Goes on with Next until this step, 1 to 12. Waits until each page is there. */
async function goTo(number: number) {
  while (!within(card()!).queryByText(`${number} of ${STEPS.length}`)) {
    await next()
    await waitFor(() => expect(within(card()!).queryByText(NOT_HERE)).toBeNull())
  }
}

const posts = (fetch: Awaited<ReturnType<typeof take>>) => fetch.mock.calls
  .filter(([, options]) => options?.method === 'POST').map(([address]) => address)

beforeEach(() => {
  window.location.hash = '#/'
  localStorage.setItem('docqa.reviewer', 'Asha Example')
})

test('it goes through all pages, highlights a real part each time, and decides nothing', async () => {
  const fetch = await take()
  for (const [at, step] of STEPS.entries()) {
    expect(within(card()!).getByText(`${at + 1} of ${STEPS.length}`)).toBeTruthy()
    expect(title()).toBe(step.title)
    expect(within(card()!).getByText(step.text)).toBeTruthy()
    await waitFor(() => expect(outlined()?.getAttribute('data-tour')?.split(' ')).toContain(step.target))
    await waitFor(() => expect(within(card()!).queryByText(NOT_HERE)).toBeNull())
    expect(card()!.contains(outlined())).toBe(false)
    expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
    expect(inCard('Skip')).toBeTruthy()
    expect(Boolean(inCard('Back'))).toBe(at > 0)
    await next(at < STEPS.length - 1 ? 'Next' : 'Finish')
  }
  expect(card()).toBeNull()
  expect(window.location.hash).toBe('#/report/run-1')
  expect(posts(fetch)).toEqual(['/sample'])
})

test('Back goes all the way back', async () => {
  await take()
  await goTo(STEPS.length)
  for (let at = STEPS.length - 1; at > 0; at--) await next('Back')
  expect(title()).toBe(STEPS[0].title)
  expect(window.location.hash).toBe('#/')
})

test('nothing on the Upload page is chosen by the tour', async () => {
  await take()
  expect(screen.getAllByRole<HTMLInputElement>('radio').some((radio) => radio.checked)).toBe(false)
})

// --- The real buttons ---

test('the real buttons work during the tour, and the tour stays where it is', async () => {
  const fetch = await take()
  await goTo(5)
  await press('Accept')
  await screen.findByRole('region', { name: 'Last decision' })
  expect(posts(fetch)).toEqual(['/sample', '/runs/run-1/decisions'])
  expect(title()).toBe(STEPS[4].title)
})

test('it works from the keyboard', async () => {
  await take()
  await user.tab() // from the title to the first button
  while (document.activeElement !== inCard('Next')) await user.tab()
  await user.keyboard('{Enter}')
  expect(title()).toBe(STEPS[1].title)
  expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
  expect(document.activeElement).toBe(screen.getByRole('heading', { level: 1 }))
})

test('Escape elsewhere on the page does not end the tour', async () => {
  await take()
  await goTo(7)
  await user.click(screen.getByRole('button', { name: 'Accept all fixes' }))
  await user.keyboard('{Escape}')
  expect(card()).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Accept all fixes' })).toBeTruthy()
})

// --- When something is missing ---

test('without a name, the name form is what is highlighted, and the tour goes on', async () => {
  localStorage.clear()
  await take()
  await goTo(5)
  expect(within(outlined() as HTMLElement).getByLabelText('Your name')).toBeTruthy()
  await next()
  await next()
  expect(title()).toBe(STEPS[6].title)
  expect(within(card()!).getByText(NOT_HERE)).toBeTruthy()
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.click(screen.getByRole('button', { name: 'Save name' }))
  await waitFor(() => expect(within(card()!).queryByText(NOT_HERE)).toBeNull()) // as soon as it is there
  await next()
  expect(title()).toBe(STEPS[7].title)
})

test('a name typed on the Upload page is there on the next page', async () => {
  localStorage.clear()
  await take()
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await goTo(3)
  expect(screen.getByText('Reviewing as Asha Example')).toBeTruthy()
})

test('emptying the name field does not wipe the remembered name', async () => {
  await take()
  await user.clear(screen.getByLabelText('Your name'))
  await goTo(3)
  expect(screen.getByText('Reviewing as Asha Example')).toBeTruthy()
})

test('when the sample cannot be opened, the page says so and still works', async () => {
  let works = false
  apiAnswers(answers({ '/sample': () => works ? Response.json({ run_id: 'run-1' })
    : Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }) }))
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  expect(card()).toBeNull()
  works = true
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  await waitFor(() => expect(card()).toBeTruthy())
  expect(screen.queryByRole('alert')).toBeNull()
})

test('the button cannot be pressed twice', async () => {
  let finish = (_answer: Response) => {}
  const fetch = apiAnswers(answers({ '/sample': () => new Promise((resolve) => { finish = resolve }) }))
  render(<App />)
  const button = screen.getByRole<HTMLButtonElement>('button', { name: 'Take the tour' })
  await user.click(button)
  expect(button.disabled).toBe(true)
  expect(screen.getByText('Opening the sample…')).toBeTruthy()
  finish(Response.json({ run_id: 'run-1' }))
  await waitFor(() => expect(card()).toBeTruthy())
  expect(posts(fetch)).toEqual(['/sample'])
})

test('when a page does not load, Next, Back and Skip still work', async () => {
  await take({ '/runs/run-1/review': () => Response.json({ detail: 'Run not found.' }, { status: 404 }) })
  await next()
  await next()
  await screen.findByText('Run not found.')
  expect(within(card()!).getByText(NOT_HERE)).toBeTruthy()
  await next()
  expect(title()).toBe(STEPS[3].title)
  await next('Back')
  expect(title()).toBe(STEPS[2].title)
  await next('Skip')
  expect(card()).toBeNull()
})

// --- Leaving the path ---

test('the tour follows the user to another page of the same document, and back', async () => {
  await take()
  await goTo(5)
  await user.click(screen.getByRole('link', { name: 'Go to download' }))
  await waitFor(() => expect(title()).toBe(STEPS[7].title))
  act(() => { window.location.hash = '#/review/run-1' }) // what the Back button of the browser does
  await waitFor(() => expect(title()).toBe(STEPS[4].title))
})

const VISITS = [
  ['Upload', 1, async () => {
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Check document' }).disabled).toBe(false)
    await user.click(screen.getByRole('radio', { name: /^US/ }))
    expect(screen.getByRole<HTMLInputElement>('radio', { name: /^US/ }).checked).toBe(true)
  }],
  ['Review', 5, async () => {
    await user.click(highlight(/^Spacing/))
    await press('Accept')
    await waitFor(() => expect(within(item()).queryByText('One space after a sentence.')).toBeNull())
  }],
  ['Download', 9, async () => {
    const link = screen.getByRole('link', { name: 'Download draft' })
    expect(link.getAttribute('href')).toBe('/runs/run-1/corrected')
  }],
  ['report', 11, async () => {
    await user.click(screen.getByRole('link', { name: 'Back to download' }))
    await screen.findByRole('heading', { level: 1, name: 'Draft' })
  }],
] as const

test.each(VISITS)('skipping on the %s page leaves a page that works', async (_name, number, works) => {
  await take()
  await goTo(number)
  await next('Skip')
  expect(card()).toBeNull()
  expect(document.querySelector('style[data-tour-outline]')).toBeNull()
  await works()
  expect(card()).toBeNull()
})

async function uploadOwn() {
  await user.click(screen.getByRole('radio', { name: /^US/ }))
  await user.click(screen.getByRole('radio', { name: /^Arial 10/ }))
  await user.upload(screen.getByLabelText('Word document'), new File(['made up'], 'engagement_letter_16.docx'))
  await user.click(screen.getByRole('button', { name: 'Check document' }))
  await screen.findByRole('heading', { level: 1, name: 'own.docx' })
}

test('a file uploaded during the tour gets a new check, and the tour ends', async () => {
  const fetch = await take()
  await goTo(2)
  await uploadOwn()
  expect(posts(fetch)).toEqual(['/sample', '/check'])
  expect(card()).toBeNull()
  expect(document.querySelector('style[data-tour-outline]')).toBeNull()
  expect(screen.queryByText(NOTE)).toBeNull()
  act(() => { window.location.hash = '#/' })
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(card()).toBeNull() // it does not come back by itself
})

test('a file uploaded after skipping the tour gets a new check', async () => {
  const fetch = await take()
  await goTo(4)
  await screen.findByText(NOTE)
  await next('Skip')
  await user.click(screen.getByRole('link', { name: 'Check another document' }))
  await screen.findByRole('heading', { name: 'Check a Word document' })
  await uploadOwn()
  expect(posts(fetch)).toEqual(['/sample', '/check'])
  expect(screen.queryByText(NOTE)).toBeNull()
})

test('someone who leaves while the sample is opening is not pulled back', async () => {
  let finish = (_answer: Response) => {}
  apiAnswers(answers({ '/sample': () => new Promise((resolve) => { finish = resolve }) }))
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  act(() => { window.location.hash = '#/review/run-2' })
  await screen.findByRole('heading', { level: 1, name: 'own.docx' })
  finish(Response.json({ run_id: 'run-1' }))
  await new Promise((resolve) => setTimeout(resolve, 20))
  expect(card()).toBeNull()
  expect(window.location.hash).toBe('#/review/run-2')
})

// --- Where the card is ---

/** jsdom draws nothing, so the test says where the highlighted part and the card are. */
function drawn(part: { top: number; bottom: number }, window: { width: number; height: number }) {
  vi.stubGlobal('innerWidth', window.width)
  vi.stubGlobal('innerHeight', window.height)
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this.matches('[data-tour-card]')) return new DOMRect(0, 0, Math.min(360, window.width - 24), 210)
    return new DOMRect(12, part.top, window.width - 24, part.bottom - part.top)
  })
}

test.each([
  ['the decision panel at the bottom of a phone', { top: 230, bottom: 733 }, { width: 360, height: 640 }, 'top-3'],
  ['a part at the top of a phone', { top: 8, bottom: 330 }, { width: 360, height: 640 }, 'bottom-3'],
  ['a part at the end of a page on a laptop', { top: 586, bottom: 704 }, { width: 1366, height: 768 }, 'top-3'],
])('the card keeps away from %s', async (_name, part, window, place) => {
  drawn(part, window)
  await take()
  expect(card()!.className.split(' ')).toContain(place)
  vi.restoreAllMocks()
})

// --- The Help page and paper ---

test('it can be started again from the Help page', async () => {
  window.location.hash = '#/help'
  apiAnswers(answers())
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(title()).toBe(STEPS[0].title)
})

test('the card and the outline are not printed', async () => {
  await take()
  expect(card()!.className).toContain('print:hidden')
  expect(document.querySelector('style[data-tour-outline]')!.textContent).toContain('@media screen')
})
