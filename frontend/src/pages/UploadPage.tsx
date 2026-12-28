import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { checkAccess, checkDocument, isCodeNeeded, type ApiError } from '../api/client'
import { AccessCodeField } from '../components/AccessForm'
import { ExamplePage } from '../components/ExamplePage'
import { HelpLink } from '../components/HelpLink'
import { HomeButton } from '../components/HomeLink'
import { Message } from '../components/Message'
import { TourButton } from '../components/TourButton'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'
import { reviewAddress } from '../lib/address'
import { rememberReviewer, reviewerName } from '../lib/reviewer'
import { SAMPLE_CHOSEN, type Chosen } from '../lib/tour'
import { useAccessCode } from '../lib/useAccessCode'
import type { DocumentType, FontChoice } from '../types/api'

const TYPES: { value: DocumentType; name: string; rule: string }[] = [
  { value: 'us', name: 'US', rule: 'Two spaces after a sentence' },
  { value: 'european', name: 'European, financial or marketing', rule: 'One space after a sentence' },
]
// The example is shown at twice the size it has in Word.
const FONTS: { value: FontChoice; name: string; face: string; size: string }[] = [
  { value: 'arial_10', name: 'Arial 10', face: 'font-arial', size: 'text-[20px]' },
  { value: 'times_new_roman_12', name: 'Times 12', face: 'font-document', size: 'text-[24px]' },
  { value: 'calibri_11', name: 'Calibri 11', face: 'font-calibri', size: 'text-[22px]' },
]

function Choices({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="max-w-[520px] min-w-0">
      <legend className="mb-2 text-[15px] font-semibold">{legend}</legend>
      <div className="flex flex-wrap gap-2.5">{children}</div>
    </fieldset>
  )
}

type ChoiceProps = {
  name: string
  value: string
  chosen: string | undefined
  onChoose: () => void
  width: string
  children: ReactNode
}

