import { useContext, useEffect, useLayoutEffect, useRef, useState } from 'react'
import {
  checkAgain, decide, getReport, getReview, isClearNo, previewReplacement, whenReady, type ApiError,
} from '../api/client'
import { AllFixes, type Sent } from '../components/AllFixes'
import { Checking } from '../components/Checking'
import { Checklist } from '../components/Checklist'
import { FindingsInText } from '../components/FindingsInText'
import { HelpLink } from '../components/HelpLink'
import { HomeButton } from '../components/HomeLink'
import { LastDecision } from '../components/LastDecision'
import { Opening } from '../components/Opening'
import { Paper } from '../components/Paper'
import { SampleNote } from '../components/SampleNote'
import { SelectedItem } from '../components/SelectedItem'
import { Button } from '../components/ui/button'
import { downloadAddress } from '../lib/address'
import { DOCUMENT_TYPES, FONTS } from '../lib/choices'
import { focusTitle } from '../lib/focus'
import { inOrder } from '../lib/findings'
import { Home } from '../lib/home'
import { rememberReviewer, reviewerOf } from '../lib/reviewer'
import { wantedItem, type Wanted } from '../lib/tour'
import type { Action, Report, Review, ReviewFinding } from '../types/api'

/** Why the document is not shown, and what the button under it does. */
type Problem = { message: string; next?: 'wait' | 'check again' }

/** Waits for the check of the document, and then opens it. wanted: the kind of item that the tour talks about. */
export function ReviewPage({ runId, wanted }: { runId: string; wanted?: Wanted }) {
  const [opened, setOpened] = useState<{ review: Review; report: Report }>()
  const [checking, setChecking] = useState(false)
  const [silent, setSilent] = useState(false)
  const [problem, setProblem] = useState<Problem>()
  const [round, setRound] = useState(0) // of waiting. Both buttons start a new one

  useEffect(() => {
    const leaving = new AbortController()
    async function open() {
      const { state, message } = await whenReady(runId, leaving.signal, (now) => {
        setSilent(now === 'silent')
        if (now === 'checking') setChecking(true)
      })
      if (state !== 'ready') {
        setProblem({
          message: message ?? 'This document could not be checked.', next: state === 'failed' ? 'check again' : undefined,
        })
        return
      }
      const [review, report] = await Promise.all([getReview(runId), getReport(runId)])
      if (!leaving.signal.aborted) setOpened({ review, report })
    }
    open().catch((error: ApiError) => {
      if (!leaving.signal.aborted) setProblem({ message: error.message, next: isClearNo(error) ? undefined : 'wait' })
    })
    return () => leaving.abort()
  }, [runId, round])

  function wait() {
    setProblem(undefined)
    setSilent(false)
    setChecking(true)
    setRound((number) => number + 1)
  }

  async function startAgain() {
    setProblem(undefined)
    setSilent(false)
    setChecking(true)
    try {
      await checkAgain(runId)
    } catch (reason) {
      const error = reason as ApiError
      if (error.status !== 409) { // 409: someone else was first, so wait for their check
        const isOver = isClearNo(error) && error.status !== 429 // 429: too many checks now, so try again later
        setProblem({ message: error.message, next: isOver ? undefined : 'check again' })
        return
      }
    }
    wait()
  }

  if (opened) return <OpenReview first={opened.review} report={opened.report} wanted={wanted} />
  return (
    <Opening
      page="Review" waiting="Opening your document…" silent={silent} problem={problem?.message ?? ''}
      action={problem?.next && (problem.next === 'wait'
        ? <Button type="button" onClick={wait}>Try again</Button>
        : <Button type="button" onClick={startAgain}>Check again</Button>)}
    >
      {checking && <Checking />}
    </Opening>
  )
}

/** After these the next open item is shown. A typed replacement stays, so that the new text can be read. */
const MOVES_ON: Action[] = ['accept', 'reject', 'correct_in_word', 'not_a_problem']

/** The first open finding after this one, or else from the start of the document. */
function nextOpen(findings: ReviewFinding[], id: number): ReviewFinding | undefined {
  const at = findings.findIndex((finding) => finding.id === id)
  return [...findings.slice(at + 1), ...findings.slice(0, at)].find((finding) => !finding.decision)
}

const firstOpen = (findings: ReviewFinding[]) => findings.find((finding) => !finding.decision) ?? findings[0]

