import { render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpCheck, madeUpFinding, madeUpPiece, REPORT } from '../test-api'
import {
  user, FLAG, FONT, spacing, date, term, REVIEW, by, decided, open, paper, highlight, item, itemButtons,
  press, sent,
} from '../test-review'
import type { FontPiece, Review } from '../types/api'

beforeEach(() => {
  window.location.hash = '#/review/run-1'
  localStorage.setItem('docqa.reviewer', 'Asha Example')
})

// --- The document ------------------------------------------------------------------------

test('a fix is blue and a flag is red and underlined, and both say what they are', async () => {
  await open(REVIEW)
  expect(highlight('Spacing, fix: Paid. Next').className).toContain('bg-fix')
  const flag = highlight('Defined terms, flag: the Provider')
  expect(flag.className).toContain('bg-flag-pale')
  expect(flag.className).toContain('underline')
})

const lines = () => [...paper().children].map((element) => element.textContent)

test('an open fix shows its spaces as they are now, and no other spaces', async () => {
  await open(REVIEW)
  expect(lines()).toEqual(['Paid.·Next. Then rest.', 'Due on 5·January the Provider pays.'])
})

test('an accepted fix shows the fixed text of the API with a thin blue line under it', async () => {
  await open(decided(decided(REVIEW, 1, 'accept'), 2, 'accept'))
  expect(lines()).toEqual(['Paid.··Next. Then rest.', 'Due on 5°January the Provider pays.'])
  const fixed = highlight('Non-breaking spaces, fix, fixed: 5 January')
  expect(fixed.className).toContain('underline')
  expect(fixed.className).toContain('decoration-done')
  expect(fixed.className).not.toContain('bg-fix')
})

test('a rejected fix shows the plain original text', async () => {
  await open(decided(REVIEW, 2, 'reject'))
  expect(lines()[1]).toBe('Due on 5 January the Provider pays.')
  expect(highlight('Non-breaking spaces, fix, decided: 5 January').className).not.toMatch(/bg-fix|underline/)
})

test('an accepted replacement shows the new words with the same line', async () => {
  const changes = [{ start: 21, end: 27, text: 'Suppli' }]
  const decision = { ...by('replace'), text: 'the Supplier' }
  await open(decided(REVIEW, 3, 'replace', { changes, decision }))
  expect(lines()[1]).toBe('Due on 5·January the Supplier pays.')
  const words = highlight('Defined terms, flag, fixed: the Supplier')
  expect(words.className).toContain('decoration-done')
  expect(words.className).not.toContain('bg-flag')
})

test('undo shows the text and the highlight as they were before', async () => {
  await open(decided(REVIEW, 2, 'accept'), {}, () => Response.json(REVIEW))
  await user.click(highlight(/^Non-breaking spaces/))
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Accept' })
  expect(lines()[1]).toBe('Due on 5·January the Provider pays.')
  expect(highlight('Non-breaking spaces, fix: 5 January').className).toContain('bg-fix')
})

const line = () => highlight(/^Font and size/)
const lineLook = () => line().firstElementChild!.className

test('an open wrong font has only a strong blue line beside the paragraph', async () => {
  await open({ ...REVIEW, findings: [spacing, FONT] })
  expect(line().getAttribute('aria-label')).toBe('Font and size, fix: Paid. Next. Then rest.')
  expect(line().closest('p')).toBe(paper().children[0])
  expect(lineLook()).toContain('bg-primary')
  // The only thing that is highlighted in the text is the small fix.
  expect([...paper().querySelectorAll('.bg-fix')].map((element) => element.textContent)).toEqual(['Paid.·Next'])
})

test('a selected line has a frame, and the text has none', async () => {
  await open({ ...REVIEW, findings: [spacing, FONT] })
  await user.click(line())
  expect(within(item()).getByRole('heading', { name: 'Font and size' })).toBeTruthy()
  expect(line().getAttribute('aria-pressed')).toBe('true')
  expect(lineLook()).toContain('ring-ink')
  expect(paper().querySelectorAll('.ring-ink')).toHaveLength(1)
  expect(highlight(/^Spacing/).getAttribute('aria-pressed')).toBe('false')
})

