import { findingLabel, isFontFix } from '../lib/findings'
import type { ParagraphBlock, ReviewFinding } from '../types/api'
import { HighlightedText } from './HighlightedText'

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

type Props = {
  block: ParagraphBlock
  findings: ReviewFinding[] // of the whole document
  names: Record<string, string>
  selectedId: number | undefined
  onPick: (id: number) => void
}

/** The text of one paragraph with its findings, each of which can be picked. */
export function FindingsInText({ block, findings, names, selectedId, onPick }: Props) {
  const here = findings.filter((finding) => finding.paragraph_index === block.index)
  return (
    <>
      {here.filter(isFontFix).map((finding) => (
        <FontLine
          key={finding.id} finding={finding} names={names} selected={finding.id === selectedId} onPick={onPick}
        />
      ))}
      <HighlightedText
        text={block.text} fonts={block.fonts} findings={here.filter((finding) => !isFontFix(finding))} names={names}
        selectedId={selectedId} onPick={onPick}
      />
    </>
  )
}
