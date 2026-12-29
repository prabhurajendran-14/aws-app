import { useEffect, useRef, useState, type FormEvent, type ReactNode, type RefObject } from 'react'
import { useAccessCode } from '../lib/useAccessCode'
import { Opening } from './Opening'
import { TourButton } from './TourButton'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

type CodeProps = {
  code: { field: RefObject<HTMLInputElement | null>; send: () => Promise<boolean> }
  problem: string
  hint: ReactNode
}

/** The field for the access code with its button. */
export function AccessCode({ code: { field, send }, problem, hint }: CodeProps) {
  const [sending, setSending] = useState(false)
  useEffect(() => { if (problem) field.current?.focus() }, [field, problem])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    setSending(true)
    if (!await send()) setSending(false)
  }

  return (
    <form
      onSubmit={submit} noValidate aria-label="Access code"
      className="card flex flex-wrap items-center gap-x-5 gap-y-3 border-l-[5px] border-primary/40 border-l-primary bg-panel px-4.5 py-3.5"
    >
      <div className="flex min-w-0 flex-[1_1_260px] flex-col gap-0.5">
        <Label htmlFor="access-code" className="text-lg font-bold text-primary-hover">Enter your access code</Label>
        <p id="access-code-hint" className="text-[15px]">{hint}</p>
      </div>
      <div className="flex min-w-0 flex-[1_1_250px] gap-2">
        <Input
          ref={field} id="access-code" type="password" autoComplete="off" required placeholder="Access code"
          aria-invalid={problem !== ''} aria-describedby={problem ? 'access-code-problem access-code-hint' : 'access-code-hint'}
        />
        <Button type="submit" disabled={sending}>Continue</Button>
      </div>
      {problem && (
        <p id="access-code-problem" role="alert" className="w-full rounded-lg bg-stop-pale px-3 py-2 font-medium">{problem}</p>
      )}
    </form>
  )
}

type FormProps = {
  over: string // why the tour does not open this document any more, or ''
  onEntered: () => void
  onTour: (runId: string) => void
}

/** In place of any page that the server does not open. The address stays, so the page opens after the code. */
export function AccessForm({ over, onEntered, onTour }: FormProps) {
  const code = useAccessCode(onEntered)
  const { field } = code
  const why = useRef<HTMLParagraphElement>(null)
  useEffect(() => (over ? why : field).current?.focus(), [field, over])
  const tour = <TourButton onStart={onTour} />
  return (
    <Opening page={over ? 'Guided tour' : 'Access code'} waiting="" problem="">
      <div className="flex flex-col gap-5">
        {over && <p ref={why} tabIndex={-1} className="text-lg font-semibold outline-none">{over}</p>}
        {over && tour}
        <AccessCode
          code={code} problem={code.problem}
          hint={over ? 'With the code you can go on where you were. You stay in for 12 hours after you enter it.'
            : 'This page needs the access code. You stay in for 12 hours after you enter it.'}
        />
        {!over && tour}
      </div>
    </Opening>
  )
}
