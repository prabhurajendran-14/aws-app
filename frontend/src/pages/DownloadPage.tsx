import { useEffect, useRef, useState, type ReactNode } from 'react'
import { correctedUrl, decide, getResult, getReview, type ApiError } from '../api/client'
import { MarkedText, type MarkLook } from '../components/MarkedText'
import { Message } from '../components/Message'
import { NameForm } from '../components/NameForm'
import { Opening } from '../components/Opening'
import { Paper } from '../components/Paper'
import { Button } from '../components/ui/button'
import { reviewAddress, UPLOAD_ADDRESS } from '../lib/address'
import { isFontFix } from '../lib/findings'
import { rememberReviewer, reviewerName } from '../lib/reviewer'
import type { CheckState, Mark, ParagraphBlock, Problem, Result, Review, ReviewFinding, SafetyCheck } from '../types/api'

const LOOKS = {
  ready: { title: 'Ready', band: 'bg-primary' },
  draft: { title: 'Draft', band: 'bg-draft' },
  blocked: { title: 'Blocked', band: 'bg-flag' },
}
const STATUS = {
  passed: { name: 'Passed', colour: '' },
  failed: { name: 'Failed', colour: 'text-flag' },
  not_run: { name: 'Not run', colour: 'text-ink-soft' },
}
const SAFETY = {
  same_words: { name: 'Same words', failed: 'The text is not what you approved.' },
  same_document: { name: 'Same document', failed: 'The file does not open, or something else in it has changed.' },
  checklist_again: { name: 'Checklist again', failed: 'A fix did not work, or caused a new problem.' },
}
const MOST_PROBLEMS = 5 // one mistake can damage every paragraph

