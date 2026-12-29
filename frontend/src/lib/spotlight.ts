/** Where the spotlight of the tour is, what is in it, and where there is room for its card. All sizes are in pixels. */
import type { Seen, Step } from './tour'

export type Box = { left: number; top: number; right: number; bottom: number }
export type Side = 'right' | 'left' | 'bottom' | 'top'
type Size = { width: number; height: number }

export const AROUND = 8 // between a part and its ring
export const BESIDE = 6 // between the ring and the arrow
export const EDGE = 12 // between the card and the edge of the window
// The strip at the top of the window with the Home button (10 + 44 pixels, see HomeLink.tsx). The card and the
// highlighted parts stay below it.
export const BELOW_HOME = 64
export const ARROW = 10 // how far the arrow sticks out
const CLEAR = 40 // above and below a part, so that the arrow beside it is not at a corner of the card
const PHONE = 768 // below this width the card is never beside a part

const windowSize = (): Size => ({ width: window.innerWidth, height: window.innerHeight })

export const together = (boxes: Box[]): Box => ({
  left: Math.min(...boxes.map((box) => box.left)), top: Math.min(...boxes.map((box) => box.top)),
  right: Math.max(...boxes.map((box) => box.right)), bottom: Math.max(...boxes.map((box) => box.bottom)),
})

/** The part of a box inside another one. When it is outside, a line at the nearest edge. */
export function within(box: Box, limit: Box): Box {
  const x = (value: number) => Math.min(Math.max(value, limit.left), limit.right)
  const y = (value: number) => Math.min(Math.max(value, limit.top), limit.bottom)
  return { left: x(box.left), top: y(box.top), right: x(box.right), bottom: y(box.bottom) }
}

export function windowBox(): Box {
  return { left: EDGE, top: BELOW_HOME, right: window.innerWidth - EDGE, bottom: window.innerHeight - EDGE }
}

export function between(from: Box, to: Box, progress: number): Box {
  const at = (side: keyof Box) => from[side] + (to[side] - from[side]) * progress
  return { left: at('left'), top: at('top'), right: at('right'), bottom: at('bottom') }
}

/** What is left over on each side of a part, after the card. Below zero: the card does not fit there. */
function roomFor(part: Box, card: Size, { width, height }: Size): [Side, number][] {
  const gap = BESIDE + ARROW + EDGE
  const above = BESIDE + ARROW + BELOW_HOME
  const besides: [Side, number][] = [
    ['right', width - part.right - gap - card.width], ['left', part.left - gap - card.width],
  ]
  const others: [Side, number][] = [
    ['bottom', height - part.bottom - gap - card.height], ['top', part.top - above - card.height],
  ]
  return width < PHONE ? others : [...besides, ...others]
}

/** The side with room for the card. It changes only when the present one is full. */
export function sideFor(part: Box, card: Size, size: Size = windowSize(), now?: Side): Side {
  const room = roomFor(part, card, size)
  const fits = room.filter(([, left]) => left >= 0).map(([side]) => side)
  if (now && fits.includes(now)) return now
  return fits[0] ?? room.reduce((best, other) => (other[1] > best[1] ? other : best))[0]
}

/** What the card is placed against: clear of all parts, with the arrow at the nearest one. */
export function anchorFor(boxes: Box[], side: Side): Box {
  const all = together(boxes)
  const nearest = boxes.find((box) => box[side] === all[side])!
  return side === 'left' || side === 'right' ? { ...all, top: nearest.top, bottom: nearest.bottom }
    : { ...all, left: nearest.left, right: nearest.right }
}

/** Whether any of a box can be seen in the window. */
export const inWindow = ({ left, top, right, bottom }: Box) =>
  right > left && bottom > top && right > 0 && bottom > 0 && left < window.innerWidth && top < window.innerHeight

/** Whether a mark is on one line, without another mark right beside it. */
const isAlone = (mark: Element) => mark.getClientRects().length < 2
  && ![mark.previousSibling, mark.nextSibling].some((beside) => beside instanceof Element && beside.matches('[data-mark]'))

