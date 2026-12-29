/** The guided tour, in the whole app with a replaced API. */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { apiAnswers, madeUpResult, REPORT } from '../test-api'
import { decided, highlight, item, itemButtons, press, REVIEW, user } from '../test-review'
import { reduceMotion } from '../test-setup'
import { card, goTo, inCard, lit, next, rememberingApi, title } from '../test-tour'

const SAMPLE = { ...REVIEW, saved_ai_answers: true }
const OWN = { ...REVIEW, run_id: 'run-2', document: 'own.docx' }
const NOT_HERE = 'You cannot see this part right now.'
const NOTE = /^This is the sample document/
const close = () => next('Close tour')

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
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  return fetch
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
    await waitFor(() => expect(lit()).toHaveLength(step.title === 'Green and amber' ? 2 : 1))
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

test('deleting the sample ends the tour, because there is nothing left to show', async () => {
  await take()
  await goTo(12)
  apiAnswers(answers({ '/runs/run-1': () => Response.json({ state: 'gone' }) }))
  await user.click(screen.getByRole('button', { name: 'Delete document' }))
  await user.click(screen.getByRole('button', { name: 'Yes, delete it' }))
  const message = await screen.findByText(/^Deleted\./)
  expect(card()).toBeNull()
  expect(document.activeElement).toBe(message)
  expect(sessionStorage.length).toBe(0) // a refresh does not bring it back
})

test('Escape first closes the question about deleting, and then the tour', async () => {
  await take()
  await goTo(12)
  await user.click(screen.getByRole('button', { name: 'Delete document' }))
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('button', { name: 'Keep it' })).toBeNull()
  expect(card()).toBeTruthy()
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
})

// --- What it points at ---

test('it points at small parts', async () => {
  await take()
  await goTo(3)
  expect(within(lit()[0]).getAllByRole('combobox')).toEqual([screen.getByLabelText('Document type'), screen.getByLabelText('Body font')])
  expect(within(lit()[0]).queryByLabelText('Your name')).toBeNull()
  await goTo(4)
  expect(within(lit()[0]).getByLabelText('Word document')).toBeTruthy()
  expect(within(lit()[0]).queryByRole('button', { name: 'Check document' })).toBeNull()
  await goTo(5)
  expect(within(lit()[0]).getAllByRole('link').map((link) => link.getAttribute('aria-label')))
    .toEqual(['Open Non-breaking spaces', 'Open Spacing', 'Open Defined terms'])
  expect(lit()[0].textContent).not.toContain('passed')
  await goTo(6)
  expect(lit().map((part) => [part.closest('[role=group]')!.getAttribute('aria-label'), part.textContent]))
    .toEqual([['Non-breaking spaces', '1 fix left'], ['Defined terms', '1 needs you']])
  await goTo(7)
  expect(within(lit()[0]).getAllByRole('button').map((button) => button.textContent)).toEqual(['Apply all 2 rule fixes'])
  await goTo(8)
  expect(within(lit()[0]).getAllByRole('button').map((button) => button.textContent)).toEqual(['Apply fix', 'Keep original'])
  await goTo(11)
  expect(lit()[0].textContent).toMatch(/^Draft.*decision/)
  expect(within(lit()[0]).queryByRole('link')).toBeNull()
  await goTo(12)
  expect(within(lit()[0]).getAllByRole('link').map((link) => link.textContent)).toEqual(['Download draft ↓', 'View report'])
  await goTo(15)
  expect(lit()).toEqual([screen.getByRole('region', { name: 'Summary' })])
})

test('step 9 opens an amber finding, and Back a green one. Nothing is decided', async () => {
  const fetch = await take()
  await goTo(8)
  expect(itemButtons()).toContain('Apply fix')
  await next()
  await screen.findByRole('heading', { level: 2, name: 'Defined terms' })
  await waitFor(() => expect(lit()[0]?.textContent).toContain('Replace wording'))
  expect(lit()[0].textContent).toContain('Keep as written')
  expect(lit()[0].textContent).not.toContain('Previous')
  expect(title()).toBe(STEPS[8].title)
  expect(document.activeElement).toBe(within(card()!).getByRole('heading')) // not taken by the finding
  await next('Back')
  await screen.findByRole('heading', { level: 2, name: 'Spacing' })
  expect(itemButtons()).toContain('Apply fix')
  expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
  expect(posts(fetch)).toEqual(['/sample'])
})