function Choice({ name, value, chosen, onChoose, width, children }: ChoiceProps) {
  return (
    <label
      className={`flex min-h-12 cursor-pointer items-center gap-3 rounded-md border border-edge-light bg-white px-3.5 py-2.5 has-checked:border-primary has-checked:bg-panel ${width}`}
    >
      <input
        type="radio" name={name} value={value} checked={value === chosen} onChange={onChoose} required
        className="size-5 flex-none accent-primary"
      />
      {children}
    </label>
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
  const code = useAccessCode(onEntered)
  const codeFirst = async () => codeNeeded === undefined || code.send()
  const [uploading, setUploading] = useState(false)
  const [problem, setProblem] = useState('')
  // The tour shows the choices of its sample. What the user tries then is gone when it ends.
  const [tried, setTried] = useState<Chosen>()
  if (!touring && tried) setTried(undefined)
  const shown = touring ? { ...SAMPLE_CHOSEN, ...tried } : chosen
  const choose = (choice: Chosen) => (touring ? setTried({ ...tried, ...choice }) : onChoose({ ...chosen, ...choice }))
  const font = FONTS.find(({ value }) => value === shown.font)

  // The browser itself refuses to send the form while the name or a choice is missing, and says which one.
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const answers = new FormData(form)
    const file = (form.elements.namedItem('file') as HTMLInputElement).files?.[0]
    rememberReviewer(answers.get('reviewer') as string)
    if (!file) {
      setProblem('Choose a Word document to upload.')
      return
    }
    setProblem('')
    setUploading(true)
    try {
      if (!await codeFirst()) {
        setUploading(false)
        return
      }
      const runId = await checkDocument(
        file, answers.get('document_type') as DocumentType, answers.get('font') as FontChoice)
      onChoose({}) // the next document starts without a choice
      if (form.isConnected) window.location.hash = reviewAddress(runId) // unless the person has left this page
    } catch (error) {
      if (!isCodeNeeded(error)) setProblem((error as ApiError).message) // the field for the code says it
      setUploading(false)
    }
  }

  return (
    <div className="min-h-screen min-[1104px]:grid min-[1104px]:grid-cols-[664px_minmax(0,1fr)]">
      <title>Check a Word document - AI Document QA</title>
      <main className="flex min-w-0 flex-col gap-7 px-[clamp(20px,5vw,72px)] pt-10 pb-12">
        <div className="flex flex-wrap items-center justify-between gap-x-6">
          {touring ? <HomeButton /> : <p className="font-semibold">AI Document QA</p>}
          <HelpLink className="text-primary hover:text-primary-hover" />
        </div>
        <div data-tour="purpose" className="flex flex-col gap-2.5">
          <h1 ref={title} tabIndex={-1} aria-describedby={finished ? 'tour-finished' : undefined} className="text-[40px]/[1.1] font-semibold outline-none tracking-tight text-balance">Check a Word document</h1>
          <p className="max-w-[34em] text-[17px]/normal text-ink-soft">
            Choose how it should look, then review each suggestion. Your original file is never changed.
          </p>
        </div>

        {finished && (
          <p id="tour-finished" className="max-w-[520px] rounded-md bg-panel px-4 py-3 font-medium">
            Tour finished. Now try your own document.
          </p>
        )}
        <TourButton onStart={onTour} first={codeFirst} />

        <form onSubmit={send} className="flex flex-col gap-7">
          {codeNeeded !== undefined && <AccessCodeField field={code.field} problem={code.problem || codeNeeded} />}

          <div className="flex max-w-[520px] flex-col gap-2">
            <Label htmlFor="reviewer">Your name</Label>
            <Input
              id="reviewer" name="reviewer" defaultValue={reviewerName()} aria-describedby="reviewer-hint"
              onBlur={({ target }) => { if (target.value.trim()) rememberReviewer(target.value) }}
              autoComplete="off" required maxLength={100} pattern=".*\S.*" title="Enter your name."
            />
            <p id="reviewer-hint" className="text-sm text-ink-soft">Saved with every change you approve.</p>
          </div>

          <div data-tour="choices" className="flex max-w-[520px] flex-col gap-7">
            <Choices legend="Document type">
              {TYPES.map(({ value, name, rule }) => (
                <Choice
                  key={value} name="document_type" value={value} width="flex-[1_1_220px]"
                  chosen={shown.documentType} onChoose={() => choose({ documentType: value })}
                >
                  <span className="flex flex-col gap-0.5">
                    <span className="font-medium">{name}</span>
                    <span className="text-sm text-ink-soft">{rule}</span>
                  </span>
                </Choice>
              ))}
            </Choices>

            <Choices legend="Body font">
              {FONTS.map((choice) => (
                <Choice
                  key={choice.value} name="font" value={choice.value} width="flex-[1_1_150px]"
                  chosen={shown.font} onChoose={() => choose({ font: choice.value })}
                >
                  <span className={choice.face}>{choice.name}</span>
                </Choice>
              ))}
            </Choices>
          </div>

          <div data-tour="file" className="flex max-w-[520px] flex-col gap-2">
            <Label htmlFor="file">Word document</Label>
            {/* The box is the input itself, so a file dropped anywhere in it is taken by the browser. */}
            <div className="relative">
              <input
                id="file" name="file" type="file" accept=".docx" aria-describedby="file-hint"
                className="w-full cursor-pointer rounded-md border-[1.5px] border-dashed border-edge px-4 pt-4.5 pb-13 text-base file:mr-3 file:cursor-pointer file:rounded file:border file:border-solid file:border-edge file:bg-panel-light file:px-3 file:py-1"
              />
              <p id="file-hint" className="pointer-events-none absolute bottom-4 left-4 text-sm text-ink-soft">
                Drop a .docx file here, up to 10 MB.
              </p>
            </div>
          </div>

          {problem && <Message>{problem}</Message>}

          <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
            <Button type="submit" size="lg" disabled={uploading}>Check document</Button>
            <p role="status">{uploading && 'Uploading your document… Keep this page open.'}</p>
          </div>
        </form>

        <p className="max-w-[37em] text-sm/[1.55] text-ink-soft">
          We delete your document and any text taken from it after about 24 hours, or as soon as you choose Delete now.
          Text is also sent to Anthropic for the AI checks and is covered by its own retention period.
        </p>
      </main>
      <ExamplePage documentType={shown.documentType} face={font && `${font.face} ${font.size}`} />
    </div>
  )
}
