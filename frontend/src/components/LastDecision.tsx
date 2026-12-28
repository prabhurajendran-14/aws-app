import type { Decision, ReviewFinding } from '../types/api'
import { decisionText } from '../lib/findings'
import { Button } from './ui/button'

type Props = {
  finding: ReviewFinding
  decision: Decision
  saving: boolean
  onUndo: () => void
}

/** What was just saved. The page has moved on to the next finding, so its Undo is here. */
export function LastDecision({ finding, decision, saving, onUndo }: Props) {
  const what = decisionText(decision)
  return (
    <section
      aria-label="Last decision" data-tour={`last-decision ${finding.kind === 'flag' ? 'last-amber-decision' : ''}`}
      // It stays in view when the panel scrolls, so that its Undo is never far from the buttons.
      className="sticky top-0 z-1 flex items-center justify-between gap-2 rounded-lg border border-primary/30 bg-panel py-1 pr-1 pl-3.5 text-[15px]"
    >
      <p role="status" className="line-clamp-2 min-w-0 wrap-anywhere">
        <span className="font-semibold">{what}</span>: “{finding.quote}”
      </p>
      <Button type="button" variant="quiet" className="flex-none px-3" disabled={saving} onClick={onUndo} aria-label={`Undo: ${what}`}>
        Undo
      </Button>
    </section>
  )
}