/** An open green and an open amber mark, on the cards of the checks or in the text: rather two that are easy to see, and then
 * the two nearest to each other. In the same card or paragraph, where their rings could touch, only when there are no others.
 * With one colour left it is one mark, and with none a decided one. */
function marks(): HTMLElement[] {
  const all = (kind: string) => [...document.querySelectorAll<HTMLElement>(`[data-mark="${kind}"]`)]
  const place = (mark: Element) => mark.closest('[data-paragraph], [role=group]')
  const cost = (group: Element[]) => {
    const { top, bottom } = together(group.map((mark) => mark.getBoundingClientRect()))
    return bottom - top + window.innerHeight * (group.filter((mark) => !isAlone(mark)).length
      + (group.length > 1 && place(group[0]) === place(group[1]) ? 10 : 0))
  }
  const [green, amber] = [all('fix'), all('flag')]
  const pairs = green.flatMap((one) => amber.map((other) => [one, other]))
  const groups = pairs.length ? pairs : [...green, ...amber].map((mark) => [mark])
  if (!groups.length) return all('done').slice(0, 1)
  return groups.map((group) => ({ group, cost: cost(group) }))
    .reduce((best, other) => (other.cost < best.cost ? other : best)).group
}

/** The parts that a step highlights now. */
export function partsOf({ targets, or }: Pick<Step, 'targets' | 'or'>): HTMLElement[] {
  const find = (name: string) => (name === 'marks' ? marks()
    : [...document.querySelectorAll<HTMLElement>(`[data-tour~="${name}"]`)].slice(0, 1))
  const parts = targets.flatMap(find)
  return parts.length || !or ? parts : find(or)
}

/** What the words of the tour call a button: "Apply all 19 rule fixes" is "Apply all rule fixes". */
export const nameOf = (button: Element) => button.textContent.trim().replace(/ \d+ /, ' ')

/** What can be read in these parts. */
export function seenIn(parts: HTMLElement[]): Seen {
  const buttons = parts.flatMap((part) => [...part.querySelectorAll('button, a')].map(nameOf))
  const kinds = parts.flatMap((part) => part.dataset.mark ?? [])
  return { buttons, marks: kinds, text: parts.map((part) => part.textContent).join(' ') }
}

/** The panels with their own scroll bar that a part is in, from the inside out. */
export function panelsOf(part: Element): Element[] {
  const panels: Element[] = []
  for (let box = part.parentElement; box && box !== document.body; box = box.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(box).overflowY)) panels.push(box)
  }
  return panels
}

/** What can be seen of the parts: one box for each, or one for each line of a mark. A part too tall to leave room for the card counts
 * only from its start. One that is scrolled out of its panel is a line at the edge of that panel. */
export function boxesOf(parts: Element[], card: Size): Box[] {
  const size = windowSize()
  const pieces = parts.flatMap((part) => {
    const lines = part.matches('[data-mark]') ? [...part.getClientRects()] : []
    return (lines.length > 1 ? lines : [part.getBoundingClientRect()]).map((box) => ({ part, box: box as Box }))
  })
  return pieces.map(({ part, box }) => {
    const { top, bottom } = box
    const panels = panelsOf(part).map((panel) => panel.getBoundingClientRect())
    for (const panel of panels) box = within(box, panel)
    if (box.top === box.bottom && top !== bottom) return box
    let around = { left: box.left - AROUND, top: box.top - AROUND, right: box.right + AROUND, bottom: box.bottom + AROUND }
    for (const panel of panels) around = within(around, panel)
    const beside = roomFor(around, card, size).some(([side, left]) => (side === 'left' || side === 'right') && left >= 0)
    const most = size.height - BELOW_HOME - (beside ? CLEAR : EDGE + card.height + BESIDE + ARROW)
    return { ...around, bottom: Math.min(around.bottom, around.top + most) }
  })
}

