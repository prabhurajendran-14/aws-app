import { useEffect, useEffectEvent, useRef, useState } from 'react'
import { decide, getReview, type ApiError } from '../api/client'
import { AppHeader, Banner } from '../components/AppHeader'
import { ChecksOverview } from '../components/ChecksOverview'
import { CheckView } from '../components/CheckView'
import { UndoAll, type Many } from '../components/DecideMany'
import { DocumentBar } from '../components/DocumentBar'
import { HomeLink } from '../components/HomeLink'
import { SampleNote } from '../components/SampleNote'
import { Button } from '../components/ui/button'
import { downloadAddress, replaceAddress, reviewAddress } from '../lib/address'
import { DOCUMENT_TYPES, FONTS } from '../lib/choices'
import { decidedIn, inOrder } from '../lib/findings'
import { focusTitle } from '../lib/focus'
import { plural } from '../lib/result'
import { rememberReviewer, reviewerOf } from '../lib/reviewer'
import { wantedItem, type Shown, type Step } from '../lib/tour'
import type { Action, Deletion, Report, Review } from '../types/api'

type Props = {
  first: Review
  report: Report
  check?: string // from the address
  findingId?: number
  step?: Step // of the tour
  onDeleted: (state: Deletion['state']) => void
}

/** The review of a checked document: all checks, or one of them. */
export function OpenReview({ first, report, check: skill, findingId, step, onDeleted }: Props) {
  const [review, setReview] = useState(first)
  const [reviewer, setReviewer] = useState(() => reviewerOf(first))
  const [saving, setSaving] = useState(false)
  const [undoing, setUndoing] = useState<'check' | 'everything'>()
  const [notice, setNotice] = useState('')
  const title = useRef<HTMLHeadingElement>(null)
  const { run_id: runId, checks, findings } = review
  // An address of a check without findings, or of no check at all, shows all checks.
  const check = checks.find((one) => one.skill === skill && findings.some((finding) => finding.skill === skill))

  const [cameFrom, setCameFrom] = useState<string>() // the check that was open before
  const [shown, setShown] = useState(check?.skill)
  if (shown !== check?.skill) {
    setCameFrom(shown)
    setShown(check?.skill)
    if (check) setNotice('')
  }
  const isOpened = useRef(check !== undefined)
  useEffect(() => { if (!isOpened.current) focusTitle(title.current) }, []) // the button that led here is gone

  // The tour only shows. It neither decides nor takes the focus, and it scrolls the page itself.
  const showWanted = useEffectEvent((what: Shown) => {
    const item = what === 'checks' ? undefined : wantedItem(inOrder(findings), what, findingId)
    replaceAddress(reviewAddress(runId, item?.skill, item?.id))
  })
  useEffect(() => { if (step?.select) showWanted(step.select) }, [step])

  async function save(action: Action, finding_ids: number[], text?: string): Promise<Review> {
    setSaving(true)
    setNotice('')
    try {
      const answer = await decide(runId, { action, finding_ids, reviewer, text })
      setReview(answer)
      return answer
    } catch (error) {
      if ((error as ApiError).status === 409) { // the page was out of date; if this fails too, the first error is enough
        await getReview(runId).then(setReview, () => {})
      }
      throw error
    } finally {
      setSaving(false)
    }
  }

  function saveName(name: string) {
    rememberReviewer(name)
    setReviewer(name.trim())
  }

  const many: Many = {
    checks, findings, reviewer, saving, onName: saveName,
    onSend: (action, ids) => save(action, ids).then(() => undefined, (error: ApiError) => error),
  }
  const left = findings.filter(({ decision }) => !decision).length
  const progress = !findings.length ? 'No findings to review.'
    : !left ? 'Every finding has a decision.'
      : `${left < findings.length ? `${left} of ` : ''}${plural(findings.length, 'finding')} left to review.`

  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${check ? `${check.name}: ` : ''}${review.document} - AI Document QA`}</title>
      <AppHeader start={<Button asChild variant="outline"><HomeLink>Upload new document</HomeLink></Button>}>
        <Button asChild>
          <a href={downloadAddress(runId)}>Preview and download <span aria-hidden="true">→</span></a>
        </Button>
      </AppHeader>
      <Banner title="Review your document" titleRef={title} file={review.document} about="progress" low={check !== undefined}>
        <div className={`text-[15px] text-night-soft ${check ? 'flex flex-wrap gap-x-5' : 'mt-1.5'}`}>
          <p id="progress" aria-live="polite" className={check ? '' : 'text-[17px]'}>{progress}</p>
          <p>
            {DOCUMENT_TYPES[review.document_type]}, {FONTS[review.font]}{reviewer && `. Reviewing as ${reviewer}`}
          </p>
        </div>
      </Banner>
      <main className="flex flex-1 flex-col gap-4 px-[clamp(12px,2.5vw,30px)] py-5">
        <div className={`mx-auto w-full empty:hidden ${check ? 'max-w-[1320px]' : 'max-w-[1000px]'}`}><SampleNote review={review} /></div>
        {check ? (
          <CheckView
            key={check.skill} review={review} report={report} check={check} findingId={findingId} reviewer={reviewer}
            saving={saving} onName={saveName} onSave={save} onUndoCheck={() => setUndoing('check')}
          />
        ) : (
          <ChecksOverview
            runId={runId} many={many} report={report} cameFrom={cameFrom} notice={notice}
            onApplied={() => setNotice('The fixes are applied. Open a check to see them or to undo one.')}
          />
        )}
      </main>
      <DocumentBar
        runId={runId} onDeleted={onDeleted}
        words={left ? `You can preview a draft with ${plural(left, 'open finding')}.` : 'Nothing is open.'}
      >
        {left > 0 && <Button asChild variant="outline"><a href={downloadAddress(runId)}>Preview draft</a></Button>}
        {decidedIn(findings).length > 0 && (
          <Button type="button" variant="outline" disabled={saving} onClick={() => setUndoing('everything')}>Undo all decisions</Button>
        )}
      </DocumentBar>
      {undoing && (
        <UndoAll
          many={many} check={undoing === 'check' ? check : undefined}
          onClose={() => setUndoing(undefined)} onClosed={() => title.current?.focus({ preventScroll: undoing === 'check' })}
        />
      )}
    </div>
  )
}
