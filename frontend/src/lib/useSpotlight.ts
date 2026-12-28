import { useEffect, useRef, useState, type RefObject } from 'react'
import { flushSync } from 'react-dom'
import {
  anchorFor, between, boxesOf, inWindow, outline, panelsOf, partsOf, scrollTo, seenIn, sideFor, together, windowBox, within, type Box,
  type Side,
} from './spotlight'
import { wordsFor, type Step } from './tour'

const GLIDE = 250 // milliseconds
const MISSING = 400 // a page that is still loading is not worth a message

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const slowDown = (time: number) => 1 - (1 - time) ** 3

/** Follows the parts of a step, frame by frame, because they move when anything on the page changes.
 * The boxes are drawn at once and not through React, which would render the card 60 times a second. */
export function useSpotlight(step: Step, card: RefObject<HTMLElement | null>) {
  const [lit, setLit] = useState(false)
  const [missing, setMissing] = useState(false)
  const [read, setRead] = useState({ step, words: step.words[0].text })
  const [side, setSide] = useState<Side>('top')
  const drawing = useRef<SVGSVGElement>(null)
  const shown = useRef<Box[]>([]) // where the last step was, to glide from there
  // What the Popover places the card beside. At first the middle of the lower edge.
  const place = useRef<Box | undefined>(undefined)
  const anchor = useRef({
    getBoundingClientRect() {
      const middle = window.innerWidth / 2
      const { left, top, right, bottom } = within(
        place.current ?? { left: middle, right: middle, top: window.innerHeight, bottom: window.innerHeight }, windowBox())
      return new DOMRect(left, top, right - left, bottom - top)
    },
  })

  useEffect(() => {
    const since = performance.now()
    let frame = 0
    let glide: { began: number; from: Box[]; to: Box[]; scrolls: ReturnType<typeof scrollTo> } | undefined
    let beside: Side | undefined
    let path = ''
    let said = step.words[0].text
    // The parts, their heights, the selected item if the page moves on to another, and what is opened in the
    // card. When one of them changes, the parts are brought into view again.
    let about: (Element | number | string | null | undefined)[] = []

    function draw(boxes: Box[]) {
      shown.current = boxes
      const next = outline(boxes.filter(inWindow))
      setLit(next !== '') // out of sight: the page is not dimmed, or there would be nothing bright
      if (next === '' || next === path) return // the last one fades away
      path = next
      drawing.current?.querySelectorAll('path').forEach((shape) => shape.setAttribute('d', next))
    }

    function put(boxes: Box[], size: { width: number; height: number }) {
      beside = sideFor(within(together(boxes), windowBox()), size, undefined, beside)
      place.current = anchorFor(boxes, beside)
      setSide(beside)
    }

    function follow() {
      frame = requestAnimationFrame(follow)
      const now = performance.now()
      const parts = partsOf(step)
      if (!parts.length || !card.current) {
        setLit(false)
        if (now - since > MISSING) setMissing(true)
        return
      }
      setMissing(false)
      const words = wordsFor(step, seenIn(parts))
      if (words !== said) flushSync(() => setRead({ step, words })) // before this frame is drawn
      said = words
      const selected = document.querySelector('[data-paragraph] [data-selected]')
      const next = [
        ...parts, ...parts.map((part) => part.offsetHeight), panelsOf(parts[0]).length ? selected : null, card.current.dataset.opened,
      ]
      if (glide && (next.length !== about.length || next.some((one, at) => one !== about[at]))) glide = undefined
      about = next
      const size = { width: card.current.offsetWidth, height: card.current.offsetHeight }
      if (!glide) {
        const scrolls = scrollTo(parts, card.current, step.select && selected)
        const to = boxesOf(parts, size) // where they will be
        for (const { box, from } of scrolls) box.scrollTop = from // nothing of this has been seen
        const from = shown.current.length ? shown.current : to
        const moves = from !== to && !reducedMotion()
        glide = { began: moves ? now : now - GLIDE, from: to.map((_box, at) => from[at] ?? from[0]), to, scrolls }
        card.current.toggleAttribute('data-gliding', moves)
        put(to, size)
      }
      const time = Math.min((now - glide.began) / GLIDE, 1)
      if (glide.scrolls.length) {
        for (const { box, from, to } of glide.scrolls) box.scrollTop = from + (to - from) * slowDown(time)
        if (time === 1) glide.scrolls = [] // from here on the user scrolls
      }
      if (time < 1) {
        const { from, to } = glide
        draw(to.map((box, at) => between(from[at], box, slowDown(time))))
        return
      }
      if (now - glide.began > GLIDE + 100) card.current.removeAttribute('data-gliding') // it began a little later
      const boxes = boxesOf(parts, size)
      draw(boxes)
      put(boxes, size)
    }

    frame = requestAnimationFrame(follow)
    return () => cancelAnimationFrame(frame)
  }, [step, card])

  // A new step starts with its usual words, and has the exact ones before the browser draws it.
  return { words: read.step === step ? read.words : step.words[0].text, lit, missing, side, anchor, drawing }
}
