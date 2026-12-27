/** The guided tour, in the whole app with a replaced API. */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { partsOf } from '../lib/spotlight'
import { STEPS } from '../lib/tour'
import { apiAnswers, madeUpResult, REPORT } from '../test-api'
import { decided, highlight, item, itemButtons, press, REVIEW, user } from '../test-review'
import { reduceMotion } from '../test-setup'

const SAMPLE = { ...REVIEW, saved_ai_answers: true }
const OWN = { ...REVIEW, run_id: 'run-2', document: 'own.docx' }
const NOT_HERE = 'You cannot see this part right now.'
const NOTE = /^This is the sample document/

const card = () => screen.queryByRole('region', { name: 'Tour' })
const inCard = (name: string) => within(card()!).queryByRole('button', { name })
const next = (name = 'Next') => user.click(inCard(name)!)
const title = () => within(card()!).getByRole('heading').textContent
const close = () => next('Close tour')
/** The parts that are bright now. */
const lit = () => {
  const name = document.querySelector('[data-tour-spotlight]')?.getAttribute('data-lit')
  return name ? partsOf(name) : []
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
    await waitFor(() => expect(lit()).not.toEqual([]))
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
    await waitFor(() => expect(lit()).toHaveLength(step.target === 'marks' ? 2 : 1))
    expect(within(card()!).queryByText(NOT_HERE)).toBeNull()
    expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
    expect(inCard('Close tour')).toBeTruthy()
    expect(Boolean(inCard('Back'))).toBe(at > 0)
    await next(at < STEPS.length - 1 ? 'Next' : 'Finish')
  }
  expect(card()).toBeNull()
  expect(window.location.hash).toBe('#/')
  expect(posts(fetch)).toEqual(['/sample'])
})

test('Finish leads to an own document', async () => {
  const fetch = await take()
  await goTo(STEPS.length)
  await next('Finish')
  const heading = screen.getByRole('heading', { level: 1, name: 'Check a Word document' })
  expect(document.activeElement).toBe(heading)
  const message = screen.getByText('Tour finished. Now try your own document.')
  expect(heading.getAttribute('aria-describedby')).toBe(message.id) // read together with the title
  await uploadOwn()
  expect(posts(fetch)).toEqual(['/sample', '/check'])
  expect(screen.queryByText(NOTE)).toBeNull()
  act(() => { window.location.hash = '#/' })
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(screen.queryByText(/^Tour finished/)).toBeNull() // only once
})

// --- What it points at ---

test('it points at small parts', async () => {
  await take()
  await goTo(2)
  expect(within(lit()[0]).getAllByRole('group').map((group) => group.querySelector('legend')!.textContent))
    .toEqual(['Document type', 'Body font'])
  expect(within(lit()[0]).queryByLabelText('Your name')).toBeNull()
  await goTo(3)
  expect(within(lit()[0]).getAllByRole('button')).toHaveLength(3)
  expect(lit()[0].textContent).not.toContain('Passed')
  await goTo(4)
  expect(lit()).toEqual([highlight(/^Spacing/), highlight(/^Defined terms/)])
  await goTo(5)
  expect(within(lit()[0]).getAllByRole('button').map((button) => button.textContent))
    .toEqual(['Accept', 'Reject', 'Previous', 'Next'])
  await goTo(9)
  expect(lit()[0].textContent).toMatch(/^Draft.*decision/)
  expect(within(lit()[0]).queryByRole('link')).toBeNull()
  await goTo(10)
  expect(within(lit()[0]).getAllByRole('link').map((link) => link.textContent)).toEqual(['Change report', 'Download draft'])
})

test('step 6 selects a red item, and Back a blue one. Nothing is decided', async () => {
  const fetch = await take()
  await goTo(5)
  expect(itemButtons()).toContain('Accept')
  await next()
  expect(within(item()).getByRole('heading').textContent).toBe('Defined terms')
  await waitFor(() => expect(lit()[0]?.textContent).toContain('Correct in Word'))
  expect(lit()[0].textContent).toContain('Not a problem')
  expect(lit()[0].textContent).not.toContain('Previous')
  expect(title()).toBe(STEPS[5].title)
  expect(document.activeElement).toBe(within(card()!).getByRole('heading')) // not taken by the item
  await next('Back')
  expect(itemButtons()).toContain('Accept')
  expect(posts(fetch)).toEqual(['/sample'])
})

test('someone who picks another item at step 6 keeps it', async () => {
  await take()
  await goTo(6)
  await user.click(highlight(/^Spacing/))
  expect(within(item()).getByRole('heading').textContent).toBe('Spacing')
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy() // the red buttons
})

test('a red item that is decided is not selected again', async () => {
  await take({ '/runs/run-1/review': () => Response.json({ ...decided(SAMPLE, 3, 'not_a_problem'), saved_ai_answers: true }) })
  await goTo(5)
  await next()
  expect(within(item()).getByRole('heading').textContent).toBe('Spacing')
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy()
})

// --- The spotlight ---

test('the dimmed page cannot be clicked, so the page below it can', async () => {
  await take()
  const spotlight = document.querySelector('[data-tour-spotlight]')!
  expect(spotlight.getAttribute('class')).toContain('pointer-events-none')
  expect(spotlight.getAttribute('aria-hidden')).toBe('true')
})