function OpenReview({ first, report, wanted }: { first: Review; report: Report; wanted?: Wanted }) {
  const [review, setReview] = useState(first)
  const [reviewer, setReviewer] = useState(() => reviewerOf(first))
  const [saving, setSaving] = useState(false)
  const [problem, setProblem] = useState('')
  const findings = inOrder(review.findings)
  const [selectedId, setSelectedId] = useState(() => firstOpen(findings)?.id)
  const picked = useRef(selectedId) // the newest choice, also while a decision is being saved
  const [savedId, setSavedId] = useState<number>() // decided just now, before moving on
  const [jump, setJump] = useState<{ paragraph: number }>()
  const { touring } = useContext(Home)
  const pageTitle = useRef<HTMLHeadingElement>(null)
  const itemTitle = useRef<HTMLHeadingElement>(null)
  const panel = useRef<HTMLElement>(null)
  useEffect(() => focusTitle(pageTitle.current), []) // the button that led here is gone

  // The tour only selects. It neither decides nor takes the focus, and it scrolls the page itself.
  const [shownFor, setShownFor] = useState<Wanted>()
  if (wanted !== shownFor) {
    setShownFor(wanted)
    const next = wanted && wantedItem(findings, wanted, selectedId)
    if (next) {
      setSelectedId(next.id)
      setProblem('')
    }
  }
  useLayoutEffect(() => { picked.current = selectedId }, [selectedId])

  const selected = findings.find((finding) => finding.id === selectedId)
  const names = Object.fromEntries(review.checks.map((check) => [check.skill, check.name]))
  const saved = findings.find((finding) => finding.id === savedId)
  const decided = findings.filter((finding) => finding.decision).length
  const sameFont = report.font_groups.find((group) => group.findings.some(({ id }) => id === selectedId))

  // The buttons that were just used can be gone, so the focus goes to the item they are about.
  const focusItem = () => itemTitle.current?.focus({ preventScroll: true })

  function select(finding: ReviewFinding) {
    setProblem('')
    setSelectedId(finding.id)
    picked.current = finding.id
    setJump({ paragraph: finding.paragraph_index })
  }

  function move(steps: 1 | -1) {
    const at = findings.findIndex((finding) => finding.id === selectedId)
    select(findings[(at + steps + findings.length) % findings.length])
  }

  /** Saves a decision and shows the review that the API answers with. Fails with an ApiError if it was not saved. */
  async function save(action: Action, finding_ids: number[], text?: string): Promise<Review> {
    setSaving(true)
    try {
      const answer = await decide(review.run_id, { action, finding_ids, reviewer, text })
      setReview(answer)
      setSavedId(undefined)
      return answer
    } catch (error) {
      if ((error as ApiError).status === 409) { // the page was out of date; if this fails too, the first error is enough
        await getReview(review.run_id).then(setReview, () => {})
      }
      throw error
    } finally {
      setSaving(false)
    }
  }

  /** One decision for many findings. After accepting, the next open item is shown, as after a single one. */
  async function send(action: 'accept' | 'undo', ids: number[]): Promise<Sent> {
    try {
      const after = inOrder((await save(action, ids)).findings)
      if (action === 'undo' || selectedId === undefined || picked.current !== selectedId) return 'stayed'
      const current = after.find((finding) => finding.id === selectedId)
      const next = current?.decision ? nextOpen(after, selectedId) : current
      if (!next) return 'stayed'
      select(next)
      panel.current?.scrollTo?.({ top: 0 })
      focusItem()
      return 'moved'
    } catch (error) {
      return error as ApiError
    }
  }

  async function act(action: Action, text?: string) {
    if (selectedId === undefined) return
    setProblem('')
    try {
      const answer = await save(action, [selectedId], text)
      const next = MOVES_ON.includes(action) ? nextOpen(inOrder(answer.findings), selectedId) : undefined
      if (next) setSavedId(selectedId)
      if (picked.current !== selectedId) return // another item was picked in the meantime
      if (next) {
        select(next)
        panel.current?.scrollTo?.({ top: 0 }) // on a phone the buttons are below the start of the item
      }
      focusItem()
    } catch (error) {
      setProblem((error as ApiError).message)
    }
  }

  async function undoSaved(finding: ReviewFinding) {
    setProblem('')
    try {
      await save('undo', [finding.id])
      select(finding)
      focusItem()
    } catch (error) {
      setProblem((error as ApiError).message)
    }
  }

  function saveName(name: string) {
    rememberReviewer(name)
    setReviewer(name.trim())
    focusItem()
  }

  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${review.document} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3.5 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <div className="flex min-w-0 flex-[1_1_440px] flex-wrap gap-x-5 gap-y-3.5">
          <HomeButton />
          <div className="flex min-w-0 flex-[1_1_260px] flex-col gap-1">
            <h1 ref={pageTitle} tabIndex={-1} className="text-2xl/tight font-semibold wrap-anywhere outline-none">
              {review.document}
            </h1>
            <p className="text-[15px]">{DOCUMENT_TYPES[review.document_type]}, {FONTS[review.font]}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2.5">
          <div className="flex flex-col gap-1">
            {findings.length > 0 && (
              <div className="flex items-center gap-3">
                <p aria-live="polite" className="font-medium">
                  {decided < findings.length ? `${decided} of ${findings.length} decided` : 'Everything is decided'}
                </p>
                <div aria-hidden="true" className="h-1.5 w-28 overflow-hidden rounded-full bg-white ring-1 ring-white">
                  <div data-progress className="h-full bg-done" style={{ width: `${(100 * decided) / findings.length}%` }} />
                </div>
              </div>
            )}
            {reviewer && <p className="text-[15px]">Reviewing as {reviewer}</p>}
          </div>
          <HelpLink />
          <Button asChild variant="light"><a href={downloadAddress(review.run_id)}>Go to download</a></Button>
        </div>
      </header>

      {/* On a wide screen both side panels stay in view. On a narrow one the selected item stays at the bottom. */}
      <div className={`flex-1 min-[1030px]:grid ${selected ? 'min-[1030px]:grid-cols-[260px_minmax(0,1fr)_320px]' : 'min-[1030px]:grid-cols-[260px_minmax(0,1fr)]'}`}>
        {/* During the tour the Home button stays above the checklist. */}
        <div className={`min-[1030px]:sticky min-[1030px]:self-start min-[1030px]:overflow-y-auto ${touring ? 'min-[1030px]:top-17.5 min-[1030px]:max-h-[calc(100vh-70px)]' : 'min-[1030px]:top-0 min-[1030px]:max-h-screen'}`}>
          <Checklist
            checks={review.checks} notChecked={report.not_checked} selectedSkill={selected?.skill}
            onPick={(skill) => {
              select(firstOpen(findings.filter((finding) => finding.skill === skill)))
              focusItem()
            }}
          />
        </div>
        <main className="flex flex-col items-center bg-desk px-[clamp(14px,2vw,28px)] pt-7 pb-10">
          <div className="flex w-full max-w-4xl flex-col gap-3.5">
            <SampleNote review={review} />
            {report.partial && (
              <p className="rounded-md border-l-4 border-flag bg-white px-4 py-3 font-medium">
                Some checks did not run, so there may be more problems. See “Not checked”.
              </p>
            )}
            {findings.length === 0 && (
              <div className="rounded-md bg-white px-4 py-3">
                <h2 className="text-lg font-semibold">No problems found</h2>
                <p>This is about the parts that were checked. See “Not checked” for the rest.</p>
              </div>
            )}
            <p className="text-[15px] text-ink-soft">
              {findings.length > 0 && 'Click a highlight or a blue line to see the problem. '}
              <span>This view shows the text, not the exact page layout.</span>
            </p>
            <Paper blocks={review.blocks} jump={jump}>
              {(block) => (
                <FindingsInText
                  block={block} findings={findings} names={names} selectedId={selected?.id}
                  onPick={(id) => {
                    select(findings.find((finding) => finding.id === id)!)
                    focusItem()
                  }}
                />
              )}
            </Paper>
          </div>
        </main>
        {selected && (
          <aside
            ref={panel} aria-label="Decide"
            className="sticky bottom-0 flex max-h-[50vh] flex-col gap-7 overflow-y-auto border-t-2 border-edge-light bg-white px-5.5 pt-5 pb-6 min-[1030px]:top-0 min-[1030px]:bottom-auto min-[1030px]:max-h-screen min-[1030px]:self-start min-[1030px]:border-t-0 min-[1030px]:pt-6 min-[1030px]:pb-8"
          >
            {saved?.decision && (
              <LastDecision
                finding={saved} decision={saved.decision} saving={saving} onUndo={() => undoSaved(saved)}
                check={review.checks.find((check) => check.skill === saved.skill)}
              />
            )}
            <SelectedItem
              finding={selected} check={review.checks.find((check) => check.skill === selected.skill)}
              others={sameFont ? sameFont.findings.length - 1 : 0}
              reviewer={reviewer} saving={saving} problem={problem} titleRef={itemTitle}
              onAct={act} onName={saveName} onMove={move}
              onPreview={(text) => previewReplacement(review.run_id, selected.id, text)}
            />
            {reviewer && (
              <AllFixes
                checks={review.checks} findings={findings} saving={saving}
                downloadAddress={downloadAddress(review.run_id)} onSend={send}
              />
            )}
          </aside>
        )}
      </div>
    </div>
  )
}