test('Back from an opened check shows all checks again', async () => {
  await take()
  await goTo(8)
  await next('Back')
  await waitFor(() => expect(lit()[0]?.textContent).toContain('Apply all 2 rule fixes'))
  expect(window.location.hash).toBe('#/review/run-1')
  expect(document.activeElement).toBe(within(card()!).getByRole('heading')) // not taken by the check that was open
})

test('a check that was opened at step 5 is closed again for step 6', async () => {
  await take()
  await goTo(5)
  await user.click(screen.getByRole('link', { name: 'Open Spacing' }))
  await screen.findByRole('heading', { level: 2, name: 'Spacing' })
  expect(title()).toBe(STEPS[4].title)
  await next()
  await waitFor(() => expect(lit()).toHaveLength(2))
  expect(window.location.hash).toBe('#/review/run-1')
})

test('someone who opens another check at step 9 keeps it', async () => {
  await take()
  await goTo(9)
  await user.click(screen.getByRole('link', { name: 'Back to checks' }))
  await user.click(await screen.findByRole('link', { name: 'Open Spacing' }))
  await screen.findByRole('heading', { level: 2, name: 'Spacing' })
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy() // the amber buttons
  expect(itemButtons()).toContain('Apply fix')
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

test('a part that grows is brought into view again, and one that the user scrolls away is not', async () => {
  let [top, height] = [100, 50]
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => new DOMRect(50, top, 200, height))
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(() => height)
  await take()
  await waitFor(() => expect(lit()).not.toEqual([]))
  const page = document.documentElement
  const before = page.scrollTop
  const wait = () => new Promise((resolve) => setTimeout(resolve, 100))
  top = 700
  await wait()
  expect(page.scrollTop).toBe(before)
  height = 300 // such as a field that opens
  await wait()
  expect(page.scrollTop).toBeGreaterThan(before)
  vi.restoreAllMocks()
})

/** Every outline that is drawn in 30 frames after Next, with the parts at made-up places. The clock moves
 * 16 ms with each frame, so a busy computer, which draws fewer frames in a second, counts the same outlines. */
async function outlinesAfterNext() {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    return new DOMRect(50, this.matches('[data-tour="choices"]') ? 400 : 100, 200, 50)
  })
  await take()
  await goTo(2) // the welcome and step 2 are about the same part
  // The first frame of a step writes its outline, even when it is the one that is there already. On a busy computer
  // that frame of step 2 can come late, and it would be counted as well.
  await new Promise(requestAnimationFrame)
  const drawn = new Set<string>()
  const watch = new MutationObserver(() => drawn.add(document.querySelector('[data-tour-spotlight] [data-ring]')!.getAttribute('d')!))
  watch.observe(document.querySelector('[data-tour-spotlight]')!, { attributes: true, subtree: true, attributeFilter: ['d'] })
  let time = performance.now()
  vi.spyOn(performance, 'now').mockImplementation(() => time)
  await next()
  for (let frame = 0; frame < 30; frame++) {
    await new Promise(requestAnimationFrame)
    time += 16
  }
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

test('each step begins at its title, also when the text of the one before was scrolled', async () => {
  await take()
  await goTo(4)
  const text = card()!.querySelector('[data-tour-scrolls]')!
  text.scrollTop = 80
  await next('Which files can I use?')
  expect(text.scrollTop).toBe(80) // a question opens where it is
  await next()
  expect(text.scrollTop).toBe(0)
})

test.each([[true, 'instant'], [false, 'smooth']])('an opened answer is scrolled into view inside the card. Less motion: %s', async (less, behavior) => {
  reduceMotion(less)
  await take()
  await goTo(4)
  const text = card()!.querySelector<HTMLElement>('[data-tour-scrolls]')!
  const scrolled = vi.fn()
  text.scrollTo = scrolled
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this === text) return new DOMRect(0, 100, 300, 150)
    return this.matches('[data-opened-question]') ? new DOMRect(0, 200, 300, 110) : new DOMRect(0, 0, 300, 50)
  })
  await next('Which files can I use?')
  vi.restoreAllMocks()
  expect(scrolled.mock.calls).toEqual([[{ top: 60, behavior }]]) // it ended 60 pixels below the text
})

