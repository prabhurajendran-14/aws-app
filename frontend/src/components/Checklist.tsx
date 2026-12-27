import type { CheckState } from '../types/api'

type Props = {
  checks: CheckState[]
  notChecked: string[]
  selectedSkill: string | undefined
  onPick: (skill: string) => void
}

/** Every check with how much is left. The API decides the status of each. */
export function Checklist({ checks, notChecked, selectedSkill, onPick }: Props) {
  const passed = checks.filter((check) => check.status === 'passed').map((check) => check.name)
  return (
    <nav aria-label="Checklist" className="flex flex-col gap-0.5 px-3.5 pt-6 pb-8">
      <h2 className="mb-2 px-2.5 text-lg font-semibold">Checklist</h2>
      <div data-tour="checklist" className="flex flex-col gap-0.5">
        {checks.filter((check) => check.total > 0).map(({ skill, name, status, left }) => (
          <button
            key={skill} type="button" aria-pressed={skill === selectedSkill} onClick={() => onPick(skill)}
            className="flex min-h-11.5 w-full cursor-pointer items-center justify-between gap-2.5 rounded-md px-2.5 py-1.5 text-left text-[15px] hover:bg-panel-light aria-pressed:bg-desk aria-pressed:font-semibold"
          >
            <span>{name}</span>
            <span
              // Teal is only easy to read on white, and a chosen or hovered line is grey.
              className={`flex-none text-sm font-semibold ${left === 0 ? 'rounded-[3px] bg-white px-1 text-done' : status === 'to_fix' ? 'text-primary' : 'text-flag'}`}
            >
              {left ? `${left} left` : 'Done'}
            </span>
          </button>
        ))}
      </div>
      <div className="mx-2.5 mt-4 flex flex-col gap-1.5 border-t border-divider pt-3.5 text-sm/[1.55] text-ink-soft">
        <p><span className="rounded-[3px] bg-fix px-1.5 py-0.5 text-ink">Blue</span> we can fix it</p>
        <p><span className="rounded-[3px] bg-flag-pale px-1.5 py-0.5 text-ink">Red</span> you decide</p>
        <p><span className="text-ink underline decoration-done decoration-1 underline-offset-4">Underlined:</span> fixed</p>
        <p>
          <span className="rounded-sm border-l-4 border-primary pl-1.5 text-ink">Blue line:</span> wrong font or size
        </p>
        {passed.length > 0 && (
          <p className="mt-2.5"><strong className="font-semibold text-ink">Passed:</strong> {passed.join(', ')}</p>
        )}
        {notChecked.length > 0 && (
          <div className="mt-1.5 wrap-anywhere">
            <strong className="font-semibold text-ink">Not checked:</strong>
            <ul className="flex list-disc flex-col gap-1 pl-4">
              {notChecked.map((sentence) => <li key={sentence}>{sentence}</li>)}
            </ul>
          </div>
        )}
      </div>
    </nav>
  )
}
