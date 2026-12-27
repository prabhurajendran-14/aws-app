import { useEffect, useRef, useState, type RefObject } from 'react'
import { flushSync } from 'react-dom'
import type { Step } from '../lib/tour'
import { Button } from './ui/button'

/** Where the card goes: away from the part that the step is about. */
type Place = { top: boolean; left: boolean }

const EDGE = 12 // pixels between the card and the window, as inset-x-3
const PHONE = 768 // below this width the card is as wide as the window

/** On the side away from the part, and at the end of the window where it covers less of it. */
function placeFor(part: DOMRect, card: DOMRect): Place {
  const left = part.left + part.width / 2 > window.innerWidth / 2
  const cardLeft = left ? EDGE : window.innerWidth - EDGE - card.width
  if (part.right <= cardLeft || part.left >= cardLeft + card.width) return { top: false, left }
  const covered = (top: number) => Math.max(0, Math.min(part.bottom, top + card.height) - Math.max(part.top, top))
  return { top: covered(EDGE) < covered(window.innerHeight - EDGE - card.height), left }
}

/** Brings the part into view once for each step, also when its page is still loading. null: it is not there. */
function usePlace(step: Step, card: RefObject<HTMLElement | null>): Place | null {
  const [place, setPlace] = useState<Place | null>(null)
  useEffect(() => {
    let shown: Element | null = null
    let scrolled = false
    function look() {
      const part = document.querySelector(`[data-tour~="${step.target}"]`)
      if (part === shown && part !== null) return
      shown = part
      if (!part) {
        setPlace(null)
        return
      }
      if (!scrolled) {
        const tall = part.getBoundingClientRect().height > window.innerHeight
        part.scrollIntoView({ block: tall || window.innerWidth < PHONE ? 'start' : 'center' })
        scrolled = true
      }
      if (card.current) setPlace(placeFor(part.getBoundingClientRect(), card.current.getBoundingClientRect()))
    }
    look()
    const watch = new MutationObserver(look)
    watch.observe(document.body, { childList: true, subtree: true })
    return () => watch.disconnect()
  }, [step, card])
  return place
}

/** One CSS rule, so the outline is there whenever the part is. It covers nothing. A part at the edge of
 * the window or on a dark background sets its own --tour-offset or --tour-line. */
const outline = (target: string) => `@media screen {
  [data-tour~="${target}"] { outline: 4px solid var(--tour-line, var(--color-primary)); outline-offset: var(--tour-offset, 4px); scroll-margin-top: 12px; }
}`

type Props = {
  step: Step
  number: number // from 1
  count: number
  onMove: (steps: 1 | -1) => void
  onEnd: () => void
}

/** One step of the tour. The page behind it stays usable. */
export function TourCard({ step, number, count, onMove, onEnd }: Props) {
  const title = useRef<HTMLHeadingElement>(null)
  const card = useRef<HTMLElement>(null)
  const place = usePlace(step, card)
  useEffect(() => title.current?.focus({ preventScroll: true }), [])

  function move(steps: 1 | -1) {
    flushSync(() => onMove(steps))
    title.current?.focus({ preventScroll: true })
  }

  function end() {
    flushSync(onEnd)
    document.querySelector<HTMLElement>('h1')?.focus()
  }

  return (
    <section
      ref={card} aria-label="Tour" data-tour-card
      onKeyDown={(event) => { if (event.key === 'Escape') end() }}
      className={`fixed inset-x-3 z-10 flex max-h-[45vh] flex-col gap-3 overflow-y-auto rounded-lg border-2 border-primary bg-white p-4 shadow-lg md:w-[360px] print:hidden ${place?.top ? 'top-3' : 'bottom-3'} ${place?.left ? 'md:right-auto' : 'md:left-auto'}`}
    >
      <style data-tour-outline>{outline(step.target)}</style>
      <div aria-live="polite" className="flex flex-col gap-1.5">
        <h2 ref={title} tabIndex={-1} className="text-lg/tight font-semibold outline-none">{step.title}</h2>
        <p className="text-[15px]">{step.text}</p>
      </div>
      {!place && <p className="text-sm text-ink-soft">You cannot see this part right now.</p>}
      <div className="flex flex-wrap items-center gap-2">
        <p className="mr-auto text-sm text-ink-soft">{number} of {count}</p>
        <Button type="button" variant="outline" className="min-h-11" onClick={end}>Skip</Button>
        {number > 1 && <Button type="button" variant="outline" className="min-h-11" onClick={() => move(-1)}>Back</Button>}
        <Button type="button" className="min-h-11" onClick={() => (number < count ? move(1) : end())}>
          {number < count ? 'Next' : 'Finish'}
        </Button>
      </div>
    </section>
  )
}
