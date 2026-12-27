import type { Result, Review } from '../types/api'

export const RESULTS = {
  ready: { name: 'Ready', band: 'bg-done', text: 'text-done' },
  draft: { name: 'Draft', band: 'bg-draft', text: 'text-draft' },
  blocked: { name: 'Blocked', band: 'bg-flag', text: 'text-flag' },
}

export const SAFETY = {
  same_words: { name: 'Same words', failed: 'The text is not what you approved.' },
  same_document: { name: 'Same document', failed: 'The file does not open, or something else in it has changed.' },
  checklist_again: { name: 'Checklist again', failed: 'A fix did not work, or caused a new problem.' },
}

export const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`

/** How many fixes were accepted, and how many replacements were typed. */
export function changesIn(review: Review): { fixes: number; typed: number } {
  const count = (action: string) => review.findings.filter(({ decision }) => decision?.action === action).length
  return { fixes: count('accept'), typed: count('replace') }
}

/** The result in one or two sentences. */
export function summary(result: Result, { fixes, typed }: { fixes: number; typed: number }): string {
  if (result.result === 'blocked') return 'A safety check failed, so you cannot download this copy yet.'
  const parts = [fixes && plural(fixes, 'fix', 'fixes'), typed && `your ${plural(typed, 'text change')}`].filter(Boolean)
  const made = parts.length ? `We made ${parts.join(' and ')}.` : 'We changed nothing in this document.'
  if (result.result === 'ready') return parts.length ? `${made} Nothing else in the text has changed.` : made
  const open = result.undecided.length
  const why = open ? `${plural(open, 'item still needs', 'items still need')} a decision` : 'Some checks did not run'
  return `${made} ${why}, so this is not the final version.`
}
