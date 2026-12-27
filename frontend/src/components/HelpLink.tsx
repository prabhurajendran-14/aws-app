import { HELP_ADDRESS } from '../lib/address'

/** Help opens in a new tab, so that a chosen file, the selected item or the tour is not lost. */
export function HelpLink({ className = '' }: { className?: string }) {
  return (
    <a
      href={HELP_ADDRESS} target="_blank"
      className={`inline-flex min-h-11 items-center font-medium underline print:hidden ${className}`}
    >
      Help (opens in a new tab)
    </a>
  )
}
