import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { previewReplacement, type ApiError } from '../api/client'
import { replaceAddress, reviewAddress } from '../lib/address'
import { byParagraph, decidedIn, firstOpen, inOrder } from '../lib/findings'
import { focusTitle } from '../lib/focus'
import { fontOfWords } from '../lib/fonts'
import { useNarrow } from '../lib/useNarrow'
import type { Action, Block, CheckState, Report, Review, ReviewFinding } from '../types/api'
import { FindingPanel } from './FindingPanel'
import { FindingsInText } from './FindingsInText'
import { FindingsList } from './FindingsList'
import { LastDecision } from './LastDecision'
import { Paper } from './Paper'
import { Pill } from './Pill'
import { Button } from './ui/button'

/** After these the next open finding is shown. A typed wording stays, so that the new text can be read. */
const MOVES_ON: Action[] = ['accept', 'reject', 'correct_in_word', 'not_a_problem']

/** The first open finding after this one, or else from the start of the check. */
function nextOpen(findings: ReviewFinding[], id: number): ReviewFinding | undefined {
  const at = findings.findIndex((finding) => finding.id === id)
  return [...findings.slice(at + 1), ...findings.slice(0, at)].find((finding) => !finding.decision)
}

/** The heading that a paragraph is under. */
function placeOf(blocks: Block[], paragraph: number): string {
  let heading = ''
  for (const block of blocks) {
    if (block.type !== 'paragraph') continue
    if (block.index > paragraph) break
    if (block.heading_level !== null && block.text.trim()) heading = block.text
  }
  return heading ? `Under “${heading}”` : 'At the start of the document'
}

type Props = {
  review: Review
  report: Report
  check: CheckState
  findingId: number | undefined // from the address
  reviewer: string
  saving: boolean
  onName: (name: string) => void
  /** Saves a decision and gives the review as it is now. Fails with an ApiError if it was not saved. */
  onSave: (action: Action, ids: number[], text?: string) => Promise<Review>
  onUndoCheck: () => void
}

