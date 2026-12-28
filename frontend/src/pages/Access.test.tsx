/** The access code, in the whole app with a replaced API that lets nobody in without it. */
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpResult, madeUpReview, REPORT, type Answers } from '../test-api'

const CODE = 'made-up-code-0001'
const FIRST = 'Enter the access code first.'
const WRONG = 'This access code is not right.'
const REVIEW = madeUpReview()
const user = userEvent.setup()

const refused = (detail: string, status = 401) => Response.json({ detail }, { status })

/** Like the server: the cookie is in the browser, so the page cannot see it. */
function closedApi(more: Answers = {}, inside = false) {
  const cookie = { inside }
  const pages: Answers = {
    '/check': () => Response.json({ run_id: 'run-1' }, { status: 202 }),
    '/sample': () => Response.json({ run_id: 'run-1' }),
    '/help': () => Response.json({ checks: [], known_limits: [], max_file_mb: 10, max_paragraphs: 2000 }),
    '/runs/run-1/status': () => Response.json({ state: 'ready', message: null }),
    '/runs/run-1/review': () => Response.json(REVIEW),
    '/runs/run-1/result': () => Response.json(madeUpResult()),
    '/runs/run-1/history': () => Response.json([]),
    '/runs/run-1': () => Response.json(REPORT),
  }
  const closed = Object.entries(pages).map(([address, answer]) => (
    [address, (options?: RequestInit) => (cookie.inside ? answer(options) : refused(FIRST))]))
  const fetch = apiAnswers({
    ...Object.fromEntries(closed),
    '/access': (options) => {
      if (options?.method !== 'POST') return Response.json({ needed: !cookie.inside })
      if (JSON.parse(options.body as string).code !== CODE) return refused(WRONG)
      cookie.inside = true
      return Response.json({ needed: false })
    },
    ...more,
  })
  /** The addresses that were asked, without the question whether a code is needed. */
  const asked = () => fetch.mock.calls.filter(([address, options]) => address !== '/access' || options?.method === 'POST')
    .map(([address]) => address)
  return { fetch, cookie, asked }
}

const field = () => screen.findByLabelText<HTMLInputElement>('Enter your access code')
/** React moves the focus just after it has drawn the field. */
const focused = (code: HTMLInputElement) => waitFor(() => expect(document.activeElement).toBe(code))
const noField = () => expect(screen.queryByLabelText('Enter your access code')).toBeNull()
const press = (name: string) => user.click(screen.getByRole('button', { name }))

async function fillIn() {
  await user.type(screen.getByLabelText('Your name'), 'Asha Example')
  await user.selectOptions(screen.getByLabelText('Document type'), 'us')
  await user.selectOptions(screen.getByLabelText('Body font'), 'Arial 10')
  await user.upload(screen.getByLabelText('Word document'), new File(['made up'], 'letter.docx'))
}

// --- The Upload page ------------------------------------------------------------------------------------------------

