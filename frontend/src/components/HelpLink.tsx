import { HELP_ADDRESS } from '../lib/address'

/** Help opens in a new tab, so that a chosen file, the selected item or the tour is not lost. */
export function HelpLink({ className = '' }: { className?: string }) {
  return (
    <a
      href={HELP_ADDRESS} target="_blank"
      className={`inline-flex min-h-11 items-center gap-1 px-1 font-semibold underline-offset-4 hover:underline print:hidden ${className}`}
    >
      Help <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span>
    </a>
  )
}
