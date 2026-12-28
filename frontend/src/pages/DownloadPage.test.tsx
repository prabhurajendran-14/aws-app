import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpPiece, madeUpResult } from '../test-api'
import { by, date, decided, FLAG, FONT, NB, REVIEW, spacing, term } from '../test-review'
import type { ParagraphBlock, Result, Review } from '../types/api'

const user = userEvent.setup()
const paragraph = (index: number, text: string): ParagraphBlock =>
  ({ type: 'paragraph', index, text, heading_level: null, fonts: [madeUpPiece(0, text.length, 'Arial', 10)] })

/** Both spacing fixes accepted and the term typed over. */
const DONE = decided(decided(decided(REVIEW, 1, 'accept'), 2, 'accept'), 3, 'replace', { changes: [{ start: 17, end: 29, text: 'the Supplier' }] })
const READY = madeUpResult({
  blocks: [paragraph(0, 'Paid.  Next. Then rest.'), paragraph(1, `Due on 5${NB}January the Supplier pays.`)],
})

function answers(review: Review, result: Result, more: Parameters<typeof apiAnswers>[0] = {}) {
  return apiAnswers({
    '/runs/run-1/review': () => Response.json(review), '/runs/run-1/result': () => Response.json(result), ...more,
  })
}

async function open(...options: Parameters<typeof answers>) {
  const fetch = answers(...options)
  render(<App />)
  await screen.findByRole('article')
  return fetch
}

const paper = () => screen.getByRole('article')
const marks = () => [...paper().querySelectorAll('mark')].map((mark) => mark.textContent)
const region = (name: string) => screen.getByRole('region', { name })
/** The title of the result and the word beside it. */
const shownResult = () => {
  const title = within(region('Result')).getByRole('heading', { level: 2 })
  return [title.textContent, title.nextElementSibling!.textContent]
}
const safety = () => within(region('Safety checks')).getAllByRole('listitem').map((row) => row.textContent)

beforeEach(() => {
  localStorage.setItem('docqa.reviewer', 'Asha Example')
  window.location.hash = '#/download/run-1'
})

// --- Ready ---

test('a ready document can be downloaded', async () => {
  await open(DONE, READY)
  const title = screen.getByRole('heading', { level: 1, name: 'Preview and download' })
  await waitFor(() => expect(document.activeElement).toBe(title))
  expect(title.getAttribute('aria-describedby')).toBe('result-title summary') // the result is read out with the title
  expect(shownResult()).toEqual(['Ready to download', 'Ready'])
  expect(screen.getByText('We applied 2 fixes and used your wording in 1 place. Nothing else in the text has changed.')).toBeTruthy()
  const link = screen.getByRole('link', { name: 'Download Word file' })
  expect(link.getAttribute('href')).toBe('/runs/run-1/corrected')
  expect(link.hasAttribute('download')).toBe(true)
  expect(screen.getByRole('link', { name: 'Back to review' }).getAttribute('href')).toBe('#/review/run-1')
  expect(screen.getByRole('link', { name: 'Home' }).getAttribute('href')).toBe('#/')
})

test('the corrected text is drawn in its fonts, as text', async () => {
  await open(DONE, { ...READY, blocks: [paragraph(0, '<b>x</b> now')] })
  expect(paper().textContent).toBe('<b>x</b> now')
  const drawn = paper().querySelector<HTMLElement>('[style]')!
  expect([drawn.style.fontFamily, drawn.style.fontSize]).toEqual(['Arial, sans-serif', '16px'])
  expect(within(paper()).queryByRole('button')).toBeNull() // nothing here can be pressed
})

test('nothing accepted is said plainly', async () => {
  await open({ ...REVIEW, findings: [] }, READY)
  expect(screen.getByText('We changed nothing in this document.')).toBeTruthy()
})

