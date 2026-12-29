import { expect, test } from 'vitest'
import { anchorFor, AROUND, BELOW_HOME, between, boxesOf, partsOf, placeOfQuestion, scrollTo, sideFor, sizeOf, together, windowBox, type Box } from './spotlight'

const box = (left: number, top: number, width: number, height: number): Box =>
  ({ left, top, right: left + width, bottom: top + height })
const CARD = { width: 360, height: 200 }
const LAPTOP = { width: 1280, height: 720 }
const PHONE = { width: 390, height: 844 }

test.each([
  ['beside it, on the right', box(72, 100, 500, 120), LAPTOP, 'right'],
  ['on the left when the right is full', box(980, 300, 280, 110), LAPTOP, 'left'],
  ['below a part as wide as the page', box(100, 100, 1080, 120), LAPTOP, 'bottom'],
  ['above one at the end of the page', box(100, 560, 1080, 120), LAPTOP, 'top'],
  ['below it on a phone', box(20, 20, 350, 300), PHONE, 'bottom'],
  ['above it on a phone', box(20, 600, 350, 200), PHONE, 'top'],
  ['never beside it on a phone, also for a small part', box(10, 100, 5, 5), PHONE, 'bottom'],
  ['where most of it fits, when it fits nowhere', box(0, 150, 1280, 520), LAPTOP, 'top'],
])('the card goes %s', (_name, part, window, side) => {
  expect(sideFor(part, CARD, window)).toBe(side)
})

test('the card says how high it wants to be, also while it has less room', () => {
  const card = document.createElement('div')
  card.innerHTML = '<div data-tour-content style="max-height: 400px"><div data-tour-scrolls></div></div>'
  document.body.append(card)
  const height = (of: Element, name: string, value: number) => Object.defineProperty(of, name, { value, configurable: true })
  const text = card.querySelector('[data-tour-scrolls]')!
  height(card, 'offsetWidth', 360)
  height(card, 'offsetHeight', 200)
  height(text, 'clientHeight', 100)
  height(text, 'scrollHeight', 100)
  expect(sizeOf(card)).toEqual({ width: 360, height: 200 }) // all of it can be seen
  height(text, 'scrollHeight', 250)
  expect(sizeOf(card).height).toBe(350) // 150 pixels are hidden
  height(text, 'scrollHeight', 900)
  expect(sizeOf(card).height).toBe(400) // its own limit
  card.remove()
})

test.each([
  ['below what can be seen', 210, 100, 80 + 60],
  ['higher than the card, so it starts at the top', 210, 400, 80 + 110],
  ['above what can be seen', 70, 100, 80 - 30],
  ['in view', 120, 100, 80],
])('an opened question %s', (_name, top, height, expected) => {
  const text = document.createElement('div')
  text.innerHTML = '<div data-opened-question></div>'
  text.scrollTop = 80
  text.getBoundingClientRect = () => new DOMRect(0, 100, 300, 150)
  text.firstElementChild!.getBoundingClientRect = () => new DOMRect(0, top, 300, height)
  expect(placeOfQuestion(text)).toBe(expected)
  text.innerHTML = '' // no question is open
  expect(placeOfQuestion(text)).toBe(80)
})

test('the card stays on its side while there is room', () => {
  const middle = box(500, 250, 200, 50)
  expect(sideFor(middle, CARD, LAPTOP)).toBe('right')
  expect(sideFor(middle, CARD, LAPTOP, 'left')).toBe('left')
  expect(sideFor(box(100, 250, 200, 50), CARD, LAPTOP, 'left')).toBe('right')
})

test('a glide goes from one place to the other', () => {
  const [from, to] = [box(0, 0, 100, 100), box(200, 400, 50, 20)]
  expect(between(from, to, 0)).toEqual(from)
  expect(between(from, to, 0.5)).toEqual({ left: 100, top: 200, right: 175, bottom: 260 })
  expect(between(from, to, 1)).toEqual(to)
})

test('two parts together are the box around both', () => {
  expect(together([box(10, 10, 20, 20), box(100, 50, 5, 5)])).toEqual({ left: 10, top: 10, right: 105, bottom: 55 })
})

test('the arrow points at the part that is nearest to the card, which stays clear of both', () => {
  const [high, low] = [box(100, 100, 50, 20), box(300, 200, 50, 20)]
  expect(anchorFor([high, low], 'right')).toEqual({ left: 100, right: 350, top: 200, bottom: 220 })
  expect(anchorFor([high, low], 'left')).toEqual({ left: 100, right: 350, top: 100, bottom: 120 })
  expect(anchorFor([high, low], 'top')).toEqual({ left: 100, right: 150, top: 100, bottom: 220 })
  expect(anchorFor([high, low], 'bottom')).toEqual({ left: 300, right: 350, top: 100, bottom: 220 })
})

test('the page glides from where it was, also when the selected item was brought into view', () => {
  document.body.innerHTML = '<p id="selected"></p><p id="part"></p><div id="card"></div>'
  const [selected, part, card] = ['selected', 'part', 'card'].map((id) => document.getElementById(id)!)
  selected.scrollIntoView = () => { document.documentElement.scrollTop = 300 }
  document.documentElement.scrollTop = 40
  part.getBoundingClientRect = () => new DOMRect(100, 200, 50, 20)
  expect(scrollTo([part], card, selected)).toEqual([{ box: document.documentElement, from: 40, to: 300 }])
})

