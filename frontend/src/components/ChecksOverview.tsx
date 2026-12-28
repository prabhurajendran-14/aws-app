import { useEffect, useRef, useState, type ReactNode } from 'react'
import { downloadAddress, reviewAddress } from '../lib/address'
import { ABOUT } from '../lib/checks'
import { firstOpen, rulesToApply } from '../lib/findings'
import { focusTitle } from '../lib/focus'
import { plural } from '../lib/result'
import type { CheckState, Report, ReviewFinding } from '../types/api'
import { ApplyAll, type Many } from './DecideMany'
import { Pill } from './Pill'
import { Button } from './ui/button'

const openOnes = (findings: ReviewFinding[], kind: ReviewFinding['kind']) =>
  findings.filter((finding) => finding.kind === kind && !finding.decision).length

/** How much is open, green for what the app can fix and amber for what needs a person. */
function Left({ findings, marked = false }: { findings: ReviewFinding[]; marked?: boolean }) {
  const [fixes, flags] = [openOnes(findings, 'fix'), openOnes(findings, 'flag')]
  if (!fixes && !flags) return <Pill look="plain" mark={marked ? 'done' : undefined}>Done</Pill>
  return (
    <>
      {fixes > 0 && <Pill look="fix" mark={marked ? 'fix' : undefined}>{plural(fixes, 'fix', 'fixes')} left</Pill>}
      {flags > 0 && <Pill look="flag" mark={marked ? 'flag' : undefined}>{flags} {flags === 1 ? 'needs' : 'need'} you</Pill>}
    </>
  )
}

function Card({ runId, check: { skill, name, by_ai }, findings }: { runId: string; check: CheckState; findings: ReviewFinding[] }) {
  return (
    <div role="group" aria-label={name} className="card flex flex-col gap-2 p-4">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h4 className="text-lg/tight font-bold">{name}</h4>
        <div className="flex flex-wrap gap-1.5"><Left findings={findings} marked /></div>
      </div>
      <p className="text-[15px] text-ink-soft">{ABOUT[skill]}</p>
      <p className="text-sm text-ink-soft">{by_ai ? 'AI check' : 'Rule check'} · {plural(findings.length, 'finding')}</p>
      <Button asChild variant="outline" className="mt-auto justify-between">
        <a href={reviewAddress(runId, skill, firstOpen(findings).id)} data-check={skill} aria-label={`Open ${name}`}>
          Open check <span aria-hidden="true">→</span>
        </a>
      </Button>
    </div>
  )
}

function Group({ title, about, tour, children }: { title: string; about?: ReactNode; tour?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-3 border-t border-edge-light pt-4">
      <div>
        <h3 className="text-lg/tight font-bold">{title}</h3>
        {about && <p className="text-[15px] text-ink-soft">{about}</p>}
      </div>
      <div data-tour={tour} className="grid gap-3 min-[640px]:grid-cols-2">{children}</div>
    </section>
  )
}

function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="card px-4 py-1">
      <summary className="min-h-11 cursor-pointer py-2.5 font-bold text-primary">{title}</summary>
      <div className="pb-3 text-[15px] wrap-anywhere text-ink-soft">{children}</div>
    </details>
  )
}

type Props = {
  runId: string
  many: Many
  report: Report
  cameFrom: string | undefined // the check that was open just now
  notice: string
  onApplied: () => void
}

