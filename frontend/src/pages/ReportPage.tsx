import { useEffect, useRef, type ReactNode } from 'react'
import { HelpLink } from '../components/HelpLink'
import { HomeButton } from '../components/HomeLink'
import { Opening } from '../components/Opening'
import { ReportTable } from '../components/ReportTable'
import { SampleNote } from '../components/SampleNote'
import { Button } from '../components/ui/button'
import { VisibleSpaces } from '../components/VisibleSpaces'
import { downloadAddress } from '../lib/address'
import { DOCUMENT_TYPES, FONTS } from '../lib/choices'
import { decisionText, fewWords, inOrder } from '../lib/findings'
import { focusTitle } from '../lib/focus'
import { fontName } from '../lib/fonts'
import { changesIn, RESULTS, summary } from '../lib/result'
import { useResult, type Opened } from '../lib/useResult'
import type { FontLook, ReviewFinding } from '../types/api'

const DAY_AND_TIME = {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
} as const

/** In the time zone of the computer that makes the report. */
const when = (at: string) => new Date(at).toLocaleString('en-GB', DAY_AND_TIME)
function timeZone(at: string): string {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZoneName: 'short' }).formatToParts(new Date(at))
  return parts.find(({ type }) => type === 'timeZoneName')?.value ?? ''
}

function InFont({ words, look }: { words: string; look: FontLook }) {
  return <>{fewWords(words)}<span className="block text-ink-soft">{fontName(look)}</span></>
}

function Before({ finding: { quote, font_before } }: { finding: ReviewFinding }) {
  return font_before ? <InFont words={quote} look={font_before} /> : <VisibleSpaces text={quote} />
}

/** What the document says now. Only an accepted fix or typed text changes it. */
function After({ finding: { quote, after, font_after, decision } }: { finding: ReviewFinding }) {
  if (decision?.action === 'replace') return <VisibleSpaces text={decision.text ?? ''} />
  if (decision?.action !== 'accept') return 'Not changed'
  return font_after ? <InFont words={quote} look={font_after} /> : <VisibleSpaces text={after ?? quote} />
}

function Part({ title, tour, children }: { title: string; tour?: string; children: ReactNode }) {
  return (
    <section aria-label={title} data-tour={tour} className="flex flex-col gap-2.5">
      <h2 className="break-after-avoid text-xl font-semibold print:text-[13pt]">{title}</h2>
      {children}
    </section>
  )
}

export function ReportPage({ runId }: { runId: string }) {
  const { opened, problem } = useResult(runId)
  if (opened) return <Report {...opened} />
  return <Opening page="Change report" waiting="Making the report…" problem={problem} />
}

/** Every decision that counts now, for the file. It comes from the saved history, without undone decisions. */
function Report({ review, result }: Opened) {
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => focusTitle(title.current), [])

  const names = Object.fromEntries(review.checks.map((check) => [check.skill, check.name]))
  const findings = inOrder(review.findings)
  const undecided = new Set(result.undecided)
  const open = findings.filter(({ id }) => undecided.has(id))
  const changes = changesIn(review)
  const { name, text } = RESULTS[result.result]
  const facts: [string, ReactNode][] = [
    ['Document', review.document],
    ['Document type', DOCUMENT_TYPES[review.document_type]],
    ['Font', FONTS[review.font]],
    ['Checked', `${when(review.checked_at)} ${timeZone(review.checked_at)}`],
    ['Result', <strong key="result" className={`font-semibold ${text}`}>{name}</strong>],
    ['Fixes made', changes.fixes],
    ['Text changes typed', changes.typed],
  ]

  return (
    <div className="min-h-screen bg-desk print:bg-white">
      <title>{`Change report - ${review.document}`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-2.5 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white print:hidden">
        <div className="flex flex-wrap gap-x-5 self-start">
          <HomeButton />
          <a href={downloadAddress(review.run_id)} className="inline-flex min-h-11 items-center font-medium underline">Back to download</a>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2.5">
          <HelpLink />
          <Button type="button" variant="light" onClick={() => window.print()}>Print or save as PDF</Button>
        </div>
      </header>
      <main className="mx-auto my-7 flex max-w-5xl flex-col gap-8 bg-white px-[clamp(20px,4vw,48px)] py-9 shadow-sm print:m-0 print:max-w-none print:gap-6 print:p-0 print:text-[10pt] print:shadow-none">
        <h1 ref={title} tabIndex={-1} className="text-[32px]/tight font-semibold outline-none print:text-[18pt]">Change report</h1>
        <Part title="Summary" tour="summary">
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1">
            {facts.map(([fact, value]) => (
              <div key={fact} className="contents">
                <dt className="font-medium">{fact}</dt>
                <dd className="wrap-anywhere">{value}</dd>
              </div>
            ))}
          </dl>
          <p>{summary(result, changes)}</p>
          <SampleNote review={review} />
        </Part>
        <Part title="Decisions" tour="decisions">
          <p className="text-[15px] text-ink-soft print:text-[9pt]">
            · is a space and ° is a non-breaking space. Times are in {timeZone(review.checked_at)}.
          </p>
          {findings.some(({ decision }) => decision) ? (
            <ReportTable
              name="Decisions" columns={['Check', 'Before', 'After', 'Action', 'Person', 'Time']}
              rows={findings.flatMap((finding) => finding.decision ? [{ id: finding.id, cells: [
                names[finding.skill], <Before key="before" finding={finding} />, <After key="after" finding={finding} />,
                finding.decision.action === 'replace' ? 'Text changed' : decisionText(finding.decision),
                finding.decision.reviewer, when(finding.decision.at),
              ] }] : [])}
            />
          ) : (
            <p>No decisions have been made.</p>
          )}
        </Part>
        <Part title="Still open">
          {open.length > 0 ? (
            <ReportTable
              name="Still open" columns={['Check', 'Text', 'Problem']}
              rows={open.map((finding) => ({ id: finding.id, cells: [
                names[finding.skill], <Before key="text" finding={finding} />, finding.issue] }))}
            />
          ) : (
            <p>Nothing is open.</p>
          )}
        </Part>
        {result.not_checked.length > 0 && (
          <Part title="Not checked" tour="not-checked">
            <ul className="flex list-disc flex-col gap-1 pl-5">
              {result.not_checked.map((sentence) => <li key={sentence}>{sentence}</li>)}
            </ul>
          </Part>
        )}
      </main>
    </div>
  )
}
