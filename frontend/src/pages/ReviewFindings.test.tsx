import { render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpFinding, madeUpPiece, REPORT } from '../test-api'
import {
  user, FLAG, FONT, spacing, date, term, REVIEW, at, by, decided, open, paper, highlight, item, itemButtons,
  press, sent, title,
} from '../test-review'
import type { Block, FontPiece, Review } from '../types/api'

beforeEach(() => {
  at('spacing')
  localStorage.setItem('docqa.reviewer', 'Asha Example')
})

// --- The document ------------------------------------------------------------------------

test('a fix is green, and says what it is', async () => {
  await open(REVIEW)
  expect(highlight('Spacing, fix: Paid. Next').className).toContain('bg-fix')
})

test('a flag is amber and underlined, and says what it is', async () => {
  at('defined_terms')
  await open(REVIEW)
  const flag = highlight('Defined terms, flag: the Provider')
  expect(flag.className).toContain('bg-flag-pale')
  expect(flag.className).toContain('underline')
})

const lines = () => [...paper().children].map((element) => element.textContent)

test('only the marks of the opened check are shown, with its spaces as they are now', async () => {
  await open(REVIEW)
  expect(lines()).toEqual(['Paid.·Next. Then rest.', 'Due on 5 January the Provider pays.'])
  expect(within(paper()).getAllByRole('button')).toEqual([highlight(/^Spacing/)])
})

test('a change that was approved in another check is in the text, without a mark', async () => {
  at('defined_terms')
  await open(decided(decided(REVIEW, 1, 'accept'), 2, 'accept'))
  expect(lines()).toEqual(['Paid.  Next. Then rest.', 'Due on 5\u00a0January the Provider pays.'])
  expect(within(paper()).getAllByRole('button')).toEqual([highlight(/^Defined terms/)])
})

test('an accepted fix shows the fixed text of the API with a thin line under it', async () => {
  at('non_breaking_spaces')
  await open(decided(decided(REVIEW, 1, 'accept'), 2, 'accept'))
  expect(lines()[1]).toBe('Due on 5°January the Provider pays.')
  const fixed = highlight('Non-breaking spaces, fix, fixed: 5 January')
  expect(fixed.className).toContain('underline')
  expect(fixed.className).toContain('decoration-done')
  expect(fixed.className).not.toContain('bg-fix')
})

test('a fix that was not applied shows the plain original text', async () => {
  at('non_breaking_spaces')
  await open(decided(REVIEW, 2, 'reject'))
  expect(lines()[1]).toBe('Due on 5 January the Provider pays.')
  expect(highlight('Non-breaking spaces, fix, decided: 5 January').className).not.toMatch(/bg-fix|underline/)
})

test('an approved wording shows the new words with the same line', async () => {
  at('defined_terms')
  const changes = [{ start: 21, end: 27, text: 'Suppli' }]
  const decision = { ...by('replace'), text: 'the Supplier' }
  await open(decided(REVIEW, 3, 'replace', { changes, decision }))
  expect(lines()[1]).toBe('Due on 5 January the Supplier pays.')
  const words = highlight('Defined terms, flag, fixed: the Supplier')
  expect(words.className).toContain('decoration-done')
  expect(words.className).not.toContain('bg-flag')
})

test('undo shows the text and the highlight as they were before', async () => {
  at('non_breaking_spaces')
  await open(decided(REVIEW, 2, 'accept'), {}, () => Response.json(REVIEW))
  await user.click(highlight(/^Non-breaking spaces/))
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Apply fix' })
  expect(lines()[1]).toBe('Due on 5·January the Provider pays.')
  expect(highlight('Non-breaking spaces, fix: 5 January').className).toContain('bg-fix')
})

const line = () => highlight(/^Font and size/)
const lineLook = () => line().firstElementChild!.className