test('Back goes all the way back', async () => {
  await take()
  await goTo(STEPS.length)
  for (let at = STEPS.length - 1; at > 0; at--) await next('Back')
  expect(title()).toBe(STEPS[0].title)
  expect(window.location.hash).toBe('#/')
})

// --- The name ---

test('without a name the sample is reviewed as Tour guest, which is not remembered', async () => {
  localStorage.clear()
  window.location.hash = '#/'
  const { decisions } = rememberingApi()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  await goTo(8)
  expect(screen.getByText(/Reviewing as Tour guest/)).toBeTruthy()
  await press('Apply fix')
  await screen.findByRole('region', { name: 'Last decision' })
  expect(decisions.map(({ reviewer }) => reviewer)).toEqual(['Tour guest'])
  await goTo(13)
  expect(lit()[0].textContent).toContain('Tour guest')
  await goTo(STEPS.length)
  await next('Finish')
  expect(screen.getByLabelText<HTMLInputElement>('Your name').value).toBe('')
  expect(localStorage).toHaveLength(0)
})

test('a saved name is used for the sample too', async () => {
  await take()
  await goTo(5)
  expect(screen.getByText(/Reviewing as Asha Example/)).toBeTruthy()
})

test('an uploaded file still asks for a name', async () => {
  localStorage.clear()
  window.location.hash = '#/review/run-2/spacing/1'
  apiAnswers(answers())
  render(<App />)
  expect(await screen.findByRole('button', { name: 'Save name' })).toBeTruthy()
  expect(screen.queryByText(/Reviewing as/)).toBeNull()
  expect(screen.queryByRole('button', { name: 'Apply fix' })).toBeNull()
})

test('an own document cannot be sent without a name, also after the tour', async () => {
  localStorage.clear()
  const fetch = await take()
  await goTo(5)
  await close()
  await user.click(screen.getAllByRole('link', { name: 'Home' })[0])
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(screen.getByLabelText<HTMLInputElement>('Your name').validity.valueMissing).toBe(true)
  await user.click(screen.getByRole('button', { name: 'Check document' }))
  expect(posts(fetch)).toEqual(['/sample'])
})

// --- The choices ---

const chosen = () => screen.getAllByRole<HTMLSelectElement>('combobox').map(({ value }) => value).filter(Boolean)
const choose = (label: string, value: string) => user.selectOptions(screen.getByLabelText(label), value)

test('US and Arial 10 are shown as chosen, and nothing is chosen after closing', async () => {
  await take()
  expect(chosen()).toEqual(['us', 'arial_10'])
  await choose('Body font', 'calibri_11') // it can be tried
  expect(chosen()).toEqual(['us', 'calibri_11'])
  await close()
  expect(chosen()).toEqual([])
})

test.each([['closing', 3], ['closing on another page', 6], ['Finish', STEPS.length]])(
  'what the user had chosen is back after %s, also with a refresh in between', async (_name, number) => {
    apiAnswers(answers())
    const page = render(<App />)
    await choose('Document type', 'european')
    await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
    await screen.findByRole('region', { name: 'Tour' })
    expect(chosen()).toEqual(['us', 'arial_10'])
    await goTo(number)
    page.unmount()
    render(<App />)
    await waitFor(() => expect(lit()).not.toEqual([]))
    if (number === STEPS.length) await next('Finish')
    else await close()
    if (number === 6) await user.click(screen.getAllByRole('link', { name: 'Home' })[0])
    await screen.findByRole('heading', { name: 'Check a Word document' })
    expect(chosen()).toEqual(['european'])
  })

test('nothing is chosen for the next document after one was sent', async () => {
  apiAnswers(answers())
  render(<App />)
  await uploadOwn()
  act(() => { window.location.hash = '#/' })
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(chosen()).toEqual([])
})

// --- A refresh ---

