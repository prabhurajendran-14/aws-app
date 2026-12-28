/** The chapters of the tour, and what its card says besides the words of a step. */
import { render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { CHAPTERS, STEPS } from '../lib/tour'
import { user } from '../test-review'
import { card, goTo, inCard, lit, next, rememberingApi, title } from '../test-tour'

const NAMES = CHAPTERS.map(({ name }) => name)
const FIRST = [2, 5, 10, 13] // the first step of each chapter

async function start() {
  window.location.hash = '#/'
  const api = rememberingApi()
  const page = render(<App />)
  await user.click(screen.getByRole('button', { name: 'Take the guided tour' }))
  await screen.findByRole('region', { name: 'Tour' })
  return { ...api, page }
}

const list = () => within(card()!).queryByRole('navigation', { name: 'Chapters' })
const links = () => within(list()!).getAllByRole('button')
const link = (name: string) => within(list()!).getByRole('button', { name: new RegExp(`^${name}`) })
/** The button above the title, which opens the list. */
const opener = () => within(card()!).queryByRole('button', { name: /^Chapter/ })
const step = () => within(card()!).getByText(new RegExp(`^\\d+ of ${STEPS.length}$`)).textContent
const heading = () => within(card()!).getByRole('heading')
const question = (name: string) => within(card()!).getByRole('button', { name })

beforeEach(() => localStorage.setItem('docqa.reviewer', 'Asha Example'))

// --- The welcome ---

test('the welcome says what the app does and has the chapters as links', async () => {
  await start()
  expect(title()).toBe('Welcome')
  expect(card()!.textContent).toContain(
    'You upload a Word document, the app marks what looks wrong, and you decide what changes. Press Next to see everything, or go to a chapter.')
  expect(links().map((one) => one.textContent)).toEqual([
    'Upload: your choices and your file', 'Review: decide on each problem',
    'Preview: read and get your new copy', 'Change report: see who decided what',
  ])
  expect(opener()).toBeNull() // the list is there already
})

test.each(NAMES.map((name, at) => [name, FIRST[at]] as const))('from the welcome to the chapter %s', async (name, number) => {
  await start()
  await user.click(link(name))
  await waitFor(() => expect(lit()).not.toEqual([]))
  expect(step()).toBe(`${number} of ${STEPS.length}`)
  expect(document.activeElement).toBe(heading())
  expect(list()).toBeNull()
})

test('Escape closes the tour at the welcome, where the list is not a question of its own', async () => {
  await start()
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
})

// --- The chapter on every other step ---

test('each step names its chapter, and the recap only offers the list', async () => {
  await start()
  const names = ['Upload', 'Upload', 'Upload', 'Review', 'Review', 'Review', 'Review', 'Review',
    'Preview', 'Preview', 'Preview', 'Change report', 'Change report']
  for (const [at, name] of names.entries()) {
    await goTo(at + 2)
    expect(opener()!.textContent).toBe(`Chapter ${NAMES.indexOf(name) + 1} of 4: ${name}`)
  }
  await goTo(STEPS.length)
  expect(opener()!.textContent).toBe('Chapters')
})

test('the list takes the place of the words, and a chapter can be chosen on another page', async () => {
  const { decisions } = await start()
  await goTo(8)
  expect(opener()!.getAttribute('aria-expanded')).toBe('false')
  await user.click(opener()!)
  expect(opener()!.getAttribute('aria-expanded')).toBe('true')
  expect(within(card()!).queryByText(/^Press Apply fix to try it/)).toBeNull()
  expect(title()).toBe('Decide one at a time')
  expect(links().map((one) => one.getAttribute('aria-current'))).toEqual([null, 'step', null, null])
  expect(document.activeElement).toBe(link('Review')) // where the user is

  await user.click(link('Change report'))
  await waitFor(() => expect(lit()).not.toEqual([]))
  expect(window.location.hash).toBe('#/report/run-1')
  expect(step()).toBe('13 of 15')
  expect(document.activeElement).toBe(heading())
  expect(list()).toBeNull()

  await user.click(opener()!)
  await user.click(link('Upload')) // and back
  expect(window.location.hash).toBe('#/')
  expect(step()).toBe('2 of 15')
  expect(decisions).toEqual([])
})

test('the same chapter again goes to its first step', async () => {
  await start()
  await goTo(9)
  await user.click(opener()!)
  await user.click(link('Review'))
  expect(step()).toBe('5 of 15')
  expect(list()).toBeNull()
})

test('Escape closes the list first, and then the tour', async () => {
  await start()
  await goTo(6)
  await user.click(opener()!)
  await user.keyboard('{Escape}')
  expect(list()).toBeNull()
  expect(title()).toBe('Green and amber')
  expect(document.activeElement).toBe(opener())
  await user.keyboard('{Escape}')
  expect(card()).toBeNull()
})

test('the button closes the list too, and so does going to another step', async () => {
  await start()
  await goTo(6)
  await user.click(opener()!)
  await user.click(opener()!)
  expect(list()).toBeNull()
  await user.click(opener()!)
  await next()
  expect(title()).toBe('Many fixes at once')
  expect(list()).toBeNull()
  await user.click(opener()!)
  await user.keyboard('{ArrowLeft}')
  expect(title()).toBe('Green and amber')
  expect(list()).toBeNull()
})

test('it works from the keyboard, after Next and before the X', async () => {
  await start()
  await goTo(5)
  await user.tab()
  expect(document.activeElement).toBe(inCard('Back')) // as before there were chapters
  await user.tab()
  await user.tab()
  expect(document.activeElement).toBe(opener())
  await user.keyboard('{Enter}')
  expect(document.activeElement).toBe(link('Review'))
  await user.tab()
  await user.keyboard('{Enter}')
  expect(step()).toBe('10 of 15')
})

test('a refresh keeps the step, with the list closed', async () => {
  const { page } = await start()
  await goTo(6)
  await user.click(opener()!)
  page.unmount()
  render(<App />)
  await waitFor(() => expect(lit()).not.toEqual([]))
  expect(step()).toBe('6 of 15')
  expect(list()).toBeNull()
})

test('one bar for each chapter shows how far the tour is', async () => {
  await start()
  const bars = () => [...card()!.querySelectorAll('[data-bar]')].map((bar) => bar.getAttribute('data-bar'))
  expect(bars()).toEqual(['later', 'later', 'later', 'later'])
  await goTo(5)
  expect(bars()).toEqual(['done', 'now', 'later', 'later'])
  await goTo(STEPS.length)
  expect(bars()).toEqual(['done', 'done', 'done', 'done'])
})

// --- What else the card says ---

test('difficult words are explained in plain words', async () => {
  await start()
  await goTo(5)
  const box = () => within(card()!).queryByRole('note', { name: 'In plain words' })
  expect(box()!.textContent).toContain('Non-breaking space: a space that keeps two words on the same line, such as "3 May".')
  expect(box()!.textContent).toContain('Cross-reference: words that point to another part of the document, such as "section 8".')
  await next()
  expect(box()).toBeNull()
  await goTo(9)
  expect(box()!.textContent).toContain('Defined term: a word to which the document gives one fixed meaning, such as "Client".')
})

test('step 4 asks for made-up documents, and opens one answer at a time', async () => {
  await start()
  await goTo(4)
  expect(within(card()!).getByText('This is a proof of concept, so please use only made-up documents.')).toBeTruthy()
  const [files, time] = [question('Which files can I use?'), question('How long does a check take?')]
  expect(question('Where does my text go?')).toBeTruthy()
  expect(card()!.textContent).not.toMatch(/10 MB|17|AI provider/)

  await user.click(files)
  expect(files.getAttribute('aria-expanded')).toBe('true')
  expect(card()!.textContent).toContain('10 MB and 2,000 paragraphs')
  await user.click(time)
  expect([files, time].map((one) => one.getAttribute('aria-expanded'))).toEqual(['false', 'true'])
  expect(card()!.textContent).not.toContain('10 MB')
  expect(card()!.textContent).toContain('In our tests, 20 paragraphs took about 6 seconds and 400 took about 17.')
  await user.click(time)
  expect(card()!.textContent).not.toContain('In our tests')
  expect(document.activeElement).toBe(time)
})

test('step 12 says when a document is deleted, and the button it names is on the page', async () => {
  await start()
  await goTo(12)
  expect(within(card()!).getByText('When is my document deleted?')).toBeTruthy()
  expect(within(card()!).getByText(
    'About 24 hours after the upload, or at once with Delete document at the bottom of this page.')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Delete document' })).toBeTruthy()
})

test('the recap has three short points before Finish', async () => {
  await start()
  await goTo(STEPS.length)
  expect(within(card()!).getAllByRole('listitem').map((point) => point.textContent)).toEqual([
    'The app marks the problems, and you decide on each one.',
    'You get a new Word file, and your original is never changed.',
    'Some parts are not checked, such as tables and footnotes, so read those yourself.',
  ])
  expect(inCard('Finish')).toBeTruthy()
  expect(inCard('Next')).toBeNull()
})
