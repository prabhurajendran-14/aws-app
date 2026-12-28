import type { Decision, Review, ReviewFinding } from '../types/api'

/** A font fix has a line beside the paragraph, not a highlight. */
export const isFontFix = (finding: ReviewFinding) => finding.font_after !== null

/** Whether a finding is about spaces only: then its highlight has the words around them too. */
export const isAboutSpaces = (finding: ReviewFinding) =>
  finding.highlight_end - finding.highlight_start > finding.end - finding.start

/** The first one without a decision, or else the first one. */
export const firstOpen = (findings: ReviewFinding[]) => findings.find(({ decision }) => !decision) ?? findings[0]

/** How the text of a finding looks while it is open, and after each decision. */
export function textLook({ kind, decision, changes }: Pick<ReviewFinding, 'kind' | 'decision' | 'changes'>): string {
  const line = 'underline underline-offset-4'
  if (!decision) return kind === 'fix' ? 'bg-fix' : `bg-flag-pale ${line} decoration-flag decoration-[3px]`
  if (changes.length) return `${line} decoration-done decoration-1`
  if (decision.action === 'correct_in_word') return `${line} decoration-flag decoration-[3px]`
  if (decision.action === 'not_a_problem') return `${line} decoration-decided decoration-dotted decoration-2`
  return ''
}

/** The colour of the line beside a paragraph with a wrong font. */
export function fontLineLook(decision: Decision | null): string {
  if (!decision) return 'bg-primary'
  if (decision.action === 'accept') return 'bg-fix'
  return 'bg-transparent group-hover:bg-edge-light group-focus-visible:bg-edge-light'
}

/** What a screen reader says for a finding in the document. */
export function findingLabel({ skill, kind, decision, changes, quote }: ReviewFinding, names: Record<string, string>): string {
  const fixed = changes.length > 0 || decision?.action === 'accept'
  const state = fixed ? ', fixed' : decision ? ', decided' : ''
  return `${names[skill]}, ${kind}${state}: ${decision?.text ?? quote}`
}

/** A decision in words. */
export function decisionText({ action, text }: Decision): string {
  switch (action) {
    case 'accept': return 'Fix applied'
    case 'reject': return 'Original kept'
    case 'correct_in_word': return 'To correct in Word'
    case 'not_a_problem': return 'Kept as written'
    case 'replace': return `Replaced with “${text}”`
  }
}

/** The findings in the order of the document. Of two that start together, the longer one first. */
export function inOrder(findings: ReviewFinding[]): ReviewFinding[] {
  return [...findings].sort((a, b) => a.paragraph_index - b.paragraph_index
    || a.highlight_start - b.highlight_start || b.highlight_end - a.highlight_end || a.id - b.id)
}

const FEW = 5

/** The first few words, for text whose words do not matter. */
export function fewWords(text: string): string {
  const words = text.split(' ')
  return words.slice(0, FEW).join(' ') + (words.length > FEW ? '…' : '')
}

/** What the API offers to apply, of the checks that are rules. */
export function rulesToApply({ checks, findings }: Pick<Review, 'checks' | 'findings'>): ReviewFinding[] {
  const rules = new Set(checks.filter((check) => !check.by_ai).map(({ skill }) => skill))
  return findings.filter(({ skill, actions }) => rules.has(skill) && actions.includes('accept'))
}

export const decidedIn = (findings: ReviewFinding[]) => findings.filter(({ actions }) => actions.includes('undo'))

/** What a document of 2,000 paragraphs asks for: each paragraph finds its own findings at once. */
export type InParagraph = { marked: ReviewFinding[]; others: ReviewFinding[] }

/** The findings of the opened check in each paragraph, and those of other checks that changed its text. */
export function byParagraph(findings: ReviewFinding[], check: string): Map<number, InParagraph> {
  const found = new Map<number, InParagraph>()
  for (const finding of findings) {
    const isMarked = finding.skill === check
    if (!isMarked && !finding.changes.length) continue
    const here = found.get(finding.paragraph_index) ?? { marked: [], others: [] }
    here[isMarked ? 'marked' : 'others'].push(finding)
    found.set(finding.paragraph_index, here)
  }
  return found
}
