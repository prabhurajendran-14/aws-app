import { useRef, useState, type ReactNode, type Ref } from 'react'
import { flushSync } from 'react-dom'
import { decisionText, fewWords } from '../lib/findings'
import { fontName, fontStyle } from '../lib/fonts'
import type { Action, CheckState, FontLook, ReviewFinding } from '../types/api'
import { ChangeText } from './ChangeText'
import { Message } from './Message'
import { NameForm } from './NameForm'
import { Pill } from './Pill'
import { Button } from './ui/button'
import { VisibleSpaces } from './VisibleSpaces'

const BUTTONS: { action: Action; name: string; main?: boolean }[] = [
  { action: 'accept', name: 'Apply fix', main: true },
  { action: 'reject', name: 'Keep original' },
  { action: 'correct_in_word', name: 'Correct in Word', main: true },
  { action: 'not_a_problem', name: 'Keep as written' },
]

function Row({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-bold">{name}</dt>
      <dd className="wrap-anywhere">{children}</dd>
    </div>
  )
}

/** A few words of the text in the font, with its name and size. */
function InFont({ words, look }: { words: string; look: FontLook }) {
  return (
    <>
      <span className="block leading-7" style={fontStyle(look)}>{fewWords(words)}</span>
      <span className="text-sm text-ink-soft">{fontName(look)}</span>
    </>
  )
}

/** The words in the document, and how they will be when the app can say that. */
function Evidence({ finding: { quote, after, font_before, font_after, kind } }: { finding: ReviewFinding }) {
  // Dots between ordinary words only distract. They are for a fix, which is often about the spaces themselves.
  const words = (text: string) => (
    <span className="font-document text-lg/7">{kind === 'fix' ? <VisibleSpaces text={text} /> : text}</span>
  )
  if (!quote) return null
  return (
    <dl className={`flex flex-col gap-1.5 rounded-lg border-l-4 bg-desk px-3.5 py-2.5 ${kind === 'fix' ? 'border-primary' : 'border-flag'}`}>
      <Row name="Found in the document">{font_before ? <InFont words={quote} look={font_before} /> : words(quote)}</Row>
      {font_after ? <Row name="After the fix"><InFont words={quote} look={font_after} /></Row>
        : after !== null && after !== quote && <Row name="After the fix">{words(after)}</Row>}
    </dl>
  )
}

type Props = {
  finding: ReviewFinding
  check: CheckState
  number: number // in this check, from 1
  count: number
  place: string // the heading it is under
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
export function FindingPanel(props: Props) {
  const { finding, check, number, count, place, others, reviewer, saving, problem, titleRef } = props
  const { onAct, onPreview, onName, onMove } = props
  const { actions, decision, kind, quote } = finding
  const [typing, setTyping] = useState<number>() // the finding whose wording is being changed
  const change = useRef<HTMLButtonElement>(null)

  function cancel() {
    flushSync(() => setTyping(undefined))
    change.current?.focus()
  }

  let choices: ReactNode
  if (!reviewer) {
    choices = <NameForm onName={onName} />
  } else if (decision) {
    choices = (
      <div className="flex items-center justify-between gap-2 rounded-lg bg-panel py-1.5 pr-1 pl-3.5">
        <p className="min-w-0 wrap-anywhere">
          <span className="font-bold">{decisionText(decision)}</span>
          <span className="text-[15px] text-ink-soft"> by {decision.reviewer}</span>
        </p>
        {actions.includes('undo') && (
          <Button type="button" variant="quiet" disabled={saving} onClick={() => onAct('undo')}>Undo</Button>
        )}
      </div>
    )
  } else if (typing === finding.id && actions.includes('replace')) {
    choices = (
      <ChangeText
        key={finding.id} words={quote} saving={saving} onPreview={onPreview}
        onConfirm={(text) => onAct('replace', text)} onCancel={cancel}
      />
    )
  } else {
    const canType = actions.includes('replace')
    choices = (
      <div className="flex flex-wrap gap-2.5">
        {canType && (
          <Button ref={change} type="button" className="flex-auto" disabled={saving} onClick={() => setTyping(finding.id)}>
            Change the wording
          </Button>
        )}
        {BUTTONS.filter(({ action }) => actions.includes(action)).map(({ action, name, main }) => (
          <Button
            key={action} type="button" variant={main && !canType ? 'default' : 'outline'} className="flex-auto"
            disabled={saving} onClick={() => onAct(action)}
          >
            {name}
          </Button>
        ))}
      </div>
    )
  }

  return (
    <section aria-label="Selected finding" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Pill look={kind}>{kind === 'fix' ? 'The app can fix this' : 'Needs your decision'}</Pill>
        <p className="text-sm text-ink-soft">Finding {number} of {count}</p>
      </div>
      <div aria-live="polite" className="flex flex-col gap-3">
        <div>
          <h3 ref={titleRef} tabIndex={-1} className="text-lg/snug font-bold wrap-anywhere outline-none">
            {finding.issue}
          </h3>
          <p className="mt-1 text-sm wrap-anywhere text-ink-soft">{place}</p>
        </div>
        <Evidence finding={finding} />
        <div>
          <p className="text-sm font-bold">{check.by_ai ? 'What the AI advises' : kind === 'fix' ? 'What changes' : 'What to do'}</p>
          <p className="wrap-anywhere">{finding.suggested_fix}</p>
        </div>
        {others > 0 && (
          <p>{others === 1 ? '1 other paragraph has' : `${others} other paragraphs have`} the same problem.</p>
        )}
        {!finding.exact && <p>The exact words were not found, so the whole paragraph is marked.</p>}
        {finding.reason && <p>{finding.reason}</p>}
        {finding.conflicts_with.length > 0 && (
          <p>You approved another change to the same text. Undo that one first to apply this.</p>
        )}
        {check.by_ai && (
          <p className="text-[15px] text-ink-soft">Found by AI, so please check it.{finding.uncertain && ' The AI was not sure.'}</p>
        )}
      </div>
      {problem && <Message>{problem}</Message>}
      <div data-tour="buttons" className="flex flex-col gap-3">
        <div data-tour={kind === 'flag' ? 'red-buttons' : undefined}>{choices}</div>
        {count > 1 && (
          <div className="flex justify-between gap-2.5 border-t border-divider pt-2">
            <Button type="button" variant="quiet" className="px-1" onClick={() => onMove(-1)}>Previous</Button>
            <Button type="button" variant="quiet" className="px-1" onClick={() => onMove(1)}>Next</Button>
          </div>
        )}
      </div>
    </section>
  )
}
