import type { KeyboardEvent, ReactNode } from 'react'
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
function look({ kind, decision }: ReviewFinding): string {
  const line = 'underline underline-offset-4'
  if (!decision) return kind === 'fix' ? 'bg-fix' : `bg-flag-pale ${line} decoration-flag decoration-[3px]`
  if (decision.action === 'correct_in_word') return `${line} decoration-flag decoration-[3px]`
  if (decision.action === 'accept') return ''
  return `${line} decoration-decided decoration-dotted decoration-2`
}

/** The spaces that a finding is about: drawn as they will be while it is open, plain once it is decided. */
function spacesOf(finding: ReviewFinding, text: string): ReactNode {
  const { after, start, end, highlight_start, highlight_end, decision, kind } = finding
  const fixed = after?.slice(start - highlight_start, after.length - (highlight_end - end))
  if (decision) return decision.action === 'accept' ? fixed ?? text : text
  return (
    <span className={`font-bold ${kind === 'fix' ? 'text-primary' : 'text-flag'}`}>
      <VisibleSpaces text={fixed ?? text} />
    </span>
  )
}

function PieceText({ piece }: { piece: Segment }) {
  const end = piece.start + piece.text.length
  const about = piece.findings.find((finding) => // only findings on spaces have a wider highlight
    finding.highlight_end - finding.highlight_start > finding.end - finding.start
    && finding.start === piece.start && finding.end === end)
  return about ? spacesOf(about, piece.text) : piece.text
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
  return groups(segments(text, findings)).map((pieces) => {
    const content = pieces.map((piece) => <PieceText key={piece.start} piece={piece} />)
    const finding = pieces[0].findings[0]
    if (!finding) return content
    const selected = pieces.every((piece) => piece.findings.some(({ id }) => id === selectedId))
    const pick = () => onPick(finding.id)
    const shared = {
      className: `cursor-pointer scroll-mt-24 scroll-mb-[55vh] rounded-[3px] box-decoration-clone py-0.5 min-[1030px]:scroll-mb-24 ${look(finding)} ${selected ? 'relative z-1 ring-3 ring-ink' : ''}`,
      'data-selected': selected || undefined,
      onClick: pick,
    }
    // The other parts of the same finding can be clicked too, but the keyboard stops only once.
    if (reached.has(finding.id)) return <span key={pieces[0].start} {...shared}>{content}</span>
    reached.add(finding.id)
    // A real button is a box that cannot break over lines like the text around it.
    return (
      <span
        key={pieces[0].start} {...shared} role="button" tabIndex={0} aria-pressed={finding.id === selectedId}
        aria-label={`${names[finding.skill]}, ${finding.kind}${finding.decision ? ', decided' : ''}: ${finding.quote}`}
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
