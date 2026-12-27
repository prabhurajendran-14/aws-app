import type { CheckState, Decision, ReviewFinding } from '../types/api'
import { decisionText } from '../lib/findings'

type Props = {
  finding: ReviewFinding
  decision: Decision
  check: CheckState | undefined
  saving: boolean
  onUndo: () => void
}

/** What was just saved. The page has moved on to the next item, so its Undo is here. */
export function LastDecision({ finding, decision, check, saving, onUndo }: Props) {
  const about = `${decisionText(decision)}: ${check?.name}`
  return (
    <section
      aria-label="Last decision" data-tour={`last-decision ${finding.kind === 'flag' ? 'last-red-decision' : ''}`}
      // It stays in view when the panel scrolls, so that its Undo is never far from the buttons.
      // The numbers are the space at the top of the panel, and the white edge covers the text that passes below.
      className="sticky -top-5 z-1 flex min-[1030px]:-top-6 items-center justify-between gap-2 rounded-md bg-panel-light py-1 pr-1 pl-3.5 text-[15px] shadow-[0_0_0_8px_white]"
    >
      <p role="status" className="line-clamp-2 min-w-0 wrap-anywhere">
        <span className="font-semibold">{about}</span>, “{finding.quote}”
      </p>
      <button
        type="button" disabled={saving} onClick={onUndo} aria-label={`Undo ${about}`}
        className="min-h-11 flex-none cursor-pointer px-3 font-semibold text-primary underline hover:text-primary-hover disabled:opacity-60"
      >
        Undo
      </button>
    </section>
  )
}