test('the line works from the keyboard, and is pale once accepted', async () => {
  const review = { ...REVIEW, findings: [spacing, FONT] }
  await open(review, {}, () => Response.json(decided(review, 9, 'accept')))
  line().focus()
  await user.keyboard('{Enter}')
  await user.tab()
  await user.keyboard('{Enter}')
  await screen.findByText('Accepted: Font and size')
  expect(line().getAttribute('aria-label')).toBe('Font and size, fix, fixed: Paid. Next. Then rest.')
  expect(lineLook()).toContain('bg-fix')
  expect(lineLook()).not.toContain('bg-primary')
})

/** The first paragraph in these fonts, as the API would send it. */
function inFonts(review: Review, ...fonts: FontPiece[]): Review {
  return { ...review, blocks: review.blocks.map((block) =>
    block.type === 'paragraph' && block.index === 0 ? { ...block, fonts } : block) }
}
const looks = () => [...paper().children[0].querySelectorAll<HTMLElement>('[style]')]
  .map((element) => [element.textContent, element.style.fontFamily, element.style.fontSize])

test('text is drawn in the font and size that it has now', async () => {
  const review = inFonts({ ...REVIEW, findings: [FONT] }, madeUpPiece(0, 22, 'Calibri', 11))
  const fixed = inFonts(decided(review, 9, 'accept'), madeUpPiece(0, 22, 'Times New Roman', 12))
  let now = fixed
  await open(review, {}, () => Response.json(now))
  const before = [['Paid. Next. Then rest.', 'Calibri, sans-serif', '17.6px']]
  expect(looks()).toEqual(before)
  await press('Accept')
  await within(item()).findByText(/^Accepted/)
  expect(looks()).toEqual([['Paid. Next. Then rest.', 'Times New Roman, Tinos, serif', '19.2px']])
  now = review
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Accept' })
  expect(looks()).toEqual(before)
})

test('highlights keep working when the font changes inside them', async () => {
  await open(inFonts(REVIEW, madeUpPiece(0, 6, 'Arial', 10), madeUpPiece(6, 22, 'Georgia', 12)))
  expect(highlight(/^Spacing/).textContent).toBe('Paid.·Next')
  expect(looks().map(([text, family]) => [text, family])).toEqual([
    ['Paid.·Next', 'Arial, sans-serif'], // the highlight itself, so that it is as high as its text
    ['Paid.', 'Arial, sans-serif'], ['·', 'Arial, sans-serif'], ['Next', 'Georgia, sans-serif'], ['. Then rest.', 'Georgia, sans-serif']])
})

test('the look of the first words does not spread over the rest of a highlight', async () => {
  await open(inFonts(REVIEW, madeUpPiece(0, 6, 'Arial', 10, { italic: true, bold: true, colour: 'C00000' }), madeUpPiece(6, 22, 'Arial', 10)))
  const whole = highlight(/^Spacing/)
  expect([...whole.style]).toEqual(['font-family', 'font-size']) // only what makes it as high as its text
  const pieces = [...whole.querySelectorAll<HTMLElement>('[style]')]
  expect(pieces.map((piece) => [piece.textContent, piece.style.fontStyle, piece.style.color])).toEqual([
    ['Paid.', 'italic', 'rgb(192, 0, 0)'], ['·', 'italic', 'rgb(192, 0, 0)'], ['Next', '', '']])
})

test('headings are drawn in their font too', async () => {
  const fonts = [madeUpPiece(0, 4, 'Georgia', 16)]
  await open({ ...REVIEW, blocks: [{ type: 'paragraph', index: 0, text: 'Fees', heading_level: 1, fonts }], findings: [] })
  expect(within(screen.getByRole('heading', { name: 'Fees' })).getByText('Fees').style.fontFamily).toBe('Georgia, sans-serif')
})

