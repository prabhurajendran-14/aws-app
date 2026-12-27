import { useEffect, useRef, useState } from 'react'
import { decide, getReport, getReview, previewReplacement, type ApiError } from '../api/client'
import { AllFixes } from '../components/AllFixes'
import { Checklist } from '../components/Checklist'
import { FindingsInText } from '../components/FindingsInText'
import { Opening } from '../components/Opening'
import { Paper } from '../components/Paper'
import { SelectedItem } from '../components/SelectedItem'
import { Button } from '../components/ui/button'
import { downloadAddress } from '../lib/address'
import { rememberReviewer, reviewerName } from '../lib/reviewer'
import type { Action, Report, Review, ReviewFinding } from '../types/api'

const TYPES = { us: 'US document', european: 'European, financial or marketing document' }
const FONTS = { arial_10: 'Arial 10', times_new_roman_12: 'Times New Roman 12', calibri_11: 'Calibri 11' }

export function ReviewPage({ runId }: { runId: string }) {
  const [opened, setOpened] = useState<{ review: Review; report: Report }>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let left = false
    Promise.all([getReview(runId), getReport(runId)]).then(
      ([review, report]) => { if (!left) setOpened({ review, report }) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [runId])

  if (opened) return <OpenReview first={opened.review} report={opened.report} />
  return <Opening page="Review" waiting="Opening your document…" problem={problem} />
}

/** The findings in the order of the document. Of two that start together, the longer one first. */
function inOrder(findings: ReviewFinding[]): ReviewFinding[] {
  return [...findings].sort((a, b) => a.paragraph_index - b.paragraph_index
    || a.highlight_start - b.highlight_start || b.highlight_end - a.highlight_end || a.id - b.id)
}

const firstOpen = (findings: ReviewFinding[]) => findings.find((finding) => !finding.decision) ?? findings[0]

function OpenReview({ first, report }: { first: Review; report: Report }) {
  const [review, setReview] = useState(first)
  const [reviewer, setReviewer] = useState(reviewerName)
  const [saving, setSaving] = useState(false)
  const [problem, setProblem] = useState('')
  const findings = inOrder(review.findings)
  const [selectedId, setSelectedId] = useState(() => firstOpen(findings)?.id)
  const [jump, setJump] = useState<{ paragraph: number }>()
  const pageTitle = useRef<HTMLHeadingElement>(null)
  const itemTitle = useRef<HTMLHeadingElement>(null)
  useEffect(() => pageTitle.current?.focus(), []) // the button that led here is gone

  const selected = findings.find((finding) => finding.id === selectedId)
  const names = Object.fromEntries(review.checks.map((check) => [check.skill, check.name]))
  const decided = findings.filter((finding) => finding.decision).length
  const sameFont = report.font_groups.find((group) => group.findings.some(({ id }) => id === selectedId))

  // The buttons that were just used can be gone, so the focus goes to the item they are about.
  const focusItem = () => itemTitle.current?.focus({ preventScroll: true })

  function select(finding: ReviewFinding) {
    setProblem('')
    setSelectedId(finding.id)
    setJump({ paragraph: finding.paragraph_index })
  }

  function move(steps: 1 | -1) {
    const at = findings.findIndex((finding) => finding.id === selectedId)
    select(findings[(at + steps + findings.length) % findings.length])
  }

  /** Saves a decision and shows the review that the API answers with. Gives the error if it was not saved. */
  async function send(action: Action, finding_ids: number[], text?: string): Promise<ApiError | null> {
    setSaving(true)
    try {
      setReview(await decide(review.run_id, { action, finding_ids, reviewer, text }))
      return null
    } catch (error) {
      if ((error as ApiError).status === 409) { // the page was out of date; if this fails too, the first error is enough
        await getReview(review.run_id).then(setReview, () => {})
      }
      return error as ApiError
    } finally {
      setSaving(false)
    }
  }

  async function act(action: Action, text?: string) {
    if (selectedId === undefined) return
    setProblem('')
    const error = await send(action, [selectedId], text)
    if (error) setProblem(error.message)
    else focusItem()
  }

  function saveName(name: string) {
    rememberReviewer(name)
    setReviewer(reviewerName())
    focusItem()
  }

  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${review.document} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3.5 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 ref={pageTitle} tabIndex={-1} className="text-2xl/tight font-semibold wrap-anywhere outline-none">
            {review.document}
          </h1>
          <p className="text-[15px]">{TYPES[review.document_type]}, {FONTS[review.font]}</p>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2.5">
          <div className="flex flex-col gap-1">
            {findings.length > 0 && (
              <p aria-live="polite" className="font-medium">
                {decided < findings.length ? `${decided} of ${findings.length} decided` : 'Everything is decided'}
              </p>
            )}
            {reviewer && <p className="text-[15px]">Reviewing as {reviewer}</p>}
          </div>
          <Button asChild variant="light"><a href={downloadAddress(review.run_id)}>Go to download</a></Button>
        </div>
      </header>

      {/* On a wide screen both side panels stay in view. On a narrow one the selected item stays at the bottom. */}
      <div className={`flex-1 min-[1030px]:grid ${selected ? 'min-[1030px]:grid-cols-[260px_minmax(0,1fr)_320px]' : 'min-[1030px]:grid-cols-[260px_minmax(0,1fr)]'}`}>
        <div className="min-[1030px]:sticky min-[1030px]:top-0 min-[1030px]:max-h-screen min-[1030px]:self-start min-[1030px]:overflow-y-auto">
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
            aria-label="Decide"
            className="sticky bottom-0 flex max-h-[50vh] flex-col gap-7 overflow-y-auto border-t-2 border-edge-light bg-white px-5.5 pt-5 pb-6 min-[1030px]:top-0 min-[1030px]:bottom-auto min-[1030px]:max-h-screen min-[1030px]:self-start min-[1030px]:border-t-0 min-[1030px]:pt-6 min-[1030px]:pb-8"
          >
            <SelectedItem
              finding={selected} check={review.checks.find((check) => check.skill === selected.skill)}
              others={sameFont ? sameFont.findings.length - 1 : 0}
              reviewer={reviewer} saving={saving} problem={problem} titleRef={itemTitle}
              onAct={act} onName={saveName} onMove={move}
              onPreview={(text) => previewReplacement(review.run_id, selected.id, text)}
            />
            {reviewer && <AllFixes checks={review.checks} findings={findings} saving={saving} onSend={send} />}
          </aside>
        )}
      </div>
    </div>
  )
}
