import { useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { checkOpen, correctedUrl, decide, getResult, type ApiError } from '../api/client'
import { AppHeader, Banner } from '../components/AppHeader'
import { BlockedCopy } from '../components/BlockedCopy'
import { Deleted } from '../components/DeleteDocument'
import { DocumentBar } from '../components/DocumentBar'
import { HomeLink } from '../components/HomeLink'
import { Message } from '../components/Message'
import { NameForm } from '../components/NameForm'
import { Opening } from '../components/Opening'
import { Pill } from '../components/Pill'
import { Preview } from '../components/Preview'
import { SafetyChecks } from '../components/SafetyChecks'
import { SampleNote } from '../components/SampleNote'
import { Button } from '../components/ui/button'
import { reportAddress, reviewAddress } from '../lib/address'
import { focusTitle } from '../lib/focus'
import { fontOfWords } from '../lib/fonts'
import { Home } from '../lib/home'
import { changesIn, plural, RESULTS, summary } from '../lib/result'
import { rememberReviewer, reviewerOf } from '../lib/reviewer'
import { useResult, type Opened } from '../lib/useResult'
import type { CheckState, Deletion, ReviewFinding } from '../types/api'

function Card({ title, tour, children }: { title: string; tour?: string; children: ReactNode }) {
  return (
    <section aria-label={title} data-tour={tour} className="card flex flex-col gap-3 p-4.5">
      <h2 className="text-lg/tight font-bold">{title}</h2>
      {children}
    </section>
  )
}

const LINK = 'font-semibold text-primary underline underline-offset-4 hover:text-primary-hover'

/** The checks with open findings, each with a link to its first one. */
function StillOpen({ runId, findings, checks }: { runId: string; findings: ReviewFinding[]; checks: CheckState[] }) {
  return (
    <ul className="divide-y divide-divider">
      {checks.map(({ skill, name }) => {
        const open = findings.filter((finding) => finding.skill === skill)
        const fixes = open.filter(({ kind }) => kind === 'fix').length
        const flags = open.length - fixes
        return open.length > 0 && (
          <li key={skill} className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 py-1">
            <a href={reviewAddress(runId, skill, open[0].id)} className={`inline-flex min-h-9 items-center ${LINK}`}>{name}</a>
            <span className="flex flex-wrap gap-1.5">
              {fixes > 0 && <Pill look="fix">{plural(fixes, 'fix', 'fixes')}</Pill>}
              {flags > 0 && <Pill look="flag">{flags} {flags === 1 ? 'needs' : 'need'} you</Pill>}
            </span>
          </li>
        )
      })}
    </ul>
  )
}

/** The preview of the new copy, its safety checks and the download. */
export function DownloadPage({ runId }: { runId: string }) {
  const { opened, problem, again } = useResult(runId)
  const [deleted, setDeleted] = useState<Deletion['state']>()
  const { endTour } = useContext(Home)
  if (deleted) return <Deleted state={deleted} />
  if (opened) return <OpenResult first={opened} onDeleted={(state) => { setDeleted(state); endTour() }} />
  return (
    <Opening
      page="Preview" waiting="Making the new copy and checking it…" problem={problem}
      action={again && <Button type="button" onClick={again}>Try again</Button>}
    />
  )
}

function OpenResult({ first, onDeleted }: { first: Opened; onDeleted: (state: Deletion['state']) => void }) {
  const [{ review, result }, setShown] = useState(first)
  const [reviewer, setReviewer] = useState(() => reviewerOf(first.review))
  const [saving, setSaving] = useState(false)
  const [problem, setProblem] = useState('')
  const [noFile, setNoFile] = useState('') // why the download did not work
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => focusTitle(title.current), [])

  const { run_id: runId } = review
  const byId = new Map(review.findings.map((finding) => [finding.id, finding]))
  const listed = (ids: number[]) => ids.flatMap((id) => byId.get(id) ?? [])
  const names = Object.fromEntries(review.checks.map((check) => [check.skill, check.name]))
  const { fixes, typed } = changesIn(review)
  const undecided = listed(result.undecided)
  const forWord = listed(result.correct_in_word)
  const isBlocked = result.result === 'blocked'
  const { name, title: resultTitle, look, edge } = RESULTS[result.result]
  const causes = listed(result.problems.flatMap(({ finding_id: id }) => id ?? []))
  const needsName = !reviewer && causes.some(({ actions }) => actions.includes('undo'))

  async function undo(id: number) {
    setSaving(true)
    setProblem('')
    try {
      const changed = await decide(runId, { action: 'undo', finding_ids: [id], reviewer })
      setShown({ review: changed, result: await getResult(runId) })
      title.current?.focus()
    } catch (error) {
      setProblem((error as ApiError).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${name}: ${review.document} - AI Document QA`}</title>
      <AppHeader start={<Button asChild variant="outline"><HomeLink>Upload new document</HomeLink></Button>}>
        <Button asChild variant="bar"><a href={reviewAddress(runId)}><span aria-hidden="true">←</span>Back to review</a></Button>
      </AppHeader>
      <Banner title="Preview and download" titleRef={title} about="result-title summary" file={review.document} />
      <main className="mx-auto flex w-full max-w-[1380px] flex-1 flex-col gap-4 px-[clamp(12px,2.5vw,30px)] py-5">
        <section
          aria-label="Result"
          className={`card flex flex-wrap items-center justify-between gap-x-8 gap-y-3.5 border-l-[6px] px-5 py-4 ${edge}`}
        >
          <div data-tour="result" className="flex min-w-0 flex-[1_1_420px] flex-col gap-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h2 id="result-title" className="text-2xl/tight font-bold tracking-tight">{resultTitle}</h2>
              <Pill look={look}>{name}</Pill>
            </div>
            <p id="summary">{summary(result, { fixes, typed })}</p>
          </div>
          <div data-tour="download" className="flex flex-wrap items-center gap-2.5">
            {isBlocked ? (
              <Button asChild size="lg">
                <a href={causes.length ? reviewAddress(runId, causes[0].skill, causes[0].id) : reviewAddress(runId)}>
                  {causes.length ? 'Review flagged change' : 'Open the review'}
                </a>
              </Button>
            ) : (
              <Button asChild size="lg">
                {/* The browser follows the link by itself, so only a question of our own hears why there is no file. */}
                <a
                  href={correctedUrl(runId)} download
                  onClick={() => {
                    setNoFile('')
                    checkOpen(runId).catch((error: ApiError) => setNoFile(error.message))
                  }}
                >
                  {result.result === 'draft' ? 'Download draft' : 'Download Word file'} <span aria-hidden="true">↓</span>
                </a>
              </Button>
            )}
            <Button asChild variant="outline" size="lg"><a href={reportAddress(runId)}>View report</a></Button>
          </div>
          {noFile && <div className="w-full"><Message>{noFile}</Message></div>}
        </section>
        <SampleNote review={review} />
        <div className="grid items-start gap-5 min-[1030px]:grid-cols-[minmax(0,1fr)_380px]">
          {/* On a phone the reason comes before the text, because nothing else can be done here. */}
          <div className={`min-w-0 ${isBlocked ? 'max-[1029px]:order-last' : ''}`}><Preview review={review} result={result} /></div>
          <aside aria-label="About this copy" className="flex min-w-0 flex-col gap-4">
            {isBlocked && (
              <Card title="What went wrong">
                <BlockedCopy
                  runId={runId} problems={result.problems} marks={result.marks} findingOf={(id) => byId.get(id)}
                  fontOf={(finding) => fontOfWords(review.blocks, finding)}
                  canUndo={reviewer !== ''} saving={saving} onUndo={undo}
                />
                {needsName && (
                  <NameForm onName={(given) => { rememberReviewer(given); setReviewer(given.trim()) }} />
                )}
                {problem && <Message>{problem}</Message>}
                <p role="status" className="empty:hidden">{saving && 'Undoing the fix and checking the new copy…'}</p>
              </Card>
            )}
            <Card title="Safety checks" tour="safety">
              <SafetyChecks checks={result.safety_checks} fixes={fixes} typed={typed} />
            </Card>
            {!isBlocked && undecided.length > 0 && (
              <Card title="Still open">
                <StillOpen runId={runId} checks={review.checks} findings={undecided} />
              </Card>
            )}
            {!isBlocked && forWord.length > 0 && (
              <Card title="Correct in Word">
                <ul className="divide-y divide-divider">
                  {forWord.map((finding) => (
                    <li key={finding.id} className="flex flex-col gap-0.5 py-2.5 wrap-anywhere first:pt-0 last:pb-0">
                      <span className="font-semibold">{names[finding.skill]}</span>
                      <span className="text-[15px] text-ink-soft">{finding.issue}</span>
                      <span className="font-document text-lg/7" style={fontOfWords(review.blocks, finding)}>“{finding.quote}”</span>
                    </li>
                  ))}
                </ul>
              </Card>
            )}
            {result.not_checked.length > 0 && (
              // Open from the start when a check did not run, because that is then the news.
              <details className="card px-4.5 py-1" open={Object.keys(result.checks_not_run).length > 0}>
                <summary className="min-h-11 cursor-pointer py-2.5 font-bold text-primary">What was not checked</summary>
                <ul className="flex list-disc flex-col gap-1 pb-3 pl-5 text-[15px] text-ink-soft">
                  {result.not_checked.map((sentence) => <li key={sentence}>{sentence}</li>)}
                </ul>
              </details>
            )}
          </aside>
        </div>
      </main>
      <DocumentBar
        runId={runId} onDeleted={onDeleted}
        words="We delete this document about 24 hours after upload. Until then you can go back, undo any fix and download a new copy."
      />
    </div>
  )
}
