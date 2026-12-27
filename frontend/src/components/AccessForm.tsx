import { useEffect, useState, type FormEvent, type RefObject } from 'react'
import { useAccessCode } from '../lib/useAccessCode'
import { Opening } from './Opening'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

export function AccessCodeField({ field, problem }: { field: RefObject<HTMLInputElement | null>; problem: string }) {
  useEffect(() => { if (problem) field.current?.focus() }, [field, problem])
  return (
    <div className="flex max-w-[520px] flex-col gap-2">
      <Label htmlFor="access-code">Access code</Label>
      <Input
        ref={field} id="access-code" type="password" autoComplete="off" required pattern=".*\S.*"
        title="Enter the access code." aria-invalid={problem !== ''}
        aria-describedby={problem ? 'access-code-problem access-code-hint' : 'access-code-hint'}
      />
      <p id="access-code-hint" className="text-sm text-ink-soft">The code you were given</p>
      {problem && (
        <p id="access-code-problem" role="alert" className="rounded-md bg-flag-pale px-4 py-3">{problem}</p>
      )}
    </div>
  )
}

/** In place of any page that the server refuses without the code. The address stays, so the page opens after it. */
export function AccessForm({ onEntered }: { onEntered: () => void }) {
  const { field, problem, send } = useAccessCode(onEntered)
  const [sending, setSending] = useState(false)
  useEffect(() => field.current?.focus(), [field])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    setSending(true)
    if (!await send()) setSending(false)
  }

  return (
    <Opening page="Access code" waiting="" problem="">
      <form onSubmit={submit} className="flex flex-col items-start gap-5 [&>div]:w-full">
        <p>This page needs the access code. You stay in for 12 hours after you enter it.</p>
        <AccessCodeField field={field} problem={problem} />
        <Button type="submit" disabled={sending}>Continue</Button>
      </form>
    </Opening>
  )
}
