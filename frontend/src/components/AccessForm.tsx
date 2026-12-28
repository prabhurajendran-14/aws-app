import { useEffect, useState, type FormEvent, type ReactNode, type RefObject } from 'react'
import { useAccessCode } from '../lib/useAccessCode'
import { Opening } from './Opening'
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

/** In place of any page that the server refuses without the code. The address stays, so the page opens after it. */
export function AccessForm({ onEntered }: { onEntered: () => void }) {
  const code = useAccessCode(onEntered)
  const { field } = code
  useEffect(() => field.current?.focus(), [field])
  return (
    <Opening page="Access code" waiting="" problem="">
      <AccessCode
        code={code} problem={code.problem}
        hint="This page needs the access code. You stay in for 12 hours after you enter it."
      />
    </Opening>
  )
}
