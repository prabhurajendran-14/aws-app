/** The Help page, and the link to it on every page. */
import { render, screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpResult, REPORT } from '../test-api'
import { NB, REVIEW, user } from '../test-review'
import type { Help } from '../types/api'

const HELP: Help = {
  checks: [
    { skill: 'spacing', name: 'Spacing', by_ai: false, finds: 'The wrong number of spaces.', example: 'Paid. Next.',
      example_fixed: 'Paid.  Next.', in_app: 'fix' },
    { skill: 'non_breaking_spaces', name: 'Non-breaking spaces', by_ai: false, finds: 'Words that belong together.',
      example: '30 days', example_fixed: `30${NB}days`, in_app: 'fix' },
    { skill: 'placeholders', name: 'Placeholders', by_ai: false, finds: 'Text such as <b>TBC</b>.', example: 'Start: TBC',
      example_fixed: null, in_app: 'word' },
    { skill: 'party_names', name: 'Party names', by_ai: true, finds: 'Another name.', example: 'Ltd, not Limited',
      example_fixed: null, in_app: 'type' },
  ],
  known_limits: [{ title: 'Headings get fewer checks', text: 'Font and spacing are not checked in headings.' }],
  max_file_mb: 7, max_paragraphs: 2000,
}
const SECTIONS = ['What the app is for', 'The checks', 'What you can do', 'Colours, lines and marks',
  'Ready, Draft and Blocked', 'Files and limits', 'Messages', 'What is not checked']

const section = (name: string) => screen.getByRole('region', { name })

async function open(answer: () => Response = () => Response.json(HELP)) {
  window.location.hash = '#/help'
  apiAnswers({ '/help': answer })
  render(<App />)
  await screen.findByRole('heading', { level: 1, name: 'Help' })
}

test('every section is there, and the list at the top leads to each', async () => {
  await open()
  expect(screen.getAllByRole('heading', { level: 2 }).map((title) => title.textContent)).toEqual(SECTIONS)
  const list = screen.getByRole('navigation', { name: 'On this page' })
  for (const name of SECTIONS) {
    await user.click(within(list).getByRole('button', { name }))
    expect(document.activeElement).toBe(within(section(name)).getByRole('heading', { level: 2 }))
  }
  expect(window.location.hash).toBe('#/help')
})

test('each check says what it finds, with an example, what the app does and whether it uses AI', async () => {
  await open()
  await screen.findByRole('heading', { name: 'Spacing' })
  const entries = within(section('The checks')).getAllByRole('listitem').map((entry) => entry.textContent)
  expect(entries).toHaveLength(4)
  expect(entries[0]).toContain('Paid.·Next.')
  expect(entries[0]).toContain('Paid.··Next.')
  expect(entries[0]).toContain('The app can fix it. It does not use AI.')
  expect(entries[1]).toContain('30°days')
  expect(entries[2]).toContain('Text such as <b>TBC</b>.')
  expect(entries[2]).toContain('You correct it in Word. It does not use AI.')
  expect(entries[3]).toContain('You can type the right words in the app. It uses AI, so please check it.')
})

test.each([
  ['What you can do', ['Apply fix', 'Keep original', 'Undo', 'Replace wording', 'Show the final text', 'Save this wording',
    'I will correct it in Word instead', 'Correct in Word', 'Keep as written', 'Apply all rule fixes', 'Apply selected',
    'Undo all in this check', 'Undo all decisions', 'Previous and Next', 'Open check', 'Back to checks',
    'Preview and download, or Preview draft', 'Corrected copy and Original', 'Download Word file or Download draft',
    'Review flagged change, or Open this finding', 'Undo this fix and check again', 'View report',
    'Print or save as PDF', 'Check document', 'Save name', 'Delete document', 'Yes, delete it and Keep it',
    'Check another document', 'Scope']],
  ['Messages', ['This document has been deleted.', 'Deleted. Your document and any text taken from it are gone from this app.',
    'Nobody can open this document any more.']],
  ['Colours, lines and marks', ['Green highlight', 'Amber highlight', 'Green line', 'Pale green line', 'Thin green underline',
    'Amber underline', 'Dotted underline', 'No mark', 'Dark ring', 'Solid red', '· and °', 'Fixes left', 'Needs you', 'Done']],
  ['Ready, Draft and Blocked', ['Ready', 'Draft', 'Blocked', 'Only approved text changes', 'Word file structure preserved',
    'Approved fixes verified',
    'Passed, Failed and Not run']],
])('%s explains each of them', async (name, terms) => {
  await open()
  const explained = within(section(name)).getAllByRole('term').map((term) => term.textContent)
  for (const term of terms) expect(explained).toContain(term)
})

