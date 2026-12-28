import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import { getOriginal, type ApiError } from '../api/client'
import { drawnInCopy, drawnInOriginal, legend } from '../lib/preview'
import type { Block, ParagraphBlock, Result, Review } from '../types/api'
import { MarkedText } from './MarkedText'
import { Message } from './Message'
import { Paper } from './Paper'
import { Button } from './ui/button'

type Shown = 'corrected' | 'original'
/** The paragraph at the top of the window, and how far down it was. */
type Reading = { paragraph: string; top: number }

const NOT_DRAWN = { marks: [], spaces: [], line: undefined }
// As on the Review page: open, and approved.
const LINES = { open: 'bg-primary', fixed: 'bg-fix' }

/** The new copy with its marks, or the document as it was uploaded. */
export function Preview({ review, result }: { review: Review; result: Result }) {
  const [shown, setShown] = useState<Shown>('corrected')
  const [original, setOriginal] = useState<Block[]>() // loaded once, when it is chosen for the first time
  const [problem, setProblem] = useState('')
  const [height, setHeight] = useState(0) // of the text that was shown before
  const isAsking = useRef(false) // or a double click would load it twice
  const section = useRef<HTMLElement>(null)
  const buttons = useRef<HTMLDivElement>(null)
  const reading = useRef<Reading>(undefined)
  const isBlocked = result.result === 'blocked'
  const now = isBlocked ? 'corrected' : shown // undoing a decision here can unblock the copy, never the other way
  const blocks = now === 'corrected' ? result.blocks : original
  const drawn = useMemo(
    () => (now === 'corrected' ? drawnInCopy(review, result) : drawnInOriginal(review)), [now, review, result])

  /** Remembers where the person is reading, below the two buttons. */
  function remember() {
    const paper = section.current?.querySelector('article')
    if (!paper) return // still loading: the place from before counts
    const under = buttons.current!.getBoundingClientRect().bottom
    const place = [...paper.querySelectorAll<HTMLElement>('[data-paragraph]')]
      .find((one) => one.getBoundingClientRect().bottom > under)
    reading.current = place && { paragraph: place.dataset.paragraph!, top: place.getBoundingClientRect().top }
    setHeight(paper.offsetHeight)
  }

  // The same paragraph stays where it was, so that the two texts can be compared.
  useLayoutEffect(() => {
    const place = reading.current && section.current?.querySelector(`article [data-paragraph="${reading.current.paragraph}"]`)
    if (!place) return
    document.documentElement.scrollTop += place.getBoundingClientRect().top - reading.current!.top
    reading.current = undefined
  }, [blocks])

  async function show(next: Shown) {
    if (next !== shown) remember()
    setShown(next)
    if (next === 'corrected' || original || isAsking.current) return
    isAsking.current = true
    setProblem('')
    try {
      setOriginal((await getOriginal(review.run_id)).blocks)
    } catch (error) {
      setProblem((error as ApiError).message)
    } finally {
      isAsking.current = false
    }
  }

  /** The text of one paragraph with its marked places. */
  function text(block: ParagraphBlock) {
    const { marks, spaces, line } = drawn.get(block.index) ?? NOT_DRAWN
    return (
      <>
        {line && (
          <span data-font-line={line} aria-hidden="true" className={`absolute inset-y-0 -left-3.5 w-1 rounded-full ${LINES[line]}`} />
        )}
        <MarkedText text={block.text} fonts={block.fonts} marks={marks} spaces={spaces} />
      </>
    )
  }

  const choice = (value: Shown, name: string) => (
    <Button type="button" variant={now === value ? 'default' : 'outline'} aria-pressed={now === value} onClick={() => show(value)}>
      {name}
    </Button>
  )
  return (
    <section ref={section} aria-label="Word preview" className="flex min-w-0 flex-col gap-3">
      {/* It stays in view, so that a person can switch while reading. On a phone the title scrolls away. */}
      <div className={`flex flex-wrap items-center justify-between gap-x-4 bg-page ${isBlocked ? '' : 'sticky -top-11 z-1 pb-2 min-[640px]:top-0 min-[640px]:pt-2'}`}>
        <h2 className="flex min-h-11 items-center text-2xl/tight font-bold tracking-tight">Word preview</h2>
        {!isBlocked && (
          <div ref={buttons} role="group" aria-label="Which copy to show" className="flex w-full gap-2 pt-2 min-[640px]:w-auto min-[640px]:pt-0">
            {choice('corrected', 'Corrected copy')}
            {choice('original', 'Original')}
          </div>
        )}
      </div>
      <p className="text-[15px] text-ink-soft">
        {legend(isBlocked ? 'blocked' : now, blocks ?? [], drawn)}{' '}
        <span>This view shows the text, not the exact page layout.</span>
      </p>
      {blocks ? <Paper blocks={blocks}>{text}</Paper>
        : problem ? (
          <div className="card flex flex-col items-start gap-3 p-5">
            <Message>{problem}</Message>
            <Button type="button" variant="outline" onClick={() => show('original')}>Try again</Button>
          </div>
        ) : (
          // As high as the text before it, or the page would jump to the top while it waits.
          <div className="card p-5" style={{ minHeight: height }}><p role="status" className="sticky top-20">Opening the original…</p></div>
        )}
    </section>
  )
}
