import { useRef, useState } from 'react'
import { isCodeNeeded, openSample, type ApiError } from '../api/client'
import { Message } from './Message'
import { Button } from './ui/button'

type Props = {
  onStart: (runId: string) => void
  first?: () => Promise<boolean> // what has to go well before the sample is opened
  onCodeNeeded?: () => void // this page has no field for the access code
  onDark?: boolean
}

/** Opens the sample document and starts the tour with it. */
export function TourButton({ onStart, first, onCodeNeeded, onDark = false }: Props) {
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
      if (isCodeNeeded(error)) onCodeNeeded?.()
      else setProblem((error as ApiError).message)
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
        {opening ? 'Opening the sample…' : 'Uses a fictional document. About three minutes.'}
      </p>
      {problem && <Message>{problem}</Message>}
    </div>
  )
}
