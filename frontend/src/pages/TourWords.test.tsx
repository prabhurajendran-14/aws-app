/** Every step of the tour, in every state of the sample: its words must be about what is on the screen. */
import { render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { item, user } from '../test-review'
import { card, goTo, inCard, lit, litButtons, next, rememberingApi, title, words } from '../test-tour'

/** Every button and link that a text could name. A longer name comes before one that it contains. */
const NAMES = [
  'Accept all fixes', 'Undo everything', 'Change text', 'Correct in Word', 'Not a problem', 'Change report',
  'Download draft', 'Download Word file', 'Print or save as PDF', 'Go to download', 'Check document', 'Home',
  'Take the tour', 'Save name', 'Accept', 'Reject', 'Undo', 'Previous', 'Next', 'Cancel', 'Confirm',
]
/** What a text says about a button that comes later. The tests at the end press the button and look. */
const LATER = ['An Undo then appears', 'After that, Undo everything takes them all back']
/** What the welcome says about the button of the card itself. */
const ON_CARD = 'Press Next to see everything'

function namedIn(text: string): string[] {
  let rest = [...LATER, ON_CARD].reduce((all, phrase) => all.replace(phrase, ''), text)
  return NAMES.filter((name) => {
    const found = new RegExp(`\\b${name}\\b`).test(rest)
    rest = rest.replaceAll(name, '')
    return found
  })
}

const openMarks = (kind: 'fix' | 'flag') => document.querySelectorAll(`article [data-mark="${kind}"]`).length > 0

/** One step: something is highlighted, and the words are true. */
async function check(number: number) {
  await waitFor(() => isTrue(number)) // the page can still be loading, and the exact words come with the next frame
}

function isTrue(number: number) {
  expect(within(card()!).getByText(`${number} of ${STEPS.length}`)).toBeTruthy()
  expect(title()).toBe(STEPS[number - 1].title)
  expect(lit()).not.toEqual([])
  expect(litButtons()).toEqual(expect.arrayContaining(namedIn(words())))
  if (words().includes(ON_CARD)) expect(inCard('Next')).toBeTruthy()
  expect(within(card()!).queryByText(/^You cannot see this part/)).toBeNull()
  expect(screen.queryByRole('button', { name: 'Save name' })).toBeNull()
  const part = lit().map((one) => one.textContent).join(' ')
  if (number === 3) {
    const chosen = screen.getAllByRole<HTMLInputElement>('radio').filter((radio) => radio.checked).map(({ value }) => value)
    expect(chosen).toEqual(['us', 'arial_10'])
  }
  if (number === 5) expect(words().includes('number of items left')).toBe(/\d left/.test(part))
  if (number === 6) {
    const bright = lit().map((mark) => mark.dataset.mark)
    expect(words().includes('Blue is something')).toBe(bright.includes('fix'))
    expect(words().includes('Red needs')).toBe(bright.includes('flag'))
    expect([bright.includes('fix'), bright.includes('flag')]).toEqual([openMarks('fix'), openMarks('flag')])
  }
  if (number === 7) expect(words().includes('already decided')).toBe(/ by (Asha Example|Tour guest)/.test(part))
  if (number === 8) { // the item itself, or the line about the last decision
    expect(words().includes('already decided')).toBe(/ by (Asha Example|Tour guest)|^(Not a problem|To correct in Word): /.test(part))
  }
  if (number === 11) expect(words()).toContain(`${/^(Ready|Draft)/.exec(part)![0]} `)
  if (number === 13) expect(words().includes('none yet')).toBe(part.includes('No decisions have been made.'))
}

async function walk() {
  for (let number = 1; number <= STEPS.length; number++) {
    await check(number)
    if (number < STEPS.length) await next()
  }
}

async function start(from = '#/') {
  window.location.hash = from
  const api = rememberingApi()
  const page = render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  return { ...api, page }
}

async function acceptAll() {
  await goTo(9)
  await user.click(screen.getByRole('button', { name: 'Accept all fixes' }))
  await waitFor(() => expect(words()).toContain('Cancel')) // the question has its own words
  await check(9)
  await user.click(screen.getByRole('button', { name: /^Accept \d fix/ }))
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Accept all fixes' })).toBeNull())
  await check(9)
}

async function decideRed() {
  await goTo(8)
  for (const name of [/^Defined terms/, /^Party names/]) {
    await user.click(within(screen.getByRole('navigation', { name: 'Checklist' })).getByRole('button', { name }))
    await user.click(within(item()).getByRole('button', { name: 'Not a problem' }))
    await waitFor(() => expect(screen.getByRole('navigation', { name: 'Checklist' }).textContent).toMatch(new RegExp(`${name.source.slice(1)}Done`)))
  }
}

async function backToStart() {
  await goTo(1, 'Back')
}

beforeEach(() => localStorage.setItem('docqa.reviewer', 'Asha Example'))

test('with a name', async () => {
  await start()
  await walk()
})

test('without a name', async () => {
  localStorage.clear()
  await start()
  await walk()
})

test('started from the Help page without a name', async () => {
  localStorage.clear()
  await start('#/help')
  await walk()
})

test('after Accept all fixes', async () => {
  await start()
  await acceptAll()
  await backToStart()
  await walk()
})

test('after deciding every red item', async () => {
  await start()
  await decideRed()
  await check(8)
  await backToStart()
  await walk()
})

test('after deciding everything', async () => {
  await start()
  await decideRed()
  await acceptAll()
  await backToStart()
  await walk()
})

test.each([['with a name', 'Asha Example'], ['without a name', '']])('after a refresh at every step, %s', async (_name, name) => {
  if (!name) localStorage.clear()
  let { page } = await start()
  for (let number = 1; number <= STEPS.length; number++) {
    await check(number)
    page.unmount()
    page = render(<App />)
    await check(number)
    if (number < STEPS.length) await next()
  }
})

// --- The buttons that the words announce ---

test('step 7: Undo appears after Accept, and is highlighted with the buttons', async () => {
  await start()
  await goTo(7)
  expect(words()).toBe('Press Accept to try it. An Undo then appears, so you can always go back.')
  expect(litButtons()).toEqual(['Accept', 'Reject', 'Previous', 'Next'])
  await user.click(within(item()).getByRole('button', { name: 'Accept' }))
  await waitFor(() => expect(litButtons()).toEqual(['Undo', 'Accept', 'Reject', 'Previous', 'Next']))
  await check(7)
  await user.click(screen.getByRole('button', { name: /^Undo Accepted/ }))
  await waitFor(() => expect(litButtons()).toEqual(['Accept', 'Reject', 'Previous', 'Next']))
  await check(7)
})

test('step 7: the words fit after every single decision, down to the last item', async () => {
  await start()
  await goTo(7)
  for (let left = 5; left > 0; left--) {
    const action = within(item()).queryByRole('button', { name: 'Accept' }) ? 'Accept' : 'Not a problem'
    await user.click(within(item()).getByRole('button', { name: action }))
    await screen.findByText(left > 1 ? `${6 - left} of 5 decided` : 'Everything is decided')
    await waitFor(() => expect(litButtons()).toEqual(expect.arrayContaining(['Undo', ...namedIn(words())])))
  }
  await waitFor(() => expect(words()).toContain('already decided')) // the exact words come with the next frame
})

test('step 8: after Defined terms the other red item is used, and then a decided one', async () => {
  await start()
  await goTo(8)
  expect(within(item()).getByRole('heading').textContent).toBe('Defined terms')
  expect(litButtons()).toEqual(['Change text', 'Correct in Word', 'Not a problem'])
  await user.click(within(item()).getByRole('button', { name: 'Correct in Word' }))
  await goTo(7, 'Back')
  await goTo(8)
  expect(within(item()).getByRole('heading').textContent).toBe('Party names')
  expect(litButtons()).toEqual(['Correct in Word', 'Not a problem'])
  await check(8)
  await user.click(within(item()).getByRole('button', { name: 'Not a problem' }))
  await waitFor(() => expect(litButtons()).toEqual(['Undo'])) // the page went on to a blue item
  expect(lit()[0].textContent).toContain('Not a problem: Party names')
  await goTo(7, 'Back')
  await goTo(8)
  expect(within(item()).getByRole('heading').textContent).toBe('Defined terms')
  expect(litButtons()).toEqual(['Undo'])
  await check(8)
})

test('step 9: Undo everything appears after a decision', async () => {
  await start()
  await goTo(9)
  expect(words()).toBe('Accept all fixes asks first and leaves the red items alone. After that, Undo everything takes them all back.')
  expect(litButtons()).toEqual(['Accept all fixes'])
  await acceptAll()
  expect(litButtons()).toEqual(['Undo everything'])
  await user.click(screen.getByRole('button', { name: 'Undo everything' }))
  await user.click(screen.getByRole('button', { name: /^Undo \d decisions/ }))
  await waitFor(() => expect(litButtons()).toEqual(['Accept all fixes']))
  await check(9)
})

test('no wrong words are ever drawn, not even for one frame', async () => {
  await start()
  await decideRed()
  await goTo(7, 'Back') // not past step 6: the app would remember its right words, and none could be late
  const drawn = new Set<string>()
  let frames = 0
  let frame = requestAnimationFrame(function look() {
    queueMicrotask(() => { // after everything else in this frame, so these are the words that would be drawn
      if (title() !== 'Blue and red') return
      drawn.add(words())
      frames++
    })
    frame = requestAnimationFrame(look)
  })
  await next('Back')
  await waitFor(() => expect(frames).toBeGreaterThan(4))
  cancelAnimationFrame(frame)
  expect([...drawn]).toEqual([expect.stringContaining('were red, and they are all decided')])
})
