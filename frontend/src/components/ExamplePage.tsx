import type { ReactNode } from 'react'
import type { DocumentType } from '../types/api'
import { VisibleSpaces } from './VisibleSpaces'

/** Fixed text, written by hand. Every second part is what changes. */
const EXAMPLES: Record<DocumentType, { before: string[]; after: string[] }> = {
  us: {
    before: ['Payment is due within 30', ' ', 'days.', ' ', 'Late payments carry interest.'],
    after: ['Payment is due within 30', '\u00a0', 'days.', '  ', 'Late payments carry interest.'],
  },
  european: {
    before: ['Payment is due within 30', ' ', 'days.', '  ', 'Late payments carry interest.'],
    after: ['Payment is due within 30', '\u00a0', 'days.', ' ', 'Late payments carry interest.'],
  },
}

function Clause({ name, parts, face, mark }: { name: string; parts: string[]; face: string; mark: string }) {
  return (
    <figure className="flex flex-col gap-1.5">
      <figcaption className="text-[15px] font-semibold">{name}</figcaption>
      <p className={`leading-[1.7] ${face}`}>
        {parts.map((part, index) =>
          index % 2 ? (
            <mark key={index} className={`mx-0.5 rounded-[3px] px-[5px] py-px font-bold ${mark}`}>
              <VisibleSpaces text={part} />
            </mark>
          ) : (
            <VisibleSpaces key={index} text={part} />
          ),
        )}
      </p>
    </figure>
  )
}

function Meaning({ name, colour, children }: { name: string; colour: string; children: ReactNode }) {
  return (
    <p className="flex items-baseline gap-2.5">
      <span className={`w-9 flex-none font-bold ${colour}`}>{name}</span>
      <span>{children}</span>
    </p>
  )
}

type Props = {
  documentType?: DocumentType
  face?: string // the classes of the chosen font
}

/** The made-up example next to the upload form. It follows the choices and checks nothing. */
export function ExamplePage({ documentType, face }: Props) {
  const { before, after } = EXAMPLES[documentType ?? 'us']
  const look = face ?? 'font-document text-[24px]'
  return (
    <aside aria-label="Example" className="min-w-0 bg-primary px-[clamp(16px,4vw,56px)]">
      {/* Beside the form, the panel is centred in the window and stays there while the form scrolls. */}
      <div className="flex items-center justify-center py-10 min-[1104px]:sticky min-[1104px]:top-0 min-[1104px]:min-h-screen">
        <div className="flex w-full max-w-[620px] flex-col gap-5 bg-white px-[clamp(20px,3vw,44px)] py-9">
          <h2 className="text-[24px]/tight font-semibold">What we fix</h2>
          {!(documentType && face) && <p className="text-ink-soft">Choose a type and font to see the difference</p>}
          <Clause name="Before" parts={before} face={look} mark="bg-fix text-ink" />
          <Clause name="After" parts={after} face={look} mark="bg-primary text-white" />
          <div className="flex flex-col gap-1 text-[15px]/normal text-ink-soft">
            <p><span className="font-bold text-primary">°</span> keeps words together on one line</p>
            <p><span className="font-bold text-primary">·</span> is one space</p>
          </div>
          <div className="flex flex-col gap-2 border-t border-divider pt-4.5 text-[15px]/normal">
            <Meaning name="Fix" colour="text-primary">You approve it and we make the change.</Meaning>
            <Meaning name="Flag" colour="text-flag">It needs your judgement, so you decide.</Meaning>
          </div>
        </div>
      </div>
    </aside>
  )
}
