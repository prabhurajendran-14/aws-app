import { Fragment } from 'react'
import type { ReviewFinding } from '../types/api'

/** Text with every space drawn: · for an ordinary one, where a line may break, and ° for a non-breaking one. */
export function VisibleSpaces({ text }: { text: string }) {
  return text.split(/( +)/).map((part, index) =>
    part.startsWith(' ') ? (
      <Fragment key={index}>{'·'.repeat(part.length)}<wbr /></Fragment>
    ) : (
      part.replaceAll('\u00a0', '°')
    ),
  )
}

/** The spaces of a finding in the document, in its colour. */
export function SpaceSigns({ text, kind }: { text: string; kind: ReviewFinding['kind'] }) {
  return <span className={`font-bold ${kind === 'fix' ? 'text-primary' : 'text-flag'}`}><VisibleSpaces text={text} /></span>
}