test('nothing is dimmed while the part is out of sight', async () => {
  let top = 100
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => new DOMRect(50, top, 200, 50))
  await take()
  await waitFor(() => expect(lit()).not.toEqual([]))
  top = -500 // the user scrolled
  await waitFor(() => expect(lit()).toEqual([]))
  expect(within(card()!).queryByText(NOT_HERE)).toBeNull() // it can be scrolled back
  top = 100
  await waitFor(() => expect(lit()).not.toEqual([]))
  vi.restoreAllMocks()
})

/** Every outline that is drawn in half a second after Next, with the parts at made-up places. */
async function outlinesAfterNext() {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    return new DOMRect(50, this.matches('[data-tour="choices"]') ? 400 : 100, 200, 50)
  })
  await take()
  await waitFor(() => expect(lit()).not.toEqual([]))
  const drawn = new Set<string>()
  const watch = new MutationObserver(() => drawn.add(document.querySelector('[data-tour-spotlight] [data-ring]')!.getAttribute('d')!))
  watch.observe(document.querySelector('[data-tour-spotlight]')!, { attributes: true, subtree: true, attributeFilter: ['d'] })
  await next()
  await new Promise((resolve) => setTimeout(resolve, 500))
  watch.disconnect()
  vi.restoreAllMocks()
  return drawn.size
}

test('the spotlight glides to the next part', async () => {
  reduceMotion(false)
  expect(await outlinesAfterNext()).toBeGreaterThan(5)
})

test('with reduced motion it is there at once', async () => {
  expect(await outlinesAfterNext()).toBe(1)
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

test('the arrow keys go back and forward', async () => {
  await take()
  await user.keyboard('{ArrowRight}')
  expect(title()).toBe(STEPS[1].title)
  expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
  await user.click(screen.getByText('Document type')) // the focus is not in the card
  await user.keyboard('{ArrowLeft}')
  expect(title()).toBe(STEPS[0].title)
  await user.keyboard('{ArrowLeft}') // nothing before the first
  expect(title()).toBe(STEPS[0].title)
})

test('the arrow keys keep their own work in a field, a choice and the browser', async () => {
  await take()
  await user.click(screen.getByLabelText('Your name'))
  await user.keyboard('{ArrowLeft}{ArrowRight}')
  await user.click(screen.getByRole('radio', { name: /^US/ }))
  await user.keyboard('{ArrowRight}')
  await user.click(within(card()!).getByRole('heading'))
  await user.keyboard('{Alt>}{ArrowRight}{/Alt}')
  expect(title()).toBe(STEPS[0].title)
})

test('the right arrow does not finish the tour', async () => {
  await take()
  await goTo(STEPS.length)
  await user.keyboard('{ArrowRight}')
  expect(title()).toBe(STEPS[STEPS.length - 1].title)
})

test('Tab leaves the card, so that the whole page can be reached', async () => {
  await take()
  await goTo(5)
  await user.tab()
  expect(document.activeElement).toBe(inCard('Back'))
  await user.tab({ shift: true })
  expect(card()!.contains(document.activeElement)).toBe(false)
  act(() => inCard('Close tour')!.focus())
  await user.tab()
  expect(card()!.contains(document.activeElement)).toBe(false)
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

test('Escape closes a question on the page first, and then the tour', async () => {
  await take()
  await goTo(7)
  await user.click(screen.getByRole('button', { name: 'Accept all fixes' }))
  await user.keyboard('{Escape}')
  expect(card()).toBeTruthy()
  const button = screen.getByRole('button', { name: 'Accept all fixes' })
  expect(document.activeElement).toBe(button)
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
  expect(document.activeElement).toBe(button) // the user stays there
})

// --- When something is missing ---

test('without a name, the name form is what is highlighted, and the tour goes on', async () => {
  localStorage.clear()
  await take()
  await goTo(5)
  expect(within(lit()[0]).getByLabelText('Your name')).toBeTruthy()
  await next()
  await next()
  expect(title()).toBe(STEPS[6].title)
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy()
  expect(lit()).toEqual([])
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

test('when a page does not load, Next, Back and the X still work', async () => {
  await take({ '/runs/run-1/review': () => Response.json({ detail: 'Run not found.' }, { status: 404 }) })
  await next()
  await next()
  await screen.findByText('Run not found.')
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy()
  await next()
  expect(title()).toBe(STEPS[3].title)
  await next('Back')
  expect(title()).toBe(STEPS[2].title)
  await close()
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

test.each(VISITS)('closing on the %s page leaves a page that works', async (_name, number, works) => {
  await take()
  await goTo(number)
  await close()
  expect(card()).toBeNull()
  expect(document.querySelector('[data-tour-spotlight]')).toBeNull()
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
  expect(document.querySelector('[data-tour-spotlight]')).toBeNull()
  expect(screen.queryByText(NOTE)).toBeNull()
  act(() => { window.location.hash = '#/' })
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(card()).toBeNull() // it does not come back by itself
})

test('a file uploaded after closing the tour gets a new check', async () => {
  const fetch = await take()
  await goTo(4)
  await screen.findByText(NOTE)
  await close()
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

// --- The Help page and paper ---

test('it can be started again from the Help page', async () => {
  window.location.hash = '#/help'
  apiAnswers(answers())
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(title()).toBe(STEPS[0].title)
})

test('the card and the spotlight are not printed', async () => {
  await take()
  expect(card()!.className).toContain('print:hidden')
  expect(document.querySelector('[data-tour-spotlight]')!.getAttribute('class')).toContain('print:hidden')
})
