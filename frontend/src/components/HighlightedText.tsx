import { Fragment, type KeyboardEvent } from 'react'
import { segments, type Segment } from '../lib/segments'
import type { ReviewFinding } from '../types/api'
import { VisibleSpaces } from './VisibleSpaces'

type Props = {
  text: string
  findings: ReviewFinding[]
  names: Record<string, string> // the readable name of each check
  selectedId: number | undefined
  onPick: (id: number) => void
}

/** How a finding looks while it is open, and after each decision. */
function look({ kind, decision, changes }: ReviewFinding): string {
  const line = 'underline underline-offset-4'
  if (!decision) return kind === 'fix' ? 'bg-fix' : `bg-flag-pale ${line} decoration-flag decoration-[3px]`
  if (changes.length) return `${line} decoration-primary decoration-1`
  if (decision.action === 'correct_in_word') return `${line} decoration-flag decoration-[3px]`
  if (decision.action === 'not_a_problem') return `${line} decoration-decided decoration-dotted decoration-2`
  return ''
}

/** Whether a finding is about spaces only: then its highlight has the words around them too. */
const isAboutSpaces = (finding: ReviewFinding) =>
  finding.highlight_end - finding.highlight_start > finding.end - finding.start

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

function label({ skill, kind, decision, changes, quote }: ReviewFinding, names: Record<string, string>): string {
  const fixed = changes.length > 0 || decision?.action === 'accept'
  const state = fixed ? ', fixed' : decision ? ', decided' : ''
  return `${names[skill]}, ${kind}${state}: ${decision?.text ?? quote}`
}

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
export function HighlightedText({ text, findings, names, selectedId, onPick }: Props) {
  const reached = new Set<number>()
  return groups(segments(text, findings)).map((pieces, position) => {
    const content = pieces.map((piece, index) => <PieceText key={index} piece={piece} />)
    const finding = pieces[0].findings[0]
    if (!finding) return <Fragment key={position}>{content}</Fragment>
    const selected = pieces.every((piece) => piece.findings.some(({ id }) => id === selectedId))
    const pick = () => onPick(finding.id)
    const shared = {
      className: `cursor-pointer scroll-mt-24 scroll-mb-[55vh] rounded-[3px] box-decoration-clone py-0.5 min-[1030px]:scroll-mb-24 ${look(finding)} ${selected ? 'relative z-1 ring-3 ring-ink' : ''}`,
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
        aria-label={label(finding, names)}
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
