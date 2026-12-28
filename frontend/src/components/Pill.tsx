import type { ReactNode } from 'react'

const LOOKS = {
  fix: 'bg-fix text-primary-hover', // the app can do it, or it is done
  flag: 'bg-flag-pale text-flag', // a person has to look
  plain: 'bg-desk text-ink-soft',
}

/** A short word or number in its colour. The words must say the same as the colour. */
export function Pill({ look, children }: { look: keyof typeof LOOKS; children: ReactNode }) {
  return <span className={`inline-block flex-none rounded-md px-2 py-0.5 text-sm font-bold ${LOOKS[look]}`}>{children}</span>
}
