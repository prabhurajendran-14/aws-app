/** Every call to the API. No other file uses fetch or knows an API address. */
import type { DecisionRequest, DocumentType, FontChoice, Help, Report, Result, Review } from '../types/api'

const NO_ANSWER = 'The server did not answer. Check that it is running, then try again.'
const TOO_LONG = 'This is taking too long. Try again later.'
const CHECK_LIMIT = 10 * 60_000 // milliseconds
const LIMIT = 30_000

/** A failed call. The message is safe to show to the user. */
export class ApiError extends Error {
  status: number // 0 when there was no usable answer
  findingIds: number[]

  constructor(message: string, status = 0, findingIds: number[] = [], cause?: unknown) {
    super(message, { cause })
    this.status = status
    this.findingIds = findingIds
  }
}

async function request<Answer>(address: string, limit: number, options: RequestInit = {}): Promise<Answer> {
  let response: Response
  let body
  try {
    response = await fetch(address, { ...options, signal: AbortSignal.timeout(limit) })
    body = await response.json()
  } catch (error) {
    const late = error instanceof DOMException && error.name === 'TimeoutError'
    throw new ApiError(late ? TOO_LONG : NO_ANSWER, 0, [], error)
  }
  if (!response.ok) {
    // A refused upload has its message in "error", everything else in "detail".
    throw new ApiError(body.error ?? body.detail ?? NO_ANSWER, response.status, body.finding_ids)
  }
  return body
}

/**
 * Checks a document and gives its run ID when the check is finished.
 *
 * Today /check answers only then. When it answers at once, as planned for AWS, this function
 * asks "is it ready?" until it is. The pages do not change.
 */
export async function checkDocument(file: File, documentType: DocumentType, font: FontChoice): Promise<string> {
  const body = new FormData()
  body.set('file', file)
  body.set('document_type', documentType)
  body.set('font', font)
  const report = await request<{ run_id: string }>('/check', CHECK_LIMIT, { method: 'POST', body })
  return report.run_id
}

/** The parts of the Help page that depend on the checks and the settings. */
export function getHelp(): Promise<Help> {
  return request('/help', LIMIT)
}

/** Checks the sample document of the tour and gives its run ID. The server knows which one, so nothing is sent. */
export async function openSample(): Promise<string> {
  const answer = await request<{ run_id: string }>('/sample', LIMIT, { method: 'POST' })
  return answer.run_id
}

const run = (runId: string) => `/runs/${encodeURIComponent(runId)}`
const sending = (body: object): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export function getReview(runId: string): Promise<Review> {
  return request(`${run(runId)}/review`, LIMIT)
}

export function getReport(runId: string): Promise<Report> {
  return request(run(runId), LIMIT)
}

/** Saves one action for all the findings, or for none of them, and gives the whole review as it is now. */
export function decide(runId: string, decision: DecisionRequest): Promise<Review> {
  return request(`${run(runId)}/decisions`, LIMIT, sending(decision))
}

/** The final text of a typed replacement, with the right spaces. Nothing is saved. */
export async function previewReplacement(runId: string, findingId: number, text: string): Promise<string> {
  const body = { finding_id: findingId, text }
  const answer = await request<{ final_text: string }>(`${run(runId)}/preview`, LIMIT, sending(body))
  return answer.final_text
}

/** Makes the corrected copy and checks it. */
export function getResult(runId: string): Promise<Result> {
  return request(`${run(runId)}/result`, LIMIT)
}

/** The address of the corrected Word file, for a link. The browser saves it. */
export function correctedUrl(runId: string): string {
  return `${run(runId)}/corrected`
}
