import { useEffect, useRef, useState } from 'react'
import { deleteDocument, type ApiError } from '../api/client'
import type { Deletion } from '../types/api'
import { Dialog } from './Dialog'
import { HomeLink } from './HomeLink'
import { Message } from './Message'
import { Opening } from './Opening'
import { Button } from './ui/button'

/** Deletes the document now. It asks first. */
export function DeleteDocument({ runId, onDeleted }: { runId: string; onDeleted: (state: Deletion['state']) => void }) {
  const [step, setStep] = useState<'idle' | 'asking' | 'deleting'>('idle')
  const [problem, setProblem] = useState('')
  const busy = step === 'deleting'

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

  function close() {
    setStep('idle')
    setProblem('')
  }

  return (
    <>
      <Button type="button" variant="remove" onClick={() => setStep('asking')}>Delete document</Button>
      {step !== 'idle' && (
        <Dialog title="Delete this document?" busy={busy} onClose={close}>
          <p>
            This deletes the document and all its results from the app. You will not be able to undo decisions or
            download it again.
          </p>
          {problem && <Message>{problem}</Message>}
          <div className="flex flex-wrap items-center gap-2.5">
            <Button type="button" variant="danger" disabled={busy} onClick={remove}>Yes, delete it</Button>
            <Button type="button" variant="outline" disabled={busy} onClick={close}>Keep it</Button>
            <p role="status">{busy && 'Deleting…'}</p>
          </div>
        </Dialog>
      )}
    </>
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
