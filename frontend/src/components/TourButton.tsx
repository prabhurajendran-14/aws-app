import { useRef, useState } from 'react'
import { isCodeNeeded, openSample, type ApiError } from '../api/client'
import { Message } from './Message'
import { Button } from './ui/button'

type Props = {
  onStart: (runId: string) => void
  first?: () => Promise<boolean> // what has to go well before the sample is opened
}

/** Opens the sample document and starts the tour with it. */
export function TourButton({ onStart, first }: Props) {
  const [opening, setOpening] = useState(false)
  const [problem, setProblem] = useState('')
  const box = useRef<HTMLDivElement>(null)

  async function open() {
    setProblem('')
    setOpening(true)
    try {
      if (first && !await first()) return
      const runId = await openSample()
      if (box.current) onStart(runId) // unless the person has left this page
    } catch (error) {
      if (!isCodeNeeded(error)) setProblem((error as ApiError).message)
    } finally {
      setOpening(false)
    }
  }

  return (
    <div ref={box} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <Button type="button" variant="outline" disabled={opening} onClick={open}>Take the tour</Button>
        <p aria-live="polite" className="text-[15px] text-ink-soft">
          {opening ? 'Opening the sample…' : 'About three minutes, with a sample document.'}
        </p>
      </div>
      {problem && <Message>{problem}</Message>}
    </div>
  )
}
