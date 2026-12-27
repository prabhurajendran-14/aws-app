import { Popover } from 'radix-ui'
import { useEffect, useEffectEvent, useRef } from 'react'
import { flushSync } from 'react-dom'
import { ARROW, BELOW_HOME, BESIDE, EDGE } from '../lib/spotlight'
import type { Step } from '../lib/tour'
import { useSpotlight } from '../lib/useSpotlight'
import { Spotlight } from './Spotlight'
import { Button } from './ui/button'

type Props = {
  step: Step
  number: number // from 1
  count: number
  onMove: (steps: 1 | -1) => void
  onClose: () => void
  onFinish: () => void
}

/** One step of the tour, beside the part that it explains. The page behind it stays usable. */
export function TourCard({ step, number, count, onMove, onClose, onFinish }: Props) {
  const card = useRef<HTMLDivElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const { words, lit, missing, side, anchor, drawing } = useSpotlight(step, card)

  function move(steps: 1 | -1) {
    if (number + steps < 1 || number + steps > count) return
    flushSync(() => onMove(steps))
    title.current?.focus({ preventScroll: true })
  }

  /** The user stays where they are. Only a focus that was in the card needs a new place. */
  function close() {
    const inCard = card.current?.contains(document.activeElement)
    flushSync(onClose)
    if (inCard) document.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true })
  }

  const onKey = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === 'Escape') close()
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return // for the browser
    if ((event.target as Element).closest?.('input, textarea, select, [contenteditable]')) return
    if (event.key === 'ArrowRight') move(1)
    if (event.key === 'ArrowLeft') move(-1)
  })
  useEffect(() => {
    const listen = (event: KeyboardEvent) => onKey(event)
    document.addEventListener('keydown', listen)
    return () => document.removeEventListener('keydown', listen)
  }, [])

  return (
    <>
      <Spotlight lit={lit} drawing={drawing} />
      <Popover.Root open>
        <Popover.Anchor virtualRef={anchor} />
        <Popover.Content
          ref={card} role="region" aria-label="Tour" data-tour-card
          side={side} sideOffset={BESIDE} collisionPadding={{ top: BELOW_HOME, right: EDGE, bottom: EDGE, left: EDGE }} arrowPadding={14} sticky="always"
          updatePositionStrategy="always"
          onOpenAutoFocus={(event) => {
            event.preventDefault()
            title.current?.focus({ preventScroll: true })
          }}
          onCloseAutoFocus={(event) => event.preventDefault()}
          className="z-20 w-[360px] max-w-[calc(100vw-24px)] rounded-lg bg-white shadow-xl ring-2 ring-primary print:hidden"
        >
          {/* A Popover keeps Tab inside. Here it must lead to the page, whose buttons can be tried. */}
          <div
            className="flex max-h-[45vh] flex-col gap-3 overflow-y-auto p-4"
            onKeyDown={(event) => { if (event.key === 'Tab') event.stopPropagation() }}
          >
            <div aria-live="polite" className="flex flex-col gap-1.5">
              <h2 ref={title} tabIndex={-1} className="pr-9 text-lg/tight font-semibold outline-none">{step.title}</h2>
              <p className="text-[15px]">{words}</p>
            </div>
            {missing && <p className="text-sm text-ink-soft">You cannot see this part right now.</p>}
            <div className="flex items-center gap-2">
              <div aria-hidden="true" className="flex items-center gap-[3px]">
                {Array.from({ length: count }, (_, at) => (
                  <span
                    key={at}
                    className={`h-1.5 rounded-full ${at + 1 === number ? 'w-3.5 bg-primary' : `w-1.5 ${at < number ? 'bg-primary/45' : 'bg-divider'}`}`}
                  />
                ))}
              </div>
              <p className="mr-auto text-sm whitespace-nowrap text-ink-soft">{number} of {count}</p>
              {number > 1 && (
                <Button type="button" variant="outline" className="min-h-11 px-3 text-[15px]" onClick={() => move(-1)}>Back</Button>
              )}
              <Button type="button" className="min-h-11 px-3.5 text-[15px]" onClick={() => (number < count ? move(1) : onFinish())}>
                {number < count ? 'Next' : 'Finish'}
              </Button>
            </div>
            <button
              type="button" aria-label="Close tour" onClick={close}
              className="absolute top-1 right-1 flex size-11 cursor-pointer items-center justify-center rounded-md text-ink-soft hover:text-ink"
            >
              <svg aria-hidden="true" viewBox="0 0 12 12" className="size-3 stroke-current" strokeWidth="1.75" strokeLinecap="round">
                <path d="M1 1l10 10M11 1L1 11" />
              </svg>
            </button>
          </div>
          {lit && <Popover.Arrow width={20} height={ARROW} className="fill-primary" />}
        </Popover.Content>
      </Popover.Root>
    </>
  )
}
