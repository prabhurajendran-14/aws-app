import { fontStyle } from '../lib/fonts'
import type { DrawnSpaces, MarkLook, Place, TextMark } from '../lib/preview'
import type { FontPiece } from '../types/api'
import { SpaceSigns } from './VisibleSpaces'

const LINE = 'underline decoration-flag decoration-[3px] underline-offset-4'
const LOOKS: Record<MarkLook, string> = {
  changed: 'bg-transparent text-inherit underline decoration-done decoration-1 underline-offset-4',
  fix: 'bg-fix text-inherit',
  flag: `bg-flag-pale text-inherit ${LINE}`,
  word: `bg-transparent text-inherit ${LINE}`,
  failed: 'bg-stop text-white',
}

const length = (mark: TextMark) => mark.end - mark.start
const covers = (place: number) => (part: Place) => part.start <= place && place < part.end

/** A piece of the text from this place on, with only its drawn spaces as signs. */
function Words({ text, from, spaces }: { text: string; from: number; spaces: DrawnSpaces[] }) {
  const inside = spaces.flatMap(({ start, end }) => [start - from, end - from]).filter((cut) => cut > 0 && cut < text.length)
  const cuts = [...new Set([0, ...inside, text.length])].sort((a, b) => a - b)
  return cuts.slice(0, -1).map((cut, index) => {
    const part = text.slice(cut, cuts[index + 1])
    const drawn = spaces.find(covers(from + cut))
    return drawn ? <SpaceSigns key={cut} text={part} kind={drawn.kind} /> : part
  })
}

type Props = { text: string; fonts: FontPiece[]; marks: TextMark[]; spaces?: DrawnSpaces[] }

/** One paragraph in its own fonts, with marked places that only show something. Of two on the same words, the shorter. */
export function MarkedText({ text, fonts, marks, spaces = [] }: Props) {
  const cuts = new Set([0, text.length, ...[...fonts, ...marks].flatMap(({ start, end }) => [start, end])])
  const places = [...cuts].sort((a, b) => a - b)
  return places.slice(0, -1).map((start, index) => {
    const words = <Words text={text.slice(start, places[index + 1])} from={start} spaces={spaces} />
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