/** One opened check: the whole document with the marks of this check only, and the selected finding beside it. */
export function CheckView(props: Props) {
  const { review, report, check, findingId, reviewer, saving, onName, onSave, onUndoCheck } = props
  const { run_id: runId, blocks } = review
  const { skill } = check
  const ofCheck = useCallback(
    (of: Review) => inOrder(of.findings.filter((finding) => finding.skill === skill)), [skill])
  const findings = useMemo(() => ofCheck(review), [ofCheck, review])
  const places = useMemo(() => byParagraph(review.findings, skill), [review, skill])
  const names = useMemo(() => ({ [skill]: check.name }), [skill, check.name])
  const selected = findings.find(({ id }) => id === findingId) ?? firstOpen(findings)
  const { id: selectedId, paragraph_index: paragraph } = selected

  const [problem, setProblem] = useState('')
  const [savedId, setSavedId] = useState<number>() // decided just now, before moving on
  const [jump, setJump] = useState({ paragraph })
  const [focus, setFocus] = useState<object>() // a new object each time that the title has to take the focus
  const title = useRef<HTMLHeadingElement>(null)
  const panel = useRef<HTMLElement>(null)
  const isNarrow = useNarrow()
  const picked = useRef(selectedId) // the newest choice, also while a decision is being saved
  useEffect(() => { picked.current = selectedId }, [selectedId])

  // The address always names the finding, so that a refresh and a link open the same one.
  useEffect(() => replaceAddress(reviewAddress(runId, skill, selectedId)), [runId, skill, selectedId, findingId])
  useEffect(() => focusTitle(title.current), []) // the button that led here is gone
  useEffect(() => { if (focus) title.current?.focus({ preventScroll: true }) }, [focus])

  /** Selects a finding. Its title takes the focus, but not after Previous and Next, which are pressed again. */
  const show = useCallback((id: number, inParagraph: number, takesFocus = true) => {
    setProblem('')
    picked.current = id
    replaceAddress(reviewAddress(runId, skill, id))
    setJump({ paragraph: inParagraph })
    panel.current?.scrollTo?.({ top: 0 })
    if (takesFocus) setFocus({})
  }, [runId, skill])

  function move(steps: 1 | -1) {
    const at = findings.findIndex(({ id }) => id === selectedId)
    const { id, paragraph_index } = findings[(at + steps + findings.length) % findings.length]
    show(id, paragraph_index, isNarrow) // on a phone the panel is under another paragraph now, with a new button
  }

  /** After a decision: to the next open finding, unless another one was picked in the meantime. */
  function goOn(answer: Review, from: number) {
    const now = ofCheck(answer)
    const next = now.find(({ id }) => id === from)?.decision ? nextOpen(now, from) : undefined
    if (picked.current !== from) return
    if (next) show(next.id, next.paragraph_index)
    else setFocus({})
  }

  async function act(action: Action, text?: string) {
    setProblem('')
    try {
      const answer = await onSave(action, [selectedId], text)
      const isLast = !nextOpen(ofCheck(answer), selectedId)
      setSavedId(MOVES_ON.includes(action) && !isLast ? selectedId : undefined)
      if (MOVES_ON.includes(action)) goOn(answer, selectedId)
      else if (picked.current === selectedId) setFocus({})
    } catch (error) {
      setProblem((error as ApiError).message)
    }
  }

  async function applyTicked(ids: number[]) {
    setProblem('')
    try {
      const answer = await onSave('accept', ids)
      setSavedId(undefined)
      goOn(answer, selectedId)
      return true
    } catch (error) {
      setProblem((error as ApiError).message)
      return false
    }
  }

  async function undoSaved(finding: ReviewFinding) {
    setProblem('')
    try {
      await onSave('undo', [finding.id])
      setSavedId(undefined)
      show(finding.id, finding.paragraph_index)
    } catch (error) {
      setProblem((error as ApiError).message)
    }
  }

  const saved = findings.find(({ id, decision }) => id === savedId && decision)
  const open = new Set(findings.filter(({ decision }) => !decision).map(({ id }) => id))
  const left = open.size
  const sameFont = report.font_groups.find((group) => group.findings.some(({ id }) => id === selectedId))
  const canTick = !check.by_ai && reviewer !== '' && findings.some(({ kind }) => kind === 'fix')
  const isAboutSpaces = findings.some(({ highlight_start, start }) => highlight_start < start)

  const decide = (
    <div className="card flex flex-col gap-4 p-4">
      {saved?.decision && (
        <LastDecision
          finding={saved} decision={saved.decision} saving={saving} onUndo={() => undoSaved(saved)}
        />
      )}
      <FindingPanel
        finding={selected} check={check} number={findings.indexOf(selected) + 1} count={findings.length}
        place={placeOf(blocks, paragraph)} font={fontOfWords(blocks, selected)}
        others={sameFont?.findings.filter(({ id }) => id !== selectedId && open.has(id)).length ?? 0}
        done={left ? undefined : reviewAddress(runId)}
        reviewer={reviewer} saving={saving} problem={problem} titleRef={title}
        onAct={act} onMove={move} onPreview={(text) => previewReplacement(runId, selectedId, text)}
        onName={(name) => { onName(name); setFocus({}) }}
      />
    </div>
  )
  const list = (
    <FindingsList
      findings={findings} selectedId={selectedId} canTick={canTick} saving={saving} onPick={({ id, paragraph_index }) => show(id, paragraph_index)} onApply={applyTicked}
    />
  )
  const undo = decidedIn(findings).length > 0 && (
    <Button type="button" variant="outline" className="self-start" disabled={saving} onClick={onUndoCheck}>Undo all in this check</Button>
  )

  return (
    <div className="mx-auto flex w-full max-w-[1320px] flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <a href={reviewAddress(runId)} className="inline-flex min-h-11 items-center font-semibold text-primary underline underline-offset-4 hover:text-primary-hover">
          <span aria-hidden="true">←&nbsp;</span>Back to checks
        </a>
        <h2 className="text-2xl/tight font-bold tracking-tight">{check.name}</h2>
        <p aria-live="polite">
          <Pill look={!left ? 'plain' : check.status === 'to_fix' ? 'fix' : 'flag'}>{left ? `${left} left` : 'Done'}</Pill>
        </p>
      </div>
      {isNarrow && (
        <details className="card px-4 py-1">
          <summary className="min-h-11 cursor-pointer py-2.5 font-bold text-primary">Show the list of findings</summary>
          <div className="flex flex-col gap-3 pb-3">{list}{undo}</div>
        </details>
      )}
      <div className="grid items-start gap-4 min-[1030px]:grid-cols-[minmax(0,1.75fr)_minmax(320px,1fr)]">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="text-[15px] text-ink-soft">
            The marks show this check only.{isAboutSpaces && ' · is a space and ° is a non-breaking space.'}{' '}
            <span>This view shows the text, not the exact page layout.</span>
          </p>
          <Paper
            blocks={blocks} jump={jump}
            under={isNarrow ? { paragraph, what: decide } : undefined}
          >
            {(block) => (
              <FindingsInText
                block={block} here={places.get(block.index)} names={names} onPick={show}
                selectedId={block.index === paragraph ? selectedId : undefined}
              />
            )}
          </Paper>
        </div>
        {!isNarrow && (
          <aside
            ref={panel} aria-label="Decide"
            className="sticky top-3 flex max-h-[calc(100vh-90px)] flex-col gap-4 overflow-y-auto"
          >
            {decide}
            <div className="card flex flex-col gap-3 p-4">{list}{undo}</div>
          </aside>
        )}
      </div>
    </div>
  )
}
