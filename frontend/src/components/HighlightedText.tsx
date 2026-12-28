import { Fragment, type KeyboardEvent } from 'react'
import { findingLabel, textLook } from '../lib/findings'
import { segments, type Segment } from '../lib/segments'
import { fontStyle } from '../lib/fonts'
import type { FontPiece, ReviewFinding } from '../types/api'
import { VisibleSpaces } from './VisibleSpaces'

type Props = {
  text: string
  fonts: FontPiece[]
  findings: ReviewFinding[]
  others: ReviewFinding[] // of other checks: only their changes are shown
  names: Record<string, string> // the readable name of each check
  selectedId: number | undefined
  onPick: (id: number) => void
}

/** Whether a finding is about spaces only: then its highlight has the words around them too. */
const isAboutSpaces = (finding: ReviewFinding) =>
  finding.highlight_end - finding.highlight_start > finding.end - finding.start

/** A piece as it looks in the document. */
function Piece({ piece }: { piece: Segment }) {
  const text = <PieceText piece={piece} />
  return piece.look ? <span style={fontStyle(piece.look)}>{text}</span> : text
}

/** The spaces of an open finding, and those of an accepted fix, are drawn. All other text is plain. */
function PieceText({ piece }: { piece: Segment }) {
  const about = piece.change ?? piece.findings.find((finding) =>
    !finding.decision && finding.start <= piece.start && piece.start < finding.end && isAboutSpaces(finding))
  if (!about || !isAboutSpaces(about)) return piece.text
  return (
    <span className={`font-bold ${about.kind === 'fix' ? 'text-primary' : 'text-flag'}`}>
      <VisibleSpaces text={piece.text} />
    </span>
  )
}

/** What the tour finds it by: open, or decided with something to see. */
const markOf = (finding: ReviewFinding) => (finding.decision ? (textLook(finding) && 'done') || undefined : finding.kind)

/** Pieces next to each other that look the same, because the same finding comes first. */
function groups(pieces: Segment[]): Segment[][] {
  const found: Segment[][] = []
  for (const piece of pieces) {
    const last = found.at(-1)
    if (last && last[0].findings[0] === piece.findings[0]) last.push(piece)
    else found.push([piece])
  }
  return found
}

/** One paragraph. Each finding that can be seen is one button for the keyboard, in the flow of the text. */
export function HighlightedText({ text, fonts, findings, others, names, selectedId, onPick }: Props) {
  const reached = new Set<number>()
  return groups(segments(text, findings, fonts, others)).map((pieces, position) => {
    const { findings: [finding], look: around } = pieces[0]
    const content = pieces.map((piece, index) => <Piece key={index} piece={piece} />)
    if (!finding) return <Fragment key={position}>{content}</Fragment>
    const selected = pieces.every((piece) => piece.findings.some(({ id }) => id === selectedId))
    const pick = () => onPick(finding.id)
    const shared = {
      className: `cursor-pointer scroll-my-28 rounded-[3px] box-decoration-clone py-0.5 ${textLook(finding)} ${selected ? 'relative z-1 ring-3 ring-ink' : ''}`,
      // As high as its text. The rest of the look belongs to each piece, or it would spread to the others.
      style: around && fontStyle({ font: around.font, size: around.size }),
      'data-selected': selected || undefined,
      onClick: pick,
    }
    // The other parts of the same finding can be clicked too, but the keyboard stops only once.
    if (reached.has(finding.id)) return <span key={position} {...shared}>{content}</span>
    reached.add(finding.id)
    // A real button is a box that cannot break over lines like the text around it.
    return (
      <span
        key={position} {...shared} role="button" tabIndex={0} aria-pressed={finding.id === selectedId}
        aria-label={findingLabel(finding, names)} data-mark={markOf(finding)}
        onKeyDown={(event: KeyboardEvent) => {
          if (event.key !== 'Enter' && event.key !== ' ') return
          event.preventDefault() // a space would scroll the page
          pick()
        }}
      >
        {content}
      </span>
    )
  })
}
