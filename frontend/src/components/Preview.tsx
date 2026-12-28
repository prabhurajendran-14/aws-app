import { useRef, useState } from 'react'
import { getOriginal, type ApiError } from '../api/client'
import { isFontFix } from '../lib/findings'
import { changedPlaces } from '../lib/result'
import type { Block, ParagraphBlock, Result, Review } from '../types/api'
import { MarkedText, type MarkLook, type TextMark } from './MarkedText'
import { Message } from './Message'
import { Paper } from './Paper'
import { Button } from './ui/button'

type Shown = 'corrected' | 'original'

/** What the marks in the text mean, each only when it is there. */
function legend(result: Result, hasChanges: boolean): string {
  if (result.result === 'blocked') {
    return result.marks.length ? 'What failed is marked in solid red.' : 'The problem is not in one place, so nothing is marked.'
  }
  return [
    hasChanges && 'Thin green underline: a change you approved.',
    result.undecided.length > 0 && 'Green or amber, or a green line at the side: still open.',
    result.correct_in_word.length > 0 && 'Thick amber underline: to correct in Word.',
  ].filter(Boolean).join(' ')
}

/** The new copy with its marks, or the document as it was uploaded. */
export function Preview({ review, result }: { review: Review; result: Result }) {
  const [shown, setShown] = useState<Shown>('corrected')
  const [original, setOriginal] = useState<Block[]>() // loaded once, when it is chosen for the first time
  const [problem, setProblem] = useState('')
  const isAsking = useRef(false) // or a double click would load it twice
  const isBlocked = result.result === 'blocked'
  const now = isBlocked ? 'corrected' : shown // undoing a decision here can unblock the copy, never the other way

  async function show(next: Shown) {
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

  const byId = new Map(review.findings.map((finding) => [finding.id, finding]))
  const changed = isBlocked ? [] : review.findings.filter(({ changes }) => changes.length)

  /** The text of one paragraph with its marked places. A wrong font has a line, as on the Review page. */
  function text(block: ParagraphBlock) {
    const here = result.marks.filter((mark) => mark.paragraph_index === block.index)
    const isLine = (id: number | null) => !isBlocked && id !== null && isFontFix(byId.get(id)!)
    const look = (id: number | null): MarkLook => {
      const finding = id === null ? undefined : byId.get(id)
      if (isBlocked || !finding) return 'failed'
      return finding.decision ? 'word' : finding.kind
    }
    const marks: TextMark[] = [
      ...here.filter((mark) => !isLine(mark.finding_id))
        .map(({ start, end, finding_id }) => ({ start, end, look: look(finding_id) })),
      ...changedPlaces(block, changed).map((place) => ({ ...place, look: 'changed' as const })),
    ]
    return (
      <>
        {here.some((mark) => isLine(mark.finding_id)) && (
          <span data-font-line aria-hidden="true" className="absolute inset-y-0 -left-3.5 w-1 rounded-full bg-primary" />
        )}
        <MarkedText text={block.text} fonts={block.fonts} marks={marks} />
      </>
    )
  }

  const choice = (value: Shown, name: string) => (
    <Button type="button" variant={now === value ? 'default' : 'outline'} aria-pressed={now === value} onClick={() => show(value)}>
      {name}
    </Button>
  )
  return (
    <section aria-label="Word preview" className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-2xl/tight font-bold tracking-tight">Word preview</h2>
        {!isBlocked && (
          <div role="group" aria-label="Which copy to show" className="flex flex-wrap gap-2">
            {choice('corrected', 'Corrected copy')}
            {choice('original', 'Original')}
          </div>
        )}
      </div>
      <p className="text-[15px] text-ink-soft">
        {now === 'original' ? 'Your document as you uploaded it. It is never changed.' : legend(result, changed.length > 0)}{' '}
        <span>This view shows the text, not the exact page layout.</span>
      </p>
      {now === 'corrected' ? <Paper blocks={result.blocks}>{text}</Paper>
        : original ? <Paper blocks={original}>{(block) => <MarkedText text={block.text} fonts={block.fonts} marks={[]} />}</Paper>
          : problem ? (
            <div className="card flex flex-col items-start gap-3 p-5">
              <Message>{problem}</Message>
              <Button type="button" variant="outline" onClick={() => show('original')}>Try again</Button>
            </div>
          ) : <p role="status" className="card p-5">Opening the original…</p>}
    </section>
  )
}
