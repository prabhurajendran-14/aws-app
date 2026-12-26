import type { Block } from '../types/api'

const PLACEHOLDERS = {
  table: 'Table: not checked',
  not_shown: 'Part of the document: not shown',
}

function BlockView({ block }: { block: Block }) {
  if (block.type !== 'paragraph') return <p className="font-sans text-sm">{PLACEHOLDERS[block.type]}</p>
  if (block.heading_level === null) return <p>{block.text}</p>
  if (block.heading_level === 0) return <h2 className="text-center text-2xl font-bold">{block.text}</h2>
  // The page itself has h1 and the title h2, so Heading 1 is h3. There is nothing below h6.
  const Heading = `h${Math.min(block.heading_level + 2, 6)}` as 'h3' | 'h4' | 'h5' | 'h6'
  return <Heading className="mt-2 font-bold">{block.text}</Heading>
}

/** The document as plain text. React shows it as text, whatever it contains. */
export function Paper({ blocks }: { blocks: Block[] }) {
  return (
    <article
      aria-label="Document"
      className="flex flex-col gap-3 bg-white px-[clamp(22px,5vw,60px)] pt-12 pb-14 font-document text-lg/[1.6] wrap-anywhere whitespace-pre-wrap shadow-sm"
    >
      {blocks.map((block, position) => <BlockView key={position} block={block} />)}
    </article>
  )
}
