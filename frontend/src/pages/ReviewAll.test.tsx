/** All checks on the first screen, decisions on many findings at once, the list of a check, and typing other words. */
import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { madeUpCheck, madeUpFinding, madeUpPiece } from '../test-api'
import {
  address, at, card, date, decided, dialog, FLAG, FONT, inDialog, item, list, open, press, REVIEW, sent, spacing, term, title, user,
} from '../test-review'
import type { Block, Review } from '../types/api'

const second = madeUpFinding({ id: 4, quote: 'Next. Then', start: 11, end: 12, highlight_start: 6, highlight_end: 16 })
const MANY = { ...REVIEW, findings: [spacing, second, FONT, date, term] }
const everyFix = (review: Review) => [1, 4, 9, 2].reduce((now, id) => decided(now, id, 'accept'), review)
const ticks = () => within(dialog()).getAllByRole<HTMLInputElement>('checkbox')
  .map((tick) => [tick.closest('label')!.textContent, tick.checked])
const tick = (name: string) => user.click(within(dialog()).getByRole('checkbox', { name }))
const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const pressPage = (name: string) => user.click(button(name))
const group = (name: string) => within(screen.getByRole('region', { name })).queryAllByRole('group')
  .map((one) => one.getAttribute('aria-label'))

beforeEach(() => {
  at()
  localStorage.setItem('docqa.reviewer', 'Asha Example')
})

// --- The first screen ------------------------------------------------------------------------

test('checks with findings are in two groups, each with what is left', async () => {
  await open(decided(MANY, 1, 'reject'))
  expect(group('Rule checks')).toEqual(['Non-breaking spaces', 'Spacing', 'Font and size'])
  expect(group('AI findings')).toEqual(['Defined terms'])
  expect(card('Spacing').textContent).toContain('1 fix left')
  expect(card('Spacing').textContent).toContain('Rule check · 2 findings')
  expect(card('Defined terms').textContent).toContain('1 needs you')
  expect(card('Defined terms').textContent).toContain('AI check · 1 finding')
  expect(screen.getByText('4 of 5 findings left to review.')).toBeTruthy()
})

test('green is for fixes and amber for what needs a person, also in a rule check', async () => {
  const flag = { ...spacing, id: 7, skill: 'placeholders', ...FLAG, actions: [...FLAG.actions] }
  await open({ ...REVIEW, findings: [spacing, flag] })
  expect(within(card('Spacing')).getByText('1 fix left').className).toContain('bg-fix')
  expect(within(card('Placeholders')).getByText('1 needs you').className).toContain('bg-flag-pale')
  expect(group('Rule checks')).toEqual(['Spacing', 'Placeholders'])
})

test('all ten checks can be there', async () => {
  const checks = Array.from({ length: 10 }, (_one, id) => madeUpCheck({ skill: `check_${id}`, name: `Check ${id}`, by_ai: id > 6 }))
  await open({ ...REVIEW, checks, findings: checks.map(({ skill }, id) => ({ ...spacing, id, skill })) })
  expect([group('Rule checks').length, group('AI findings').length]).toEqual([7, 3])
  expect(screen.queryByText(/passed with no findings/)).toBeNull()
})

test('a card opens its check at the first open finding', async () => {
  await open(decided(MANY, 1, 'reject'))
  await user.click(screen.getByRole('link', { name: 'Open Spacing' }))
  expect(address()).toBe('#/review/run-1/spacing/4')
  await waitFor(() => expect(document.activeElement).toBe(within(item()).getByRole('heading')))
})

test('passed checks are folded together', async () => {
  const checks = REVIEW.checks.filter(({ skill }) => skill !== 'font_and_size')
  await open({ ...REVIEW, checks: [...checks, madeUpCheck({ skill: 'x', name: 'Heading styles', status: 'passed', total: 0, left: 0 })] })
  const fold = screen.getByText('2 checks passed with no findings').closest('details')!
  expect(fold.open).toBe(false)
  expect(fold.textContent).toContain('Placeholders, Heading styles')
})