test('no name of an old button or colour is left', async () => {
  await open()
  await screen.findByRole('heading', { name: 'Spacing' })
  expect(document.body.textContent).not.toMatch(
    /\b(Accept all|Undo everything|Change text|Not a problem|Delete now|Go to download|Download page|[Bb]lue|[Cc]hecklist)\b/)
})

test('the limits for a file are those of the server', async () => {
  await open()
  expect(await within(section('Files and limits')).findByText(/at most 7 MB and 2,000 paragraphs/)).toBeTruthy()
  expect(within(section('What is not checked')).getByRole('heading', { name: 'Headings get fewer checks' })).toBeTruthy()
})

test('it says how long a document is kept, and what stays', async () => {
  await open()
  const kept = within(section('Files and limits')).getByText(/about 24 hours after upload/).textContent
  expect(kept).toMatch(/Delete document/)
  expect(within(section('Files and limits')).getByText(/for 30 days/).textContent).toMatch(/name of the person/)
})

test('without the server, the rest of the page is still there', async () => {
  await open(() => new Response('', { status: 502 }))
  const sentence = 'The server did not answer. Check that it is running, then try again.'
  expect(await within(section('The checks')).findByText(sentence)).toBeTruthy()
  expect(within(section('Files and limits')).getByText(sentence)).toBeTruthy()
  expect(within(section('What is not checked')).getByText(sentence)).toBeTruthy()
  expect(within(section('What you can do')).getAllByRole('term').length).toBeGreaterThan(10)
})

test('an unknown address below Help is the Upload page', async () => {
  window.location.hash = '#/help/x'
  render(<App />)
  expect(screen.getByRole('heading', { name: 'Check a Word document' })).toBeTruthy()
})

// --- The link ---

const PAGES = { upload: '#/', review: '#/review/run-1', download: '#/download/run-1', report: '#/report/run-1' }

beforeEach(() => localStorage.setItem('docqa.reviewer', 'Asha Example'))

function helpLink() {
  const link = screen.getByRole<HTMLAnchorElement>('link', { name: 'Help (opens in a new tab)' })
  expect([link.getAttribute('href'), link.target]).toEqual(['#/help', '_blank'])
  expect(link.textContent).toBe("Help ↗ (opens in a new tab)") // everyone can read it, not only screen readers
  expect(link.className).toContain('print:hidden')
}

test.each(Object.entries(PAGES))('the %s page has a link to Help, which opens in a new tab', async (_name, address) => {
  apiAnswers({
    '/runs/run-1/review': () => Response.json(REVIEW), '/runs/run-1/result': () => Response.json(madeUpResult()),
    '/runs/run-1': () => Response.json(REPORT),
  })
  window.location.hash = address
  render(<App />)
  await screen.findByRole('heading', { level: 1 })
  helpLink()
})

test.each(['review', 'download', 'report'] as const)('so has the %s page when it cannot be opened', async (page) => {
  const gone = () => Response.json({ detail: 'Run not found.' }, { status: 404 })
  apiAnswers({ '/runs/run-1/review': gone, '/runs/run-1/result': gone, '/runs/run-1': gone })
  window.location.hash = PAGES[page]
  render(<App />)
  await screen.findByRole('alert')
  helpLink()
})
