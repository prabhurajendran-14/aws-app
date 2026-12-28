import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react'
import type { ApiError } from '../api/client'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'
import { VisibleSpaces } from './VisibleSpaces'

type Props = {
  words: string // in the document now
  font: CSSProperties // of these words
  saving: boolean
  onPreview: (text: string) => Promise<string>
  onConfirm: (text: string) => void
  onCancel: () => void
  onInWord?: () => void // only where the API offers it
}

/** Type other words. The API sets the spaces, so its final text is shown before anything is saved. */
export function ReplaceWording({ words, font, saving, onPreview, onConfirm, onCancel, onInWord }: Props) {
  const field = useRef<HTMLInputElement>(null)
  useEffect(() => field.current?.focus(), []) // the button that opened this is gone
  const [text, setText] = useState(words)
  const [final, setFinal] = useState<string>()
  const [problem, setProblem] = useState('')
  const latest = useRef(words)

  function type(typed: string) {
    latest.current = typed
    setText(typed)
    setFinal(undefined)
    setProblem('')
  }

  async function preview(event: FormEvent) {
    event.preventDefault()
    setProblem('')
    try {
      const answer = await onPreview(text)
      if (latest.current === text) setFinal(answer) // or it is about text that has changed since
    } catch (error) {
      if (latest.current === text) setProblem((error as ApiError).message)
    }
  }

  return (
    <form onSubmit={preview} className="flex flex-col gap-2.5">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="change">New wording</Label>
        <Input
          ref={field} id="change" value={text} autoComplete="off" className="font-document text-lg" style={font}
          aria-invalid={problem !== ''} aria-describedby="change-problem"
          onChange={(event) => type(event.target.value)}
        />
        <div id="change-problem">
          {problem && <p role="alert" className="rounded-md bg-stop-pale px-3 py-2">{problem}</p>}
        </div>
        {onInWord && (
          <Button type="button" variant="quiet" className="self-start px-0 text-sm" disabled={saving} onClick={onInWord}>
            I will correct it in Word instead
          </Button>
        )}
      </div>
      <div className="flex flex-wrap gap-2.5">
        <Button type="submit" variant={final === undefined ? 'default' : 'outline'} disabled={saving}>Show the final text</Button>
        <Button type="button" variant="outline" disabled={saving} onClick={onCancel}>Cancel</Button>
      </div>
      {final !== undefined && (
        <div className="flex flex-col gap-2.5 rounded-lg bg-typed p-3.5">
          <p className="wrap-anywhere">
            The document will say: <span className="font-document text-lg" style={font}><VisibleSpaces text={final} /></span>
          </p>
          <Button type="button" disabled={saving} onClick={() => onConfirm(text)}>Save this wording</Button>
        </div>
      )}
    </form>
  )
}
