import type { ParagraphBlock, Result, Review, ReviewFinding } from '../types/api'

export const RESULTS = {
  ready: { name: 'Ready', title: 'Ready to download', look: 'fix', edge: 'border-l-primary', text: 'text-done' },
  draft: { name: 'Draft', title: 'Draft is ready to download', look: 'flag', edge: 'border-l-flag', text: 'text-flag' },
  blocked: { name: 'Blocked', title: 'Download blocked', look: 'stop', edge: 'border-l-stop', text: 'text-stop' },
} as const

export const SAFETY = {
  same_words: { name: 'Only approved text changes', failed: 'The text is not what you approved.' },
  same_document: { name: 'Word file structure preserved', failed: 'The file does not open, or something else in it has changed.' },
  checklist_again: { name: 'Approved fixes verified', failed: 'A fix did not work, or caused a new problem.' },
}

export const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`

/** How many fixes were accepted, and how many replacements were typed. */
export function changesIn(review: Review): { fixes: number; typed: number } {
  const count = (action: string) => review.findings.filter(({ decision }) => decision?.action === action).length
  return { fixes: count('accept'), typed: count('replace') }
}

/** The result in a few short sentences. */
export function summary(result: Result, { fixes, typed }: { fixes: number; typed: number }): string {
  if (result.result === 'blocked') return 'A safety check failed, so you cannot download this copy yet.'
  const parts = [
    fixes && `applied ${plural(fixes, 'fix', 'fixes')}`, typed && `used your wording in ${plural(typed, 'place')}`,
  ].filter(Boolean)
  const made = parts.length ? `We ${parts.join(' and ')}.` : 'We changed nothing in this document.'
  const inWord = result.correct_in_word.length
  const later = inWord ? ` ${plural(inWord, 'finding is', 'findings are')} left to correct in Word.` : ''
  if (result.result === 'ready') return `${made}${parts.length ? ' Nothing else in the text has changed.' : ''}${later}`
  const open = result.undecided.length
  const why = open ? `${plural(open, 'finding still needs', 'findings still need')} a decision` : 'Some checks did not run'
  return `${made} ${why}, so this is not the final version.${later}`
}

/** Where the approved changes are in the new text of a paragraph. Their places from the API are those in the original. */
export function changedPlaces({ index }: ParagraphBlock, findings: ReviewFinding[]): { start: number; end: number }[] {
  const here = findings.filter(({ paragraph_index, changes }) => paragraph_index === index && changes.length)
  const all = here.flatMap(({ changes }) => changes)
  const now = (place: number) => place + all.filter(({ end }) => end <= place)
    .reduce((more, { start, end, text }) => more + text.length - (end - start), 0)
  return here.map((finding) => ({
    start: now(Math.min(finding.highlight_start, ...finding.changes.map(({ start }) => start))),
    end: now(Math.max(finding.highlight_end, ...finding.changes.map(({ end }) => end))),
  }))
}