test('the place is kept for this tab only, and is gone after closing and after Finish', async () => {
  const kept = () => sessionStorage.getItem('docqa.tour')
  await take()
  await goTo(2)
  expect(JSON.parse(kept()!)).toMatchObject({ runId: 'run-1', at: 1 })
  expect(Object.keys(localStorage)).toEqual(['docqa.reviewer'])
  await close()
  expect(kept()).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  await goTo(STEPS.length)
  await next('Finish')
  expect(kept()).toBeNull()
})

test.each([
  'nonsense', 'null', '[]', '{"runId":"run-1"}', '{"runId":"run-1","at":15}', '{"runId":"run-1","at":-1}', '{"runId":5,"at":1}',
])('a kept place that makes no sense is ignored: %s', (kept) => {
  sessionStorage.setItem('docqa.tour', kept)
  apiAnswers(answers())
  render(<App />)
  expect(card()).toBeNull()
  expect(screen.getByRole('heading', { name: 'Check a Word document' })).toBeTruthy()
})

test('a kept place does not open the tour on another document', async () => {
  sessionStorage.setItem('docqa.tour', '{"runId":"run-1","at":6,"chosen":{}}')
  window.location.hash = '#/review/run-2'
  apiAnswers(answers())
  render(<App />)
  await screen.findByText('own.docx')
  expect(card()).toBeNull()
  expect(sessionStorage.getItem('docqa.tour')).toBeNull()
})

test('without storage in the browser the tour still works', async () => {
  const refuse = () => { throw new DOMException('Blocked', 'SecurityError') }
  for (const name of ['localStorage', 'sessionStorage'] as const) vi.spyOn(window, name, 'get').mockImplementation(refuse)
  try {
    await take()
    await goTo(7)
    expect(screen.getByText(/Reviewing as Tour guest/)).toBeTruthy()
    await goTo(STEPS.length)
    await next('Finish')
    expect(card()).toBeNull()
  } finally {
    vi.restoreAllMocks()
  }
})

// --- The real buttons ---

test('the real buttons work during the tour, and the tour stays where it is', async () => {
  const fetch = await take()
  await goTo(8)
  await press('Apply fix')
  await within(item()).findByText('Fix applied')
  expect(posts(fetch)).toEqual(['/sample', '/runs/run-1/decisions'])
  expect(title()).toBe(STEPS[7].title)
})

test('the arrow keys go back and forward', async () => {
  await take()
  await user.keyboard('{ArrowRight}')
  expect(title()).toBe(STEPS[1].title)
  expect(document.activeElement).toBe(within(card()!).getByRole('heading'))
  await user.click(screen.getByRole('heading', { level: 1 })) // the focus is not in the card
  await user.keyboard('{ArrowLeft}')
  expect(title()).toBe(STEPS[0].title)
  await user.keyboard('{ArrowLeft}') // nothing before the first
  expect(title()).toBe(STEPS[0].title)
})

test('the arrow keys keep their own work in a field, a choice and the browser', async () => {
  await take()
  await user.click(screen.getByLabelText('Your name'))
  await user.keyboard('{ArrowLeft}{ArrowRight}')
  screen.getByLabelText('Document type').focus()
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
  await goTo(7)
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
  await user.click(screen.getByRole('button', { name: 'Apply all 2 rule fixes' }))
  await user.keyboard('{ArrowRight}') // the question is about this step, so the tour waits
  expect(screen.getByRole('dialog')).toBeTruthy()
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(title()).toBe(STEPS[6].title)
  const button = screen.getByRole('heading', { level: 2, name: 'Checks with findings' })
  expect(document.activeElement).toBe(button)
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
  expect(document.activeElement).toBe(button) // the user stays there
})

// --- When something is missing ---

test('a name typed on the Upload page is there on the next page', async () => {
  localStorage.clear()
  await take()
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await goTo(5)
  expect(screen.getByText(/Reviewing as Asha Example/)).toBeTruthy()
})

test('emptying the name field does not wipe the remembered name', async () => {
  await take()
  await user.clear(screen.getByLabelText('Your name'))
  await goTo(5)
  expect(screen.getByText(/Reviewing as Asha Example/)).toBeTruthy()
})

