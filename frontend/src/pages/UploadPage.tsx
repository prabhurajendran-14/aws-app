import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { checkAccess, checkDocument, isCodeNeeded, type ApiError } from '../api/client'
import { AccessCode } from '../components/AccessForm'
import { AppHeader } from '../components/AppHeader'
import { Message } from '../components/Message'
import { Scope } from '../components/Scope'
import { TourButton } from '../components/TourButton'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'
import { Select } from '../components/ui/select'
import { reviewAddress } from '../lib/address'
import { FONTS } from '../lib/choices'
import { rememberReviewer, reviewerName } from '../lib/reviewer'
import { SAMPLE_CHOSEN, type Chosen } from '../lib/tour'
import { useAccessCode } from '../lib/useAccessCode'
import type { DocumentType, FontChoice } from '../types/api'

const TYPES: Record<DocumentType, string> = {
  us: 'US · two spaces after a sentence',
  european: 'European, financial or marketing · one space',
}
const STEPS = [
  { name: 'Check', text: 'Check font, spacing, defined terms and cross-references.' },
  { name: 'Review', text: 'See each finding in context and approve the changes you want.' },
  { name: 'Export', text: 'Download the corrected Word file and view the report.' },
]

/** What the check needs, in the order of the page. name: of the field, for going there. */
const NEEDED = {
  reviewer: { what: 'your name', say: 'Enter your name.' },
  document_type: { what: 'a document type', say: 'Choose a document type.' },
  font: { what: 'a font', say: 'Choose a font.' },
  file: { what: 'a Word document', say: 'Choose a Word document.' },
}
type Needed = keyof typeof NEEDED

type FieldProps = {
  name: Needed
  label: string
  asked: Needed | undefined // the field that was still empty when the button was pressed
  hint?: ReactNode
  children: (about: { id: string; name: string; 'aria-invalid': boolean; 'aria-describedby': string }) => ReactNode
}

function Field({ name, label, asked, hint, children }: FieldProps) {
  const isAsked = asked === name
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <Label htmlFor={name}>{label}</Label>
      {children({ id: name, name, 'aria-invalid': isAsked, 'aria-describedby': `${name}-hint` })}
      <div id={`${name}-hint`} className="text-sm text-ink-soft">
        {isAsked && <p role="alert" className="font-semibold text-stop">{NEEDED[name].say}</p>}
        {hint && <p>{hint}</p>}
      </div>
    </div>
  )
}

type Props = {
  chosen: Chosen
  onChoose: (chosen: Chosen) => void
  touring: boolean // the tour is at this page
  finished: boolean // the tour, just now
  cameHome: boolean // with Home, just now
  codeNeeded: string | undefined // the access code: undefined when it is not needed, or why it is, which can be ''
  onEntered: () => void // the code was right
  onTour: (runId: string) => void
}