const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`

function safetyText({ check, status }: SafetyCheck, fixes: number, typed: number): string {
  if (status === 'failed') return SAFETY[check].failed
  if (status === 'not_run') return 'It runs when nothing else is wrong.'
  if (check === 'same_document') return 'It opens, nothing is missing, and only fonts you approved have changed.'
  if (check === 'checklist_again') {
    return fixes ? 'The accepted fixes worked and caused no new problems.' : 'There are no new problems.'
  }
  if (typed) return `Only the ${plural(typed, 'change')} you typed ${typed === 1 ? 'is' : 'are'} different.`
  return 'The text says exactly what your original says.'
}

/** The sentence under the title. */
function summary(result: Result, fixes: number, typed: number): string {
  if (result.result === 'blocked') return 'A safety check failed, so you cannot download this copy yet.'
  const parts = [fixes && plural(fixes, 'fix', 'fixes'), typed && `your ${plural(typed, 'text change')}`].filter(Boolean)
  const made = parts.length ? `We made ${parts.join(' and ')}.` : 'We changed nothing in this document.'
  if (result.result === 'ready') return parts.length ? `${made} Nothing else in the text has changed.` : made
  const open = result.undecided.length
  const why = open ? `${plural(open, 'item still needs', 'items still need')} a decision` : 'Some checks did not run'
  return `${made} ${why}, so this is not the final version.`
}

function hint(result: Result): string {
  if (result.result === 'blocked') {
    return result.marks.length ? 'What failed is marked in solid red.'
      : 'The problem is not in one place, so nothing is marked.'
  }
  return [
    'Your corrected document. This view shows the text, not the exact page layout.',
    result.undecided.length > 0 && 'Highlights and blue lines still need a decision.',
    result.correct_in_word.length > 0 && 'A red underline is something to correct in Word.',
  ].filter(Boolean).join(' ')
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title}>
      <h2 className="mb-2.5 text-xl font-semibold">{title}</h2>
      {children}
    </section>
  )
}

const LIST = 'divide-y divide-divider border-t border-divider'

/** The undecided findings of one colour, counted for each check. */
function StillOpen({ findings, checks, name }: { findings: ReviewFinding[]; checks: CheckState[]; name: string }) {
  if (!findings.length) return null
  const counts = checks.map((check) => ({ ...check, open: findings.filter(({ skill }) => skill === check.skill).length }))
  return (
    <li className="flex flex-col gap-0.5 py-3">
      <span className="font-medium">{plural(findings.length, name, name === 'blue fix' ? 'blue fixes' : 'red items')}</span>
      <span className="text-[15px] text-ink-soft">
        {counts.filter(({ open }) => open).map((check) => `${check.name}: ${check.open}`).join(', ')}
      </span>
    </li>
  )
}

function Version({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex gap-3.5">
      <dt className="w-20 flex-none text-base/7">{name}</dt>
      <dd className="min-w-0 font-document text-lg/7 wrap-anywhere whitespace-pre-wrap">{children}</dd>
    </div>
  )
}

type WrongProps = { problems: Problem[]; marks: Mark[]; canUndo: (id: number) => boolean; saving: boolean; onUndo: (id: number) => void }

function WhatWentWrong({ problems, marks, canUndo, saving, onUndo }: WrongProps) {
  const more = problems.length - MOST_PROBLEMS
  return problems.slice(0, MOST_PROBLEMS).map((problem, position) => {
    const { finding_id: id, message, original_text: original, new_text: now } = problem
    const last = problems.slice(0, MOST_PROBLEMS).findLastIndex((other) => other.finding_id === id) === position
    return (
      <div key={position} className="flex flex-col gap-3.5">
        <p>{message}</p>
        {original !== null && now !== null && (
          <dl className="flex flex-col gap-1.5">
            <Version name="Original">{original}</Version>
            <Version name="New copy">
              <MarkedText
                text={now} fonts={[]}
                marks={marks.filter((mark) => mark.finding_id === id && mark.paragraph_index === problem.paragraph_index)
                  .map(({ start, end }) => ({ start, end, look: 'failed' }))}
              />
            </Version>
          </dl>
        )}
        {id !== null && last && canUndo(id) && ( // one button, also when one fix caused several problems
          <Button type="button" variant="danger" disabled={saving} onClick={() => onUndo(id)}>
            Undo this fix and check again
          </Button>
        )}
        {position === MOST_PROBLEMS - 1 && more > 0 && <p>There {more === 1 ? 'is 1 more problem' : `are ${more} more problems`}.</p>}
      </div>
    )
  })
}

export function DownloadPage({ runId }: { runId: string }) {
  const [opened, setOpened] = useState<{ review: Review; result: Result }>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let left = false
    Promise.all([getReview(runId), getResult(runId)]).then(
      ([review, result]) => { if (!left) setOpened({ review, result }) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [runId])

  if (opened) return <OpenResult first={opened} />
  return <Opening page="Download" waiting="Making the new copy and checking it…" problem={problem} />
}

function OpenResult({ first }: { first: { review: Review; result: Result } }) {
  const [{ review, result }, setShown] = useState(first)
  const [reviewer, setReviewer] = useState(reviewerName)
  const [saving, setSaving] = useState(false)
  const [problem, setProblem] = useState('')
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => title.current?.focus(), [])

  const byId = new Map(review.findings.map((finding) => [finding.id, finding]))
  const listed = (ids: number[]) => ids.flatMap((id) => byId.get(id) ?? [])
  const count = (action: string) => review.findings.filter((finding) => finding.decision?.action === action).length
  const names = Object.fromEntries(review.checks.map((check) => [check.skill, check.name]))
  const fixes = count('accept')
  const typed = count('replace')
  const undecided = listed(result.undecided)
  const forWord = listed(result.correct_in_word)
  const blocked = result.result === 'blocked'
  const { title: name, band } = LOOKS[result.result]
  const canUndo = (id: number) => byId.get(id)?.actions.includes('undo') ?? false
  const needsName = !reviewer && result.problems.some(({ finding_id: id }) => id !== null && canUndo(id))

  async function undo(id: number) {
    setSaving(true)
    setProblem('')
    try {
      const changed = await decide(review.run_id, { action: 'undo', finding_ids: [id], reviewer })
      setShown({ review: changed, result: await getResult(review.run_id) })
      title.current?.focus()
    } catch (error) {
      setProblem((error as ApiError).message)
    } finally {
      setSaving(false)
    }
  }

  /** The text of one paragraph with its marked places. A wrong font has a line, as on the Review page. */
  function text(block: ParagraphBlock) {
    const here = result.marks.filter((mark) => mark.paragraph_index === block.index)
    const isLine = (id: number | null) => !blocked && id !== null && isFontFix(byId.get(id)!)
    const look = (id: number | null): MarkLook => {
      const finding = id === null ? undefined : byId.get(id)
      if (blocked || !finding) return 'failed'
      return finding.decision ? 'word' : finding.kind
    }
    return (
      <>
        {here.some((mark) => isLine(mark.finding_id)) && (
          <span data-font-line aria-hidden="true" className="absolute inset-y-0 -left-3.5 w-1 rounded-full bg-primary" />
        )}
        <MarkedText
          text={block.text} fonts={block.fonts}
          marks={here.filter((mark) => !isLine(mark.finding_id))
            .map(({ start, end, finding_id }) => ({ start, end, look: look(finding_id) }))}
        />
      </>
    )
  }

  const link = 'inline-flex min-h-11 items-center font-medium underline'
  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${name}: ${review.document} - AI Document QA`}</title>
      <header className={`flex flex-col gap-2.5 px-[clamp(20px,2.5vw,32px)] pt-4.5 pb-7 text-white ${band}`}>
        <div className="flex flex-wrap justify-between gap-x-8">
          <a href={reviewAddress(review.run_id)} className={link}>Back to review</a>
          <a href={UPLOAD_ADDRESS} className={link}>Check another document</a>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-5">
          <div className="flex min-w-0 flex-[1_1_440px] flex-col gap-2">
            <h1 ref={title} tabIndex={-1} aria-describedby="summary" className="text-[44px]/[1.05] font-semibold tracking-tight outline-none">
              {name}
            </h1>
            <p id="summary" className="max-w-[36em] text-lg">{summary(result, fixes, typed)}</p>
            <p className="text-[15px] wrap-anywhere">{review.document}</p>
          </div>
          {!blocked && (
            <Button asChild variant="light" size="lg">
              <a href={correctedUrl(review.run_id)} download>
                {result.result === 'draft' ? 'Download draft' : 'Download Word file'}
              </a>
            </Button>
          )}
        </div>
      </header>

      <div className="flex-1 min-[1030px]:grid min-[1030px]:grid-cols-[minmax(0,1fr)_420px]">
        <main className="flex flex-col items-center bg-desk px-[clamp(14px,3vw,48px)] pt-7 pb-10">
          <div className="flex w-full max-w-4xl flex-col gap-3.5">
            <p className="text-[15px] text-draft">{hint(result)}</p>
            <Paper blocks={result.blocks}>{text}</Paper>
          </div>
        </main>
        <aside aria-label="About this copy" className="flex flex-col gap-8 px-[clamp(20px,2.5vw,32px)] pt-7 pb-9">
          {blocked && (
            <section aria-label="What went wrong" className="flex flex-col gap-3.5 rounded-lg bg-flag-pale p-5">
              <h2 className="text-[22px] font-semibold">What went wrong</h2>
              <WhatWentWrong
                problems={result.problems} marks={result.marks} saving={saving} onUndo={undo}
                canUndo={(id) => Boolean(reviewer) && canUndo(id)}
              />
              {needsName && (
                <NameForm onName={(given) => { rememberReviewer(given); setReviewer(reviewerName()) }} />
              )}
              {problem && <Message>{problem}</Message>}
              <p role="status">{saving && 'Undoing the fix and checking the new copy…'}</p>
            </section>
          )}
          <Section title="Safety checks on the new copy">
            <ul className={LIST}>
              {result.safety_checks.map((check) => (
                <li key={check.check} className="flex items-baseline justify-between gap-4 py-3">
                  <div className="flex min-w-0 flex-col gap-0.5">
                    <span className="font-medium">{SAFETY[check.check].name}</span>
                    <span className="text-[15px] text-ink-soft">{safetyText(check, fixes, typed)}</span>
                  </div>
                  <span className={`flex-none font-semibold ${STATUS[check.status].colour}`}>{STATUS[check.status].name}</span>
                </li>
              ))}
            </ul>
          </Section>
          {!blocked && undecided.length > 0 && (
            <Section title="Still to decide">
              <ul className={LIST}>
                <StillOpen name="blue fix" checks={review.checks} findings={undecided.filter(({ kind }) => kind === 'fix')} />
                <StillOpen name="red item" checks={review.checks} findings={undecided.filter(({ kind }) => kind === 'flag')} />
              </ul>
            </Section>
          )}
          {!blocked && forWord.length > 0 && (
            <Section title="Correct these in Word">
              <ul className={LIST}>
                {forWord.map(({ id, skill, issue, quote }) => (
                  <li key={id} className="flex flex-col gap-0.5 py-3 wrap-anywhere">
                    <span className="font-medium">{names[skill]}</span>
                    <span className="text-[15px] text-ink-soft">{issue}</span>
                    <span className="font-document text-lg/7">“{quote}”</span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
          {result.not_checked.length > 0 && (
            <Section title="Not checked">
              <ul className="flex list-disc flex-col gap-1 pl-5 text-[15px] text-ink-soft">
                {result.not_checked.map((sentence) => <li key={sentence}>{sentence}</li>)}
              </ul>
            </Section>
          )}
        </aside>
      </div>
    </div>
  )
}
