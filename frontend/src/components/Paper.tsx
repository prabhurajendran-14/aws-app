import { useEffect, useRef, type ReactNode } from 'react'
import type { Block, ParagraphBlock, ReviewFinding } from '../types/api'
import { HighlightedText } from './HighlightedText'

const PLACEHOLDERS = {
  table: 'Table: not checked',
  not_shown: 'Part of the document: not shown',
}

function Paragraph({ block, children }: { block: ParagraphBlock; children: ReactNode }) {
  const place = { 'data-paragraph': block.index }
  if (block.heading_level === null) return <p {...place}>{children}</p>
  if (block.heading_level === 0) return <h2 {...place} className="text-center text-2xl font-bold">{children}</h2>
  // The page itself has h1 and the title h2, so Heading 1 is h3. There is nothing below h6.
  const Heading = `h${Math.min(block.heading_level + 2, 6)}` as 'h3' | 'h4' | 'h5' | 'h6'
  return <Heading {...place} className="mt-2 font-bold">{children}</Heading>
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
      {blocks.map((block, position) =>
        block.type === 'paragraph' ? (
          <Paragraph key={position} block={block}>
            <HighlightedText
              text={block.text} findings={findings.filter((finding) => finding.paragraph_index === block.index)}
              names={names} selectedId={selectedId} onPick={onPick}
            />
          </Paragraph>
        ) : (
          <p key={position} className="font-sans text-sm">{PLACEHOLDERS[block.type]}</p>
        ),
      )}
    </article>
  )
}
