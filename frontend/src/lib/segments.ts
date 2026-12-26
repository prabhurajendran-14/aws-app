import type { ReviewFinding } from '../types/api'

/** A piece of a paragraph, with the findings that cover it. The first one gives it its look. */
export type Segment = { start: number; text: string; findings: ReviewFinding[] }

const length = (finding: ReviewFinding) => finding.highlight_end - finding.highlight_start

/** The shortest first, because it is the hardest to reach. Of two on the same words, the undecided one. */
const byReach = (a: ReviewFinding, b: ReviewFinding) =>
  length(a) - length(b) || Number(a.decision !== null) - Number(b.decision !== null) || a.id - b.id

/** Cuts the text wherever a finding, or the spaces that it is about, start or end. */
export function segments(text: string, findings: ReviewFinding[]): Segment[] {
  const shown = findings.filter((finding) => length(finding) > 0).sort(byReach)
  const cuts = new Set([0, text.length])
  for (const finding of shown) {
    for (const cut of [finding.highlight_start, finding.start, finding.end, finding.highlight_end]) cuts.add(cut)
  }
  const places = [...cuts].sort((a, b) => a - b)
  return places.slice(0, -1).map((start, index) => ({
    start,
    text: text.slice(start, places[index + 1]),
    findings: shown.filter((finding) => finding.highlight_start <= start && start < finding.highlight_end),
  }))
}