test('colour, bold and italic are drawn, in headings too', async () => {
  const fonts = [
    madeUpPiece(0, 2, 'Arial', 10, { colour: '365F91', bold: true }), madeUpPiece(2, 4, 'Arial', 10, { italic: true, colour: 'FFFFFF' })]
  await open({ ...REVIEW, blocks: [{ type: 'paragraph', index: 0, text: 'Fees', heading_level: 1, fonts }], findings: [] })
  const heading = within(screen.getByRole('heading', { name: 'Fees' }))
  const [first, second] = [heading.getByText('Fe'), heading.getByText('es')]
  expect([first.style.color, first.style.fontWeight, first.style.fontStyle]).toEqual(['rgb(54, 95, 145)', '700', ''])
  expect([second.style.color, second.style.fontWeight, second.style.fontStyle]).toEqual(['', '400', 'italic'])
})

test('a harmful font name can only choose a font', async () => {
  const font = 'x"; position: fixed; background: url(https://evil.example/a.png) } body { display: none }'
  await open(inFonts(REVIEW, madeUpPiece(0, 22, font, 11)))
  const allowed = ['font-weight', 'font-family', 'font-size']
  const drawn = [...paper().querySelectorAll<HTMLElement>('[style]')]
  expect(drawn.length).toBeGreaterThan(2)
  for (const { style } of drawn) {
    expect([...style].filter((property) => !allowed.includes(property))).toEqual([])
    expect(style.cssText).not.toMatch(/url\(|[{}]/)
  }
})

test('a font finding shows a few words before and after, each in its own font', async () => {
  await open({ ...REVIEW, findings: [{ ...FONT, quote: 'One two three four five six seven', after: 'One two three four five six seven' }] })
  const shown = within(item()).getAllByRole('definition')
  expect(shown.map((element) => element.textContent)).toEqual([
    'One two three four five…Calibri 11 pt', 'One two three four five…Times New Roman 12 pt'])
  expect(shown.map((element) => element.querySelector<HTMLElement>('[style]')!.style.fontFamily)).toEqual([
    'Calibri, sans-serif', 'Times New Roman, Tinos, serif'])
})

test('a rejected wrong font has no line until the mouse or the keyboard is on it', async () => {
  await open(decided({ ...REVIEW, findings: [FONT, date] }, 9, 'reject'))
  expect(lineLook()).toContain('bg-transparent')
  await user.click(line())
  expect(itemButtons()).toEqual(['Undo', 'Previous', 'Next'])
})

test('a wrong font that cannot be fixed is red like every flag', async () => {
  const flag = { ...FONT, ...FLAG, font_before: null, font_after: null, actions: [...FLAG.actions], reason: 'This paragraph has tracked changes.' }
  await open({ ...REVIEW, findings: [flag] })
  expect(line().className).toContain('bg-flag-pale')
})

test('a spacing fix inside a wrong font can be decided without the other', async () => {
  const review = { ...REVIEW, findings: [FONT, spacing] }
  const fetch = await open(review, {}, () => Response.json(decided(review, 1, 'accept')))

  await user.click(highlight(/^Font and size/))
  expect(within(item()).getByRole('heading', { name: 'Font and size' })).toBeTruthy()
  await user.click(highlight(/^Spacing/))
  await press('Accept')

  expect(await screen.findByText('Accepted: Spacing')).toBeTruthy()
  expect(sent(fetch)[0].finding_ids).toEqual([1])
  expect(lineLook()).toContain('bg-primary')
})

test('the keyboard stops once at each finding, also when another one is inside it', async () => {
  const font = madeUpFinding({
    id: 9, skill: 'font_and_size', after: null, start: 0, end: 22, highlight_start: 0, highlight_end: 22 })
  const inside = { ...spacing, start: 11, end: 12, highlight_start: 6, highlight_end: 16 }
  await open({ ...REVIEW, findings: [font, inside] })
  expect(within(paper()).getAllByRole('button').map((button) => button.tabIndex)).toEqual([0, 0])
})

test('picking a finding scrolls to it and so does moving on, but opening the page does not', async () => {
  const scroll = vi.mocked(Element.prototype.scrollIntoView)
  scroll.mockClear()
  await open(REVIEW, {}, () => Response.json(decided(REVIEW, 1, 'accept')))
  expect(scroll).not.toHaveBeenCalled()
  await press('Accept')
  await screen.findByText('Accepted: Spacing')
  expect(scroll.mock.contexts).toEqual([highlight(/^Non-breaking spaces/)])
  await press('Next')
  expect(scroll.mock.contexts[1]).toBe(highlight(/^Defined terms/))
})

test('document text in a finding is shown as text', async () => {
  const quote = '<b>x</b> y'
  await open({ ...REVIEW, findings: [{ ...spacing, quote, after: '<b>x</b>  y' }] })
  expect(item().textContent).toContain('<b>x</b>·y')
  expect(item().querySelector('b')).toBeNull()
})

// --- The checklist and the selected item ---------------------------------------------------

test('the checklist shows what is left, what passed and what was not checked', async () => {
  const checks = REVIEW.checks.map((check) => (check.skill === 'spacing' ? { ...check, left: 0 } : check))
  const sentences = ['Headers, footers and footnotes are not checked.', 'Party names were not checked, because the AI service did not answer.']
  await open({ ...REVIEW, checks }, { not_checked: sentences })
  const list = screen.getByRole('navigation', { name: 'Checklist' })
  expect(within(list).getAllByRole('button').map((button) => button.textContent)).toEqual([
    'Non-breaking spaces1 left', 'SpacingDone', 'Defined terms1 left'])
  expect(list.textContent).toContain('Underlined: fixed')
  expect(list.textContent).toContain('Blue line: wrong font or size')
  expect(list.textContent).toContain('Passed: Placeholders, Font and size')
  expect(within(list).getAllByRole('listitem').map((line) => line.textContent)).toEqual(sentences)
})

test('choosing a check opens its first undecided finding', async () => {
  const later = madeUpFinding({ id: 4, quote: 'Next. Then', start: 11, end: 12, highlight_start: 6, highlight_end: 16 })
  const review = decided({ ...REVIEW, findings: [spacing, later, date, term] }, 1, 'reject')
  await open(review)
  const check = screen.getByRole('button', { name: /^Spacing.*left$/ })
  await user.click(check)
  expect(item().textContent).toContain('Next.·Then')
  expect(check.getAttribute('aria-pressed')).toBe('true')
  expect(document.activeElement).toBe(within(item()).getByRole('heading', { name: 'Spacing' }))
})

test('Next and Previous go through every finding, also one without any text', async () => {
  const empty = madeUpFinding({
    id: 4, skill: 'heading_styles', paragraph_index: 2, quote: '', start: 0, end: 0, highlight_start: 0,
    highlight_end: 0, ...FLAG, actions: [...FLAG.actions] })
  await open({
    ...REVIEW,
    blocks: [...REVIEW.blocks, { type: 'paragraph', index: 2, text: '', heading_level: null, fonts: [] }],
    checks: [...REVIEW.checks, madeUpCheck({ skill: 'heading_styles', name: 'Heading styles' })],
    findings: [empty, term, date, spacing], // the page puts them in the order of the document
  })
  const title = () => within(item()).getByRole('heading').textContent
  const seen = [title()]
  for (let i = 0; i < 4; i++) {
    await press('Next')
    seen.push(title())
  }
  expect(seen).toEqual(['Spacing', 'Non-breaking spaces', 'Defined terms', 'Heading styles', 'Spacing'])
  expect(document.activeElement).toBe(within(item()).getByRole('button', { name: 'Next' }))
  await press('Previous')
  expect(title()).toBe('Heading styles')
})

test('a fix shows the problem, the advice and the text before and after', async () => {
  await open(REVIEW)
  const text = item().textContent
  for (const part of ['We can fix this', 'One space after a sentence.', 'Use two spaces.', 'Paid.·Next', 'Paid.··Next']) {
    expect(text).toContain(part)
  }
  expect(text).not.toContain('Found by AI')
})

test('a finding of an AI check says so, and when the AI was not sure', async () => {
  await open({ ...REVIEW, findings: [{ ...term, uncertain: true }] })
  const text = item().textContent
  expect(text).toContain('You decide')
  expect(text).toContain('Found by AI, so please check it.')
  expect(text).toContain('The AI was not sure.')
})

test('the reason why there is no fix is shown', async () => {
  await open({ ...REVIEW, findings: [{ ...spacing, ...FLAG, actions: [], reason: 'This paragraph has tracked changes.' }] })
  expect(item().textContent).toContain('This paragraph has tracked changes.')
})

test('a wrong font says how many other paragraphs have it', async () => {
  await open({ ...REVIEW, findings: [FONT] }, { font_groups: [{ findings: [{ id: 9 }, { id: 10 }, { id: 11 }] }] })
  expect(item().textContent).toContain('2 other paragraphs have the same problem.')
})

test('words that were not found are explained', async () => {
  await open({ ...REVIEW, findings: [{ ...term, exact: false }] })
  expect(item().textContent).toContain('The exact words were not found, so the whole paragraph is highlighted.')
})

test.each([
  [['accept', 'reject'], ['Accept', 'Reject']],
  [['reject'], ['Reject']],
  [['correct_in_word', 'not_a_problem'], ['Correct in Word', 'Not a problem']],
  [['replace', 'correct_in_word', 'not_a_problem'], ['Change text', 'Correct in Word', 'Not a problem']],
] as const)('the buttons for %s', async (actions, names) => {
  await open({ ...REVIEW, findings: [{ ...spacing, actions: [...actions] }] })
  expect(itemButtons()).toEqual([...names, 'Previous', 'Next'])
})

test('a fix that overlaps an accepted change says why it cannot be accepted', async () => {
  await open({ ...REVIEW, findings: [{ ...spacing, actions: ['reject'], conflicts_with: [2] }, date] })
  expect(item().textContent).toContain('You accepted another change to the same text. Undo that one first to accept this.')
})

// --- Deciding ------------------------------------------------------------------------------

test('accepting sends one finding, and the page shows what the API answers', async () => {
  let finish = (_answer: Response) => {}
  const fetch = await open(REVIEW, {}, () => new Promise((resolve) => { finish = resolve }))
  expect(screen.getByText('0 of 3 decided')).toBeTruthy()

  await press('Accept')
  const accept = within(item()).getByRole<HTMLButtonElement>('button', { name: 'Accept' })
  expect(accept.disabled).toBe(true)
  await user.click(accept)
  expect(sent(fetch)).toEqual([{ action: 'accept', finding_ids: [1], reviewer: 'Asha Example' }])

  finish(Response.json(decided(REVIEW, 1, 'accept')))
  expect(await screen.findByText('1 of 3 decided')).toBeTruthy()
  await press('Previous')
  expect(within(item()).getByText('Accepted')).toBeTruthy()
  expect(itemButtons()).toEqual(['Undo', 'Previous', 'Next'])
})

test.each([
  ['reject', 'Rejected'], ['correct_in_word', 'To correct in Word'], ['not_a_problem', 'Not a problem'],
] as const)('the decision %s is named, with who made it', async (action, words) => {
  await open(decided({ ...REVIEW, findings: [spacing] }, 1, action))
  expect(item().textContent).toContain(`${words} by Asha Example`)
  expect(screen.getByText('Everything is decided')).toBeTruthy()
})

test('a refused decision shows the message and loads the review again', async () => {
  const message = 'This has already been decided. Undo that first.'
  let now = REVIEW
  const fetch = apiAnswers({
    '/runs/run-1/review': () => Response.json(now),
    '/runs/run-1': () => Response.json(REPORT),
    '/runs/run-1/decisions': () => Response.json({ detail: message, finding_ids: [1] }, { status: 409 }),
  })
  render(<App />)
  await screen.findByRole('article')
  now = decided(REVIEW, 1, 'reject') // by someone else
  await press('Accept')

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(message)
  await waitFor(() => expect(itemButtons()).toEqual(['Undo', 'Previous', 'Next']))
  expect(document.activeElement).toBe(alert)
  expect(sent(fetch)).toHaveLength(1)

  await press('Next')
  expect(screen.queryByRole('alert')).toBeNull()
})

test('when the server does not answer, the item stays as it was', async () => {
  await open(REVIEW, {}, () => new Response('', { status: 502 }))
  await press('Reject')
  expect((await screen.findByRole('alert')).textContent).toContain('The server did not answer.')
  expect(itemButtons()).toEqual(['Accept', 'Reject', 'Previous', 'Next'])
  expect(within(item()).getByRole<HTMLButtonElement>('button', { name: 'Accept' }).disabled).toBe(false)
})

test('someone without a remembered name is asked for it before deciding', async () => {
  localStorage.clear()
  const fetch = await open(REVIEW, {}, () => Response.json(decided(REVIEW, 1, 'accept')))
  expect(itemButtons()).toEqual(['Save name', 'Previous', 'Next'])
  await user.type(within(item()).getByLabelText('Your name'), ' Ben Example ')
  await press('Save name')
  expect(screen.getByText('Reviewing as Ben Example')).toBeTruthy()
  await press('Accept')
  expect(sent(fetch)[0].reviewer).toBe('Ben Example')
})

test('a finding can be decided and undone with the keyboard only', async () => {
  let now = REVIEW
  const fetch = apiAnswers({
    '/runs/run-1/review': () => Response.json(now),
    '/runs/run-1': () => Response.json(REPORT),
    '/runs/run-1/decisions': () => Response.json(now),
  })
  render(<App />)
  await screen.findByRole('article')
  while (document.activeElement !== highlight(/^Non-breaking spaces/)) await user.tab()
  now = decided(REVIEW, 2, 'accept')
  await user.keyboard('{Enter}')
  await user.tab()
  await user.keyboard('{Enter}')
  await screen.findByText('Accepted: Non-breaking spaces')
  now = REVIEW
  await user.tab({ shift: true }) // from the next item back to the Undo above it
  await user.keyboard(' ')
  await waitFor(() => expect(itemButtons()).toEqual(['Accept', 'Reject', 'Previous', 'Next']))
  expect(sent(fetch).map((request) => [request.action, request.finding_ids])).toEqual([['accept', [2]], ['undo', [2]]])
})

// --- Notices -------------------------------------------------------------------------------

test('without findings the page says so, and what was not checked', async () => {
  await open({ ...REVIEW, findings: [], checks: [madeUpCheck({ status: 'passed', total: 0, left: 0 })] })
  expect(screen.getByRole('heading', { name: 'No problems found' })).toBeTruthy()
  expect(document.body.textContent).toContain('Headers, footers and footnotes are not checked.')
  expect(screen.queryByRole('region', { name: 'Selected item' })).toBeNull()
  expect(screen.queryByText(/decided/)).toBeNull()
})

test('a check that did not run gives a clear warning', async () => {
  const sentence = 'Defined terms were not checked, because the AI service did not answer.'
  await open(REVIEW, { partial: true, not_checked: [sentence] })
  expect(screen.getByText('Some checks did not run, so there may be more problems. See “Not checked”.')).toBeTruthy()
  expect(screen.getByRole('navigation', { name: 'Checklist' }).textContent).toContain(sentence)
})

test('there is no warning when every check ran', async () => {
  await open(REVIEW)
  expect(screen.queryByText(/Some checks did not run/)).toBeNull()
})