test('an open wrong font has only a strong line beside the paragraph', async () => {
  at('font_and_size')
  await open({ ...REVIEW, findings: [spacing, FONT] })
  expect(line().getAttribute('aria-label')).toBe('Font and size, fix: Paid. Next. Then rest.')
  expect(line().closest('p')).toBe(paper().children[0])
  expect(lineLook()).toContain('bg-primary')
  expect(paper().querySelector('.bg-fix')).toBeNull() // nothing in the text itself
})

test('a selected line has a frame, and the text has none', async () => {
  at('font_and_size')
  await open({ ...REVIEW, findings: [spacing, FONT] })
  expect(line().getAttribute('aria-pressed')).toBe('true')
  expect(lineLook()).toContain('ring-ink')
  expect(paper().querySelectorAll('.ring-ink')).toHaveLength(1)
})

test('the line works from the keyboard, and is pale once the fix is applied', async () => {
  at('font_and_size')
  const review = { ...REVIEW, findings: [spacing, FONT] }
  await open(review, {}, () => Response.json(decided(review, 9, 'accept')))
  line().focus()
  await user.keyboard('{Enter}')
  expect(document.activeElement).toBe(within(item()).getByRole('heading'))
  await user.tab()
  await user.keyboard('{Enter}')
  await within(item()).findByText('Fix applied')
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
  at('font_and_size')
  const review = inFonts({ ...REVIEW, findings: [FONT] }, madeUpPiece(0, 22, 'Calibri', 11))
  const fixed = inFonts(decided(review, 9, 'accept'), madeUpPiece(0, 22, 'Times New Roman', 12))
  let now = fixed
  await open(review, {}, () => Response.json(now))
  const before = [['Paid. Next. Then rest.', 'Calibri, Carlito, sans-serif', '17.6px']]
  expect(looks()).toEqual(before)
  await press('Apply fix')
  await within(item()).findByText('Fix applied')
  expect(looks()).toEqual([['Paid. Next. Then rest.', 'Times New Roman, Tinos, serif', '19.2px']])
  now = review
  await press('Undo')
  await within(item()).findByRole('button', { name: 'Apply fix' })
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
  await open({ ...REVIEW, blocks: [{ type: 'paragraph', index: 0, text: 'Fees', heading_level: 1, fonts }], findings: [{ ...spacing, paragraph_index: 9 }] })
  expect(within(screen.getByRole('heading', { name: 'Fees' })).getByText('Fees').style.fontFamily).toBe('Georgia, sans-serif')
})

test('colour, bold and italic are drawn, in headings too', async () => {
  const fonts = [
    madeUpPiece(0, 2, 'Arial', 10, { colour: '365F91', bold: true }), madeUpPiece(2, 4, 'Arial', 10, { italic: true, colour: 'FFFFFF' })]
  await open({ ...REVIEW, blocks: [{ type: 'paragraph', index: 0, text: 'Fees', heading_level: 1, fonts }], findings: [{ ...spacing, paragraph_index: 9 }] })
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
  at('font_and_size')
  await open({ ...REVIEW, findings: [{ ...FONT, quote: 'One two three four five six seven', after: 'One two three four five six seven' }] })
  const shown = within(item()).getAllByRole('definition')
  expect(shown.map((element) => element.textContent)).toEqual([
    'One two three four five…Calibri 11 pt', 'One two three four five…Times New Roman 12 pt'])
  expect(shown.map((element) => element.querySelector<HTMLElement>('[style]')!.style.fontFamily)).toEqual([
    'Calibri, Carlito, sans-serif', 'Times New Roman, Tinos, serif'])
})

test('a wrong font that is kept has no line until the mouse or the keyboard is on it', async () => {
  at('font_and_size')
  await open(decided({ ...REVIEW, findings: [FONT, date] }, 9, 'reject'))
  expect(lineLook()).toContain('bg-transparent')
  await user.click(line())
  expect(itemButtons()).toEqual(['Undo'])
})

test('a wrong font that cannot be fixed is amber like every flag', async () => {
  at('font_and_size')
  const flag = { ...FONT, ...FLAG, font_before: null, font_after: null, actions: [...FLAG.actions], reason: 'This paragraph has tracked changes.' }
  await open({ ...REVIEW, findings: [flag] })
  expect(line().className).toContain('bg-flag-pale')
})

