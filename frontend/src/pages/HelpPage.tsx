import { useEffect, useRef, useState, type ReactNode } from 'react'
import { getHelp, type ApiError } from '../api/client'
import { AppHeader, Banner } from '../components/AppHeader'
import { MarkedText } from '../components/MarkedText'
import { Pill } from '../components/Pill'
import { TourButton } from '../components/TourButton'
import { VisibleSpaces } from '../components/VisibleSpaces'
import { fontLineLook, textLook } from '../lib/findings'
import { ACTIONS, JOURNEY, MESSAGES, RESULTS_HELP, SAFETY_HELP, type Entry } from '../lib/help'
import { RESULTS, SAFETY } from '../lib/result'
import type { CheckHelp, Decision, Help } from '../types/api'

const IN_APP = {
  fix: 'The app can fix it.',
  type: 'You can type the right words in the app.',
  word: 'You correct it in Word.',
}

const decided = (action: Decision['action']): Decision => ({ action, text: null, reviewer: '', at: '' })
const CHANGE = [{ start: 0, end: 1, text: '' }]

/** Drawn with the same classes as the document, so that they always look the same. */
const Text = (look: Parameters<typeof textLook>[0]) =>
  <span className={`rounded-[3px] py-0.5 font-document text-lg ${textLook(look)}`}>the text</span>
const Line = ({ decision }: { decision: Decision | null }) => (
  <span className="flex gap-2 font-document text-lg">
    <span className={`w-1 rounded-full ${fontLineLook(decision)}`} />the text
  </span>
)

const MARKS: { term: string; sample?: ReactNode; text: string }[] = [
  { term: 'Green highlight', sample: <Text kind="fix" decision={null} changes={[]} />, text: 'The app can fix it, and you have not decided yet.' },
  { term: 'Amber highlight', sample: <Text kind="flag" decision={null} changes={[]} />, text: 'It needs a person, and you have not decided yet. It also has a thick amber line under it.' },
  { term: 'Green line', sample: <Line decision={null} />, text: 'Beside a paragraph: some of its text has the wrong font or size.' },
  { term: 'Pale green line', sample: <Line decision={decided('accept')} />, text: 'The font of the paragraph is fixed. On the Preview page it is beside both copies.' },
  { term: 'Thin green underline', sample: <Text kind="fix" decision={decided('accept')} changes={CHANGE} />, text: 'The text is fixed, or it is your own wording. In the original on the Preview page, it is under the old text that was changed.' },
  { term: 'Amber underline', sample: <Text kind="flag" decision={decided('correct_in_word')} changes={[]} />, text: 'Without a highlight: you will correct this in Word.' },
  { term: 'Dotted underline', sample: <Text kind="flag" decision={decided('not_a_problem')} changes={[]} />, text: 'You keep it as it is written.' },
  { term: 'No mark', sample: <Text kind="fix" decision={decided('reject')} changes={[]} />, text: 'There is no problem here, or you kept the original. Previous and Next still find it.' },
  { term: 'Dark ring', sample: <span className="rounded-[3px] font-document text-lg ring-3 ring-ink">the text</span>, text: 'The finding you have selected. An outline around a button or a link shows where the keyboard is.' },
  { term: 'Solid red', sample: <span className="font-document text-lg"><MarkedText text="the text" fonts={[]} marks={[{ start: 0, end: 8, look: 'failed' }]} /></span>, text: 'Only on a blocked document: what a safety check refused.' },
  { term: '· and °', sample: <span className="font-bold text-primary">· °</span>, text: 'One space, and one non-breaking space, which keeps two words on the same line. They are shown only where they matter, such as at a fix for spaces, and they are not in the Word file.' },
  { term: 'Fixes left', sample: <Pill look="fix">3 fixes left</Pill>, text: 'On a check: how many findings the app can still fix.' },
  { term: 'Needs you', sample: <Pill look="flag">2 need you</Pill>, text: 'On a check: how many findings still need a person, because only you know what is meant.' },
  { term: 'Done', sample: <Pill look="plain">Done</Pill>, text: 'Every finding of the check has a decision. In the opened check it also says “This check is done”.' },
  { term: 'Passed with no findings', text: 'A folded line below the checks. Open it to see which checks found nothing.' },
  { term: 'Did not run', text: 'A check that could not run, with the reason. It never counts as passed, and the document stays a draft.' },
  { term: 'Fonts and colours of the text', text: 'The text is drawn in the font, size, colour, bold and italic it has now, after the fixes you applied. Original on the Preview page shows how it was. Very pale text is shown in the normal colour. Underlines of the document are left out, because an underline means something else here.' },
  { term: 'Paler buttons', sample: <span className="rounded-md bg-primary px-3 py-1 font-semibold text-white opacity-60">Apply fix</span>, text: 'They are off for a moment, because something is being saved or nothing is ticked.' },
]

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="card flex flex-col gap-4 px-[clamp(16px,3vw,32px)] py-6">
      <h2 id={idOf(title)} tabIndex={-1} className="scroll-mt-10 text-2xl/tight font-bold tracking-tight outline-none">{title}</h2>
      {children}
    </section>
  )
}