test('a check that did not run is shown on its own, with the reason, and does not count as passed', async () => {
  const names = ['Defined terms', 'Party names']
  const missing = names.map((name) => madeUpCheck({ skill: name, name, by_ai: true, status: 'not_checked', total: 0, left: 0 }))
  await open({ ...REVIEW, checks: [madeUpCheck(), ...missing], findings: [spacing] }, { partial: true, not_checked: [
    'Tables are not checked.', 'Defined terms were not checked, because the AI service did not answer.'] })
  const region = screen.getByRole('region', { name: 'Did not run' })
  expect(within(region).getAllByRole('listitem').map((line) => line.textContent!.trim())).toEqual([
    'Defined terms: did not run. Defined terms were not checked, because the AI service did not answer.',
    'Party names: did not run.'])
  expect(screen.queryByText(/passed with no findings/)).toBeNull()
  expect(screen.queryByRole('region', { name: 'AI findings' })).toBeNull()
})

test('without findings the page says so, and that not everything was checked', async () => {
  await open({ ...REVIEW, findings: [], checks: [madeUpCheck({ status: 'passed', total: 0, left: 0 })] })
  expect(screen.getByRole('heading', { name: 'No findings' })).toBeTruthy()
  expect(screen.getByText('No findings to review.')).toBeTruthy()
  expect(document.body.textContent).toContain('Headers, footers and footnotes are not checked.')
  expect(screen.queryByRole('button', { name: /Apply|Undo/ })).toBeNull()
  const links = screen.getAllByRole('link', { name: 'Preview and download' }) // at the top, and in the text
  expect(links.map((link) => link.getAttribute('href'))).toEqual(['#/download/run-1', '#/download/run-1'])
})

test('without findings, a check that did not run is part of the title', async () => {
  await open({ ...REVIEW, findings: [], checks: [madeUpCheck({ status: 'not_checked', total: 0, left: 0 })] })
  expect(screen.getByRole('heading', { name: 'No findings in the checks that ran' })).toBeTruthy()
})

