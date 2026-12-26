import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers } from '../test-api'

const REVIEW = { run_id: 'run-1', document: 'letter.docx', blocks: [] }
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

test('the page says what happens to the document', () => {
  render(<App />)
  expect(screen.getByText(
    'Use made-up documents only for now. Automatic deletion is not built yet, so files stay on the computer ' +
    'running this app. Text for the AI checks is sent to Anthropic, which may keep it for a limited time.',
  )).toBeTruthy()
})

test('a checked document opens on the review page', async () => {
  const fetch = apiAnswers({
    '/check': () => Response.json({ run_id: 'run-1' }),
    '/runs/run-1/review': () => Response.json(REVIEW),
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

test('a check in progress is shown and cannot be started twice', async () => {
  let finish = (_answer: Response) => {}
  const fetch = apiAnswers({
    '/check': () => new Promise((resolve) => { finish = resolve }),
    '/runs/run-1/review': () => Response.json(REVIEW),
  })
  render(<App />)
  await fillIn()
  await send()

  expect(screen.getByRole('status').textContent).toContain('Checking your document…')
  await send()
  await user.type(screen.getByLabelText('Your name'), '{Enter}')
  expect(fetch).toHaveBeenCalledTimes(1)

  finish(Response.json({ run_id: 'run-1' }))
  expect(await screen.findByRole('heading', { name: 'letter.docx' })).toBeTruthy()
})

test('a wrong file type shows the message of the API and keeps the choices', async () => {
  const message = "Only .docx files are accepted, not '.pdf'."
  apiAnswers({ '/check': () => Response.json({ run_id: 'x', error: message }, { status: 400 }) })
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

test('a check that finishes after the person has left does not pull them back', async () => {
  let finish = (_answer: Response) => {}
  apiAnswers({
    '/check': () => new Promise((resolve) => { finish = resolve }),
    '/runs/older/review': () => Response.json({ ...REVIEW, document: 'older.docx' }),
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
  apiAnswers({ '/check': () => Response.json({ error: 'No.' }, { status: 400 }) })
  const visit = render(<App />)
  await fillIn()
  await send()
  await screen.findByRole('alert')
  visit.unmount()

  render(<App />)
  expect(screen.getByLabelText<HTMLInputElement>('Your name').value).toBe('Asha Example')
})

test('the form can be filled in and sent with the keyboard only', async () => {
  const fetch = apiAnswers({ '/check': () => Response.json({ error: 'No.' }, { status: 400 }) })
  render(<App />)
  await user.tab()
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