test('what to correct in Word is listed and marked', async () => {
  const review = decided(DONE, 3, 'correct_in_word')
  await open(review, { ...READY, correct_in_word: [3], marks: [{ finding_id: 3, paragraph_index: 1, start: 17, end: 29 }] })
  const row = within(region('Correct in Word')).getByRole('listitem')
  expect(row.textContent).toBe('Defined termsThis term is not defined.“the Provider”')
  expect(marks()).toEqual(['Paid.··Next', '5°January', 'the Supplier'])
  expect(screen.getByText(/Thick amber underline: to correct in Word\./)).toBeTruthy()
})

test('the safety checks and what was not checked are shown', async () => {
  await open(DONE, { ...READY, not_checked: ['Tables are not checked.'] })
  expect(safety()).toEqual([
    'Only approved text changesPassedBeside the fixes, only your wording in 1 place is different.',
    'Word file structure preservedPassedIt opens, nothing is missing, and only fonts you approved have changed.',
    'Approved fixes verifiedPassedThe fixes you applied worked and caused no new problems.',
  ])
  expect(within(screen.getByText('What was not checked').closest('details')!).getByText('Tables are not checked.')).toBeTruthy()
})

// --- Draft ---

const DRAFT = madeUpResult({
  result: 'draft', undecided: [1, 3, 9],
  blocks: [paragraph(0, 'Paid. Next. Then rest.'), paragraph(1, `Due on 5${NB}January the Provider pays.`)],
  marks: [
    { finding_id: 1, paragraph_index: 0, start: 0, end: 10 }, { finding_id: 3, paragraph_index: 1, start: 17, end: 29 },
    { finding_id: 9, paragraph_index: 0, start: 0, end: 22 },
  ],
})
const HALF = decided({ ...REVIEW, findings: [spacing, date, term, FONT] }, 2, 'accept')

