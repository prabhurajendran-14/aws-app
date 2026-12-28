import { memo } from 'react'
import { findingLabel, fontLineLook, isFontFix, type InParagraph } from '../lib/findings'
import type { ParagraphBlock, ReviewFinding } from '../types/api'
import { HighlightedText } from './HighlightedText'

type LineProps = { finding: ReviewFinding; names: Record<string, string>; selected: boolean; onPick: (id: number) => void }

/** The line beside a paragraph with a wrong font. The button is much wider than the line, so it is easy to hit. */
function FontLine({ finding, names, selected, onPick }: LineProps) {
  return (
    <button
      type="button" aria-label={findingLabel(finding, names)} aria-pressed={selected}
      data-selected={selected || undefined} onClick={() => onPick(finding.id)}
      className="group absolute inset-y-0 -left-6 flex w-6 cursor-pointer scroll-my-28 justify-center"
    >
      <span className={`rounded-full ${fontLineLook(finding.decision)} ${selected ? 'w-1.5 ring-3 ring-ink' : 'w-1 group-hover:w-1.5'}`} />
    </button>
  )
}

type Props = {
  block: ParagraphBlock
  here: InParagraph | undefined
  names: Record<string, string>
  selectedId: number | undefined // only when it is in this paragraph
  onPick: (id: number, paragraph: number) => void
}

const NONE: InParagraph = { marked: [], others: [] }

/** The text of one paragraph with the findings of one check, each of which can be picked. */
export const FindingsInText = memo(function FindingsInText({ block, here = NONE, names, selectedId, onPick }: Props) {
  const pick = (id: number) => onPick(id, block.index)
  return (
    <>
      {here.marked.filter(isFontFix).map((finding) => (
        <FontLine
          key={finding.id} finding={finding} names={names} selected={finding.id === selectedId} onPick={pick}
        />
      ))}
      <HighlightedText
        text={block.text} fonts={block.fonts} findings={here.marked.filter((finding) => !isFontFix(finding))}
        others={here.others} names={names} selectedId={selectedId} onPick={pick}
      />
    </>
  )
})
