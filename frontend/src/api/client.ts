/** Every call to the API. No other file uses fetch or knows an API address. */
import type {
  DecisionRequest, DocumentType, FontChoice, Help, Report, Result, Review, RunStatus,
} from '../types/api'

const NO_ANSWER = 'The server did not answer. Check that it is running, then try again.'
const TOO_LONG = 'This is taking too long. Try again later.'
const UPLOAD_LIMIT = 2 * 60_000 // milliseconds
const LIMIT = 30_000
const ASK_EVERY = 2_000
const MOST_FAILURES = 5 // in a row, while waiting for a check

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
  if (!response.ok) throw new ApiError(body.detail ?? NO_ANSWER, response.status, body.finding_ids)
  return body
}

/** Uploads a document and gives its run ID. The check begins after that: whenReady waits for it. */
export async function checkDocument(file: File, documentType: DocumentType, font: FontChoice): Promise<string> {
  const body = new FormData()
  body.set('file', file)
  body.set('document_type', documentType)
  body.set('font', font)
  const answer = await request<{ run_id: string }>('/check', UPLOAD_LIMIT, { method: 'POST', body })
  return answer.run_id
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

/**
 * Asks every two seconds until the check of a document has ended, and gives how. onChecking is called
 * each time that it has not. A request without an answer may be a new version of the app that is just
 * starting, so only the fifth in a row is an error. Ends with an error as well when the person has left.
 */
export async function whenReady(runId: string, left: AbortSignal, onChecking: () => void): Promise<RunStatus> {
  for (let failures = 0; ;) {
    try {
      const status = await request<RunStatus>(`${run(runId)}/status`, LIMIT)
      left.throwIfAborted()
      if (status.state !== 'checking') return status
      failures = 0
      onChecking()
    } catch (error) {
      left.throwIfAborted()
      const { status } = error as ApiError
      failures += 1
      if ((status >= 400 && status < 500) || failures === MOST_FAILURES) throw error // the server did say no
    }
    await new Promise((resolve) => setTimeout(resolve, ASK_EVERY))
    left.throwIfAborted()
  }
}

/** Begins a failed check again, with the document that the server still has. */
export async function checkAgain(runId: string): Promise<void> {
  await request(`${run(runId)}/check`, LIMIT, { method: 'POST' })
}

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