const idOf = (title: string) => `help-${title.toLowerCase().replace(/\W+/g, '-')}`

function Explained({ entries }: { entries: (Entry & { sample?: ReactNode })[] }) {
  return (
    <dl className="divide-y divide-divider border-y border-divider">
      {entries.map(({ term, text, sample }) => (
        <div key={term} className="flex flex-wrap gap-x-6 gap-y-1 py-3">
          <dt className="w-64 max-w-full flex-none font-medium wrap-anywhere">{term}</dt>
          <dd className="flex min-w-0 flex-[1_1_300px] flex-col items-start gap-1.5">
            {sample && <span aria-hidden="true">{sample}</span>}
            <span>{text}</span>
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Groups({ groups }: { groups: { title: string; entries: Entry[] }[] }) {
  return groups.map(({ title, entries }) => (
    <div key={title} className="flex flex-col gap-2">
      <h3 className="text-lg font-semibold">{title}</h3>
      <Explained entries={entries} />
    </div>
  ))
}

function Check({ check }: { check: CheckHelp }) {
  return (
    <li className="flex flex-col gap-1.5 py-4">
      <h3 className="text-lg font-semibold">{check.name}</h3>
      <p>{check.finds}</p>
      <p className="font-document text-lg">
        {check.example_fixed === null ? check.example : (
          <><VisibleSpaces text={check.example} /> <span className="font-sans text-base">becomes</span> <VisibleSpaces text={check.example_fixed} /></>
        )}
      </p>
      <p className="text-[15px] text-ink-soft">
        {IN_APP[check.in_app]} {check.by_ai ? 'It uses AI, so please check it.' : 'It does not use AI.'}
      </p>
    </li>
  )
}

const SECTIONS = ['What the app is for', 'The checks', 'What you can do', 'Colours, lines and marks',
  'Ready, Draft and Blocked', 'Files and limits', 'Messages', 'What is not checked']

type Props = {
  onTour: (runId: string) => void
  onCodeNeeded: () => void // the tour needs the access code, which is asked for on the Upload page
}

/** Everything about the app on one page. It needs no document. */
export function HelpPage({ onTour, onCodeNeeded }: Props) {
  const [help, setHelp] = useState<Help>()
  const [problem, setProblem] = useState('')
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    let left = false
    title.current?.focus()
    getHelp().then(
      (answer) => { if (!left) setHelp(answer) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [])

  /** A link after the # would open another page, so the list has buttons. */
  function go(section: string) {
    const heading = document.getElementById(idOf(section))
    heading?.scrollIntoView()
    heading?.focus({ preventScroll: true })
  }

  const waiting = <p className={problem && 'rounded-md bg-stop-pale px-4 py-3'}>{problem || 'Loading…'}</p>
  return (
    <div className="min-h-screen">
      <title>Help - AI Document QA</title>
      <AppHeader help={false} />
      <Banner title="Help" titleRef={title} />
      <main className="mx-auto flex max-w-[1000px] flex-col gap-5 px-[clamp(12px,2.5vw,30px)] py-5">
        <nav aria-label="On this page" className="card px-[clamp(16px,3vw,32px)] py-3">
          <ul className="flex flex-wrap gap-x-6">
            {SECTIONS.map((section) => (
              <li key={section}>
                <button
                  type="button" onClick={() => go(section)}
                  className="min-h-11 cursor-pointer font-medium text-primary underline hover:text-primary-hover"
                >
                  {section}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <Section title={SECTIONS[0]}>
          <p>
            The app finds style and consistency problems in a Word document before it goes out. You decide on each
            one, and get a new file with the changes you approved. Your original file is never changed.
          </p>
          <Explained entries={JOURNEY} />
          <TourButton onStart={onTour} onCodeNeeded={onCodeNeeded} />
        </Section>

        <Section title={SECTIONS[1]}>
          <p>
            Each document goes through the same checks. In the examples, <strong>·</strong> is a space
            and <strong>°</strong> is a non-breaking space.
          </p>
          {help ? (
            <ul className="divide-y divide-divider border-y border-divider">
              {help.checks.map((check) => <Check key={check.skill} check={check} />)}
            </ul>
          ) : waiting}
        </Section>

        <Section title={SECTIONS[2]}><Groups groups={ACTIONS} /></Section>
        <Section title={SECTIONS[3]}><Explained entries={MARKS} /></Section>

        <Section title={SECTIONS[4]}>
          <p>The Preview page shows one of three results.</p>
          <Explained
            entries={(['ready', 'draft', 'blocked'] as const).map((result) => ({
              term: RESULTS[result].name, text: RESULTS_HELP[result],
              sample: <Pill look={RESULTS[result].look}>{RESULTS[result].name}</Pill>,
            }))}
          />
          <p>Before every download, three safety checks compare the new file with your original.</p>
          <Explained
            entries={[
              ...(['same_words', 'same_document', 'checklist_again'] as const)
                .map((check) => ({ term: SAFETY[check].name, text: SAFETY_HELP[check] })),
              { term: 'Passed, Failed and Not run', text: 'How each safety check ended. One that was not run waits until nothing else is wrong.' },
              { term: 'Still open', text: 'On a draft: how many findings are open in each check, with a link to the first one.' },
              { term: 'Correct in Word', text: 'The findings you left for Word. Correct them in the new file.' },
              { term: 'What went wrong', text: 'On a blocked document: the reason, with the original and the new text when there is one place.' },
            ]}
          />
        </Section>

        <Section title={SECTIONS[5]}>
          <p>The app takes Word documents that end in .docx. Older .doc files, PDF files and other files are refused.</p>
          {help ? (
            <p>A document can have at most {help.max_file_mb} MB and {help.max_paragraphs.toLocaleString('en-GB')} paragraphs.</p>
          ) : waiting}
          <p>A file that is refused is not kept. The messages below say what to do.</p>
          <p>
            A document is deleted about 24 hours after upload, with its name, the quotes and the text you typed.
            Delete document, on the Review and the Preview page, does this at once. The sample of the tour is deleted in the same way.
          </p>
          <p>
            What was checked and decided stays for 30 days, without any text of the document. That is the name of the
            person, the time, the kind of decision and the number of findings.
          </p>
        </Section>

        <Section title={SECTIONS[6]}><Groups groups={MESSAGES} /></Section>

        <Section title={SECTIONS[7]}>
          <p>The app helps you, but it does not replace reading the document. These are its known limits.</p>
          {help ? help.known_limits.map((limit) => (
            <div key={limit.title} className="flex flex-col gap-1">
              <h3 className="text-lg font-semibold">{limit.title}</h3>
              <p>{limit.text}</p>
            </div>
          )) : waiting}
        </Section>
      </main>
    </div>
  )
}
