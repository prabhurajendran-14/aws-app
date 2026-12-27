import { useEffect, useRef } from 'react'
import { focusTitle } from '../lib/focus'
import { CopyLink } from './CopyLink'

/**
 * The document is being checked. The bar only says that something is going on: nobody knows how far it is.
 *
 * The title takes the focus, because the button that led here is gone. So a screen reader reads the title
 * and the sentences, once.
 */
export function Checking() {
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => focusTitle(title.current), [])
  return (
    <div className="flex flex-col items-start gap-5">
      <h1 ref={title} tabIndex={-1} aria-describedby="about-checking" className="text-[28px]/tight font-semibold tracking-tight outline-none">
        Checking your document
      </h1>
      <div aria-hidden="true" className="h-1.5 w-full overflow-hidden rounded-full bg-panel">
        <div data-waiting-bar className="mx-auto h-full w-1/3 rounded-full bg-primary motion-safe:animate-waiting" />
      </div>
      <p id="about-checking" className="max-w-[34em] text-[17px]/normal text-ink-soft">
        This can take a few minutes. You can close this page. Keep its link, and open it later to come back.
      </p>
      <CopyLink />
    </div>
  )
}
