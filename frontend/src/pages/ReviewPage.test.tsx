import { render, screen } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpCheck, madeUpFinding, madeUpReview, REPORT } from '../test-api'
import type { Block } from '../types/api'

const paragraph = (index: number, text: string, heading_level: number | null = null): Block =>
  ({ type: 'paragraph', index, text, heading_level, fonts: [] })

/** An opened check. Its only finding is in no paragraph here, so that nothing is marked. */
function open(blocks: Block[]) {
  const review = madeUpReview({ blocks, checks: [madeUpCheck()], findings: [madeUpFinding({ paragraph_index: 99 })] })
  apiAnswers({
    '/runs/run-1/review': () => Response.json(review),
    '/runs/run-1': () => Response.json(REPORT),
  })
  render(<App />)
  return screen.findByRole('article')
}

beforeEach(() => {
  window.location.hash = '#/review/run-1/spacing'
})

test('everything is shown in the order of the document', async () => {
  const paper = await open([
    paragraph(0, 'Services agreement', 0),
    paragraph(1, 'Definitions', 1),
    paragraph(2, 'The first paragraph.'),
    { type: 'table', rows: 3, columns: 2 },
    { type: 'not_shown', rows: null, columns: null },
    paragraph(3, 'The last paragraph.'),
  ])
  expect([...paper.children].map((element) => element.textContent)).toEqual([
    'Services agreement', 'Definitions', 'The first paragraph.', 'Table: not checked',
    'Part of the document: not shown', 'The last paragraph.',
  ])
  expect(screen.getByRole('heading', { name: 'Services agreement', level: 2 })).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Definitions', level: 3 })).toBeTruthy()
})

test('a deep heading is still a heading', async () => {
  await open([paragraph(0, 'Deep', 9)])
  expect(screen.getByRole('heading', { name: 'Deep', level: 6 })).toBeTruthy()
})

test('text that looks like HTML is shown as it was typed', async () => {
  const text = '<b>x</b> <img src=x onerror=alert(1)> &amp;'
  const paper = await open([paragraph(0, text)])
  expect(paper.textContent).toBe(text)
  expect(paper.querySelector('b, img')).toBeNull()
})

test('double spaces, tabs and line breaks are kept', async () => {
  const text = 'One.  Two\tthree\nfour'
  const paper = await open([paragraph(0, text)])
  expect(paper.textContent).toBe(text)
  expect(paper.className).toContain('whitespace-pre-wrap') // or the browser would draw one space
})

test('the page names the reviewer and says what the view is not', async () => {
  localStorage.setItem('docqa.reviewer', 'Asha Example')
  await open([])
  expect(screen.getByText(/Reviewing as Asha Example/)).toBeTruthy()
  expect(screen.getByText('This view shows the text, not the exact page layout.')).toBeTruthy()
})

test('the page names the choices made for this document', async () => {
  await open([])
  expect(screen.getByText(/^US document, Times New Roman 12/)).toBeTruthy()
})

test('no reviewer is named when none is known', async () => {
  await open([])
  expect(screen.queryByText(/Reviewing as/)).toBeNull()
})

test('the page says that it is loading', () => {
  apiAnswers({
    '/runs/run-1/review': () => new Promise<Response>(() => {}),
    '/runs/run-1': () => Response.json(REPORT),
  })
  render(<App />)
  expect(screen.getByRole('status').textContent).toBe('Opening your document…')
})

test('an unknown run gives the message and a way back', async () => {
  const missing = () => Response.json({ detail: 'Run not found.' }, { status: 404 })
  apiAnswers({ '/runs/run-1/review': missing, '/runs/run-1': missing })
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toBe('Run not found.')
  expect(screen.getByRole('link', { name: 'Home' }).getAttribute('href')).toBe('#/')
})
