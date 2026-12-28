import { fontStyle } from '../lib/fonts'
import type { FontPiece } from '../types/api'

/** changed: approved. fix and flag: still to decide. word: to correct in Word. failed: a safety check refused it. */
export type MarkLook = 'changed' | 'fix' | 'flag' | 'word' | 'failed'
export type TextMark = { start: number; end: number; look: MarkLook }

const LINE = 'underline decoration-flag decoration-[3px] underline-offset-4'
const LOOKS: Record<MarkLook, string> = {
  changed: 'bg-transparent text-inherit underline decoration-done decoration-1 underline-offset-4',
  fix: 'bg-fix text-inherit',
  flag: `bg-flag-pale text-inherit ${LINE}`,
  word: `bg-transparent text-inherit ${LINE}`,
  failed: 'bg-stop text-white',
}

const length = (mark: TextMark) => mark.end - mark.start

/** One paragraph in its own fonts, with marked places that only show something. Of two on the same words, the shorter. */
export function MarkedText({ text, fonts, marks }: { text: string; fonts: FontPiece[]; marks: TextMark[] }) {
  const cuts = new Set([0, text.length, ...[...fonts, ...marks].flatMap(({ start, end }) => [start, end])])
  const places = [...cuts].sort((a, b) => a - b)
  const covers = (start: number) => (part: { start: number; end: number }) => part.start <= start && start < part.end
  return places.slice(0, -1).map((start, index) => {
    const words = text.slice(start, places[index + 1])
    const font = fonts.find(covers(start))
    const style = font && fontStyle(font)
    const [mark] = marks.filter(covers(start)).sort((a, b) => length(a) - length(b))
    if (!mark) return <span key={start} style={style}>{words}</span>
    if (mark.look === 'failed') delete style?.color // white, to be read on solid red
    return (
      <mark key={start} style={style} className={`rounded-[3px] box-decoration-clone py-0.5 ${LOOKS[mark.look]}`}>
        {words}
      </mark>
    )
  })
}
