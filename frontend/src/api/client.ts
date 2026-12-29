/** Every call to the API. No other file uses fetch or knows an API address. */
import type {
  DecisionRequest, Deletion, DocumentType, FontChoice, Help, Original, Report, Result, Review, RunStatus,
} from '../types/api'

const NO_ANSWER = 'The server did not answer. Check that it is running, then try again.'
const TOO_LONG = 'This is taking too long. Try again later.'
const ACCESS = '/access'
const UPLOAD_LIMIT = 2 * 60_000 // milliseconds
const LIMIT = 30_000
// While waiting for a check
const ASK_EVERY = 2_000
const STATUS_LIMIT = 10_000 // for one answer
const SILENT_NOTICE = 6_000 // without any answer
const SILENT_LIMIT = 60_000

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

/** The server did answer, and asking again would not change it. */
export function isClearNo({ status }: ApiError): boolean {
  return status >= 400 && status < 500
}

/** The same can work in a minute. 429: too much was asked at once. */
export function canTryAgain(error: ApiError): boolean {
  return !isClearNo(error) || error.status === 429
}

/** The server wants the access code. */
export type CodeNeeded = {
  message: string // when it refused something, or '' when nothing was refused yet
  runId?: string // the document that it did not open
  tourOver?: boolean // the visitor took the tour without the code, and it does not open this document, or no longer
}
type Listener = (needed: CodeNeeded) => void
const listeners = new Set<Listener>()

/** Hears when the server wants the access code. Gives a function that stops listening. */
export function onCodeNeeded(listener: Listener): () => void {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

function codeNeeded(needed: CodeNeeded) {
  for (const listener of listeners) listener(needed)
}

/** The server wants the access code first. onCodeNeeded has already told the app, which asks for it. */
export function isCodeNeeded(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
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
  if (response.status === 401 && address !== ACCESS) {
    const runId = /^\/runs\/([^/]+)/.exec(address)?.[1]
    codeNeeded({ message: body.detail, runId: runId && decodeURIComponent(runId), tourOver: body.tour_over })
  }
  if (!response.ok) throw new ApiError(body.detail ?? NO_ANSWER, response.status, body.finding_ids)
  return body
}

/** Finds out whether this browser still has to send the access code, and tells onCodeNeeded if so.
 *  Without an answer nothing happens: the next real request finds out. */
export async function checkAccess(): Promise<void> {
  try {
    if ((await request<{ needed: boolean }>(ACCESS, LIMIT)).needed) codeNeeded({ message: '' })
  } catch (error) {
    if (!(error instanceof ApiError)) throw error
  }
}

/** Sends the access code. The browser then has a cookie, which this page cannot read, and sends it by itself. */
export async function enterCode(code: string): Promise<void> {
  await request(ACCESS, LIMIT, sending({ code }))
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
 * Asks every two seconds until the check of a document has ended, and gives how.
 *
 * onNews hears "checking" with every answer that says so, and "silent" once when there has been no answer
 * for six seconds. A new version of the app may just be starting, so only a minute without an answer is an
 * error. A clear no is one at once. Ends with an error as well when the person has left.
 */
export async function whenReady(
  runId: string, left: AbortSignal, onNews: (now: 'checking' | 'silent') => void,
): Promise<RunStatus> {
  let silence: { since: number; notice: ReturnType<typeof setTimeout> } | undefined
  function answered() {
    clearTimeout(silence?.notice)
    silence = undefined
  }
  left.addEventListener('abort', answered)
  try {
    while (true) {
      silence ??= { since: performance.now(), notice: setTimeout(() => onNews('silent'), SILENT_NOTICE) }
      try {
        const status = await request<RunStatus>(`${run(runId)}/status`, STATUS_LIMIT)
        left.throwIfAborted()
        answered()
        if (status.state !== 'checking') return status
        onNews('checking')
      } catch (error) {
        left.throwIfAborted()
        if (isClearNo(error as ApiError)) throw error
        if (silence && performance.now() - silence.since >= SILENT_LIMIT) throw error
      }
      await new Promise((resolve) => setTimeout(resolve, ASK_EVERY))
      left.throwIfAborted()
    }
  } finally {
    answered()
    left.removeEventListener('abort', answered)
  }
}

/** Whether this browser may still open the document. If not, it ends with an error, and onCodeNeeded hears why. */
export async function checkOpen(runId: string): Promise<void> {
  await request(`${run(runId)}/status`, LIMIT)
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

/** The document as it was uploaded, for the preview. */
export function getOriginal(runId: string): Promise<Original> {
  return request(`${run(runId)}/original`, LIMIT)
}

/** Deletes the document and everything taken from it. This cannot be undone. */
export async function deleteDocument(runId: string): Promise<Deletion['state']> {
  return (await request<Deletion>(run(runId), LIMIT, { method: 'DELETE' })).state
}

/** The address of the corrected Word file, for a link. The browser saves it. */
export function correctedUrl(runId: string): string {
  return `${run(runId)}/corrected`
}