test('when the sample cannot be opened, the page says so and still works', async () => {
  let works = false
  apiAnswers(answers({ '/sample': () => works ? Response.json({ run_id: 'run-1' })
    : Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }) }))
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  expect(card()).toBeNull()
  works = true
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await waitFor(() => expect(card()).toBeTruthy())
  expect(screen.queryByRole('alert')).toBeNull()
})

test('the button cannot be pressed twice', async () => {
  let finish = (_answer: Response) => {}
  const fetch = apiAnswers(answers({ '/sample': () => new Promise((resolve) => { finish = resolve }) }))
  render(<App />)
  const button = screen.getByRole<HTMLButtonElement>('button', { name: 'Take the guided tour' })
  await user.click(button)
  expect(button.disabled).toBe(true)
  expect(screen.getByText('Opening the sample…')).toBeTruthy()
  finish(Response.json({ run_id: 'run-1' }))
  await waitFor(() => expect(card()).toBeTruthy())
  expect(posts(fetch)).toEqual(['/sample'])
})

test('when a page does not load, Next, Back and the X still work', async () => {
  await take({ '/runs/run-1/review': () => Response.json({ detail: 'Run not found.' }, { status: 404 }) })
  for (let step = 1; step < 5; step++) await next()
  await screen.findByText('Run not found.')
  expect(await within(card()!).findByText(NOT_HERE)).toBeTruthy()
  await next()
  expect(title()).toBe(STEPS[5].title)
  await next('Back')
  expect(title()).toBe(STEPS[4].title)
  await close()
  expect(card()).toBeNull()
})

// --- Leaving the path ---

test('the tour follows the user to another page of the same document, and back', async () => {
  await take()
  await goTo(8)
  await user.click(screen.getByRole('link', { name: 'Preview and download' }))
  await waitFor(() => expect(title()).toBe(STEPS[9].title))
  act(() => { window.location.hash = '#/review/run-1' }) // what the Back button of the browser does
  await waitFor(() => expect(title()).toBe(STEPS[7].title))
})

const VISITS = [
  ['Upload', 2, async () => {
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Check document' }).disabled).toBe(false)
    await choose('Document type', 'us')
    expect(chosen()).toEqual(['us'])
  }],
  ['Review', 8, async () => {
    await user.click(highlight(/^Spacing/))
    await press('Apply fix')
    expect(await within(item()).findByText('Fix applied')).toBeTruthy()
  }],
  ['Preview', 11, async () => {
    const link = screen.getByRole('link', { name: 'Download draft' })
    expect(link.getAttribute('href')).toBe('/runs/run-1/corrected')
  }],
  ['report', 13, async () => {
    await user.click(screen.getByRole('link', { name: 'Back to preview' }))
    await screen.findByRole('heading', { level: 1, name: 'Preview and download' })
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
  await choose('Document type', 'us')
  await choose('Body font', 'arial_10')
  await user.upload(screen.getByLabelText('Word document'), new File(['made up'], 'engagement_letter_16.docx'))
  await user.click(screen.getByRole('button', { name: 'Check document' }))
  await screen.findByText('own.docx')
}

test('a file uploaded during the tour gets a new check, and the tour ends', async () => {
  const fetch = await take()
  await goTo(4)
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
  await goTo(6)
  await screen.findByText(NOTE)
  await close()
  await user.click(screen.getAllByRole('link', { name: 'Home' })[0])
  await screen.findByRole('heading', { name: 'Check a Word document' })
  await uploadOwn()
  expect(posts(fetch)).toEqual(['/sample', '/check'])
  expect(screen.queryByText(NOTE)).toBeNull()
})

test('someone who leaves while the sample is opening is not pulled back', async () => {
  let finish = (_answer: Response) => {}
  apiAnswers(answers({ '/sample': () => new Promise((resolve) => { finish = resolve }) }))
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  act(() => { window.location.hash = '#/review/run-2' })
  await screen.findByText('own.docx')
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
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('heading', { name: 'Check a Word document' })
  expect(title()).toBe(STEPS[0].title)
})

test('the card and the spotlight are not printed', async () => {
  await take()
  expect(card()!.className).toContain('print:hidden')
  expect(document.querySelector('[data-tour-spotlight]')!.getAttribute('class')).toContain('print:hidden')
})
