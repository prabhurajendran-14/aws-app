import type { Block, Result, Review, ReviewFinding, TextChange } from '../types/api'
import { isAboutSpaces, isFontFix } from './findings'

/** changed: approved. fix and flag: still to decide. word: to correct in Word. failed: a safety check refused it. */
export type MarkLook = 'changed' | 'fix' | 'flag' | 'word' | 'failed'
export type Place = { start: number; end: number }
export type TextMark = Place & { look: MarkLook }
/** Spaces that are drawn as signs, in the colour of their finding. */
export type DrawnSpaces = Place & { kind: ReviewFinding['kind'] }

/** What is drawn in one paragraph. All places are in the text that is shown. */
export type Drawn = { marks: TextMark[]; spaces: DrawnSpaces[]; line?: 'open' | 'fixed' }

const isIn = (place: number, { start, end }: TextChange) => start < place && place < end

/** A place of the original text in the corrected text. own: the changes of the finding that the place belongs to. */
export function placeNow({ start, end }: Place, changes: TextChange[], own: TextChange[] = []): Place {
  /** What the changes before a place add. Text added exactly there counts when it comes before the words. */
  const added = (place: number, isBefore: (change: TextChange) => boolean) => changes
    .filter((change) => change.end <= place && (change.start < place || isBefore(change)))
    .reduce((more, change) => more + change.text.length - (change.end - change.start), 0)
  const first = (place: number) => place + added(place, (change) => !own.includes(change))
  const last = (place: number) => place + added(place, (change) => own.includes(change))
  // A place inside replaced words is gone, so the new words count as a whole.
  const [atStart, atEnd] = [changes.find((change) => isIn(start, change)), changes.find((change) => isIn(end, change))]
  return {
    start: first(atStart?.start ?? start),
    end: atEnd ? first(atEnd.start) + atEnd.text.length : last(end),
  }
}

/** The words of an approved change, and the spaces of a finding, in the original text. */
const wordsOf = ({ highlight_start, highlight_end, changes }: ReviewFinding): Place => ({
  start: Math.min(highlight_start, ...changes.map(({ start }) => start)),
  end: Math.max(highlight_end, ...changes.map(({ end }) => end)),
})

const isFixedFont = (finding: ReviewFinding) => isFontFix(finding) && finding.decision?.action === 'accept'

/** Collects what is drawn, paragraph by paragraph. */
function paragraphs() {
  const all = new Map<number, Drawn>()
  const at = (index: number) => {
    const drawn = all.get(index) ?? { marks: [], spaces: [] }
    all.set(index, drawn)
    return drawn
  }
  return { all, at }
}

/** The corrected copy: approved changes and what is still open. A blocked copy only shows what failed. */
export function drawnInCopy({ findings }: Review, result: Result): Map<number, Drawn> {
  const { all, at } = paragraphs()
  if (result.result === 'blocked') {
    for (const { paragraph_index, start, end } of result.marks) at(paragraph_index).marks.push({ start, end, look: 'failed' })
    return all
  }
  const changes = new Map<number, TextChange[]>()
  for (const finding of findings) {
    changes.set(finding.paragraph_index, [...changes.get(finding.paragraph_index) ?? [], ...finding.changes])
  }
  const now = (finding: ReviewFinding, place: Place) => placeNow(place, changes.get(finding.paragraph_index)!, finding.changes)

  const byId = new Map(findings.map((finding) => [finding.id, finding]))
  for (const { finding_id: id, paragraph_index, start, end } of result.marks) {
    const drawn = at(paragraph_index)
    const finding = id === null ? undefined : byId.get(id)
    if (finding && isFontFix(finding)) { // as on the Review page, a wrong font has a line
      drawn.line = 'open'
      continue
    }
    drawn.marks.push({ start, end, look: !finding ? 'failed' : finding.decision ? 'word' : finding.kind })
    if (finding && !finding.decision && isAboutSpaces(finding)) {
      drawn.spaces.push({ ...now(finding, finding), kind: finding.kind })
    }
  }
  for (const finding of findings) {
    const { paragraph_index, kind } = finding
    if (isFixedFont(finding)) at(paragraph_index).line ??= 'fixed'
    if (!finding.changes.length) continue
    at(paragraph_index).marks.push({ ...now(finding, wordsOf(finding)), look: 'changed' })
    if (isAboutSpaces(finding)) at(paragraph_index).spaces.push({ ...now(finding, finding), kind })
  }
  return all
}

/** The original: the places that are different in the corrected copy, and nothing that is still open. */
export function drawnInOriginal({ findings }: Review): Map<number, Drawn> {
  const { all, at } = paragraphs()
  for (const finding of findings) {
    const { paragraph_index, start, end, kind } = finding
    if (isFixedFont(finding)) at(paragraph_index).line = 'fixed'
    if (!finding.changes.length) continue
    at(paragraph_index).marks.push({ ...wordsOf(finding), look: 'changed' })
    if (isAboutSpaces(finding)) at(paragraph_index).spaces.push({ start, end, kind })
  }
  return all
}

const list = (words: string[]) => words.length < 2 ? words.join() : `${words.slice(0, -1).join(', ')} or ${words.at(-1)}`
const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)

/** The signs for spaces, only those that are in the text. */
function aboutSigns(blocks: Block[], drawn: Map<number, Drawn>): string {
  const spaces = blocks.flatMap((block) => block.type !== 'paragraph' ? []
    : (drawn.get(block.index)?.spaces ?? []).map(({ start, end }) => block.text.slice(start, end))).join('')
  const signs = [
    spaces.includes('\u00a0') && '° is a non-breaking space', spaces.includes(' ') && '· is an ordinary space',
  ].filter(Boolean)
  if (!signs.length) return ''
  return `${signs.join(' and ')}. ${signs.length > 1 ? 'These signs are' : 'This sign is'} not in the Word file.`
}

/** What the marks in the text mean, each only when it is there. */
export function legend(shown: 'corrected' | 'original' | 'blocked', blocks: Block[], drawn: Map<number, Drawn>): string {
  const looks = new Set([...drawn.values()].flatMap(({ marks }) => marks.map(({ look }) => look)))
  const lines = new Set([...drawn.values()].map(({ line }) => line))
  if (shown === 'blocked') {
    return looks.size ? 'What failed is marked in solid red.' : 'The problem is not in one place, so nothing is marked.'
  }
  const approved = [
    looks.has('changed') && 'Thin green underline: a change you approved.',
    lines.has('fixed') && 'Pale green line at the side: a font you approved.',
  ]
  if (shown === 'original') {
    return [
      'Your document as you uploaded it. It is never changed.', ...approved,
      approved.some(Boolean) && 'The marked places are different in the corrected copy.', aboutSigns(blocks, drawn),
    ].filter(Boolean).join(' ')
  }
  const open = [looks.has('fix') && 'green', looks.has('flag') && 'amber', lines.has('open') && 'a green line at the side']
    .filter((name) => name !== false)
  return [
    ...approved, open.length > 0 && `${capital(list(open))}: still open.`,
    looks.has('word') && 'Thick amber underline: to correct in Word.', aboutSigns(blocks, drawn),
  ].filter(Boolean).join(' ')
}