export function UploadPage({ chosen, onChoose, touring, finished, cameHome, codeNeeded, onEntered, onTour }: Props) {
  const title = useRef<HTMLHeadingElement>(null)
  const arrived = finished || cameHome
  useEffect(() => { if (arrived) title.current?.focus() }, [arrived])
  useEffect(() => { void checkAccess() }, [])
  const [entered, setEntered] = useState(false) // just now, on this page
  const code = useAccessCode(() => {
    setEntered(true)
    onEntered()
  })
  const codeFirst = async () => codeNeeded === undefined || code.send()
  // The tour needs no code. Somebody who has typed one gets in with it, and then has no limits.
  const typedCodeFirst = async () => !code.field.current?.value.trim() || code.send()

  // All of this stays while the code is entered, because the page around it stays.
  const [name, setName] = useState(reviewerName)
  const [file, setFile] = useState<File>()
  const [asked, setAsked] = useState<Needed>()
  const [busy, setBusy] = useState<'code' | 'uploading'>()
  const [problem, setProblem] = useState('')
  // The tour shows the choices of its sample. What the user tries then is gone when it ends.
  const [tried, setTried] = useState<Chosen>()
  if (!touring && tried) setTried(undefined)
  const shown = touring ? { ...SAMPLE_CHOSEN, ...tried } : chosen
  const choose = (choice: Chosen) => (touring ? setTried({ ...tried, ...choice }) : onChoose({ ...chosen, ...choice }))

  const there = { reviewer: name.trim(), document_type: shown.documentType, font: shown.font, file }
  const missing = (Object.keys(NEEDED) as Needed[]).filter((one) => !there[one])
  if (asked && !missing.includes(asked)) setAsked(undefined)
  const isReady = codeNeeded === undefined && !missing.length

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    setProblem('')
    setBusy('code')
    const isIn = await codeFirst()
    setBusy(undefined)
    if (!isIn) return
    if (missing.length || !file || !shown.documentType || !shown.font) {
      setAsked(missing[0])
      ;(form.elements.namedItem(missing[0]) as HTMLElement).focus()
      return
    }
    rememberReviewer(name)
    setBusy('uploading')
    try {
      const runId = await checkDocument(file, shown.documentType, shown.font)
      onChoose({}) // the next document starts without a choice
      if (form.isConnected) window.location.hash = reviewAddress(runId) // unless the person has left this page
    } catch (error) {
      if (!isCodeNeeded(error)) setProblem((error as ApiError).message) // the field for the code says it
      setBusy(undefined)
    }
  }

  const still = [...(codeNeeded === undefined ? [] : ['the access code']), ...missing.map((one) => NEEDED[one].what)]
  const state = busy === 'uploading' ? 'Uploading your document… Keep this page open.'
    : isReady ? 'Ready to check.' : `Still needed: ${still.join(', ')}.`

  return (
    <div className="min-h-screen">
      <title>Check a Word document - AI Document QA</title>
      <AppHeader home={touring}><Scope /></AppHeader>
      <main className="mx-auto flex max-w-[1320px] flex-col gap-5 p-[clamp(12px,2.5vw,26px)]">
        {codeNeeded !== undefined && (
          <AccessCode
            code={code} problem={code.problem || codeNeeded}
            hint="Enter the code you were given to check your own document. The tour needs no code."
          />
        )}
        <p role="status" className="sr-only">{entered && codeNeeded === undefined && 'The access code is right.'}</p>
        {finished && (
          <p id="tour-finished" className="card bg-panel px-4 py-3 font-semibold">
            Tour finished. Now try your own document.
          </p>
        )}
        <div className="night grid items-center gap-[clamp(20px,4vw,52px)] rounded-2xl p-[clamp(18px,3.2vw,44px)] min-[900px]:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
          <div>
            <div data-tour="purpose">
              <h1
                ref={title} tabIndex={-1} aria-describedby={finished ? 'tour-finished' : undefined}
                className="max-w-[12ch] text-[clamp(34px,4.6vw,58px)]/[1.05] font-bold tracking-[-0.04em] text-balance outline-none"
              >
                Check a Word document
              </h1>
              <p className="mt-4 max-w-[40ch] text-[17px]/normal text-night-soft">
                Catch formatting and consistency issues before you send a document. You decide which changes make it
                into the Word file.
              </p>
            </div>
            <ol aria-label="How it works" className="mt-6 max-w-[460px] divide-y divide-white/20 border-y border-white/25">
              {STEPS.map(({ name: step, text }) => (
                <li key={step} className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-2.5 py-2.5 text-[15px]">
                  <strong className="font-bold text-night-mint">{step}</strong>
                  <span className="text-night-soft">{text}</span>
                </li>
              ))}
            </ol>
            <div className="mt-4"><TourButton onStart={onTour} first={typedCodeFirst} onDark /></div>
          </div>

          <section aria-labelledby="upload-title" className="card p-[clamp(16px,2.4vw,28px)] shadow-xl">
            <h2 id="upload-title" className="text-2xl/tight font-bold tracking-tight">Upload your document</h2>
            <p className="mt-0.5 text-[15px] text-ink-soft">Your original file stays unchanged.</p>
            <form onSubmit={send} noValidate className="mt-4 flex flex-col gap-3.5">
              <Field name="reviewer" label="Your name" asked={asked} hint="Saved with every change you approve.">
                {(about) => (
                  <Input
                    {...about} value={name} onChange={({ target }) => setName(target.value)}
                    onBlur={() => { if (name.trim()) rememberReviewer(name) }}
                    placeholder="Enter your name" autoComplete="off" required maxLength={100}
                  />
                )}
              </Field>
              <div data-tour="choices" className="grid gap-3.5 min-[480px]:grid-cols-2">
                <Field name="document_type" label="Document type" asked={asked}>
                  {(about) => (
                    <Select
                      {...about} required value={shown.documentType ?? ''}
                      onChange={({ target }) => choose({ documentType: target.value as DocumentType })}
                    >
                      <option value="" disabled>Choose a document type</option>
                      {Object.entries(TYPES).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                    </Select>
                  )}
                </Field>
                <Field name="font" label="Body font" asked={asked}>
                  {(about) => (
                    <Select
                      {...about} required value={shown.font ?? ''}
                      onChange={({ target }) => choose({ font: target.value as FontChoice })}
                    >
                      <option value="" disabled>Choose a font</option>
                      {Object.entries(FONTS).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                    </Select>
                  )}
                </Field>
              </div>
              <div data-tour="file">
                {/* The box is the input itself, so a file dropped anywhere in it is taken by the browser. */}
                <Field name="file" label="Word document" asked={asked} hint=".docx only, up to 10 MB. You can also drop the file here.">
                  {(about) => (
                    <input
                      {...about} type="file" accept=".docx" required onChange={({ target }) => setFile(target.files?.[0])}
                      className="w-full cursor-pointer rounded-lg border-[1.5px] border-dashed border-edge bg-desk px-3 py-3 text-base wrap-anywhere file:mr-3 file:min-h-9 file:cursor-pointer file:rounded-md file:border-0 file:bg-panel file:px-3 file:font-semibold file:text-primary-hover"
                    />
                  )}
                </Field>
              </div>
              {problem && <Message>{problem}</Message>}
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                <Button type="submit" size="lg" variant={isReady ? 'default' : 'pale'} disabled={busy !== undefined} aria-describedby="check-state">
                  Check document <span aria-hidden="true">→</span>
                </Button>
                <p id="check-state" role="status" className="min-w-0 flex-[1_1_190px] text-sm text-ink-soft">{state}</p>
              </div>
            </form>
            <p className="mt-4 border-t border-divider pt-3 text-sm text-ink-soft">
              This is a proof of concept, so please use only made-up documents. Documents are deleted after about
              24 hours, or when you choose Delete document. Text is sent to Anthropic for the AI checks and is subject
              to its retention policy.
            </p>
          </section>
        </div>
      </main>
    </div>
  )
}