test('a draft says what is still to decide', async () => {
  await open(HALF, DRAFT)
  expect(shownResult()).toEqual(['Draft is ready to download', 'Draft'])
  expect(screen.getByText('We applied 1 fix. 3 findings still need a decision, so this is not the final version.')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Download draft' })).toBeTruthy()
  const rows = within(region('Still open')).getAllByRole('listitem')
  expect(rows.map((row) => row.textContent)).toEqual(['Spacing1 fix', 'Font and size1 fix', 'Defined terms1 needs you'])
  expect(rows.map((row) => within(row).getByRole('link').getAttribute('href'))).toEqual([
    '#/review/run-1/spacing/1', '#/review/run-1/font_and_size/9', '#/review/run-1/defined_terms/3'])
})

test('a draft marks the open items, and a wrong font has a line', async () => {
  await open(HALF, DRAFT)
  expect(marks()).toEqual(['Paid.·Next', '5°January', 'the Provider'])
  const [fix, , flag] = paper().querySelectorAll('mark')
  expect([fix.className.includes('bg-fix'), flag.className.includes('bg-flag-pale')]).toEqual([true, true])
  expect(paper().querySelectorAll('[data-font-line]').length).toBe(1)
})

test('a draft because of checks that did not run says so', async () => {
  const sentence = 'Defined terms were not checked, because the AI service is not connected.'
  await open(DONE, { ...READY, result: 'draft', checks_not_run: { defined_terms: 'no key' }, not_checked: [sentence] })
  expect(screen.getByText(/Some checks did not run, so this is not the final version\./)).toBeTruthy()
  expect(screen.getByText(sentence)).toBeTruthy()
  expect(screen.queryByRole('region', { name: 'Still open' })).toBeNull()
})

// --- Blocked ---

const BLOCKED = madeUpResult({
  result: 'blocked',
  problems: [{
    check: 'same_words', message: 'This fix changed more than spaces.', finding_id: 2, paragraph_index: 1,
    start: 8, end: 9, original_text: 'Due on 5 January', new_text: 'Due on 5xJanuary',
  }],
  safety_checks: [
    { check: 'same_words', status: 'failed' }, { check: 'same_document', status: 'passed' },
    { check: 'checklist_again', status: 'not_run' },
  ],
  blocks: [paragraph(0, 'Paid.  Next.'), paragraph(1, 'Due on 5xJanuary')],
  marks: [{ finding_id: 2, paragraph_index: 1, start: 7, end: 16 }],
})

test('a blocked document cannot be downloaded and says why', async () => {
  await open(DONE, BLOCKED)
  expect(shownResult()).toEqual(['Download blocked', 'Blocked'])
  expect(screen.queryByRole('link', { name: /download/i })).toBeNull()
  const wrong = within(region('What went wrong'))
  expect(wrong.getByText('This fix changed more than spaces.')).toBeTruthy()
  expect(wrong.getAllByRole('definition').map((text) => text.textContent)).toEqual(['Due on 5 January', 'Due on 5xJanuary'])
  expect(marks()).toEqual(['5xJanuary'])
  expect([...region('What went wrong').querySelectorAll('mark')].map((mark) => mark.textContent)).toEqual(['5xJanuary'])
  expect(safety().map((row) => /Passed|Failed|Not run/.exec(row!)![0])).toEqual(['Failed', 'Passed', 'Not run'])
})

test('the two versions of a blocked change are in the font of the document', async () => {
  const blocks = REVIEW.blocks.map((block) => ({ ...block, fonts: [madeUpPiece(0, 35, 'Arial', 10)] }) as ParagraphBlock)
  await open({ ...DONE, blocks }, BLOCKED)
  const versions = within(region('What went wrong')).getAllByRole('definition')
  expect(versions.map((one) => one.style.fontFamily)).toEqual(['Arial, sans-serif', 'Arial, sans-serif'])
})

test('text on solid red stays white, whatever colour the document gives it', async () => {
  const block = { ...paragraph(1, 'Due on 5xJanuary'), fonts: [madeUpPiece(0, 16, 'Arial', 10, { colour: '365F91', bold: true })] }
  await open(DONE, { ...BLOCKED, blocks: [block] })
  const mark = paper().querySelector('mark')!
  expect([mark.style.color, mark.style.fontWeight]).toEqual(['', '700'])
  expect(paper().querySelector<HTMLElement>('span[style]')!.style.color).toBe('rgb(54, 95, 145)')
})

test('the fix that caused it can be undone, and the copy is checked again', async () => {
  let result: Result = BLOCKED
  const fetch = await open(DONE, BLOCKED, {
    '/runs/run-1/result': () => Response.json(result),
    '/runs/run-1/decisions': () => {
      result = { ...DRAFT, undecided: [2], marks: [] }
      return Response.json({ ...DONE, findings: DONE.findings.map((f) => (f.id === 2 ? date : f)) })
    },
  })
  await user.click(screen.getByRole('button', { name: 'Undo this fix and check again' }))
  await waitFor(() => expect(shownResult()).toEqual(['Draft is ready to download', 'Draft']))
  const title = screen.getByRole('heading', { level: 1 })
  await waitFor(() => expect(document.activeElement).toBe(title))
  const [, options] = fetch.mock.calls.find(([address]) => address === '/runs/run-1/decisions')!
  expect(JSON.parse(options?.body as string)).toEqual({ action: 'undo', finding_ids: [2], reviewer: 'Asha Example' })
})

test('a refused undo shows the message and keeps the page', async () => {
  await open(DONE, BLOCKED, {
    '/runs/run-1/decisions': () => Response.json({ detail: 'There is no decision to undo.' }, { status: 409 }),
  })
  await user.click(screen.getByRole('button', { name: 'Undo this fix and check again' }))
  expect((await screen.findByRole('alert')).textContent).toBe('There is no decision to undo.')
  expect(shownResult()).toEqual(['Download blocked', 'Blocked'])
})

test('undoing needs a name', async () => {
  localStorage.clear()
  await open(DONE, BLOCKED)
  expect(screen.queryByRole('button', { name: 'Undo this fix and check again' })).toBeNull()
  await user.type(screen.getByLabelText('Your name'), 'Sam Example{Enter}')
  expect(screen.getByRole('button', { name: 'Undo this fix and check again' })).toBeTruthy()
})

test('a problem that no fix caused has no undo button', async () => {
  await open(DONE, { ...BLOCKED, marks: [], problems: [{
    check: 'same_document', message: 'The corrected file does not open.', finding_id: null, paragraph_index: null,
    start: null, end: null, original_text: null, new_text: null,
  }] })
  expect(screen.getByText('The corrected file does not open.')).toBeTruthy()
  expect(screen.getByText(/The problem is not in one place, so nothing is marked\./)).toBeTruthy()
  expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual(['Delete document'])
})

test('a blocked copy leads to the change that caused it, and has no other copy to look at', async () => {
  await open(DONE, BLOCKED)
  const finding = '#/review/run-1/non_breaking_spaces/2'
  expect(screen.getByRole('link', { name: 'Review flagged change' }).getAttribute('href')).toBe(finding)
  expect(within(region('What went wrong')).getByRole('link', { name: 'Open this finding' }).getAttribute('href')).toBe(finding)
  expect(screen.getByRole('link', { name: 'View report' }).getAttribute('href')).toBe('#/report/run-1')
  expect(screen.queryByRole('group', { name: 'Which copy to show' })).toBeNull()
})

// --- Corrected copy and Original ---

const ORIGINAL = [paragraph(0, 'Paid. Next. Then rest.'), paragraph(1, 'Due on 5 January the Provider pays.')]
const chosen = () => within(screen.getByRole('group', { name: 'Which copy to show' })).getAllByRole('button')
  .filter((one) => one.getAttribute('aria-pressed') === 'true').map((one) => one.textContent)
const asked = (fetch: Awaited<ReturnType<typeof open>>) =>
  fetch.mock.calls.filter(([address]) => address === '/runs/run-1/original').length

test('the original is loaded when it is chosen, and only once', async () => {
  const fetch = await open(DONE, READY, { '/runs/run-1/original': () => Response.json({ blocks: ORIGINAL }) })
  expect(chosen()).toEqual(['Corrected copy'])
  expect(marks()).toEqual(['Paid.··Next', '5°January', 'the Supplier'])
  expect(asked(fetch)).toBe(0)

  await user.click(screen.getByRole('button', { name: 'Original' }))
  await waitFor(() => expect(paper().textContent).toBe('Paid.·Next. Then rest.Due on 5·January the Provider pays.'))
  expect(chosen()).toEqual(['Original'])
  expect(marks()).toEqual(['Paid.·Next', '5·January', 'the Provider']) // the same places, with the old text
  expect(screen.getByText(/The marked places are different in the corrected copy\./)).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Download Word file' })).toBeTruthy() // still the corrected one

  await user.click(screen.getByRole('button', { name: 'Corrected copy' }))
  expect(paper().textContent).toContain('the Supplier')
  await user.click(screen.getByRole('button', { name: 'Original' }))
  expect(paper().textContent).toContain('the Provider')
  expect(asked(fetch)).toBe(1)
})

test('the signs are drawn only at the fixes for spaces, and the sentence above says what they are', async () => {
  await open(DONE, READY)
  expect(paper().textContent).toBe('Paid.··Next. Then rest.Due on 5°January the Supplier pays.')
  expect([...paper().querySelectorAll('.text-primary')].map((sign) => sign.textContent)).toEqual(['··', '°'])
  expect(screen.getByText(/° is a non-breaking space and · is an ordinary space\. These signs are not in the Word file\./)).toBeTruthy()
  expect(screen.queryByText(/still open/)).toBeNull()
})

test('an approved font has a pale line in both copies, and an open one a solid line only in the corrected copy', async () => {
  const lines = () => [...paper().querySelectorAll<HTMLElement>('[data-font-line]')].map((line) => [line.dataset.fontLine, /bg-\w+/.exec(line.className)![0]])
  const second = { ...FONT, id: 10, paragraph_index: 1 }
  const review = decided({ ...REVIEW, findings: [FONT, second] }, 9, 'accept')
  await open(review, { ...DRAFT, undecided: [10], marks: [{ finding_id: 10, paragraph_index: 1, start: 0, end: 35 }] },
    { '/runs/run-1/original': () => Response.json({ blocks: ORIGINAL }) })
  expect(lines()).toEqual([['fixed', 'bg-fix'], ['open', 'bg-primary']])
  await user.click(screen.getByRole('button', { name: 'Original' }))
  await waitFor(() => expect(lines()).toEqual([['fixed', 'bg-fix']]))
})

test('without decisions the original has no marks, and says nothing about any', async () => {
  await open(REVIEW, { ...DRAFT, undecided: [1, 2, 3] }, { '/runs/run-1/original': () => Response.json({ blocks: ORIGINAL }) })
  await user.click(screen.getByRole('button', { name: 'Original' }))
  await waitFor(() => expect(paper().textContent).toBe('Paid. Next. Then rest.Due on 5 January the Provider pays.'))
  expect(marks()).toEqual([])
  expect(screen.queryByText(/marked places|underline|sign/)).toBeNull()
})

test('the same paragraph stays at its place in the window when the copy is switched', async () => {
  const page = document.documentElement
  // Two paragraphs. The first is 300 pixels high in the corrected copy, and 340 in the original.
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this.getAttribute('role') === 'group') return new DOMRect(0, 8, 300, 44)
    const first = screen.queryByRole('article')?.textContent?.includes('the Provider') ? 340 : 300
    return this.getAttribute('data-paragraph') === '1' ? new DOMRect(0, first - page.scrollTop, 300, 90) : new DOMRect(0, -page.scrollTop, 300, first)
  })
  try {
    await open(DONE, READY, { '/runs/run-1/original': () => Response.json({ blocks: ORIGINAL }) })
    page.scrollTop = 280 // the first paragraph ends behind the buttons, so the second is the one being read
    await user.click(screen.getByRole('button', { name: 'Original' }))
    await waitFor(() => expect(paper().textContent).toContain('the Provider'))
    expect(page.scrollTop).toBe(320)
    await user.click(screen.getByRole('button', { name: 'Corrected copy' }))
    expect(page.scrollTop).toBe(280)
  } finally {
    page.scrollTop = 0
    vi.restoreAllMocks()
  }
})