/** The first screen of the review: every check, with what is left in it. */
export function ChecksOverview({ runId, many, report, cameFrom, notice, onApplied }: Props) {
  const { checks, findings } = many
  const title = useRef<HTMLHeadingElement>(null)
  const [asking, setAsking] = useState(false)
  useEffect(() => {
    if (!cameFrom) return
    window.scrollTo?.({ top: 0 })
    focusTitle(document.querySelector<HTMLElement>(`[data-check="${CSS.escape(cameFrom)}"]`) ?? title.current)
  }, [cameFrom])

  const of = (skill: string) => findings.filter((finding) => finding.skill === skill)
  const found = checks.filter(({ skill }) => of(skill).length > 0)
  const notRun = checks.filter(({ status }) => status === 'not_checked')
  const passed = checks.filter(({ status }) => status === 'passed')
  const [rules, ai] = [found.filter((check) => !check.by_ai), found.filter((check) => check.by_ai)]
  const card = (check: CheckState) => <Card key={check.skill} runId={runId} check={check} findings={of(check.skill)} />

  const canApply = rulesToApply(many).length
  const ruleFixes = findings.filter(({ skill, kind }) => kind === 'fix' && rules.some((check) => check.skill === skill))
  const isAllDecided = findings.length > 0 && findings.every(({ decision }) => decision)
  const toPreview = (
    <a href={downloadAddress(runId)} className="font-semibold text-primary underline hover:text-primary-hover">Preview and download</a>
  )
  /** The sentence of the API that says why this check did not run. */
  const why = ({ name }: CheckState) => report.not_checked.find((line) => line.toLowerCase().includes(name.toLowerCase()))

  return (
    <div className="mx-auto flex w-full max-w-[1000px] flex-col gap-4">
      <p role="status" className={notice ? 'rounded-lg bg-panel px-4 py-2.5 font-semibold text-primary-hover' : 'sr-only'}>{notice}</p>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 ref={title} tabIndex={-1} className="text-2xl/tight font-bold tracking-tight outline-none">
          {findings.length ? 'Checks with findings' : notRun.length ? 'No findings in the checks that ran' : 'No findings'}
        </h2>
        {findings.length > 0 && <div className="flex flex-wrap gap-1.5"><Left findings={findings} /></div>}
      </div>
      {!findings.length && (
        <p>This is about the parts that were checked. See below what was not. Go to {toPreview} to see the text.</p>
      )}
      {isAllDecided && <p>Every finding has a decision. Go to {toPreview} to get your copy.</p>}

      {notRun.length > 0 && (
        <section aria-label="Did not run" className="flex flex-col gap-2 rounded-xl border border-flag/40 bg-flag-pale px-4 py-3">
          <h3 className="text-lg/tight font-bold">
            {notRun.length === 1 ? '1 check did not run' : `${notRun.length} checks did not run`}
          </h3>
          <p>So there may be more problems, and the copy stays a draft.</p>
          <ul className="flex flex-col gap-1.5">
            {notRun.map((check) => (
              <li key={check.skill}><strong className="font-bold">{check.name}:</strong> did not run. {why(check)}</li>
            ))}
          </ul>
        </section>
      )}

      {found.length > 0 && (
        <div data-tour="checklist" className="flex flex-col gap-4">
          {rules.length > 0 && <Group title="Rule checks">{rules.map(card)}</Group>}
          {ruleFixes.length > 0 && (
            <div data-tour="all-fixes" className="card flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <p className="text-[15px]">
                {canApply ? 'Applies the fixes of the rule checks above. It asks first.'
                  : ruleFixes.every(({ decision }) => decision) ? 'Every rule fix has a decision.'
                    : 'The rule fixes that are left overlap a change you approved.'}
              </p>
              {canApply > 0 && (
                <Button type="button" disabled={many.saving} onClick={() => setAsking(true)}>
                  {canApply === 1 ? 'Apply the rule fix' : `Apply all ${canApply} rule fixes`}
                </Button>
              )}
            </div>
          )}
          {ai.length > 0 && (
            <Group title="AI findings" about="The AI can be wrong, so you decide on these one at a time.">{ai.map(card)}</Group>
          )}
        </div>
      )}

      {passed.length > 0 && (
        <Fold title={`${plural(passed.length, 'check')} passed with no findings`}>
          <p>{passed.map(({ name }) => name).join(', ')}</p>
        </Fold>
      )}
      {report.not_checked.length > 0 && (
        <Fold title="What was not checked">
          <ul className="flex list-disc flex-col gap-1 pl-5">
            {report.not_checked.map((sentence) => <li key={sentence}>{sentence}</li>)}
          </ul>
        </Fold>
      )}

      {asking && (
        <ApplyAll
          many={{ ...many, onSend: async (action, ids) => {
            const refused = await many.onSend(action, ids)
            if (!refused) onApplied()
            return refused
          } }}
          onClose={() => setAsking(false)} onClosed={() => title.current?.focus()}
        />
      )}
    </div>
  )
}