test('the keyboard stops once at each finding, also when another one is inside it', async () => {
  const around = madeUpFinding({ id: 9, start: 0, end: 22, highlight_start: 0, highlight_end: 22 })
  const inside = { ...spacing, start: 11, end: 12, highlight_start: 6, highlight_end: 16 }
  await open({ ...REVIEW, findings: [around, inside] })
  expect(within(paper()).getAllByRole('button').map((button) => button.tabIndex)).toEqual([0, 0])
})

test('document text in a finding is shown as text', async () => {
  const quote = '<b>x</b> y'
  await open({ ...REVIEW, findings: [{ ...spacing, quote, after: '<b>x</b>  y' }] })
  expect(item().textContent).toContain('<b>x</b>·y')
  expect(item().querySelector('b')).toBeNull()
})

// --- The selected finding ---------------------------------------------------------------

test('a fix shows the problem, the advice and the text before and after', async () => {
  await open(REVIEW)
  const text = item().textContent
  for (const part of ['The app can fix this', 'One space after a sentence.', 'Use two spaces.', 'Paid.·Next', 'Paid.··Next']) {
    expect(text).toContain(part)
  }
  expect(text).not.toContain('Found by AI')
})

test('a finding of an AI check says so, and when the AI was not sure', async () => {
  at('defined_terms')
  await open({ ...REVIEW, findings: [{ ...term, uncertain: true }] })
  const text = item().textContent
  expect(text).toContain('Needs your decision')
  expect(text).toContain('Found by AI, so please check it.')
  expect(text).toContain('The AI was not sure.')
  expect(text).toContain('What the AI advisesUse Supplier.')
})

test('the reason why there is no fix is shown', async () => {
  await open({ ...REVIEW, findings: [{ ...spacing, ...FLAG, actions: [], reason: 'This paragraph has tracked changes.' }] })
  expect(item().textContent).toContain('This paragraph has tracked changes.')
})

test('a wrong font says how many other paragraphs still have it', async () => {
  const more = [10, 11, 12].map((id) => ({ ...FONT, id }))
  const groups = { font_groups: [{ findings: [9, 10, 11, 12].map((id) => ({ id })) }] }
  at('font_and_size', 9)
  await open(decided({ ...REVIEW, findings: [FONT, ...more] }, 11, 'accept'), groups)
  expect(item().textContent).toContain('2 other paragraphs have the same problem.') // not the one that is fixed
})

test('words that were not found are explained', async () => {
  at('defined_terms')
  await open({ ...REVIEW, findings: [{ ...term, exact: false }] })
  expect(item().textContent).toContain('The exact words were not found, so the whole paragraph is marked.')
})

test.each([
  [['accept', 'reject'], ['Apply fix', 'Keep original']],
  [['reject'], ['Keep original']],
  [['correct_in_word', 'not_a_problem'], ['Correct in Word', 'Keep as written']],
  [['replace', 'correct_in_word', 'not_a_problem'], ['Replace wording', 'Keep as written']],
  [[], []],
] as const)('the buttons for %s', async (actions, names) => {
  await open({ ...REVIEW, findings: [{ ...spacing, actions: [...actions] }] })
  expect(within(item()).queryAllByRole('button').map((button) => button.textContent)).toEqual(names)
})

test('a fix that overlaps an approved change says why it cannot be applied', async () => {
  await open({ ...REVIEW, findings: [{ ...spacing, actions: ['reject'], conflicts_with: [2] }, date] })
  expect(item().textContent).toContain('You approved another change to the same text. Undo that one first to apply this.')
})

// --- Deciding ------------------------------------------------------------------------------

