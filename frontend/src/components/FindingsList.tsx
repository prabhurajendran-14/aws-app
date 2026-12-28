import { useState } from 'react'
import { decisionText } from '../lib/findings'
import { plural } from '../lib/result'
import type { ReviewFinding } from '../types/api'
import { Button } from './ui/button'

const AT_ONCE = 50

type Props = {
  findings: ReviewFinding[] // of the opened check, in the order of the document
  selectedId: number
  canTick: boolean // for the fixes of a rule check. AI findings are decided one at a time
  saving: boolean
  onPick: (finding: ReviewFinding) => void
  onApply: (ids: number[]) => Promise<boolean> // whether it is saved
}

/** Every finding of the check, 50 at a time. Ticks stay when the list turns to other findings. */
export function FindingsList({ findings, selectedId, canTick, saving, onPick, onApply }: Props) {
  const [ticked, setTicked] = useState<ReadonlySet<number>>(new Set())
  const at = findings.findIndex(({ id }) => id === selectedId)
  const [page, setPage] = useState(Math.floor(at / AT_ONCE))
  const [followed, setFollowed] = useState(selectedId)
  if (followed !== selectedId) { // the list goes where the selected finding is
    setFollowed(selectedId)
    setPage(Math.floor(at / AT_ONCE))
  }

  const canApply = canTick ? findings.filter(({ actions }) => actions.includes('accept')) : []
  const chosen = canApply.filter(({ id }) => ticked.has(id))
  const start = page * AT_ONCE
  const shown = findings.slice(start, start + AT_ONCE)

  function tick(ids: number[], on: boolean) {
    const next = new Set(ticked)
    for (const id of ids) {
      if (on) next.add(id)
      else next.delete(id)
    }
    setTicked(next)
  }

  return (
    <section aria-label="All findings in this check" className="flex flex-col gap-1.5">
      <h3 className="font-bold">{findings.length > 1 && 'All '}{plural(findings.length, 'finding')} in this check</h3>
      {canApply.length > 1 && (
        <label className="flex min-h-11 cursor-pointer items-center gap-2.5">
          <input
            type="checkbox" className="size-5 flex-none accent-primary" disabled={saving}
            checked={chosen.length === canApply.length}
            ref={(box) => { if (box) box.indeterminate = chosen.length > 0 && chosen.length < canApply.length }}
            onChange={({ target }) => tick(canApply.map(({ id }) => id), target.checked)}
          />
          Tick all {canApply.length} open fixes
        </label>
      )}
      <ol className="divide-y divide-divider border-y border-divider">
        {shown.map((finding, position) => {
          const { id, quote, decision, actions } = finding
          const number = start + position + 1
          return (
            <li key={id} className={`flex items-start gap-2.5 ${id === selectedId ? 'bg-panel' : ''}`}>
              {canTick && (actions.includes('accept') ? (
                // The label makes the small box as large as a finger.
                <label className="flex size-11 flex-none cursor-pointer items-center justify-center">
                  <input
                    type="checkbox" className="size-5 accent-primary" aria-label={`Tick finding ${number}`} disabled={saving}
                    checked={ticked.has(id)} onChange={({ target }) => tick([id], target.checked)}
                  />
                </label>
              ) : <span className="size-11 flex-none" />)}
              <button
                type="button" aria-pressed={id === selectedId} onClick={() => onPick(finding)}
                className="min-h-11 min-w-0 flex-1 cursor-pointer px-1 py-2 text-left text-[15px] hover:underline"
              >
                <span className="line-clamp-2 wrap-anywhere">{number}. {quote || finding.issue}</span>
                {decision && <span className="line-clamp-1 text-sm font-semibold wrap-anywhere text-primary">{decisionText(decision)}</span>}
              </button>
            </li>
          )
        })}
      </ol>
      {findings.length > AT_ONCE && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button type="button" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous 50</Button>
          <p aria-live="polite" className="text-sm text-ink-soft">{start + 1} to {start + shown.length} of {findings.length}</p>
          <Button type="button" variant="outline" disabled={start + AT_ONCE >= findings.length} onClick={() => setPage(page + 1)}>
            Next 50
          </Button>
        </div>
      )}
      {canApply.length > 0 && (
        <Button
          type="button" variant={chosen.length ? 'default' : 'pale'} disabled={saving || !chosen.length} className="mt-1.5 self-start"
          onClick={async () => { if (await onApply(chosen.map(({ id }) => id))) setTicked(new Set()) }}
        >
          {chosen.length ? `Apply ${chosen.length} selected` : 'Apply selected'}
        </Button>
      )}
    </section>
  )
}
