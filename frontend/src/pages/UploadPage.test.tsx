import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpReview, REPORT } from '../test-api'

const REVIEW = madeUpReview()
const docx = new File(['made up'], 'letter.docx')
// userEvent applies the file picker's filter by default, which people can switch off.
const user = userEvent.setup({ applyAccept: false })

const type = (name: RegExp) => screen.getByRole<HTMLInputElement>('radio', { name })
const send = () => user.click(screen.getByRole('button', { name: 'Check document' }))

async function fillIn(file = docx) {
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.click(type(/^European/))
  await user.click(type(/^Times 12/))
  await user.upload(screen.getByLabelText('Word document'), file)
}

beforeEach(() => {
  window.location.hash = ''
})

test('nothing is chosen in advance', () => {
  render(<App />)
  expect(screen.getAllByRole<HTMLInputElement>('radio').map((radio) => radio.checked)).toEqual(Array(5).fill(false))
})

test('the name field says what the name is for', () => {
  render(<App />)
  expect(screen.getByRole('textbox', { name: 'Your name', description: 'Saved with every change you approve.' })).toBeTruthy()
})

const example = (part: 'Before' | 'After') => screen.getByText(part).closest('figure')!.querySelector('p')!
const changed = (part: 'Before' | 'After') => [...example(part).querySelectorAll('mark')].map((mark) => mark.textContent)
const invitation = () => screen.queryByText('Choose a type and font to see the difference')

test('before anything is chosen the example is the US one', () => {
  render(<App />)
  expect(screen.getByRole('heading', { name: 'What we fix' })).toBeTruthy()
  expect(invitation()).toBeTruthy()
  expect(example('Before').textContent).toBe('Payment·is·due·within·30·days.·Late·payments·carry·interest.')
  expect(example('After').textContent).toBe('Payment·is·due·within·30°days.··Late·payments·carry·interest.')
  expect(changed('Before')).toEqual(['·', '·'])
  expect(changed('After')).toEqual(['°', '··'])
})

test('the example follows the document type', async () => {
  render(<App />)
  await user.click(type(/^European/))
  expect(example('Before').textContent).toBe('Payment·is·due·within·30·days.··Late·payments·carry·interest.')
  expect(example('After').textContent).toBe('Payment·is·due·within·30°days.·Late·payments·carry·interest.')
  expect(changed('Before')).toEqual(['·', '··'])
  expect(changed('After')).toEqual(['°', '·'])
  await user.click(type(/^US/))
  expect(changed('After')).toEqual(['°', '··'])
})

test.each([
  [/^Arial 10/, 'font-arial'],
  [/^Times 12/, 'font-document'],
  [/^Calibri 11/, 'font-calibri'],
])('the example uses the chosen font %s', async (name, face) => {
  render(<App />)
  await user.click(type(name))
  expect(example('Before').classList).toContain(face)
  expect(example('After').classList).toContain(face)
})

test('the invitation to choose goes away once both are chosen', async () => {
  render(<App />)
  await user.click(type(/^US/))
  expect(invitation()).toBeTruthy()
  await user.click(type(/^Arial 10/))
  expect(invitation()).toBeNull()
})

test('the example explains its signs, and what a fix and a flag are', () => {
  render(<App />)
  const text = screen.getByRole('complementary').textContent
  for (const line of ['° keeps words together on one line', '· is one space',
    'You approve it and we make the change.', 'It needs your judgement, so you decide.']) {
    expect(text).toContain(line)
  }
})

test('the page says what happens to the document', () => {
  render(<App />)
  expect(screen.getByText(
    'Use made-up documents only for now. Automatic deletion is not built yet, so files stay on the computer ' +
    'running this app. Text for the AI checks is sent to Anthropic, which may keep it for a limited time.',
  )).toBeTruthy()
})

test('a document opens on the review page as soon as it is uploaded', async () => {
  const fetch = apiAnswers({
    '/check': () => Response.json({ run_id: 'run-1' }, { status: 202 }),
    '/runs/run-1/review': () => Response.json(REVIEW),
    '/runs/run-1': () => Response.json(REPORT),
  })
  render(<App />)
  await fillIn()
  await send()

  expect(await screen.findByRole('heading', { name: 'letter.docx' })).toBeTruthy()
  expect(window.location.hash).toBe('#/review/run-1')
  const form = fetch.mock.calls[0][1]?.body as FormData
  expect(form.get('document_type')).toBe('european')
  expect(form.get('font')).toBe('times_new_roman_12')
  expect((form.get('file') as File).name).toBe('letter.docx')
})

