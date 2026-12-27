import type { Decision, ReviewFinding } from '../types/api'

/** A font fix has a line beside the paragraph, not a highlight. */
export const isFontFix = (finding: ReviewFinding) => finding.font_after !== null

/** What a screen reader says for a finding in the document. */
export function findingLabel({ skill, kind, decision, changes, quote }: ReviewFinding, names: Record<string, string>): string {
  const fixed = changes.length > 0 || decision?.action === 'accept'
  const state = fixed ? ', fixed' : decision ? ', decided' : ''
  return `${names[skill]}, ${kind}${state}: ${decision?.text ?? quote}`
}

/** A decision in words. */
export function decisionText({ action, text }: Decision): string {
  switch (action) {
    case 'accept': return 'Accepted'
    case 'reject': return 'Rejected'
    case 'correct_in_word': return 'To correct in Word'
    case 'not_a_problem': return 'Not a problem'
    case 'replace': return `Changed to “${text}”`
  }
}
