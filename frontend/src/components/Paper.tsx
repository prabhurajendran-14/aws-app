import { useEffect, useRef, type ReactNode } from 'react'
import { findingLabel, isFontFix } from '../lib/findings'
import type { Block, ParagraphBlock, ReviewFinding } from '../types/api'
import { HighlightedText } from './HighlightedText'

const PLACEHOLDERS = {
  table: 'Table: not checked',
  not_shown: 'Part of the document: not shown',
}

type LineProps = { finding: ReviewFinding; names: Record<string, string>; selected: boolean; onPick: (id: number) => void }

/** The line beside a paragraph with a wrong font. The button is much wider than the line, so it is easy to hit. */
function FontLine({ finding, names, selected, onPick }: LineProps) {
  const { decision } = finding
  const colour = !decision ? 'bg-primary' : decision.action === 'accept' ? 'bg-fix'
    : 'bg-transparent group-hover:bg-edge-light group-focus-visible:bg-edge-light'
  return (
    <button
      type="button" aria-label={findingLabel(finding, names)} aria-pressed={selected}
      data-selected={selected || undefined} onClick={() => onPick(finding.id)}
      className="group absolute inset-y-0 -left-6 flex w-6 cursor-pointer scroll-mt-24 scroll-mb-[55vh] justify-center min-[1030px]:scroll-mb-24"
    >
      <span className={`rounded-full ${colour} ${selected ? 'w-1.5 ring-3 ring-ink' : 'w-1 group-hover:w-1.5'}`} />
    </button>
  )
}

function Paragraph({ block, children }: { block: ParagraphBlock; children: ReactNode }) {
  const place = { 'data-paragraph': block.index }
  if (block.heading_level === null) return <p {...place} className="relative">{children}</p>
  if (block.heading_level === 0) return <h2 {...place} className="relative text-center text-2xl font-bold">{children}</h2>
  // The page itself has h1 and the title h2, so Heading 1 is h3. There is nothing below h6.
  const Heading = `h${Math.min(block.heading_level + 2, 6)}` as 'h3' | 'h4' | 'h5' | 'h6'
  return <Heading {...place} className="relative mt-2 font-bold">{children}</Heading>
}

type Props = {
  blocks: Block[]
  findings: ReviewFinding[]
  names: Record<string, string>
  selectedId: number | undefined
  jump: { paragraph: number } | undefined // a new object each time the user picks a finding, to scroll to it
  onPick: (id: number) => void
}

/** The document as plain text. React shows it as text, whatever it contains. */
export function Paper({ blocks, findings, names, selectedId, jump, onPick }: Props) {
  const paper = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!jump) return
    const place = paper.current?.querySelector('[data-selected]')
      ?? paper.current?.querySelector(`[data-paragraph="${jump.paragraph}"]`) // nothing to highlight
    place?.scrollIntoView({ block: 'nearest' })
  }, [jump])

  return (
    <article
      ref={paper} aria-label="Document"
      className="flex flex-col gap-3 bg-white px-[clamp(22px,5vw,60px)] pt-12 pb-14 font-document text-lg/[1.6] wrap-anywhere whitespace-pre-wrap shadow-sm"
    >
      {blocks.map((block, position) => {
        if (block.type !== 'paragraph') {
          return <p key={position} className="font-sans text-sm">{PLACEHOLDERS[block.type]}</p>
        }
        const here = findings.filter((finding) => finding.paragraph_index === block.index)
        return (
          <Paragraph key={position} block={block}>
            {here.filter(isFontFix).map((finding) => (
              <FontLine
                key={finding.id} finding={finding} names={names} selected={finding.id === selectedId} onPick={onPick}
              />
            ))}
            <HighlightedText
              text={block.text} fonts={block.fonts} findings={here.filter((finding) => !isFontFix(finding))} names={names} selectedId={selectedId} onPick={onPick}
            />
          </Paragraph>
        )
      })}
    </article>
  )
}
