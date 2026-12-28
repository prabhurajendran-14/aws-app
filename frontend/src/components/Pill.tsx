import type { ReactNode } from 'react'

const LOOKS = {
  fix: 'bg-fix text-primary-hover', // the app can do it, or it is done
  flag: 'bg-flag-pale text-flag', // a person has to look
  stop: 'bg-stop-pale text-stop-dark', // Blocked
  plain: 'bg-desk text-ink-soft',
}

/** A short word or number in its colour. The words must say the same as the colour. mark: the tour can point at it. */
export function Pill({ look, mark, children }: { look: keyof typeof LOOKS; mark?: 'fix' | 'flag' | 'done'; children: ReactNode }) {
  return <span data-mark={mark} className={`inline-block flex-none rounded-md px-2 py-0.5 text-sm font-bold ${LOOKS[look]}`}>{children}</span>
}
