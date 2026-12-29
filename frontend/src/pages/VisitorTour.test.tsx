/** The guided tour for a visitor without the access code, in the whole app with a replaced API. */
import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { STEPS } from '../lib/tour'
import { apiAnswers, madeUpResult, REPORT, type Answers } from '../test-api'
import { decided, REVIEW, user } from '../test-review'
import { card, goTo, next, title } from '../test-tour'

const CODE = 'made-up-code-0001'
const ENDED = 'This tour has ended. Start a new tour, or enter the access code.'
const TOO_MANY = '10 tours were started from your network in the last hour. Try again later, or enter the access code.'
const TOO_FAST = 'That was a lot in one minute. Wait a minute, then try again. Everything you decided before is saved.'
const SAMPLE = { ...REVIEW, saved_ai_answers: true }

const no = (status: number, detail: string, more: object = {}) => Response.json({ detail, ...more }, { status })

/** Like the server: a tour opens its own run, until its pass ends. */
function server(more: Answers = {}) {
  const state = { inside: false, tours: 0, open: '', busy: false }
  let review = SAMPLE
  const pages: Record<string, (run: string) => Response> = {
    '/status': () => Response.json({ state: 'ready', message: null }),
    '/review': (run) => Response.json({ ...review, run_id: run }),
    '/result': () => Response.json(madeUpResult({ result: 'draft', undecided: [1, 2, 3], not_checked: REPORT.not_checked })),
    '/original': () => Response.json({ blocks: REVIEW.blocks }),
    '/decisions': () => Response.json(review = decided(SAMPLE, 1, 'accept')),
    '': () => Response.json(REPORT),
  }
  const runs = Object.fromEntries(['run-1', 'run-2'].flatMap((run) => Object.entries(pages).map(([page, answer]) => (
    [`/runs/${run}${page}`, () => {
      if (state.inside) return answer(run)
      if (state.open !== run) return no(401, state.tours ? ENDED : 'Enter the access code first.', { tour_over: state.tours > 0 })
      return state.busy ? no(429, TOO_FAST) : answer(run)
    }]))))
  const fetch = apiAnswers({
    ...runs,
    '/sample': () => {
      state.open = `run-${++state.tours}`
      return Response.json({ run_id: state.open })
    },
    '/access': (options) => {
      if (options?.method !== 'POST') return Response.json({ needed: !state.inside })
      if (JSON.parse(options.body as string).code !== CODE) return no(401, 'This access code is not right.')
      state.inside = true
      return Response.json({ needed: false })
    },
    '/help': () => Response.json({ checks: [], known_limits: [], max_file_mb: 10, max_paragraphs: 2000 }),
    ...more,
  })
  return { state, fetch }
}

const press = async (name: string) => user.click(await screen.findByRole('button', { name }))
const field = () => screen.findByLabelText<HTMLInputElement>('Enter your access code')
const noField = () => expect(screen.queryByLabelText('Enter your access code')).toBeNull()

async function take() {
  render(<App />)
  await field() // the server has said that a document needs the code
  await press('Take the guided tour')
  await screen.findByRole('region', { name: 'Tour' })
}

beforeEach(() => { window.location.hash = '#/' })

test('the page says that the tour needs no code', async () => {
  server()
  render(<App />)
  expect(screen.getByText('Uses a fictional document. No access code needed. About three minutes.')).toBeTruthy()
  expect(await screen.findByText('Enter the code you were given to check your own document. The tour needs no code.')).toBeTruthy()
})

test('the whole tour works without the code, and nothing asks for it on the way', async () => {
  const { fetch } = server()
  await take()
  for (const [at, step] of STEPS.entries()) {
    expect(title()).toBe(step.title)
    if (step.page !== 'upload') {
      await waitFor(() => expect(screen.queryByText(/^(Opening your document|Making the)/)).toBeNull())
      noField()
    }
    await next(at < STEPS.length - 1 ? 'Next' : 'Finish')
  }
  expect(await screen.findByText('Tour finished. Now try your own document.')).toBeTruthy()
  expect(fetch.mock.calls.some(([address, options]) => address === '/access' && options?.method === 'POST')).toBe(false)
})

test('after the tour is closed, the visitor can go on with the sample', async () => {
  server()
  await take()
  await goTo(5)
  await next('Close tour')
  await user.click(screen.getAllByRole('link', { name: /^Preview and download/ })[0])
  expect(await screen.findByRole('heading', { name: 'Preview and download' })).toBeTruthy()
  noField()
})

