/** The sample document of the tour, with an API that remembers the decisions. */
import { screen, waitFor, within } from '@testing-library/react'
import { expect, vi } from 'vitest'
import { nameOf, partsOf } from './lib/spotlight'
import { STEPS } from './lib/tour'
import { madeUpCheck, madeUpFinding, madeUpResult, ready, REPORT } from './test-api'
import { by, CHANGES, FLAG, FONT, REVIEW, user } from './test-review'
import type { Action, Review } from './types/api'

const party = madeUpFinding({
  id: 4, skill: 'party_names', paragraph_index: 2, quote: 'Example Ltd', issue: 'The name is written in another way.',
  suggested_fix: 'Use the full name.', start: 0, end: 11, highlight_start: 0, highlight_end: 11, ...FLAG,
  actions: ['correct_in_word', 'not_a_problem'],
})
/** A second one in its check, so that a decision on the first has a next one. */
const otherFont = madeUpFinding({ ...FONT, id: 10, paragraph_index: 2, quote: 'Example Ltd agrees.', after: 'Example Ltd agrees.', end: 19, highlight_end: 19 })
export const SAMPLE: Review = {
  ...REVIEW, saved_ai_answers: true,
  blocks: [...REVIEW.blocks, { type: 'paragraph', index: 2, text: 'Example Ltd agrees.', heading_level: null, fonts: [] }],
  findings: [...REVIEW.findings, party, FONT, otherFont],
  checks: [
    ...REVIEW.checks.filter(({ skill }) => skill !== 'font_and_size'),
    madeUpCheck({ skill: 'font_and_size', name: 'Font and size', total: 2, left: 2 }),
    madeUpCheck({ skill: 'party_names', name: 'Party names', by_ai: true, status: 'needs_you' }),
  ],
}
export const OWN: Review = { ...REVIEW, run_id: 'run-2', document: 'own.docx' }

type Request = { action: Exclude<Action, 'undo'> | 'undo'; finding_ids: number[]; reviewer: string }

/** Answers like the real API, for the sample (run-1) and an uploaded document (run-2). */
export function rememberingApi() {
  let review = SAMPLE
  const decisions: Request[] = []
  const decide = ({ action, finding_ids, reviewer }: Request) => {
    const findings = review.findings.map((finding) => {
      if (!finding_ids.includes(finding.id)) return finding
      if (action === 'undo') return SAMPLE.findings.find(({ id }) => id === finding.id)!
      const changes = action === 'accept' ? CHANGES[finding.id] ?? [] : []
      return { ...finding, actions: ['undo' as const], decision: { ...by(action), reviewer, at: '2026-12-27T10:00:00+00:00' }, changes }
    })
    const left = (skill: string) => findings.filter((finding) => finding.skill === skill && !finding.decision).length
    review = { ...review, findings, checks: review.checks.map((check) => ({ ...check, left: left(check.skill) })) }
    return review
  }
  const fetch = vi.fn<typeof globalThis.fetch>(async (address, options) => {
    const undecided = review.findings.filter((finding) => !finding.decision).map(({ id }) => id)
    switch (String(address)) {
      case '/sample': review = SAMPLE; return Response.json({ run_id: 'run-1' })
      case '/runs/run-1/review': return Response.json(review)
      case '/runs/run-1/result': return Response.json(madeUpResult({
        result: undecided.length ? 'draft' : 'ready', undecided, not_checked: REPORT.not_checked,
      }))
      case '/runs/run-1/decisions': {
        const request = JSON.parse(options?.body as string) as Request
        decisions.push(request)
        return Response.json(decide(request))
      }
      case '/runs/run-1/preview': return Response.json({ final_text: JSON.parse(options?.body as string).text })
      case '/check': return Response.json({ run_id: 'run-2' }, { status: 202 })
      case '/runs/run-1/status': case '/runs/run-2/status': return ready()
      case '/runs/run-2/review': return Response.json(OWN)
      case '/runs/run-1': case '/runs/run-2': return Response.json(REPORT)
      case '/help': return Response.json({ checks: [], known_limits: [], max_file_mb: 10, max_paragraphs: 2000 })
      default: throw new Error(`The test has no answer for ${String(address)}`)
    }
  })
  vi.stubGlobal('fetch', fetch)
  return { fetch, decisions }
}

export const card = () => screen.queryByRole('region', { name: 'Tour' })
export const inCard = (name: string) => within(card()!).queryByRole('button', { name })
export const next = (name = 'Next') => user.click(inCard(name)!)
export const title = () => within(card()!).getByRole('heading').textContent
export const words = () => within(card()!).getByRole('heading').nextElementSibling!.textContent!

/** The parts that are bright now. */
export function lit(): HTMLElement[] {
  const shown = document.querySelector('[data-tour-spotlight]')?.hasAttribute('data-lit')
  const step = STEPS.find((one) => one.title === card()?.querySelector('h2')?.textContent)
  return shown && step ? partsOf(step) : []
}
export const litButtons = () => lit().flatMap((part) =>
  [part, ...part.querySelectorAll('*')].filter((element) => element.matches('button, a, [role=button]'))
    .map(nameOf))

/** Goes on with Next, or back with Back, until this step, counted from 1. */
export async function goTo(number: number, way = 'Next') {
  while (!within(card()!).queryByText(`${number} of ${STEPS.length}`)) {
    await next(way)
    await waitFor(() => expect(lit()).not.toEqual([]))
  }
}