/** Rounded boxes as one SVG path. */
export function outline(boxes: Box[]): string {
  return boxes.map(({ left, top, right, bottom }) => {
    const [width, height] = [right - left, bottom - top]
    const r = Math.min(8, width / 2, height / 2)
    const corner = (x: number, y: number) => `a${r} ${r} 0 0 1 ${x * r} ${y * r}`
    return `M${left + r} ${top}h${width - 2 * r}${corner(1, 1)}v${height - 2 * r}${corner(-1, 1)}`
      + `h${2 * r - width}${corner(-1, -1)}v${2 * r - height}${corner(1, -1)}z`
  }).join('')
}

/** How large the card wants to be. It is lower while there is less room, and then its text scrolls. */
export function sizeOf(card: HTMLElement): Size {
  const [content, text] = ['[data-tour-content]', '[data-tour-scrolls]'].map((name) => card.querySelector<HTMLElement>(name))
  const hidden = text ? text.scrollHeight - text.clientHeight : 0
  const most = content ? parseFloat(getComputedStyle(content).maxHeight) : NaN // in pixels, or not a number
  const height = Math.min(card.offsetHeight + hidden, most || Infinity)
  return { width: card.offsetWidth, height: Math.max(height, card.offsetHeight) }
}

/** How far the text of the card has to be scrolled to show all of the opened question, or its start when it is too high. */
export function placeOfQuestion(text: Element): number {
  const question = text.querySelector('[data-opened-question]')
  if (!question) return text.scrollTop
  const [part, box] = [question.getBoundingClientRect(), text.getBoundingClientRect()]
  const [above, below] = [part.top - box.top, part.bottom - box.bottom]
  return text.scrollTop + (above < 0 ? above : Math.min(Math.max(below, 0), above))
}

/** Scrolls so that the parts and the card fit, and says how far everything scrolled. It moves nothing
 * that is in the right place already. selected: something in the text that is good to see too. */
export function scrollTo(
  parts: Element[], card: HTMLElement, selected?: Element | null,
): { box: Element; from: number; to: number }[] {
  const page = document.documentElement
  const last = parts[parts.length - 1] // the last decision, if it is a part too, always stays in view
  const panels = panelsOf(last)
  const start = [...panels, page].map((box) => ({ box, from: box.scrollTop }))
  const size = sizeOf(card)
  selected?.scrollIntoView({ block: 'nearest' })

  for (const panel of panels) {
    const [part, box] = [last.getBoundingClientRect(), panel.getBoundingClientRect()]
    const above = panel.querySelector<HTMLElement>('[data-tour~="last-decision"]')?.offsetHeight ?? 0
    if (part.top - AROUND >= box.top + above + EDGE && part.bottom + AROUND <= box.bottom - EDGE) continue
    const middle = Math.max(above + EDGE + AROUND, (box.height + above - part.height) / 2)
    const lowest = box.height - part.height - AROUND // where a tall part still ends inside the panel
    panel.scrollTop += part.top - box.top - Math.max(above + AROUND, Math.min(middle, lowest))
  }

  const all = together(boxesOf(parts, size))
  const [top, bottom] = [all.top - BELOW_HOME, window.innerHeight - EDGE - all.bottom] // free above and below
  const beside = ['left', 'right'].includes(sideFor(all, size))
  const covered = parts.some((part) => {
    const { left, right, bottom: end } = part.getBoundingClientRect()
    const over = document.elementsFromPoint?.((left + right) / 2, end - 2).find((element) => !card.contains(element))
    return over && !part.contains(over) && !over.contains(part) // such as the panel at the bottom of a phone
  })
  const extra = CLEAR - EDGE
  if (beside && !covered) page.scrollTop += Math.min(top, 0) || Math.max(extra - bottom, 0)
  else if (covered || top < 0 || bottom < 0 || Math.max(top, bottom) < size.height + BESIDE + ARROW) page.scrollTop += top

  return start.map(({ box, from }) => ({ box, from, to: box.scrollTop }))
}
