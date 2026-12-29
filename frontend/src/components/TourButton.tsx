import { useRef, useState } from 'react'
import { openSample, type ApiError } from '../api/client'
import { Message } from './Message'
import { Button } from './ui/button'

type Props = {
  onStart: (runId: string) => void
  first?: () => Promise<boolean> // what has to go well before the sample is opened
  onCode?: () => void // leads to the field for the access code, which this page does not have
  onDark?: boolean
}

/** Opens the sample document and starts the tour with it. It needs no access code. */
export function TourButton({ onStart, first, onCode, onDark = false }: Props) {
  const [opening, setOpening] = useState(false)
  const [problem, setProblem] = useState<ApiError>()
  const box = useRef<HTMLDivElement>(null)

  async function open() {
    setProblem(undefined)
    setOpening(true)
    try {
      if (first && !await first()) return
      const runId = await openSample()
      if (box.current) onStart(runId) // unless the person has left this page
    } catch (error) {
      setProblem(error as ApiError)
    } finally {
      setOpening(false)
    }
  }

  return (
    <div ref={box} className="flex flex-col items-start gap-1">
      <Button
        type="button" variant="quiet" disabled={opening} onClick={open}
        className={`px-0 text-base ${onDark ? 'text-night-mint hover:text-white' : ''}`}
      >
        Take the guided tour <span aria-hidden="true">→</span>
      </Button>
      <p aria-live="polite" className={`text-sm ${onDark ? 'text-night-soft' : 'text-ink-soft'}`}>
        {opening ? 'Opening the sample…' : 'Uses a fictional document. No access code needed. About three minutes.'}
      </p>
      {problem && <Message>{problem.message}</Message>}
      {/* Too many tours: with the code there is no limit. */}
      {problem?.status === 429 && onCode && (
        <Button type="button" variant="outline" className="mt-2" onClick={onCode}>Enter the access code</Button>
      )}
    </div>
  )
}