// --- The corner of the Home button ---

test('the card does not go above a part when it would reach the Home button', () => {
  const card = 200 + 16 // with its arrow
  expect(sideFor(box(20, BELOW_HOME + card, 350, 520), CARD, PHONE)).toBe('top')
  expect(sideFor(box(20, BELOW_HOME + card - 10, 350, 345), CARD, PHONE)).toBe('bottom')
})

test('a part is brought below the Home button, and one too tall leaves its strip free', () => {
  document.body.innerHTML = '<p id="part"></p><div id="card"></div>'
  const [part, card] = ['part', 'card'].map((id) => document.getElementById(id)!)
  const page = document.documentElement
  page.scrollTop = 500
  part.getBoundingClientRect = () => new DOMRect(20, 40, 350, 50)
  scrollTo([part], card)
  expect(page.scrollTop).toBe(500 + 40 - AROUND - BELOW_HOME)
  part.getBoundingClientRect = () => new DOMRect(20, BELOW_HOME + AROUND, 1000, 5000)
  expect(boxesOf([part], CARD)[0].bottom).toBeLessThanOrEqual(window.innerHeight - CARD.height)
  expect(windowBox().top).toBe(BELOW_HOME)
})

// --- Which parts ---

test('one name finds one part, and an unknown one nothing', () => {
  document.body.innerHTML = '<p data-tour="a" id="a"></p>'
  expect(partsOf({ targets: ['a'] }).map(({ id }) => id)).toEqual(['a'])
  expect(partsOf({ targets: ['b'] })).toEqual([])
  expect(partsOf({ targets: ['b'], or: 'a' }).map(({ id }) => id)).toEqual(['a'])
})

/** Marks as id, colour and paragraph. */
function marks(...all: [string, 'fix' | 'flag' | 'done', number][]) {
  document.body.innerHTML = [...new Set(all.map(([, , paragraph]) => paragraph))].map((paragraph) =>
    `<p data-paragraph="${paragraph}">${all.filter((mark) => mark[2] === paragraph)
      .map(([id, kind]) => `<span id="${id}" data-mark="${kind}"></span>`).join(' ')}</p>`).join('')
  for (const [id, , paragraph] of all) {
    const at = new DOMRect(0, paragraph * 100, 50, 20)
    document.getElementById(id)!.getBoundingClientRect = () => at
  }
}

test('for the colours it is a green and an amber mark that are near each other', () => {
  marks(['far', 'fix', 0], ['near', 'fix', 5], ['amber', 'flag', 6], ['last', 'flag', 9])
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['near', 'amber'])
})

test('not two in the same paragraph, where they could touch', () => {
  marks(['same', 'fix', 3], ['amber', 'flag', 3], ['other', 'fix', 5])
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['other', 'amber'])
})

test('rather a mark that is alone on one line', () => {
  marks(['touching', 'fix', 5], ['same', 'flag', 5], ['wraps', 'flag', 6], ['green', 'fix', 8], ['amber', 'flag', 9])
  document.getElementById('wraps')!.getClientRects = () =>
    [new DOMRect(500, 600, 50, 20), new DOMRect(0, 625, 50, 20)] as unknown as DOMRectList
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['green', 'amber'])
})

test('a mark over two lines has a ring for each line, and not around the words beside it', () => {
  marks(['wraps', 'flag', 6])
  const mark = document.getElementById('wraps')!
  mark.getClientRects = () => [new DOMRect(500, 600, 50, 20), new DOMRect(0, 630, 50, 20)] as unknown as DOMRectList
  expect(boxesOf([mark], CARD).map(({ left, right }) => [left + AROUND, right - AROUND])).toEqual([[500, 550], [0, 50]])
})

test('a ring stays inside the panel that scrolls', () => {
  document.body.innerHTML = '<div id="panel" style="overflow-y: auto"><p id="part"></p></div>'
  const [panel, part] = ['panel', 'part'].map((id) => document.getElementById(id)!)
  panel.getBoundingClientRect = () => new DOMRect(0, 400, 390, 400)
  part.getBoundingClientRect = () => new DOMRect(20, 402, 350, 50)
  expect(boxesOf([part], CARD)).toEqual([{ left: 20 - AROUND, top: 400, right: 370 + AROUND, bottom: 452 + AROUND }])
})

test('one colour is enough when the other is decided', () => {
  marks(['amber', 'flag', 3], ['later', 'flag', 4])
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['amber'])
  marks(['green', 'fix', 3], ['amber', 'flag', 3]) // only together in one paragraph: better than leaving one out
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['green', 'amber'])
  marks(['done', 'done', 3])
  expect(partsOf({ targets: ['marks'] }).map(({ id }) => id)).toEqual(['done'])
  document.body.innerHTML = ''
  expect(partsOf({ targets: ['marks'] })).toEqual([])
})
