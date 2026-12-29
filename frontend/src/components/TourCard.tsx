import { Popover } from 'radix-ui'
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { ARROW, BELOW_HOME, BESIDE, EDGE, placeOfQuestion } from '../lib/spotlight'
import { chapterOf, CHAPTERS, firstStepOf, type Step } from '../lib/tour'
import { reducedMotion, useSpotlight } from '../lib/useSpotlight'
import { Spotlight } from './Spotlight'
import { ChapterList, Chevron, MoreWords, Questions } from './TourExtras'
import { Button } from './ui/button'

type Props = {
  step: Step
  number: number // from 1
  count: number
  onMove: (steps: number) => void
  onClose: () => void
  onFinish: () => void
}

const LIST = 'chapters'
const BARS = { done: 'bg-primary/45', now: 'bg-primary', later: 'bg-divider' }

/** One step of the tour, beside the part that it explains. The page behind it stays usable. */
export function TourCard({ step, number, count, onMove, onClose, onFinish }: Props) {
  const card = useRef<HTMLDivElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const text = useRef<HTMLDivElement>(null)
  const opener = useRef<HTMLButtonElement>(null)
  const { words, lit, missing, side, anchor, drawing } = useSpotlight(step, card)
  // The list of chapters or the answer that the user opened, until the tour is at another step.
  const [opened, setOpened] = useState<{ what: string; at: number }>()
  if (opened && opened.at !== number) setOpened(undefined)
  const open = (what: string | undefined) => setOpened(what === undefined ? undefined : { what, at: number })

  // An opened answer can be below what is visible of the card, which can still grow or shrink a little after that.
  useEffect(() => {
    const box = text.current
    if (!box || !opened) return
    const show = () => {
      const top = placeOfQuestion(box)
      if (Math.abs(top - box.scrollTop) >= 1) box.scrollTo({ top, behavior: reducedMotion() ? 'instant' : 'smooth' })
    }
    show()
    const watch = new ResizeObserver(show)
    watch.observe(box)
    return () => watch.disconnect()
  }, [opened])

  const isFirst = number === 1 // it has the list in its words
  const chapter = chapterOf(number - 1)
  const reached = chapter ?? (isFirst ? -1 : CHAPTERS.length)
  const listing = !isFirst && opened?.what === LIST

  function move(steps: number) {
    if (number + steps < 1 || number + steps > count) return
    flushSync(() => {
      open(undefined)
      onMove(steps)
    })
    if (text.current) text.current.scrollTop = 0 // each step begins at its title
    title.current?.focus({ preventScroll: true })
  }

  function toggleList() {
    flushSync(() => open(listing ? undefined : LIST))
    const links = card.current?.querySelector('nav')
    const place = links?.querySelector<HTMLElement>('[aria-current]') ?? links?.querySelector('button') ?? opener.current
    place?.focus() // on a small phone the list may have to scroll to it
  }

  /** The user stays where they are. Only a focus that was in the card needs a new place. */
  function close() {
    const inCard = card.current?.contains(document.activeElement)
    flushSync(onClose)
    if (inCard) document.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true })
  }

  const onKey = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === 'Escape') return listing ? toggleList() : close()
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return // for the browser
    if ((event.target as Element).closest?.('input, textarea, select, [contenteditable], [role=dialog]')) return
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
          ref={card} role="region" aria-label="Tour" data-tour-card data-opened={opened?.what}
          side={side} sideOffset={BESIDE} collisionPadding={{ top: BELOW_HOME, right: EDGE, bottom: EDGE, left: EDGE }} arrowPadding={14} sticky="always"
          updatePositionStrategy="always"
          onOpenAutoFocus={(event) => {
            event.preventDefault()
            title.current?.focus({ preventScroll: true })
          }}
          onCloseAutoFocus={(event) => event.preventDefault()}
          // Never higher than the room on its side, or the X or Next would be outside the window.
          className="z-20 flex max-h-(--radix-popover-content-available-height) w-[360px] max-w-[calc(100vw-24px)] flex-col rounded-lg bg-white shadow-xl ring-2 ring-primary print:hidden"
        >
          {/* A Popover keeps Tab inside. Here it must lead to the page, whose buttons can be tried. */}
          <div
            data-tour-content
            // On a phone, the Review page has a panel at the lower edge, so there is less room for the card.
            className={`flex max-h-[calc(100dvh-10rem)] min-h-0 flex-col ${step.select || (listing && step.page === 'review') ? 'max-md:max-h-[40dvh]' : ''} ${isFirst ? 'pt-1' : 'pt-11'}`}
            onKeyDown={(event) => { if (event.key === 'Tab') event.stopPropagation() }}
          >
            {/* Only this scrolls, so that Back and Next can always be seen. */}
            <div ref={text} data-tour-scrolls className={`flex min-h-0 flex-col gap-3 overflow-y-auto px-4 pb-3 ${isFirst ? 'pt-3' : 'pt-0.5'}`}>
              <div aria-live="polite" className="flex flex-col gap-1.5">
                <h2 ref={title} tabIndex={-1} className={`text-lg/tight font-semibold outline-none ${isFirst ? 'pr-9' : ''}`}>{step.title}</h2>
                {!listing && (
                  <>
                    {words && <p className="text-[15px]">{words}</p>}
                    <MoreWords points={step.points} note={step.note} plain={step.plain} />
                  </>
                )}
              </div>
              {(isFirst || listing) && (
                <ChapterList now={chapter} onChoose={(chosen) => move(firstStepOf(chosen) + 1 - number)} />
              )}
              {!listing && step.questions && <Questions questions={step.questions} opened={opened?.what} onOpen={open} />}
              {missing && <p className="text-sm text-ink-soft">You cannot see this part right now.</p>}
            </div>
            <div className="flex flex-none items-center gap-2 px-4 pb-4">
              <div aria-hidden="true" className="flex items-center gap-[3px]">
                {CHAPTERS.map(({ name }, at) => {
                  const state = at < reached ? 'done' : at === reached ? 'now' : 'later'
                  return <span key={name} data-bar={state} className={`h-1.5 w-4.5 rounded-full ${BARS[state]}`} />
                })}
              </div>
              <p className="mr-auto text-sm whitespace-nowrap text-ink-soft">{number} of {count}</p>
              {number > 1 && (
                <Button type="button" variant="outline" className="min-h-11 px-3 text-[15px]" onClick={() => move(-1)}>Back</Button>
              )}
              <Button type="button" className="min-h-11 px-3.5 text-[15px]" onClick={() => (number < count ? move(1) : onFinish())}>
                {number < count ? 'Next' : 'Finish'}
              </Button>
            </div>
            {/* At the top, but after Next, so that Tab and Shift+Tab from the title go where they always went. */}
            {!isFirst && (
              <button
                ref={opener} type="button" aria-expanded={listing} onClick={toggleList}
                className="absolute top-1 left-4 flex h-11 cursor-pointer items-center gap-1.5 text-sm font-medium text-primary hover:text-primary-hover"
              >
                {chapter === undefined ? 'Chapters' : `Chapter ${chapter + 1} of ${CHAPTERS.length}: ${CHAPTERS[chapter].name}`}
                <Chevron up={listing} />
              </button>
            )}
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