test('a double click loads the original once', async () => {
  let finish: (answer: Response) => void = () => {}
  const fetch = await open(DONE, READY, { '/runs/run-1/original': () => new Promise((resolve) => { finish = resolve }) })
  await user.dblClick(screen.getByRole('button', { name: 'Original' }))
  expect(screen.getByText('Opening the original…')).toBeTruthy()
  finish(Response.json({ blocks: ORIGINAL }))
  await screen.findByRole('article')
  expect(asked(fetch)).toBe(1)
})

test('when the original cannot be loaded, it says so and can be tried again', async () => {
  let works = false
  await open(DONE, READY, { '/runs/run-1/original': () => works ? Response.json({ blocks: ORIGINAL })
    : Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }) })
  await user.click(screen.getByRole('button', { name: 'Original' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  works = true
  await user.click(screen.getByRole('button', { name: 'Try again' }))
  expect((await screen.findByRole('article')).textContent).toContain('the Provider')
  expect(screen.queryByRole('alert')).toBeNull()
})

// --- Deleting ---

const KEPT = 'We delete this document about 24 hours after upload. Until then you can go back, undo any fix and download a new copy.'
const QUESTION = 'Delete this document?'
const button = (name: string) => screen.getByRole('button', { name })
const deletes = (fetch: Awaited<ReturnType<typeof open>>) =>
  fetch.mock.calls.filter(([, options]) => options?.method === 'DELETE').map(([address]) => address)

async function deleting(answer: () => Response | Promise<Response>) {
  const fetch = await open(DONE, READY, { '/runs/run-1': answer })
  await user.click(button('Delete document'))
  await user.click(button('Yes, delete it'))
  return fetch
}

test('it says how long the document is kept, and asks before it deletes', async () => {
  const fetch = await open(DONE, READY)
  expect(screen.getByText(KEPT)).toBeTruthy()
  await user.click(button('Delete document'))
  expect(within(screen.getByRole('dialog', { name: QUESTION })).getByText(/not be able to undo decisions or\s+download it again/)).toBeTruthy()
  await user.click(button('Keep it'))
  expect(screen.getByText(KEPT)).toBeTruthy()
  expect(document.activeElement).toBe(button('Delete document'))
  await user.keyboard('{Enter}')
  expect(screen.getByRole('dialog', { name: QUESTION })).toBeTruthy()
  await user.keyboard('{Escape}')
  expect(document.activeElement).toBe(button('Delete document'))
  expect(deletes(fetch)).toEqual([])
})

test.each([
  ['gone', 'Deleted. Your document and any text taken from it are gone from this app.'],
  ['deleting', 'Nobody can open this document any more. A part of it could not be deleted yet, and the app keeps trying.'],
])('a deleted document disappears from the page (%s)', async (state, words) => {
  const fetch = await deleting(() => Response.json({ state }))
  const message = await screen.findByText(words)
  expect(document.activeElement).toBe(message)
  expect(deletes(fetch)).toEqual(['/runs/run-1'])
  expect(screen.queryByRole('article')).toBeNull()
  expect(document.documentElement.textContent).not.toContain('letter')
  expect(document.title).toBe('Deleted - AI Document QA')
  expect(screen.queryByRole('link', { name: /review|report|Download/ })).toBeNull()
  await user.click(screen.getByRole('link', { name: 'Check another document' }))
  expect(await screen.findByRole('heading', { name: 'Check a Word document' })).toBeTruthy()
})

test('while it deletes, nothing can be pressed twice', async () => {
  let answer: (response: Response) => void = () => {}
  await deleting(() => new Promise((resolve) => { answer = resolve }))
  expect(screen.getByText('Deleting…')).toBeTruthy()
  expect([button('Yes, delete it'), button('Keep it')].map((one) => (one as HTMLButtonElement).disabled)).toEqual([true, true])
  answer(Response.json({ state: 'gone' }))
  expect(await screen.findByText(/^Deleted\./)).toBeTruthy()
})

test('when it cannot be deleted, it says so, and the button stays', async () => {
  const answers = [
    Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }), Response.json({ state: 'gone' }),
  ]
  await deleting(() => answers.shift()!)
  expect((await screen.findByRole('alert')).textContent).toBe('Something went wrong on the server. Try again.')
  expect(screen.getByRole('article', { hidden: true })).toBeTruthy() // the document is still there, behind the question
  await user.click(button('Yes, delete it'))
  expect(await screen.findByText(/^Deleted\./)).toBeTruthy()
})

test('a blocked document can be deleted too', async () => {
  await open(DONE, BLOCKED)
  expect(button('Delete document')).toBeTruthy()
})

// --- Opening the page ---

test('it says that the copy is being checked, and shows an error with a way out', async () => {
  answers(DONE, READY, { '/runs/run-1/result': () => Response.json({ detail: 'Run not found.' }, { status: 404 }) })
  render(<App />)
  expect(screen.getByRole('status').textContent).toBe('Making the new copy and checking it…')
  expect((await screen.findByRole('alert')).textContent).toBe('Run not found.')
  expect(screen.getByRole('link', { name: 'Home' })).toBeTruthy()
})

test('the Review page leads here', async () => {
  window.location.hash = '#/review/run-1'
  apiAnswers({
    '/runs/run-1/review': () => Response.json({ ...REVIEW, findings: [{ ...term, ...FLAG, actions: [...FLAG.actions], decision: by('reject') }] }),
    '/runs/run-1': () => Response.json({ partial: false, not_checked: [], font_groups: [] }),
  })
  render(<App />)
  const [link] = await screen.findAllByRole('link', { name: 'Preview and download' })
  expect(link.getAttribute('href')).toBe('#/download/run-1')
})
