/** Every step of the tour, in every state of the sample: its words must be about what is on the screen. */
import { render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { inDialog, item, press, user } from '../test-review'
import { card, goTo, inCard, lit, litButtons, next, rememberingApi, title, words } from '../test-tour'

/** Every button and link that a text could name. A longer name comes before one that it contains. */
const NAMES = [
  'Apply all rule fixes', 'Apply the rule fix', 'Undo all decisions', 'Replace wording', 'Show the final text', 'Save this wording',
  'Correct in Word', 'Keep as written', 'Keep original', 'Apply fix', 'Back to checks', 'Preview and download', 'View report',
  'Download draft', 'Download Word file', 'Print or save as PDF', 'Check document', 'Home', 'Take the guided tour', 'Save name',
  'Undo', 'Previous', 'Next', 'Cancel',
]
/** What a text says about a button that comes later. The tests at the end press the button and look. */
const LATER = ['An Undo then appears']
/** What a text says about a button in another place, which it names. */
const BELOW = 'Undo all decisions at the bottom of the page'
/** What the welcome says about the button of the card itself. */
const ON_CARD = 'Press Next to see everything'

function namedIn(text: string): string[] {
  let rest = [...LATER, BELOW, ON_CARD].reduce((all, phrase) => all.replace(phrase, ''), text)
  return NAMES.filter((name) => {
    const found = new RegExp(`\\b${name}\\b`).test(rest)
    rest = rest.replaceAll(name, '')
    return found
  })
}

const openMarks = (kind: 'fix' | 'flag') => document.querySelectorAll(`main [data-mark="${kind}"]`).length > 0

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
  if (words().includes(BELOW) && !words().includes('After that')) {
    expect(within(screen.getByRole('contentinfo')).getByRole('button', { name: 'Undo all decisions' })).toBeTruthy()
  }
  expect(within(card()!).queryByText(/^You cannot see this part/)).toBeNull()
  expect(screen.queryByRole('button', { name: 'Save name' })).toBeNull()
  const part = lit().map((one) => one.textContent).join(' ')
  if (number === 3) {
    const chosen = screen.getAllByRole<HTMLSelectElement>('combobox').map(({ value }) => value)
    expect(chosen).toEqual(['us', 'arial_10'])
  }
  if (number === 5) expect(words().includes('with what is left')).toBe(/\d fix(es)? left|\d needs? you/.test(part))
  if (number === 6) {
    const bright = lit().map((mark) => mark.dataset.mark)
    expect(words().includes('Green is something')).toBe(bright.includes('fix'))
    expect(/amber needs/i.test(words())).toBe(bright.includes('flag'))
    expect([bright.includes('fix'), bright.includes('flag')]).toEqual([openMarks('fix'), openMarks('flag')])
  }
  if (number === 8) expect(words().includes('already decided')).toBe(/ by (Asha Example|Tour guest)/.test(part))
  if (number === 9) { // the finding itself, or the line about the last decision
    expect(words().includes('already decided')).toBe(/ by (Asha Example|Tour guest)|^(Kept as written|To correct in Word): /.test(part))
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
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  return { ...api, page }
}

async function applyAll(way = 'Next') {
  await goTo(7, way)
  await user.click(screen.getByRole('button', { name: /^Apply (all \d rule fixes|the rule fix)$/ }))
  await user.click(inDialog(/^Apply \d rule fix/))
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  await check(7)
}

/** Decides on the open finding of a check, from the page with all checks. */
async function openCheck(name: string) {
  await user.click(screen.getAllByRole('link', { name: 'Back to checks' })[0]) // a second one is below the last decision
  await user.click(await screen.findByRole('link', { name: `Open ${name}` }))
  await screen.findByRole('heading', { level: 2, name })
}

async function decideAmber() {
  await goTo(9)
  for (const name of ['Defined terms', 'Party names']) {
    if (!screen.queryByRole('heading', { level: 2, name })) await openCheck(name)
    await press('Keep as written')
    await screen.findByText('This check is done')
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

test('after applying all rule fixes', async () => {
  await start()
  await applyAll()
  await backToStart()
  await walk()
})

test('after deciding every amber finding', async () => {
  await start()
  await decideAmber()
  await check(9)
  await backToStart()
  await walk()
})

test('after deciding everything', async () => {
  await start()
  await decideAmber()
  await applyAll('Back')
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

test('step 8: Undo appears after Apply fix, and is highlighted with the buttons', async () => {
  await start()
  await goTo(8)
  expect(words()).toBe('Press Apply fix to try it. An Undo then appears, so you can always go back.')
  expect(litButtons()).toEqual(['Apply fix', 'Keep original', 'Previous', 'Next'])
  await press('Apply fix')
  await waitFor(() => expect(litButtons()).toEqual(['Undo', 'Apply fix', 'Keep original', 'Previous', 'Next']))
  await check(8)
  await user.click(screen.getByRole('button', { name: 'Undo: Fix applied' }))
  await waitFor(() => expect(litButtons()).toEqual(['Apply fix', 'Keep original', 'Previous', 'Next']))
  await check(8)
})

test('step 8: the words fit after every single decision, down to the last finding', async () => {
  await start()
  await goTo(8)
  let left = 6
  for (const name of ['Font and size', 'Spacing', 'Non-breaking spaces', 'Defined terms', 'Party names']) {
    if (!screen.queryByRole('heading', { level: 2, name })) await openCheck(name)
    await check(8)
    while (!screen.queryByText('This check is done')) {
      await press(within(item()).queryByRole('button', { name: 'Apply fix' }) ? 'Apply fix' : 'Keep as written')
      left -= 1
      await screen.findByText(left > 1 ? `${left} of 6 findings left to review.` : left ? '1 of 6 findings left to review.' : 'Every finding has a decision.')
      await waitFor(() => expect(litButtons()).toContain('Undo'))
      await check(8)
    }
  }
  expect(left).toBe(0)
  expect(words()).toContain('already decided')
})

test('step 9: after Defined terms the other amber finding is used, and then a decided one', async () => {
  const opened = (name: string) => screen.findByRole('heading', { level: 2, name })
  await start()
  await goTo(9)
  await opened('Defined terms')
  expect(litButtons()).toEqual(['Replace wording', 'Keep as written'])
  await press('Keep as written')
  await waitFor(() => expect(litButtons()).toEqual(['Undo'])) // the only one in its check, so it stays
  await check(9)
  await goTo(8, 'Back')
  await goTo(9)
  await opened('Party names')
  expect(litButtons()).toEqual(['Correct in Word', 'Keep as written'])
  await check(9)
  await press('Correct in Word')
  await waitFor(() => expect(litButtons()).toEqual(['Undo']))
  expect(lit()[0].textContent).toContain('To correct in Word by Asha Example')
  await goTo(8, 'Back')
  await goTo(9)
  await opened('Defined terms')
  expect(litButtons()).toEqual(['Undo'])
  await check(9)
})

test('step 9: the words fit while other words are typed', async () => {
  await start()
  await goTo(9)
  await press('Replace wording')
  await waitFor(() => expect(words()).toMatch(/^Type the words you want/))
  await check(9)
  await press('Show the final text')
  await waitFor(() => expect(words()).toMatch(/^Save this wording/))
  await check(9)
  await press('Cancel')
  await waitFor(() => expect(litButtons()).toEqual(['Replace wording', 'Keep as written']))
  await check(9)
})

test('step 7: Undo all decisions appears after the fixes are applied', async () => {
  await start()
  await goTo(7)
  expect(words()).toMatch(/^Apply all rule fixes asks first, and leaves the AI findings and everything in amber to you\. After that, Undo all decisions/)
  expect(litButtons()).toEqual(['Apply all rule fixes'])
  expect(screen.queryByRole('button', { name: 'Undo all decisions' })).toBeNull()
  await applyAll()
  expect(litButtons()).toEqual([])
  expect(words()).toMatch(/^There is no rule fix left to apply\. Undo all decisions/)
  await user.click(screen.getByRole('button', { name: 'Undo all decisions' }))
  await user.click(inDialog(/^Undo \d decisions/))
  await waitFor(() => expect(litButtons()).toEqual(['Apply all rule fixes']))
  await check(7)
})

test('step 7: the words fit when one rule fix is left', async () => {
  await start()
  await goTo(7)
  await user.click(screen.getByRole('button', { name: 'Apply all 4 rule fixes' }))
  await user.click(screen.getByRole('checkbox', { name: /^Spacing/ }))
  await user.click(inDialog('Apply 3 rule fixes'))
  await waitFor(() => expect(litButtons()).toEqual(['Apply the rule fix']))
  await check(7)
})

test('no wrong words are ever drawn, not even for one frame', async () => {
  await start()
  await decideAmber()
  await goTo(7, 'Back') // not past step 6: the app would remember its right words, and none could be late
  const drawn = new Set<string>()
  let frames = 0
  let frame = requestAnimationFrame(function look() {
    queueMicrotask(() => { // after everything else in this frame, so these are the words that would be drawn
      if (title() !== 'Green and amber') return
      drawn.add(words())
      frames++
    })
    frame = requestAnimationFrame(look)
  })
  await next('Back')
  await waitFor(() => expect(frames).toBeGreaterThan(4))
  cancelAnimationFrame(frame)
  expect([...drawn]).toEqual([expect.stringContaining('was amber, and it is all decided')])
})
