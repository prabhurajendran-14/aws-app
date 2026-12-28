import { plural, SAFETY } from '../lib/result'
import type { SafetyCheck } from '../types/api'

const STATUS = {
  passed: { name: 'Passed', colour: 'text-done' },
  failed: { name: 'Failed', colour: 'text-stop' },
  not_run: { name: 'Not run', colour: 'text-ink-soft' },
}

function explain({ check, status }: SafetyCheck, fixes: number, typed: number): string {
  if (status === 'failed') return SAFETY[check].failed
  if (status === 'not_run') return 'It runs when nothing else is wrong.'
  if (check === 'same_document') return 'It opens, nothing is missing, and only fonts you approved have changed.'
  if (check === 'checklist_again') {
    return fixes ? 'The fixes you applied worked and caused no new problems.' : 'There are no new problems.'
  }
  if (typed) return `Beside the fixes, only your wording in ${plural(typed, 'place')} is different.`
  return fixes ? 'Only the fixes you applied are different.' : 'The text says exactly what your original says.'
}

/** What was compared before the download, and how it went. */
export function SafetyChecks({ checks, fixes, typed }: { checks: SafetyCheck[]; fixes: number; typed: number }) {
  return (
    <ul className="divide-y divide-divider">
      {checks.map((check) => (
        <li key={check.check} className="py-2.5 first:pt-0 last:pb-0">
          <div className="flex items-baseline justify-between gap-4">
            <span className="font-semibold">{SAFETY[check.check].name}</span>
            <span className={`flex-none font-bold ${STATUS[check.status].colour}`}>{STATUS[check.status].name}</span>
          </div>
          <p className="text-[15px] text-ink-soft">{explain(check, fixes, typed)}</p>
        </li>
      ))}
    </ul>
  )
}
