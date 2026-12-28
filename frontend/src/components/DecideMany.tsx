import { useState, type ReactNode } from 'react'
import type { ApiError } from '../api/client'
import { decidedIn, rulesToApply } from '../lib/findings'
import { plural } from '../lib/result'
import type { CheckState, ReviewFinding } from '../types/api'
import { Dialog } from './Dialog'
import { Message } from './Message'
import { NameForm } from './NameForm'
import { Button } from './ui/button'

export type Many = {
  checks: CheckState[]
  findings: ReviewFinding[] // of the whole document
  reviewer: string
  saving: boolean
  onName: (name: string) => void
  onSend: (action: 'accept' | 'undo', ids: number[]) => Promise<ApiError | undefined> // undefined: it is saved
}

type FrameProps = {
  many: Many
  title: string
  words: string
  action: 'accept' | 'undo'
  chosen: ReviewFinding[]
  button: string
  onClose: () => void
  onClosed: () => void
  children?: ReactNode
}

/** One question about many findings. It sends only findings that offer the action. */
function Question({ many, title, words, action, chosen, button, onClose, onClosed, children }: FrameProps) {
  const { checks, findings, reviewer, saving, onName, onSend } = many
  const [error, setError] = useState<ApiError>()
  const about = checks.filter(({ skill }) =>
    findings.some((finding) => finding.skill === skill && error?.findingIds.includes(finding.id)))

  async function send() {
    setError(undefined)
    const refused = await onSend(action, chosen.map(({ id }) => id))
    if (refused) setError(refused)
    else onClose()
  }

  if (!reviewer) {
    return (
      <Dialog title="Your name first" onClose={onClose} onClosed={onClosed}><NameForm onName={onName} /></Dialog>
    )
  }
  return (
    <Dialog title={title} busy={saving} onClose={onClose} onClosed={onClosed}>
      {children}
      <p className="rounded-lg bg-desk px-3.5 py-2.5 text-[15px]">{words}</p>
      {error && (
        <Message>
          {error.message}
          {about.length > 0 && ` This is about: ${about.map((check) => check.name).join(', ')}. Nothing was saved.`}
        </Message>
      )}
      <div className="flex flex-wrap items-center gap-2.5">
        <Button type="button" disabled={saving || !chosen.length} onClick={send}>{button}</Button>
        <Button type="button" variant="outline" disabled={saving} onClick={onClose}>Cancel</Button>
        <p role="status" className="text-[15px]">{saving && 'Saving…'}</p>
      </div>
    </Dialog>
  )
}

const openWords = (count: number) => (count ? `${plural(count, 'finding')} will stay open.` : 'Nothing will stay open.')

type Closing = { onClose: () => void; onClosed: () => void }

/** All fixes of the rule checks, with a tick for each check. AI findings are decided one at a time. */
export function ApplyAll({ many, onClose, onClosed }: { many: Many } & Closing) {
  const [unticked, setUnticked] = useState<string[]>([])
  const fixes = rulesToApply(many)
  const chosen = fixes.filter(({ skill }) => !unticked.includes(skill))
  const open = many.findings.filter(({ decision }) => !decision).length - chosen.length
  const what = plural(chosen.length, 'rule fix', 'rule fixes')
  return (
    <Question
      many={many} title={`Apply ${what}?`} button={`Apply ${what}`} action="accept" chosen={chosen}
      words={`${openWords(open)} AI findings and everything in amber need your own decision.`}
      onClose={onClose} onClosed={onClosed}
    >
      <fieldset className="divide-y divide-divider border-y border-divider">
        <legend className="sr-only">Checks</legend>
        {many.checks.map(({ skill, name }) => {
          const count = fixes.filter((finding) => finding.skill === skill).length
          return count > 0 && (
            <label key={skill} className="flex min-h-11 cursor-pointer items-center gap-3">
              <input
                type="checkbox" checked={!unticked.includes(skill)} disabled={many.saving}
                className="size-5 flex-none accent-primary"
                onChange={({ target }) => setUnticked(target.checked
                  ? unticked.filter((other) => other !== skill) : [...unticked, skill])}
              />
              {name}: {plural(count, 'fix', 'fixes')}
            </label>
          )
        })}
      </fieldset>
    </Question>
  )
}

/** Takes back every decision of one check, or of the whole document. */
export function UndoAll({ many, check, onClose, onClosed }: { many: Many; check?: CheckState } & Closing) {
  const chosen = decidedIn(many.findings.filter(({ skill }) => !check || skill === check.skill))
  const what = plural(chosen.length, 'decision')
  return (
    <Question
      many={many} title={`Undo ${what}${check ? ` in ${check.name}` : ''}?`} button={`Undo ${what}`} action="undo"
      chosen={chosen}
      words={`${check ? 'These findings are' : 'Every finding in this document is'} open again, and the text is as it was. Words you typed are gone.`}
      onClose={onClose} onClosed={onClosed}
    />
  )
}
