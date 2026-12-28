import { Fragment, useEffect, useRef, type ReactNode } from 'react'
import type { Block, ParagraphBlock } from '../types/api'

const PLACEHOLDERS = {
  table: 'Table: not checked',
  not_shown: 'Part of the document: not shown',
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
  jump?: { paragraph: number } // a new object each time the user picks a finding, to scroll to it
  children: (block: ParagraphBlock) => ReactNode // the text of one paragraph
  under?: { paragraph: number; what: ReactNode } // between this paragraph and the next one
}

/** The document as plain text. React shows it as text, whatever it contains. */
export function Paper({ blocks, jump, children, under }: Props) {
  const paper = useRef<HTMLElement>(null)
  const block = under ? 'start' : 'nearest' // what is under it has to fit on the screen too
  useEffect(() => {
    if (!jump) return
    const place = paper.current?.querySelector('[data-selected]')
      ?? paper.current?.querySelector(`[data-paragraph="${jump.paragraph}"]`) // nothing to highlight
    place?.scrollIntoView({ block })
  }, [jump, block])

  return (
    <article
      ref={paper} aria-label="Document"
      className="flex flex-col gap-3 rounded-lg border border-divider bg-white px-[clamp(24px,5vw,60px)] pt-10 pb-12 font-document text-lg/[1.6] wrap-anywhere whitespace-pre-wrap"
    >
      {blocks.map((block, position) => block.type === 'paragraph' ? (
        <Fragment key={position}>
          <Paragraph block={block}>{children(block)}</Paragraph>
          {under?.paragraph === block.index && <div className="font-sans text-base/normal whitespace-normal">{under.what}</div>}
        </Fragment>
      ) : (
        <p key={position} className="font-sans text-sm">{PLACEHOLDERS[block.type]}</p>
      ))}
    </article>
  )
}