test('the upload page asks for the code above the name', async () => {
  closedApi()
  render(<App />)
  const code = await field()
  expect(code.type).toBe('password')
  expect(code.autocomplete).toBe('off')
  expect(code.required).toBe(true)
  expect(document.getElementById(code.getAttribute('aria-describedby')!)!.textContent)
    .toBe('Enter the code you were given to check your own document or to take the tour.')
  const name = screen.getByLabelText('Your name')
  expect(code.compareDocumentPosition(name) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull() // nothing has gone wrong yet
  expect(document.activeElement).not.toBe(code)
})

test('there is no field when no code is needed', async () => {
  const { fetch } = closedApi({}, true)
  render(<App />)
  await waitFor(() => expect(fetch).toHaveBeenCalled())
  await fillIn()
  noField()
})

test('Check document sends the code first, and then the document', async () => {
  const { fetch, asked } = closedApi()
  render(<App />)
  await user.type(await field(), CODE)
  await fillIn()
  await press('Check document')
  expect(await screen.findByRole('heading', { name: 'Review your document' })).toBeTruthy()
  expect(asked().slice(0, 2)).toEqual(['/access', '/check'])
  const document = fetch.mock.calls.find(([address]) => address === '/check')![1]!.body as FormData
  expect([...document.values()]).not.toContain(CODE)
})

test('Take the tour sends the code first', async () => {
  const { asked } = closedApi()
  render(<App />)
  await user.type(await field(), CODE)
  await press('Take the guided tour')
  expect(await screen.findByRole('region', { name: 'Tour' })).toBeTruthy()
  expect(asked().slice(0, 2)).toEqual(['/access', '/sample'])
  noField()
})

test.each(['Check document', 'Take the guided tour'])('with a wrong code, %s says so at the field and sends nothing else', async (button) => {
  const { asked } = closedApi()
  render(<App />)
  await user.type(await field(), 'wrong')
  await fillIn()
  await press(button)
  expect((await screen.findByRole('alert')).textContent).toBe(WRONG)
  const code = await field()
  await focused(code)
  expect(code.getAttribute('aria-invalid')).toBe('true')
  expect(code.getAttribute('aria-describedby')!.split(' ').map((id) => document.getElementById(id)!.textContent)).toContain(WRONG)
  expect(asked()).toEqual(['/access'])

  // Everything else on the form is still there, so only the code has to be typed again.
  await user.clear(code)
  await user.type(code, CODE)
  await press('Check document')
  expect(await screen.findByRole('heading', { name: 'Review your document' })).toBeTruthy()
})

test.each(['Check document', 'Take the guided tour'])('without a code, %s sends nothing', async (button) => {
  const { asked } = closedApi()
  render(<App />)
  await field()
  await fillIn()
  await press(button)
  expect(asked()).toEqual([])
  expect(screen.getByRole('alert').textContent).toBe('Enter the access code.')
  expect(document.activeElement).toBe(await field())
})

test('what was filled in before the code is still there after it', async () => {
  const { fetch } = closedApi()
  render(<App />)
  await field()
  await fillIn()
  await press('Check document') // goes to the code first
  await user.type(await field(), CODE)
  await press('Continue')
  await waitFor(noField)
  expect(screen.getByLabelText<HTMLInputElement>('Your name').value).toBe('Asha Example')
  expect(screen.getByLabelText<HTMLSelectElement>('Document type').value).toBe('us')
  expect(screen.getByLabelText<HTMLSelectElement>('Body font').value).toBe('arial_10')
  expect(screen.getByLabelText<HTMLInputElement>('Word document').files![0].name).toBe('letter.docx')
  expect(screen.getByText('Ready to check.')).toBeTruthy()
  await press('Check document')
  expect(await screen.findByRole('heading', { name: 'Review your document' })).toBeTruthy()
  const sent = fetch.mock.calls.find(([address]) => address === '/check')![1]!.body as FormData
  expect((sent.get('file') as File).name).toBe('letter.docx')
})

test('too many wrong codes are explained at the field', async () => {
  const words = 'Too many wrong codes. Try again in 10 minutes.'
  closedApi({ '/access': (options) => (options?.method === 'POST' ? refused(words, 429) : Response.json({ needed: true })) })
  render(<App />)
  await user.type(await field(), 'wrong')
  await press('Take the guided tour')
  expect((await screen.findByRole('alert')).textContent).toBe(words)
})

test.each(['Check document', 'Take the guided tour'])('when the 12 hours end on the upload page, %s asks for the code and keeps the form', async (button) => {
  const { cookie } = closedApi({}, true)
  render(<App />)
  await fillIn()
  noField()
  cookie.inside = false
  await press(button)
  const code = await field()
  expect(screen.getAllByRole('alert').map((alert) => alert.textContent)).toEqual([FIRST])
  await focused(code)
  await user.type(code, CODE)
  await press('Check document')
  expect(await screen.findByRole('heading', { name: 'Review your document' })).toBeTruthy()
})

test('the code is gone once it was accepted, also when the upload then fails', async () => {
  closedApi({ '/check': () => refused('This is not a valid .docx file.', 400) })
  render(<App />)
  await user.type(await field(), CODE)
  await fillIn()
  await press('Check document')
  expect((await screen.findByRole('alert')).textContent).toBe('This is not a valid .docx file.')
  noField()
})

test('without an answer about the code the page can still be used', async () => {
  const { fetch } = closedApi({ '/access': () => Promise.reject(new TypeError('offline')) }, true)
  render(<App />)
  await waitFor(() => expect(fetch).toHaveBeenCalled())
  noField()
  expect(screen.queryByRole('alert')).toBeNull()
})

// --- Every other page -----------------------------------------------------------------------------------------------

test.each([
  ['#/review/run-1', 'Review your document'],
  ['#/download/run-1', 'Preview and download'],
  ['#/report/run-1', 'Change report'],
])('%s asks for the code at the same address, and then opens', async (address, heading) => {
  closedApi()
  window.location.hash = address
  render(<App />)
  const code = await field()
  await focused(code)
  expect(screen.queryByRole('heading', { name: heading })).toBeNull()
  await user.type(code, 'wrong{Enter}')
  expect((await screen.findByRole('alert')).textContent).toBe(WRONG)
  await focused(code)
  await user.clear(code)
  await user.type(code, `${CODE}{Enter}`)
  expect(await screen.findByRole('heading', { name: heading })).toBeTruthy()
  expect(window.location.hash).toBe(address)
  noField()
})

test('when the 12 hours end on a page, it asks for the code and comes back', async () => {
  const { cookie } = closedApi({}, true)
  window.location.hash = '#/review/run-1'
  render(<App />)
  await screen.findByRole('heading', { name: 'Review your document' })
  cookie.inside = false
  await user.click(screen.getAllByRole('link', { name: /^Preview and download/ })[0])
  await user.type(await field(), CODE)
  await press('Continue')
  expect(await screen.findByRole('heading', { name: 'Preview and download' })).toBeTruthy()
  expect(window.location.hash).toBe('#/download/run-1')
})

test('when the 12 hours end on the download page, the download link asks for the code too', async () => {
  const { cookie } = closedApi({}, true)
  window.location.hash = '#/download/run-1'
  render(<App />)
  const link = await screen.findByRole('link', { name: 'Download Word file' })
  link.addEventListener('click', (event) => event.preventDefault()) // jsdom cannot download
  await user.click(link)
  noField()
  cookie.inside = false
  await user.click(link) // the browser follows it by itself, so the page does not see the answer
  await user.type(await field(), `${CODE}{Enter}`)
  expect(await screen.findByRole('link', { name: 'Download Word file' })).toBeTruthy()
})

test('the tour goes on after the code', async () => {
  const { cookie } = closedApi({}, true)
  render(<App />)
  await press('Take the guided tour')
  await screen.findByRole('region', { name: 'Tour' })
  cookie.inside = false
  await press('Next')
  while (window.location.hash === '') await press('Next')
  const code = await field()
  expect(screen.queryByRole('region', { name: 'Tour' })).toBeNull() // it would point at parts that are not there
  await user.type(code, `${CODE}{Enter}`)
  expect(await screen.findByRole('region', { name: 'Tour' })).toBeTruthy()
})

test('Home on the page that asks goes to the upload page, which asks too', async () => {
  closedApi()
  window.location.hash = '#/report/run-1'
  render(<App />)
  await field()
  await user.click(screen.getByRole('link', { name: 'Home' }))
  expect(await screen.findByRole('heading', { name: 'Check a Word document' })).toBeTruthy()
  await field()
  expect(screen.queryByRole('alert')).toBeNull()
})

test('Help and Scope are open without the code, and the tour in Help leads to the field', async () => {
  const { asked } = closedApi({ '/help': () => Response.json({ checks: [], known_limits: [], max_file_mb: 10, max_paragraphs: 2000 }) })
  window.location.hash = '#/help'
  render(<App />)
  expect(await screen.findByText(/A document can have at most 10 MB/)).toBeTruthy()
  noField()
  await press('Take the guided tour')
  expect(await screen.findByRole('heading', { name: 'Check a Word document' })).toBeTruthy()
  await focused(await field())
  await press('Scope')
  expect(await screen.findByRole('dialog', { name: 'What the app checks' })).toBeTruthy()
  expect(asked()).toEqual(['/help', '/sample', '/help'])
})

// --- Where the code may not be --------------------------------------------------------------------------------------

test('the code is in no address and in no storage', async () => {
  const { fetch } = closedApi()
  render(<App />)
  await user.type(await field(), CODE)
  await fillIn()
  await press('Check document')
  await screen.findByRole('heading', { name: 'Review your document' })
  const kept = JSON.stringify([{ ...localStorage }, { ...sessionStorage }, window.location.href, document.cookie,
    fetch.mock.calls.map(([address]) => address)])
  expect(kept).not.toContain(CODE)
  expect(kept).toContain('Asha Example') // the search does look at the storage
  expect(document.body.innerHTML).not.toContain(CODE)
  expect(fetch.mock.calls.filter(([, options]) => String(options?.body).includes(CODE))).toHaveLength(1)
})
