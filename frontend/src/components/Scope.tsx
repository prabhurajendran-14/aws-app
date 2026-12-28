import { useEffect, useState } from 'react'
import { getHelp, type ApiError } from '../api/client'
import { HELP_ADDRESS } from '../lib/address'
import type { Help } from '../types/api'
import { Dialog } from './Dialog'
import { Button } from './ui/button'

/** The first known limits say what is not checked. A test of the backend keeps them first. */
const NOT_CHECKED = 4

function Part({ title, rows }: { title: string; rows: { name: string; text: string }[] }) {
  return (
    <section aria-label={title}>
      <h3 className="font-bold">{title}</h3>
      <dl className="mt-1.5 divide-y divide-divider border-t border-divider">
        {rows.map(({ name, text }) => (
          <div key={name} className="py-2">
            <dt className="font-semibold">{name}</dt>
            <dd className="text-[15px] text-ink-soft">{text}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** What the app checks and what it does not, in the words of the Help page. */
export function Scope() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button type="button" variant="quiet" className="px-2 text-white no-underline hover:text-white hover:underline" aria-haspopup="dialog" onClick={() => setOpen(true)}>Scope</Button>
      {open && <ScopeDialog onClose={() => setOpen(false)} />}
    </>
  )
}

function ScopeDialog({ onClose }: { onClose: () => void }) {
  const [help, setHelp] = useState<Help>()
  const [problem, setProblem] = useState('')
  useEffect(() => {
    let left = false
    getHelp().then(
      (answer) => { if (!left) setHelp(answer) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [])
  const checks = (byAi: boolean) => (help?.checks ?? []).filter((check) => check.by_ai === byAi)
    .map(({ name, finds }) => ({ name, text: finds }))
  return (
    <Dialog title="What the app checks" wide onClose={onClose}>
      {help ? (
        <>
          <Part title="Rule checks" rows={checks(false)} />
          <Part title="AI checks" rows={checks(true)} />
          <Part
            title="What it does not check"
            rows={help.known_limits.slice(0, NOT_CHECKED).map(({ title, text }) => ({ name: title, text }))}
          />
          <p>
            <a href={HELP_ADDRESS} target="_blank" className="font-semibold text-primary underline hover:text-primary-hover">
              Help has examples and all known limits<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </p>
        </>
      ) : <p role="status">{problem || 'Loading…'}</p>}
      <div><Button type="button" onClick={onClose}>Close</Button></div>
    </Dialog>
  )
}