test.each([
  ['name', async () => { await user.clear(screen.getByLabelText('Your name')) }],
  ['name of only spaces', async () => {
    await user.clear(screen.getByLabelText('Your name'))
    await user.type(screen.getByLabelText('Your name'), '   ')
  }],
])('nothing is sent without a proper %s', async (_name, remove) => {
  const fetch = apiAnswers({})
  render(<App />)
  await fillIn()
  await remove()
  await send()
  expect(fetch).not.toHaveBeenCalled()
})

test('a missing file is named and nothing is sent', async () => {
  const fetch = apiAnswers({})
  render(<App />)
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.click(type(/^US/))
  await user.click(type(/^Arial 10/))
  await send()
  expect(screen.getByRole('alert').textContent).toBe('Choose a Word document to upload.')
  expect(fetch).not.toHaveBeenCalled()
})

test('nothing is sent without a document type and a font', async () => {
  const fetch = apiAnswers({})
  render(<App />)
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.upload(screen.getByLabelText('Word document'), docx)
  await send()
  expect(fetch).not.toHaveBeenCalled()
  expect(type(/^US/).required).toBe(true)
  expect(type(/^Arial 10/).required).toBe(true)
})

test('an upload in progress is shown and cannot be started twice', async () => {
  let finish = (_answer: Response) => {}
  const fetch = apiAnswers({
    '/check': () => new Promise((resolve) => { finish = resolve }),
    '/runs/run-1/review': () => Response.json(REVIEW),
    '/runs/run-1': () => Response.json(REPORT),
  })
  render(<App />)
  await fillIn()
  await send()

  expect(screen.getByRole('status').textContent).toBe('Uploading your document… Keep this page open.')
  await send()
  await user.type(screen.getByLabelText('Your name'), '{Enter}')
  expect(fetch).toHaveBeenCalledTimes(1)

  finish(Response.json({ run_id: 'run-1' }))
  expect(await screen.findByRole('heading', { name: 'letter.docx' })).toBeTruthy()
})

test('a wrong file type shows the message of the API and keeps the choices', async () => {
  const message = "Only .docx files are accepted, not '.pdf'."
  apiAnswers({ '/check': () => Response.json({ detail: message }, { status: 400 }) })
  render(<App />)
  await fillIn(new File(['made up'], 'letter.pdf'))
  await send()

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(message)
  expect(document.activeElement).toBe(alert)
  expect(type(/^European/).checked).toBe(true)
  expect(type(/^Times 12/).checked).toBe(true)
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Check document' }).disabled).toBe(false)
  expect(window.location.hash).toBe('')
})

test('an upload that finishes after the person has left does not pull them back', async () => {
  let finish = (_answer: Response) => {}
  apiAnswers({
    '/check': () => new Promise((resolve) => { finish = resolve }),
    '/runs/older/review': () => Response.json({ ...REVIEW, document: 'older.docx' }),
    '/runs/older': () => Response.json(REPORT),
  })
  render(<App />)
  await fillIn()
  await send()
  window.location.hash = '#/review/older'
  await screen.findByRole('heading', { name: 'older.docx' })

  finish(Response.json({ run_id: 'run-1' }))
  await new Promise((resolve) => setTimeout(resolve, 20))
  expect(window.location.hash).toBe('#/review/older')
})

test('the name is filled in on the next visit', async () => {
  apiAnswers({ '/check': () => Response.json({ detail: 'No.' }, { status: 400 }) })
  const visit = render(<App />)
  await fillIn()
  await send()
  await screen.findByRole('alert')
  visit.unmount()

  render(<App />)
  expect(screen.getByLabelText<HTMLInputElement>('Your name').value).toBe('Asha Example')
})

test('the form can be filled in and sent with the keyboard only', async () => {
  const fetch = apiAnswers({ '/check': () => Response.json({ detail: 'No.' }, { status: 400 }) })
  render(<App />)
  await user.tab()
  expect(document.activeElement).toBe(screen.getByRole('link', { name: /^Help/ }))
  await user.tab()
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Take the tour' }))
  await user.tab()
  expect(document.activeElement).toBe(screen.getByLabelText('Your name'))
  await user.keyboard('Asha Example')
  await user.tab()
  await user.keyboard(' ')
  await user.tab()
  await user.keyboard('{ArrowDown}')
  await user.tab()
  expect(document.activeElement).toBe(screen.getByLabelText('Word document'))
  await user.upload(screen.getByLabelText('Word document'), docx) // the file window belongs to the browser
  await user.tab()
  await user.keyboard('{Enter}')

  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1))
  const form = fetch.mock.calls[0][1]?.body as FormData
  expect(form.get('document_type')).toBe('us')
  expect(form.get('font')).toBe('times_new_roman_12')
})
