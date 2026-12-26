import type { ReviewFinding } from '../types/api'

/** A fix that changes no words is about the font. It has a line beside the paragraph, not a highlight. */
export const isFontFix = (finding: ReviewFinding) => finding.kind === 'fix' && finding.after === finding.quote

/** What a screen reader says for a finding in the document. */
export function findingLabel({ skill, kind, decision, changes, quote }: ReviewFinding, names: Record<string, string>): string {
  const fixed = changes.length > 0 || decision?.action === 'accept'
  const state = fixed ? ', fixed' : decision ? ', decided' : ''
  return `${names[skill]}, ${kind}${state}: ${decision?.text ?? quote}`
}
