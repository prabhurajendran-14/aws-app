import type { FontPiece, ReviewFinding } from '../types/api'

/** A piece of a paragraph as it is now, with the findings that cover it. The first one gives it its look. */
export type Segment = {
  start: number // in the original text
  text: string
  findings: ReviewFinding[]
  look?: FontPiece // the font and size, when the API gives them
  change?: ReviewFinding // the accepted finding whose new text this is
}

const length = (finding: ReviewFinding) => finding.highlight_end - finding.highlight_start

const covers = (finding: ReviewFinding, place: number) =>
  finding.highlight_start <= place && place < finding.highlight_end

/** The shortest first, because it is the hardest to reach. Of two on the same words, the undecided one. */
const byReach = (a: ReviewFinding, b: ReviewFinding) =>
  length(a) - length(b) || Number(a.decision !== null) - Number(b.decision !== null) || a.id - b.id

/**
 * Cuts the text wherever a finding, the spaces that it is about, an accepted change or a font starts or ends.
 * Accepted changes come from the API and are shown in place of the original text.
 * others: findings that are not marked here. Only the changes they made to the text count.
 */
export function segments(
  text: string, findings: ReviewFinding[], fonts: FontPiece[] = [], others: ReviewFinding[] = [],
): Segment[] {
  const shown = findings.filter((finding) => length(finding) > 0).sort(byReach)
  const changes = [
    ...shown.flatMap((finding) => finding.changes.map((change) => ({ ...change, finding }))),
    ...others.flatMap((finding) => finding.changes.map((change) => ({ ...change, finding: undefined }))),
  ]
  const cuts = new Set([0, text.length])
  for (const finding of shown) {
    for (const cut of [finding.highlight_start, finding.start, finding.end, finding.highlight_end]) cuts.add(cut)
  }
  for (const font of fonts) cuts.add(font.start)
  for (const change of changes) cuts.add(change.start).add(change.end)

  const lookAt = (place: number) => fonts.find((font) => font.start <= place && place < font.end)

  const places = [...cuts].sort((a, b) => a - b)
  const pieces = places.flatMap((start, index): Segment[] => {
    const added = changes.filter((change) => change.start === start && change.end === start).map((change) => ({
      start, text: change.text, change: change.finding,
      look: lookAt(Math.max(start - 1, 0)), // as in Word, added text looks like the text before it
      findings: shown.filter((finding) => finding === change.finding
        || (finding.highlight_start < start && covers(finding, start))),
    }))
    if (index === places.length - 1) return added
    const covering = shown.filter((finding) => covers(finding, start))
    const change = changes.find((change) => change.start <= start && start < change.end)
    const look = lookAt(change?.start ?? start)
    if (!change) return [...added, { start, text: text.slice(start, places[index + 1]), findings: covering, look }]
    // The new text stands where the change starts. The rest of the original words are gone.
    const now = change.start === start ? change.text : ''
    return [...added, { start, text: now, findings: covering, look, change: change.finding }]
  })
  return pieces.filter((piece) => piece.text !== '')
}