test.each(['review', 'download', 'report'])('when the pass has ended, the %s page says so and offers a new tour and the code', async (page) => {
  const { state } = server()
  Object.assign(state, { tours: 1, open: '' })
  window.location.hash = `#/${page}/run-1`
  render(<App />)
  const words = await screen.findByText(ENDED)
  await waitFor(() => expect(document.activeElement).toBe(words))
  expect(screen.getByRole('button', { name: 'Take the guided tour' })).toBeTruthy()
  expect(await field()).toBeTruthy()
  expect(screen.queryByText(/Opening your document|Making the/)).toBeNull()

  await press('Take the guided tour')
  await screen.findByRole('region', { name: 'Tour' })
  expect(title()).toBe(STEPS[0].title)
  await goTo(5) // the new document opens
  expect(window.location.hash).toBe('#/review/run-2')
  expect(screen.queryByText(ENDED)).toBeNull()
})

test('when the pass ends in the middle of a decision, the code goes on with the same tour and the same decisions', async () => {
  const { state } = server()
  await take()
  await goTo(8)
  await press('Apply fix')
  await screen.findByText('2 of 3 findings left to review.')
  state.open = '' // such as after a release
  await next()
  await press('Keep as written')
  await screen.findByText(ENDED)
  expect(card()).toBeNull() // it would point at parts that are not there
  await user.type(await field(), `${CODE}{Enter}`)
  await waitFor(() => expect(card()).toBeTruthy())
  expect(title()).toBe(STEPS[8].title)
  expect(await screen.findByText('2 of 3 findings left to review.')).toBeTruthy()
})

test('the code can be entered during the tour, which goes on', async () => {
  const { state } = server()
  await take()
  await goTo(3)
  await user.type(await field(), CODE)
  await press('Continue')
  await waitFor(noField)
  expect(title()).toBe(STEPS[2].title)
  state.open = '' // the pass does not matter any more
  await goTo(5)
  expect(await screen.findByRole('heading', { name: 'Review your document' })).toBeTruthy()
})

test('a link to a document asks a visitor without a tour for the code, and also offers the tour', async () => {
  server()
  window.location.hash = '#/review/run-2'
  render(<App />)
  await waitFor(async () => expect(document.activeElement).toBe(await field()))
  expect(screen.queryByText(ENDED)).toBeNull()
  await press('Take the guided tour')
  expect(await screen.findByRole('region', { name: 'Tour' })).toBeTruthy()
})

test.each(['#/', '#/review/run-2', '#/help'])('too many tours: %s says so, and the code is still offered', async (address) => {
  server({ '/sample': () => no(429, TOO_MANY) })
  window.location.hash = address
  render(<App />)
  await user.click(await screen.findByRole('button', { name: 'Take the guided tour' }))
  expect((await screen.findByRole('alert')).textContent).toBe(TOO_MANY)
  if (address === '#/help') await press('Enter the access code')
  expect(await field()).toBeTruthy()
})

test('at the limit of requests a decision says so, and works a minute later', async () => {
  const { state } = server()
  await take()
  await goTo(8)
  state.busy = true
  await press('Apply fix')
  expect(await screen.findByText(TOO_FAST)).toBeTruthy()
  expect(card()).toBeTruthy()
  state.busy = false
  await press('Apply fix')
  expect(await screen.findByText('2 of 3 findings left to review.')).toBeTruthy()
  expect(screen.queryByText(TOO_FAST)).toBeNull()
})

test.each([
  ['review', 'Review your document'], ['download', 'Preview and download'], ['report', 'Change report'],
])('at the limit of requests the %s page says so and can be opened again', async (page, heading) => {
  const { state } = server()
  Object.assign(state, { tours: 1, open: 'run-1', busy: true })
  window.location.hash = `#/${page}/run-1`
  render(<App />)
  expect(await screen.findByText(TOO_FAST)).toBeTruthy()
  state.busy = false
  await press('Try again')
  expect(await screen.findByRole('heading', { name: heading })).toBeTruthy()
})

test('at a limit the download link says why there is no file, and an ended tour too', async () => {
  const { state } = server()
  Object.assign(state, { tours: 1, open: 'run-1' })
  window.location.hash = '#/download/run-1'
  render(<App />)
  const link = await screen.findByRole('link', { name: 'Download draft' })
  link.addEventListener('click', (event) => event.preventDefault()) // jsdom cannot download
  await user.click(link)
  expect(screen.queryByRole('alert')).toBeNull()
  state.busy = true
  await user.click(link)
  expect((await screen.findByRole('alert')).textContent).toBe(TOO_FAST)
  state.busy = false
  await user.click(link)
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  state.open = ''
  await user.click(link)
  expect(await screen.findByText(ENDED)).toBeTruthy()
})
