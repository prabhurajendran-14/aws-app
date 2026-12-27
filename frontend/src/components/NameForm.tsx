import type { FormEvent } from 'react'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

/** Asks for the reviewer's name, for someone who opened a link and has not given one yet. */
export function NameForm({ onName }: { onName: (name: string) => void }) {
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onName(new FormData(event.currentTarget).get('reviewer') as string)
  }
  return (
    <form onSubmit={save} className="flex flex-col gap-2">
      <Label htmlFor="reviewer">Your name</Label>
      <Input
        id="reviewer" name="reviewer" aria-describedby="reviewer-hint" autoComplete="off" required maxLength={100}
        pattern=".*\S.*" title="Enter your name."
      />
      <p id="reviewer-hint" className="text-sm text-ink-soft">Saved with every change you approve.</p>
      <Button type="submit">Save name</Button>
    </form>
  )
}
