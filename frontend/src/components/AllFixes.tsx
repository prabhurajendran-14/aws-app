import { useRef, useState, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import type { ApiError } from '../api/client'
import type { CheckState, ReviewFinding } from '../types/api'
import { Message } from './Message'
import { Button } from './ui/button'

type Question = 'accept' | 'undo'

/** moved: the page went on to an open item and gave it the focus. */
export type Sent = ApiError | 'moved' | 'stayed'

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`

const TEXTS = {
  accept: {
    title: 'Which fixes should we make?',
    note: 'Red items are not included. Each one needs your decision.',
    confirm: (count: number) => `Accept ${plural(count, 'fix', 'fixes')}`,
  },
  undo: {
    title: 'Which decisions should we undo?',
    note: 'This includes rejected fixes, typed text and the red items you decided.',
    confirm: (count: number) => `Undo ${plural(count, 'decision', 'decisions')}`,
  },
}

type Props = {
  checks: CheckState[]
  findings: ReviewFinding[]
  saving: boolean
  downloadAddress: string
  onSend: (action: Question, ids: number[]) => Promise<Sent>
}

/** One decision for many findings. It sends only findings that offer the action. */
export function AllFixes({ checks, findings, saving, downloadAddress, onSend }: Props) {
  const [question, setQuestion] = useState<Question>()
  const [unticked, setUnticked] = useState<string[]>([])
  const [error, setError] = useState<ApiError | null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const summary = useRef<HTMLParagraphElement>(null)
  const acceptButton = useRef<HTMLButtonElement>(null)
  const undoButton = useRef<HTMLButtonElement>(null)

  const offering = (action: Question) => findings.filter((finding) => finding.actions.includes(action))
  const toAccept = offering('accept')
  const toUndo = offering('undo')
  if (!question && !toAccept.length && !toUndo.length) return null

  /** What had the focus is gone after each step, so the caller gives it to what took its place. */
  function show(next: Question | undefined) {
    flushSync(() => {
      setQuestion(next)
      setUnticked([])
      setError(null)
    })
  }

  function ask(action: Question) {
    show(action)
    title.current?.focus()
  }

  function close() {
    show(undefined)
    const opener = question === 'accept' ? acceptButton.current : undoButton.current
    const place = opener ?? summary.current
    place?.focus()
  }

  async function confirm(action: Question, ids: number[]) {
    setError(null)
    const sent = await onSend(action, ids)
    if (typeof sent !== 'string') {
      setError(sent)
      return
    }
    show(undefined)
    if (sent === 'stayed') summary.current?.focus()
  }

  let content
  if (question) {
    const { note, confirm: confirmText, title: titleText } = TEXTS[question]
    const offered = question === 'accept' ? toAccept : toUndo
    const chosen = offered.filter((finding) => !unticked.includes(finding.skill))
    const about = checks.filter(({ skill }) =>
      findings.some((finding) => finding.skill === skill && error?.findingIds.includes(finding.id)))
    content = (
      <>
        <h3 ref={title} tabIndex={-1} className="text-lg font-semibold outline-none">{titleText}</h3>
        <div>
          {checks.map(({ skill, name }) => {
            const count = offered.filter((finding) => finding.skill === skill).length
            return count > 0 && (
              <label key={skill} className="flex min-h-11 cursor-pointer items-center gap-3">
                <input
                  type="checkbox" checked={!unticked.includes(skill)} disabled={saving}
                  className="size-5 flex-none accent-primary"
                  onChange={(event) => setUnticked(event.target.checked
                    ? unticked.filter((other) => other !== skill) : [...unticked, skill])}
                />
                {name}: {count}
              </label>
            )
          })}
        </div>
        <p className="text-[15px]">{note}</p>
        {error && (
          <Message>
            {error.message}
            {about.length > 0 && ` This is about: ${about.map((check) => check.name).join(', ')}. Nothing was saved.`}
          </Message>
        )}
        <Button
          type="button" disabled={saving || !chosen.length}
          onClick={() => confirm(question, chosen.map((finding) => finding.id))}
        >
          {confirmText(chosen.length)}
        </Button>
        <Button type="button" variant="outline" disabled={saving} onClick={close}>Cancel</Button>
        <p role="status" className="text-[15px]">{saving && 'Saving…'}</p>
      </>
    )
  } else {
    const openFixes = findings.some((finding) => finding.kind === 'fix' && !finding.decision)
    let words: ReactNode = 'Every blue fix has a decision.'
    if (findings.every((finding) => finding.decision)) {
      const link = <a href={downloadAddress} className="font-semibold text-primary underline hover:text-primary-hover">Go to download</a>
      words = <>Everything is decided. {link} to get your copy.</>
    } else if (toAccept.length) words = `${plural(toAccept.length, 'blue fix is', 'blue fixes are')} left in the document.`
    else if (openFixes) words = 'The blue fixes that are left overlap a change you accepted.'
    else if (!findings.some((finding) => finding.kind === 'fix')) words = 'There are no blue fixes in this document.'
    content = (
      <>
        <p ref={summary} tabIndex={-1} className="outline-none">{words}</p>
        {toAccept.length > 0 && (
          <Button ref={acceptButton} type="button" disabled={saving} onClick={() => ask('accept')}>
            Accept all fixes
          </Button>
        )}
        {toUndo.length > 0 && (
          <Button ref={undoButton} type="button" variant="outline" disabled={saving} onClick={() => ask('undo')}>
            Undo everything
          </Button>
        )}
      </>
    )
  }

  return (
    <section
      aria-label="All fixes" data-tour="all-fixes" className="flex flex-col gap-3 rounded-lg bg-panel p-4.5"
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !question || saving) return
        event.stopPropagation() // the next Escape is for the tour
        close()
      }}
    >
      {content}
    </section>
  )
}