test('the preview is always one click away, also with open findings', async () => {
  await open(REVIEW)
  expect(screen.getByRole('link', { name: 'Preview draft' }).getAttribute('href')).toBe('#/download/run-1')
  expect(screen.getByText('You can preview a draft with 3 open findings.')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Upload new document' }).getAttribute('href')).toBe('#/')
})

test('when everything is decided the page points to the copy', async () => {
  await open(decided({ ...REVIEW, findings: [spacing] }, 1, 'accept'))
  expect(screen.getByText(/^Every finding has a decision\. Go to/)).toBeTruthy()
  expect(within(card('Spacing')).getByText('Done')).toBeTruthy()
  expect(screen.getByText('Nothing is open.')).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Preview draft' })).toBeNull()
})

// --- Apply all ---------------------------------------------------------------------------------

test('apply all asks first, with a number for each check, and says what stays open', async () => {
  const fetch = await open(MANY)
  await pressPage('Apply all 4 rule fixes')
  expect(within(dialog()).getByRole('heading', { name: 'Apply 4 rule fixes?' })).toBeTruthy()
  expect(ticks()).toEqual([['Non-breaking spaces: 1 fix', true], ['Spacing: 2 fixes', true], ['Font and size: 1 fix', true]])
  expect(dialog().textContent).toContain('1 finding will stay open.')
  await tick('Spacing: 2 fixes')
  expect(dialog().textContent).toContain('3 findings will stay open.')
  expect(sent(fetch)).toEqual([])
})

test('apply all sends one request with every fix of the ticked checks', async () => {
  let finish = (_answer: Response) => {}
  const fetch = await open(MANY, {}, () => new Promise((resolve) => { finish = resolve }))
  await pressPage('Apply all 4 rule fixes')
  await tick('Font and size: 1 fix')
  await user.click(inDialog('Apply 3 rule fixes'))
  expect(inDialog('Apply 3 rule fixes').disabled).toBe(true)
  await user.keyboard('{Escape}')
  expect(within(dialog()).getByRole('status').textContent).toBe('Saving…') // it cannot be closed now
  expect(sent(fetch)).toEqual([{ action: 'accept', finding_ids: [1, 4, 2], reviewer: 'Asha Example' }])

  finish(Response.json(everyFix(MANY)))
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(screen.getByText('The fixes are applied. Open a check to see them or to undo one.')).toBeTruthy()
  expect(screen.getByText('Every rule fix has a decision.')).toBeTruthy()
  expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Checks with findings' }))
})

test('nothing can be applied without a ticked check', async () => {
  await open({ ...REVIEW, findings: [spacing] })
  await pressPage('Apply the rule fix')
  await tick('Spacing: 1 fix')
  expect(inDialog('Apply 0 rule fixes').disabled).toBe(true)
})

test('only what the API offers is sent, and never a finding of the AI', async () => {
  const ai = { ...term, kind: 'fix', actions: ['accept', 'reject'] } as const
  const fetch = await open(
    { ...REVIEW, findings: [{ ...spacing, actions: ['reject'], conflicts_with: [3] }, date, { ...ai, actions: [...ai.actions] }] }, {},
    () => Response.json(REVIEW))
  await pressPage('Apply the rule fix')
  await user.click(inDialog('Apply 1 rule fix'))
  expect(sent(fetch)[0].finding_ids).toEqual([2])
})

test('fixes that all overlap an approved change say why there is no button', async () => {
  await open({ ...REVIEW, findings: [{ ...spacing, actions: ['reject'], conflicts_with: [3] }] })
  expect(screen.getByText('The rule fixes that are left overlap a change you approved.')).toBeTruthy()
  expect(screen.queryByRole('button', { name: /^Apply/ })).toBeNull()
})

test('there is no apply all when no rule can fix anything', async () => {
  await open({ ...REVIEW, findings: [term] })
  expect(screen.queryByRole('button', { name: /^Apply/ })).toBeNull()
})

test.each([
  ['Cancel', () => user.click(inDialog('Cancel'))],
  ['Escape', () => user.keyboard('{Escape}')],
])('%s closes the question, and the ticks start again', async (_name, close) => {
  const fetch = await open(MANY)
  await pressPage('Apply all 4 rule fixes')
  await tick('Spacing: 2 fixes')
  await close()
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Checks with findings' }))
  await pressPage('Apply all 4 rule fixes')
  expect(ticks().every(([, checked]) => checked)).toBe(true)
  expect(sent(fetch)).toEqual([])
})

test('when it is refused, the question stays open and names the check', async () => {
  const detail = 'This paragraph has tracked changes.'
  await open(MANY, {}, () => Response.json({ detail, finding_ids: [4] }, { status: 409 }))
  await pressPage('Apply all 4 rule fixes')
  await user.click(inDialog('Apply 4 rule fixes'))
  const alert = await within(dialog()).findByRole('alert')
  expect(alert.textContent).toBe(`${detail} This is about: Spacing. Nothing was saved.`)
  await waitFor(() => expect(inDialog('Apply 4 rule fixes').disabled).toBe(false))
})

test('when the server does not answer, it does not say that nothing was saved', async () => {
  await open(MANY, {}, () => new Response('', { status: 502 }))
  await pressPage('Apply all 4 rule fixes')
  await user.click(inDialog('Apply 4 rule fixes'))
  const alert = await within(dialog()).findByRole('alert')
  expect(alert.textContent).toBe('The server did not answer. Check that it is running, then try again.')
})

test('someone without a name is asked for it first, and then sees the question', async () => {
  localStorage.clear()
  const fetch = await open(MANY, {}, () => Response.json(everyFix(MANY)))
  await pressPage('Apply all 4 rule fixes')
  await user.type(within(dialog()).getByLabelText('Your name'), 'Ben Example{Enter}')
  await user.click(inDialog('Apply 4 rule fixes'))
  expect(sent(fetch)[0].reviewer).toBe('Ben Example')
})

// --- Undo ----------------------------------------------------------------------------------------

const SOME = decided(decided(decided(MANY, 1, 'accept'), 2, 'reject'), 3, 'not_a_problem')

test('undo all decisions asks first and takes back every decision', async () => {
  const fetch = await open(SOME, {}, () => Response.json(MANY))
  await pressPage('Undo all decisions')
  expect(within(dialog()).getByRole('heading', { name: 'Undo 3 decisions?' })).toBeTruthy()
  expect(sent(fetch)).toEqual([])
  await user.click(inDialog('Undo 3 decisions'))
  expect(sent(fetch)).toEqual([{ action: 'undo', finding_ids: [1, 2, 3], reviewer: 'Asha Example' }])
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Undo all decisions' })).toBeNull())
  expect(screen.getByText('5 findings left to review.')).toBeTruthy()
})

test('undo all in this check leaves the other checks alone', async () => {
  at('spacing')
  const fetch = await open(SOME, {}, () => Response.json(decided(decided(MANY, 2, 'reject'), 3, 'not_a_problem')))
  await pressPage('Undo all in this check')
  expect(within(dialog()).getByRole('heading', { name: 'Undo 1 decision in Spacing?' })).toBeTruthy()
  await user.click(inDialog('Undo 1 decision'))
  expect(sent(fetch)[0]).toEqual({ action: 'undo', finding_ids: [1], reviewer: 'Asha Example' })
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Undo all in this check' })).toBeNull())
  expect(button('Undo all decisions')).toBeTruthy()
})

// --- Deleting ------------------------------------------------------------------------------------

test('the document can be deleted from here, after a question', async () => {
  await open(REVIEW)
  await pressPage('Delete document')
  expect(within(dialog()).getByRole('heading', { name: 'Delete this document?' })).toBeTruthy()
  await user.click(inDialog('Keep it'))
  expect(document.activeElement).toBe(button('Delete document'))
})

// --- The list of a check -----------------------------------------------------------------------------

const boxes = () => within(list()).getAllByRole<HTMLInputElement>('checkbox')

test('ticked fixes are applied together', async () => {
  at('spacing')
  const fetch = await open(MANY, {}, () => Response.json(decided(MANY, 4, 'accept')))
  expect(button('Apply selected').disabled).toBe(true)
  await user.click(within(list()).getByRole('checkbox', { name: 'Tick finding 2' }))
  expect(boxes()[0].indeterminate).toBe(true)
  await pressPage('Apply 1 selected')
  expect(sent(fetch)).toEqual([{ action: 'accept', finding_ids: [4], reviewer: 'Asha Example' }])
  await waitFor(() => expect(within(list()).getByText('Fix applied')).toBeTruthy())
  expect(title()).toBe(spacing.issue) // it is still open itself
})

test('after the selected fix is applied from the list, the next open one is shown', async () => {
  at('spacing')
  await open(MANY, {}, () => Response.json(decided(MANY, 1, 'accept')))
  await user.click(within(list()).getByRole('checkbox', { name: 'Tick finding 1' }))
  await pressPage('Apply 1 selected')
  await waitFor(() => expect(address()).toBe('#/review/run-1/spacing/4'))
})

test('AI findings have no ticks, and nothing that decides on more than one', async () => {
  const other = { ...term, id: 5 }
  at('defined_terms')
  await open({ ...REVIEW, findings: [term, other] })
  expect(within(list()).queryByRole('checkbox')).toBeNull()
  expect(screen.queryByRole('button', { name: /^Apply/ })).toBeNull()
  expect(within(list()).getAllByRole('listitem')).toHaveLength(2)
  expect(within(list()).getByRole('heading').textContent).toBe('All 2 findings in this check')
})

test('rule findings that only point at something have no ticks and no Apply', async () => {
  at('placeholders')
  await open({ ...REVIEW, findings: [{ ...spacing, skill: 'placeholders', ...FLAG, actions: [...FLAG.actions] }] })
  expect(within(list()).queryByRole('checkbox')).toBeNull()
  expect(screen.queryByRole('button', { name: /^Apply/ })).toBeNull()
  expect(within(list()).getByRole('heading').textContent).toBe('1 finding in this check')
})

test('a long list shows 50 at a time, and ticking all means all of the check', async () => {
  const long = { ...REVIEW, findings: Array.from({ length: 120 }, (_one, at) => madeUpFinding({ id: at + 1, paragraph_index: at })) }
  at('spacing')
  const fetch = await open(long, {}, () => Response.json(long))
  expect(within(list()).getAllByRole('listitem')).toHaveLength(50)
  expect(list().textContent).toContain('1 to 50 of 120')
  await pressPage('Next 50')
  await pressPage('Next 50')
  expect(within(list()).getAllByRole('listitem')).toHaveLength(20)
  expect(button('Next 50').disabled).toBe(true)
  await user.click(boxes()[0])
  expect(boxes()[0].closest('label')!.textContent).toBe('Tick all 120 open fixes')
  await pressPage('Apply 120 selected')
  expect(sent(fetch)[0].finding_ids).toHaveLength(120)
})

test('the list turns to the finding that is selected', async () => {
  const long = { ...REVIEW, findings: Array.from({ length: 60 }, (_one, at) => madeUpFinding({ id: at + 1, paragraph_index: at })) }
  at('spacing')
  await open(long)
  await press('Previous') // from the first to the last
  expect(list().textContent).toContain('51 to 60 of 60')
  expect(within(list()).getByRole('button', { pressed: true }).textContent).toBe('60. Paid. Next')
})

test('when applying from the list is refused, the ticks stay', async () => {
  at('spacing')
  await open(MANY, {}, () => Response.json({ detail: 'Not now.' }, { status: 409 }))
  await user.click(boxes()[0])
  await pressPage('Apply 2 selected')
  expect((await screen.findByRole('alert')).textContent).toBe('Not now.')
  await waitFor(() => expect(button('Apply 2 selected').disabled).toBe(false))
})

// --- Typing other words ----------------------------------------------------------------------------

const ONE_TERM = { ...REVIEW, findings: [term] }
/** The field opens with a button, so nobody changes words by accident. */
async function openTerm(decisions?: () => Response, preview?: () => Response | Promise<Response>) {
  at('defined_terms')
  const fetch = await open(ONE_TERM, {}, decisions, preview)
  expect(within(item()).queryByRole('textbox')).toBeNull()
  await press('Replace wording')
  return fetch
}
const box = () => within(item()).getByRole<HTMLInputElement>('textbox', { name: 'New wording' })
const confirm = () => within(item()).queryByRole('button', { name: 'Save this wording' })
const final = (final_text: string) => () => Response.json({ final_text })

test('the wording starts with the words in the document, and has the focus', async () => {
  await openTerm()
  expect(box().value).toBe('the Provider')
  expect(document.activeElement).toBe(box())
  // The advice stays, right above the field.
  expect(item().textContent).toMatch(/What the AI advisesUse Supplier\.New wording/)
  await press('Cancel')
  expect(within(item()).queryByRole('textbox')).toBeNull()
  expect(document.activeElement).toBe(within(item()).getByRole('button', { name: 'Replace wording' }))
})

test('the field and the final text are in the font of the document', async () => {
  const blocks = REVIEW.blocks.map((block): Block => (block.type === 'paragraph'
    ? { ...block, fonts: [madeUpPiece(0, 10, 'Georgia', 12), madeUpPiece(10, block.text.length, 'Arial', 10)] } : block))
  at('defined_terms')
  await open({ ...ONE_TERM, blocks }, {}, undefined, final('Supplier'))
  const inArial = 'Arial, sans-serif'
  expect(within(item()).getByText('the Provider').style.fontFamily).toBe(inArial)
  await press('Replace wording')
  expect(box().style.fontFamily).toBe(inArial)
  await press('Show the final text')
  expect((await within(item()).findByText('Supplier')).style.fontFamily).toBe(inArial)
})

test('a small link under the field sends the finding to Word instead', async () => {
  const fetch = await openTerm(() => Response.json(decided(ONE_TERM, 3, 'correct_in_word')))
  await press('I will correct it in Word instead')
  expect(sent(fetch)).toEqual([{ action: 'correct_in_word', finding_ids: [3], reviewer: 'Asha Example' }])
  expect(await within(item()).findByText('To correct in Word')).toBeTruthy()
})

test('after undo the two buttons are there again, not the field', async () => {
  let now = decided(ONE_TERM, 3, 'correct_in_word')
  await openTerm(() => Response.json(now))
  await press('I will correct it in Word instead')
  await within(item()).findByText('To correct in Word')
  now = ONE_TERM
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Replace wording' })
  expect(within(item()).queryByRole('textbox')).toBeNull()
})

test('the final text is shown before it can be confirmed', async () => {
  const review = decided(ONE_TERM, 3, 'replace', {
    changes: [{ start: 17, end: 29, text: 'the Supplier in clause\u00a07' }],
    decision: { action: 'replace', text: 'the Supplier in clause\u00a07', reviewer: 'Asha Example', at: '' } })
  const fetch = await openTerm(() => Response.json(review), final('the Supplier in clause\u00a07'))
  await user.clear(box())
  await user.type(box(), 'the Supplier in clause 7')
  expect(confirm()).toBeNull()
  await press('Show the final text')

  expect(await within(item()).findByText(/The document will say/)).toBeTruthy()
  expect(item().textContent).toContain('the·Supplier·in·clause°7')
  expect(sent(fetch)).toEqual([])
  await press('Save this wording')
  expect(sent(fetch)).toEqual([
    { action: 'replace', finding_ids: [3], reviewer: 'Asha Example', text: 'the Supplier in clause 7' }])
  await waitFor(() => expect(item().textContent).toContain('Replaced with “the Supplier in clause\u00a07”'))
})

test('Enter in the box shows the final text and never confirms', async () => {
  const fetch = await openTerm(undefined, final('Supplier'))
  await user.clear(box())
  await user.type(box(), 'Supplier{Enter}')
  await waitFor(() => expect(confirm()).toBeTruthy())
  await user.type(box(), '{Enter}')
  expect(sent(fetch)).toEqual([])
})

test('changing the text again takes the final text and Confirm away', async () => {
  await openTerm(undefined, final('Supplier'))
  await press('Show the final text')
  await waitFor(() => expect(confirm()).toBeTruthy())
  await user.type(box(), 's')
  expect(confirm()).toBeNull()
  expect(item().textContent).not.toContain('The document will say')
})

test('a late answer for older text is ignored', async () => {
  let finish = (_answer: Response) => {}
  await openTerm(undefined, () => new Promise((resolve) => { finish = resolve }))
  await press('Show the final text')
  await user.type(box(), ' Ltd')
  finish(Response.json({ final_text: 'the Provider' }))
  await new Promise((resolve) => setTimeout(resolve, 20))
  expect(confirm()).toBeNull()
})

test('text that is not allowed gives the message under the box', async () => {
  const detail = 'The new text cannot be empty.'
  await openTerm(undefined, () => Response.json({ detail }, { status: 422 }))
  await user.clear(box())
  await press('Show the final text')
  expect((await within(item()).findByRole('alert')).textContent).toBe(detail)
  expect(confirm()).toBeNull()
  await user.type(box(), 'S')
  expect(within(item()).queryByRole('alert')).toBeNull()
})
