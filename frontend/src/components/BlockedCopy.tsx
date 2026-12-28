import type { CSSProperties, ReactNode } from 'react'
import { reviewAddress } from '../lib/address'
import type { Mark, Problem, ReviewFinding } from '../types/api'
import { MarkedText } from './MarkedText'
import { Button } from './ui/button'

const MOST_PROBLEMS = 5 // one mistake can damage every paragraph

function Version({ name, font, children }: { name: string; font: CSSProperties | undefined; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-bold">{name}</dt>
      <dd className="font-document text-lg/7 wrap-anywhere whitespace-pre-wrap" style={font}>{children}</dd>
    </div>
  )
}

type Props = {
  runId: string
  problems: Problem[]
  marks: Mark[]
  findingOf: (id: number) => ReviewFinding | undefined
  fontOf: (finding: ReviewFinding) => CSSProperties // of its words in the document
  canUndo: boolean // there is a name for the decision
  saving: boolean
  onUndo: (id: number) => void
}

/** Why there is no download: each problem, with the change that caused it. */
export function BlockedCopy({ runId, problems, marks, findingOf, fontOf, canUndo, saving, onUndo }: Props) {
  const shown = problems.slice(0, MOST_PROBLEMS)
  const more = problems.length - shown.length
  return (
    <>
      {shown.map(({ finding_id: id, paragraph_index, message, original_text: original, new_text: now }, position) => {
        const finding = id === null ? undefined : findingOf(id)
        const font = finding && fontOf(finding)
        const isLast = shown.findLastIndex((other) => other.finding_id === id) === position
        return (
          <div key={position} className="flex flex-col gap-3">
            <p>{message}</p>
            {original !== null && now !== null && (
              <dl className="flex flex-col gap-1.5">
                <Version name="Original" font={font}>{original}</Version>
                <Version name="New copy" font={font}>
                  <MarkedText
                    text={now} fonts={[]}
                    marks={marks.filter((mark) => mark.finding_id === id && mark.paragraph_index === paragraph_index)
                      .map(({ start, end }) => ({ start, end, look: 'failed' }))}
                  />
                </Version>
              </dl>
            )}
            {finding && isLast && ( // once, also when one fix caused several problems
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                {canUndo && finding.actions.includes('undo') && (
                  <Button type="button" variant="danger" disabled={saving} onClick={() => onUndo(finding.id)}>
                    Undo this fix and check again
                  </Button>
                )}
                <a
                  href={reviewAddress(runId, finding.skill, finding.id)}
                  className="inline-flex min-h-11 items-center font-semibold text-primary underline underline-offset-4 hover:text-primary-hover"
                >
                  Open this finding
                </a>
              </div>
            )}
          </div>
        )
      })}
      {more > 0 && <p>There {more === 1 ? 'is 1 more problem' : `are ${more} more problems`}.</p>}
    </>
  )
}
