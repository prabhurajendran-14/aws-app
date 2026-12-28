import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpReview, REPORT } from '../test-api'

const REVIEW = madeUpReview()
const docx = new File(['made up'], 'letter.docx')
// userEvent applies the file picker's filter by default, which people can switch off.
const user = userEvent.setup({ applyAccept: false })

const select = (name: string) => screen.getByRole<HTMLSelectElement>('combobox', { name })
const button = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Check document' })
const send = () => user.click(button())
/** What is said beside the button. */
const state = () => document.getElementById('check-state')!.textContent

async function fillIn(file = docx) {
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.selectOptions(select('Document type'), 'european')
  await user.selectOptions(select('Body font'), 'Times New Roman 12')
  await user.upload(screen.getByLabelText('Word document'), file)
}

beforeEach(() => {
  window.location.hash = ''
})

test('nothing is chosen in advance', () => {
  render(<App />)
  expect([select('Document type').value, select('Body font').value]).toEqual(['', ''])
  expect(state()).toBe('Still needed: your name, a document type, a font, a Word document.')
})

test('the name field says what the name is for', () => {
  render(<App />)
  expect(screen.getByRole('textbox', { name: 'Your name', description: 'Saved with every change you approve.' })).toBeTruthy()
})

test('the page says what happens to the document', () => {
  render(<App />)
  expect(screen.getByText(
    'This is a proof of concept, so please use only made-up documents. Documents are deleted after about 24 hours, ' +
    'or when you choose Delete document. Text is sent to Anthropic for the AI checks and is subject to its retention policy.',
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

test('Check document is pale until everything is there', async () => {
  apiAnswers({})
  render(<App />)
  expect(button().className).toContain('bg-panel')
  await fillIn()
  expect(state()).toBe('Ready to check.')
  expect(button().className).toContain('bg-primary')
  await user.clear(screen.getByLabelText('Your name'))
  await user.type(screen.getByLabelText('Your name'), '   ')
  expect(state()).toBe('Still needed: your name.')
  expect(button().className).toContain('bg-panel')
})

test('pressed too early, it says what is missing and goes there, one after the other', async () => {
  const fetch = apiAnswers({})
  render(<App />)
  const steps: [string, string, () => Promise<unknown>][] = [
    ['Your name', 'Enter your name.', () => user.keyboard('Asha Example')],
    ['Document type', 'Choose a document type.', () => user.selectOptions(select('Document type'), 'us')],
    ['Body font', 'Choose a font.', () => user.selectOptions(select('Body font'), 'Arial 10')],
    ['Word document', 'Choose a Word document.', () => user.upload(screen.getByLabelText('Word document'), docx)],
  ]
  for (const [label, words, fill] of steps) {
    await send()
    const field = screen.getByLabelText(label)
    expect(document.activeElement).toBe(field)
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(screen.getAllByRole('alert').map((alert) => alert.textContent)).toEqual([words])
    expect(document.getElementById(field.getAttribute('aria-describedby')!)!.textContent).toContain(words)
    await fill()
    expect(screen.queryByRole('alert')).toBeNull()
  }
  expect(fetch).not.toHaveBeenCalled()
  expect(state()).toBe('Ready to check.')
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

  expect(state()).toBe('Uploading your document… Keep this page open.')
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
  expect(select('Document type').value).toBe('european')
  expect(select('Body font').value).toBe('times_new_roman_12')
  expect(button().disabled).toBe(false)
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
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Scope' }))
  await user.tab()
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Take the guided tour' }))
  await user.tab()
  expect(document.activeElement).toBe(screen.getByLabelText('Your name'))
  await user.keyboard('Asha Example')
  await user.tab()
  await user.selectOptions(document.activeElement!, 'us') // the browser opens the list itself
  await user.tab()
  await user.selectOptions(document.activeElement!, 'times_new_roman_12')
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

// --- Scope ---

const help = {
  checks: [
    { skill: 'spacing', name: 'Spacing', by_ai: false, finds: 'The wrong number of spaces.', example: '', example_fixed: null, in_app: 'fix' },
    { skill: 'party_names', name: 'Party names', by_ai: true, finds: 'A name written in another way.', example: '', example_fixed: null, in_app: 'type' },
  ],
  known_limits: ['Not read', 'Headings', 'Numbers', 'Not built', 'Fifth'].map((title) => ({ title, text: `About ${title}.` })),
  max_file_mb: 10, max_paragraphs: 2000,
}

test('Scope says what is checked and what is not, from the same answer as the Help page', async () => {
  const fetch = apiAnswers({ '/help': () => Response.json(help) })
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Scope' }))
  const dialog = screen.getByRole('dialog', { name: 'What the app checks' })
  await within(dialog).findByText('The wrong number of spaces.')
  expect(within(within(dialog).getByRole('region', { name: 'AI checks' })).getAllByRole('term').map((term) => term.textContent)).toEqual(['Party names'])
  expect(within(within(dialog).getByRole('region', { name: 'What it does not check' })).getAllByRole('term').map((term) => term.textContent))
    .toEqual(['Not read', 'Headings', 'Numbers', 'Not built'])
  expect(fetch.mock.calls.map(([address]) => address)).toEqual(['/help'])
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).toBeNull()
  await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Scope' })))
})

test('Scope says when the server does not answer', async () => {
  apiAnswers({ '/help': () => Response.json({ detail: 'Something went wrong on the server. Try again.' }, { status: 500 }) })
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Scope' }))
  expect(await screen.findByText('Something went wrong on the server. Try again.')).toBeTruthy()
})
