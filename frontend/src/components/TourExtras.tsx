import { CHAPTERS, type Step } from '../lib/tour'

const LINK = 'min-h-11 cursor-pointer text-left text-[15px] text-primary hover:text-primary-hover'

/** The chapters as links. now: the one that the tour is in. */
export function ChapterList({ now, onChoose }: { now: number | undefined; onChoose: (chapter: number) => void }) {
  return (
    <nav aria-label="Chapters" className="-my-1 flex flex-col">
      {CHAPTERS.map(({ name, about }, chapter) => (
        <button
          key={name} type="button" aria-current={chapter === now ? 'step' : undefined} onClick={() => onChoose(chapter)}
          className={`${LINK} rounded-md aria-[current]:bg-panel aria-[current]:px-2`}
        >
          <span className="font-semibold underline">{name}</span>: {about}
        </button>
      ))}
    </nav>
  )
}

/** What a step says besides its words, and what a screen reader reads out with them. */
export function MoreWords({ points, note, plain }: Pick<Step, 'points' | 'note' | 'plain'>) {
  return (
    <>
      {points && (
        <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-[15px]">
          {points.map((point) => <li key={point}>{point}</li>)}
        </ol>
      )}
      {note && <p className="text-[15px] font-medium">{note}</p>}
      {plain && (
        <div role="note" aria-label="In plain words" className="mt-1 flex flex-col gap-1 rounded-md bg-panel px-3 py-2 text-sm">
          <p className="font-semibold">In plain words</p>
          {plain.map(({ term, text }) => <p key={term}><strong className="font-semibold">{term}:</strong> {text}</p>)}
        </div>
      )}
    </>
  )
}

type QuestionsProps = {
  questions: NonNullable<Step['questions']>
  opened: string | undefined // the question whose answer is shown
  onOpen: (question: string | undefined) => void
}

/** Short answers to common worries. Several of them would not fit on a small screen, so one is open at a time. */
export function Questions({ questions, opened, onOpen }: QuestionsProps) {
  if (questions.length === 1) {
    const [{ question, answer }] = questions
    return (
      <div className="flex flex-col gap-0.5 text-sm">
        <p className="font-semibold">{question}</p>
        <p>{answer}</p>
      </div>
    )
  }
  return (
    <div className="-my-1 flex flex-col">
      {questions.map(({ question, answer }) => {
        const isOpen = question === opened
        return (
          <div key={question} data-opened-question={isOpen || undefined} className="flex flex-col">
            <button
              type="button" aria-expanded={isOpen} onClick={() => onOpen(isOpen ? undefined : question)}
              className={`${LINK} flex items-center justify-between gap-2 font-medium`}
            >
              {question}
              <Chevron up={isOpen} />
            </button>
            {isOpen && <p className="pb-1.5 text-sm">{answer}</p>}
          </div>
        )
      })}
    </div>
  )
}

export function Chevron({ up }: { up: boolean }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 12 12" className={`size-3 flex-none fill-none stroke-current ${up ? 'rotate-180' : ''}`} strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2 4l4 4 4-4" />
    </svg>
  )
}