test('accepting sends one finding, and the page shows what the API answers', async () => {
  let finish = (_answer: Response) => {}
  const fetch = await open(REVIEW, {}, () => new Promise((resolve) => { finish = resolve }))
  expect(screen.getByText('3 findings left to review.')).toBeTruthy()

  await press('Apply fix')
  const accept = within(item()).getByRole<HTMLButtonElement>('button', { name: 'Apply fix' })
  expect(accept.disabled).toBe(true)
  await user.click(accept)
  expect(sent(fetch)).toEqual([{ action: 'accept', finding_ids: [1], reviewer: 'Asha Example' }])

  finish(Response.json(decided(REVIEW, 1, 'accept')))
  expect(await screen.findByText('2 of 3 findings left to review.')).toBeTruthy()
  expect(within(item()).getByText('Fix applied')).toBeTruthy()
  expect(itemButtons()).toEqual(['Undo'])
})

test.each([
  ['reject', 'Original kept'], ['correct_in_word', 'To correct in Word'], ['not_a_problem', 'Kept as written'],
] as const)('the decision %s is named, with who made it', async (action, words) => {
  await open(decided({ ...REVIEW, findings: [spacing] }, 1, action))
  expect(item().textContent).toContain(`${words} by Asha Example`)
  expect(screen.getByText('Every finding has a decision.')).toBeTruthy()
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
  await press('Apply fix')

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(message)
  await waitFor(() => expect(itemButtons()).toEqual(['Undo']))
  expect(document.activeElement).toBe(alert)
  expect(sent(fetch)).toHaveLength(1)

  await user.click(highlight(/^Spacing/))
  expect(screen.queryByRole('alert')).toBeNull()
})

test('when the server does not answer, the item stays as it was', async () => {
  await open(REVIEW, {}, () => new Response('', { status: 502 }))
  await press('Keep original')
  expect((await screen.findByRole('alert')).textContent).toContain('The server did not answer.')
  expect(itemButtons()).toEqual(['Apply fix', 'Keep original'])
  expect(within(item()).getByRole<HTMLButtonElement>('button', { name: 'Apply fix' }).disabled).toBe(false)
})

test('someone without a remembered name is asked for it before deciding', async () => {
  localStorage.clear()
  const fetch = await open(REVIEW, {}, () => Response.json(decided(REVIEW, 1, 'accept')))
  expect(itemButtons()).toEqual(['Save name'])
  expect(screen.queryByRole('checkbox')).toBeNull() // nothing can be decided from the list either
  await user.type(within(item()).getByLabelText('Your name'), ' Ben Example ')
  await press('Save name')
  expect(screen.getByText(/Reviewing as Ben Example/)).toBeTruthy()
  expect(document.activeElement).toBe(within(item()).getByRole('heading'))
  await press('Apply fix')
  expect(sent(fetch)[0].reviewer).toBe('Ben Example')
})

test('a finding can be decided and undone with the keyboard only', async () => {
  let now = REVIEW
  at('non_breaking_spaces')
  const fetch = await open(REVIEW, {}, () => Response.json(now))
  while (document.activeElement !== highlight(/^Non-breaking spaces/)) await user.tab({ shift: true })
  now = decided(REVIEW, 2, 'accept')
  await user.keyboard('{Enter}')
  await user.tab()
  await user.keyboard('{Enter}')
  await within(item()).findByText('Fix applied')
  now = REVIEW
  await user.tab()
  await user.keyboard(' ')
  await waitFor(() => expect(itemButtons()).toEqual(['Apply fix', 'Keep original']))
  expect(sent(fetch).map((request) => [request.action, request.finding_ids])).toEqual([['accept', [2]], ['undo', [2]]])
})

test('the title is the problem, with the check and the place around it', async () => {
  const heading: Block = { type: 'paragraph', index: 0, text: 'Fees', heading_level: 1, fonts: [] }
  at('defined_terms')
  await open({ ...REVIEW, blocks: [heading, REVIEW.blocks[1]], findings: [term] })
  expect(title()).toBe('This term is not defined.')
  expect(item().textContent).toContain('Under “Fees”')
  expect(item().textContent).toContain('Finding 1 of 1')
  expect(screen.getByRole('heading', { name: 'Defined terms', level: 2 })).toBeTruthy()
})
