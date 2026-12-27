import { useEffect, useState } from 'react'
import { Button } from './ui/button'

const SHOWN_FOR = 3_000 // milliseconds

/** Copies the address of this page. */
export function CopyLink() {
  const [result, setResult] = useState<'copied' | 'failed'>()
  useEffect(() => {
    if (result !== 'copied') return
    const timer = setTimeout(() => setResult(undefined), SHOWN_FOR)
    return () => clearTimeout(timer)
  }, [result])

  async function copy() {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setResult('copied')
    } catch { // the browser does not allow it, or has no clipboard because the address is not https
      setResult('failed')
    }
  }

  // The button keeps its name. The line beside it is what a screen reader reads out, once.
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      <Button type="button" variant="outline" aria-label="Copy link" onClick={copy} className="min-w-28">
        {result === 'copied' ? 'Copied' : 'Copy link'}
      </Button>
      <p aria-live="polite">
        {result === 'copied' && <span className="sr-only">Copied</span>}
        {result === 'failed' && 'The link could not be copied. Copy the address of this page in your browser.'}
      </p>
    </div>
  )
}
