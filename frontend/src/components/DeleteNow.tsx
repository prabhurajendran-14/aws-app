import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { deleteDocument, type ApiError } from '../api/client'
import type { Deletion } from '../types/api'
import { HomeLink } from './HomeLink'
import { Message } from './Message'
import { Opening } from './Opening'
import { Button } from './ui/button'

const OUTLINE = 'border border-white bg-transparent text-white hover:bg-white/15'

/** The foot of the Download page: how long the document is kept, and a way to delete it now. It asks first. */
export function DeleteNow({ runId, onDeleted }: { runId: string; onDeleted: (state: Deletion['state']) => void }) {
  const [step, setStep] = useState<'idle' | 'asking' | 'deleting'>('idle')
  const [problem, setProblem] = useState('')
  const question = useRef<HTMLParagraphElement>(null)
  const opener = useRef<HTMLButtonElement>(null)

  /** The button that had the focus is gone after this, so what took its place gets it. */
  function show(next: 'idle' | 'asking') {
    flushSync(() => {
      setStep(next)
      setProblem('')
    })
    const place = next === 'asking' ? question : opener
    place.current?.focus()
  }

  async function remove() {
    setStep('deleting')
    setProblem('')
    try {
      onDeleted(await deleteDocument(runId))
    } catch (error) {
      setProblem((error as ApiError).message)
      setStep('asking')
    }
  }

  const busy = step === 'deleting'
  return (
    <footer
      className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3.5 bg-ink px-[clamp(20px,2.5vw,32px)] py-4.5 text-white [&_:focus-visible]:outline-white"
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || step !== 'asking') return
        event.stopPropagation() // the next Escape is for the tour
        show('idle')
      }}
    >
      <div className="flex flex-[1_1_380px] flex-col gap-2.5 text-[15px]/[1.55]">
        {step === 'idle' ? (
          <p>We delete this document about 24 hours after upload. Until then you can go back, undo any fix and download a new copy.</p>
        ) : (
          <p ref={question} tabIndex={-1} className="outline-none">
            Delete the document and all its results? You will not be able to undo fixes or download it again.
          </p>
        )}
        {problem && <div className="text-ink"><Message>{problem}</Message></div>}
        <p role="status">{busy && 'Deleting…'}</p>
      </div>
      <div className="flex flex-wrap gap-2.5">
        {step === 'idle' ? (
          <Button ref={opener} type="button" className={OUTLINE} onClick={() => show('asking')}>Delete now</Button>
        ) : (
          <>
            <Button type="button" variant="danger" disabled={busy} onClick={remove}>Yes, delete it</Button>
            <Button type="button" className={OUTLINE} disabled={busy} onClick={() => show('idle')}>Keep it</Button>
          </>
        )}
      </div>
    </footer>
  )
}

/** In place of the whole page, so that nothing of the document stays on the screen. */
export function Deleted({ state }: { state: Deletion['state'] }) {
  const words = useRef<HTMLParagraphElement>(null)
  useEffect(() => words.current?.focus(), [])
  return (
    <Opening page="Deleted" waiting="" problem="">
      <p ref={words} tabIndex={-1} className="outline-none">
        {state === 'gone'
          ? 'Deleted. Your document and any text taken from it are gone from this app.'
          : 'Nobody can open this document any more. A part of it could not be deleted yet, and the app keeps trying.'}
      </p>
      <Button asChild className="mt-5"><HomeLink>Check another document</HomeLink></Button>
    </Opening>
  )
}
