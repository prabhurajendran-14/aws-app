import { useId, type FormEvent } from 'react'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

/** Asks for the reviewer's name, for someone who opened a link and has not given one yet. */
export function NameForm({ onName }: { onName: (name: string) => void }) {
  const id = useId() // it can be in a dialog and on the page below it
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onName(new FormData(event.currentTarget).get('reviewer') as string)
  }
  return (
    <form onSubmit={save} className="flex flex-col gap-2">
      <Label htmlFor={id}>Your name</Label>
      <Input
        id={id} name="reviewer" aria-describedby={`${id}-hint`} autoComplete="off" required maxLength={100}
        pattern=".*\S.*" title="Enter your name."
      />
      <p id={`${id}-hint`} className="text-sm text-ink-soft">Saved with every change you approve.</p>
      <Button type="submit">Save name</Button>
    </form>
  )
}
