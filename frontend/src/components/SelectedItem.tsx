import type { FormEvent, ReactNode, Ref } from 'react'
import { fontName, fontStyle } from '../lib/fonts'
import type { Action, CheckState, Decision, FontLook, ReviewFinding } from '../types/api'
import { ChangeText } from './ChangeText'
import { Message } from './Message'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'
import { VisibleSpaces } from './VisibleSpaces'

const BUTTONS: { action: Action; name: string; main?: boolean }[] = [
  { action: 'accept', name: 'Accept', main: true },
  { action: 'reject', name: 'Reject' },
  { action: 'correct_in_word', name: 'Correct in Word', main: true },
  { action: 'not_a_problem', name: 'Not a problem' },
]

function result({ action, text }: Decision): string {
  switch (action) {
    case 'accept': return 'Accepted'
    case 'reject': return 'Rejected'
    case 'correct_in_word': return 'To correct in Word'
    case 'not_a_problem': return 'Not a problem'
    case 'replace': return `Changed to “${text}”`
  }
}

function Version({ name, text }: { name: string; text: string }) {
  return (
    <div className="flex gap-3">
      <dt className="w-13 flex-none text-[15px]/7 font-semibold">{name}</dt>
      <dd className="min-w-0 font-document text-lg/7 wrap-anywhere"><VisibleSpaces text={text} /></dd>
    </div>
  )
}

const FEW = 5

/** A few words of the text in the font, with its name and size. */
function Sample({ name, words, look }: { name: string; words: string; look: FontLook }) {
  const all = words.split(' ')
  return (
    <div className="flex gap-3">
      <dt className="w-13 flex-none text-[15px]/7 font-semibold">{name}</dt>
      <dd className="min-w-0 wrap-anywhere">
        <span className="block leading-7" style={fontStyle(look)}>
          {all.slice(0, FEW).join(' ')}{all.length > FEW && '…'}
        </span>
        <span className="text-sm text-ink-soft">{fontName(look)}</span>
      </dd>
    </div>
  )
}

function NameForm({ onName }: { onName: (name: string) => void }) {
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

type Props = {
  finding: ReviewFinding
  check: CheckState | undefined
  others: number // paragraphs with the same wrong font
  reviewer: string
  saving: boolean
  problem: string
  titleRef: Ref<HTMLHeadingElement>
  onAct: (action: Action, text?: string) => void
  onPreview: (text: string) => Promise<string>
  onName: (name: string) => void
  onMove: (steps: 1 | -1) => void
}

/** What was found, and the actions that the API offers for it. */
export function SelectedItem(props: Props) {
  const { finding, check, others, reviewer, saving, problem, titleRef, onAct, onPreview, onName, onMove } = props
  const { actions, after, decision, kind, quote } = finding

  let choices: ReactNode
  if (!reviewer) {
    choices = <NameForm onName={onName} />
  } else if (decision) {
    choices = (
      <div className="flex items-center justify-between gap-2 rounded-md bg-panel-light py-2 pr-1 pl-3.5">
        <p className="min-w-0 wrap-anywhere">
          <span className="font-semibold">{result(decision)}</span>
          <span className="text-[15px] text-ink-soft"> by {decision.reviewer}</span>
        </p>
        {actions.includes('undo') && (
          <button
            type="button" disabled={saving} onClick={() => onAct('undo')}
            className="min-h-11 cursor-pointer px-3 font-semibold text-primary underline hover:text-primary-hover disabled:opacity-60"
          >
            Undo
          </button>
        )}
      </div>
    )
  } else {
    const canType = actions.includes('replace')
    choices = (
      <>
        {canType && (
          <ChangeText
            key={finding.id} words={quote} saving={saving} onPreview={onPreview}
            onConfirm={(text) => onAct('replace', text)}
          />
        )}
        <div className="flex flex-wrap gap-2.5">
          {BUTTONS.filter(({ action }) => actions.includes(action)).map(({ action, name, main }) => (
            <Button
              key={action} type="button" variant={main && !canType ? 'default' : 'outline'} className="flex-auto"
              disabled={saving} onClick={() => onAct(action)}
            >
              {name}
            </Button>
        ))}
        </div>
      </>
    )
  }

  return (
    <section aria-label="Selected item" aria-live="polite" className="flex flex-col gap-3.5">
      <p className={`text-[15px] font-semibold ${kind === 'fix' ? 'text-primary' : 'text-flag'}`}>
        {kind === 'fix' ? 'We can fix this' : 'You decide'}
      </p>
      <h2 ref={titleRef} tabIndex={-1} className="text-2xl/tight font-semibold outline-none">{check?.name}</h2>
      <p>{finding.issue}</p>
      <p>{finding.suggested_fix}</p>
      {after !== null && after !== quote && (
        <dl className="flex flex-col gap-1">
          <Version name="Before" text={quote} />
          <Version name="After" text={after} />
        </dl>
      )}
      {finding.font_before && finding.font_after && (
        <dl className="flex flex-col gap-2">
          <Sample name="Before" words={quote} look={finding.font_before} />
          <Sample name="After" words={quote} look={finding.font_after} />
        </dl>
      )}
      {others > 0 && (
        <p>{others === 1 ? '1 other paragraph has' : `${others} other paragraphs have`} the same problem.</p>
      )}
      {!finding.exact && <p>The exact words were not found, so the whole paragraph is highlighted.</p>}
      {finding.reason && <p>{finding.reason}</p>}
      {finding.conflicts_with.length > 0 && (
        <p>You accepted another change to the same text. Undo that one first to accept this.</p>
      )}
      {check?.by_ai && (
        <p>Found by AI, so please check it.{finding.uncertain && ' The AI was not sure.'}</p>
      )}
      {problem && <Message>{problem}</Message>}
      {choices}
      <div className="flex gap-2.5">
        <Button type="button" variant="outline" className="flex-1" onClick={() => onMove(-1)}>Previous</Button>
        <Button type="button" variant="outline" className="flex-1" onClick={() => onMove(1)}>Next</Button>
      </div>
    </section>
  )
}
