import { Fragment } from 'react'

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
