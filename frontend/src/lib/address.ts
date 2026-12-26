/** Page addresses come after the #, so they never clash with the API's own /runs/... addresses. */

export type Page = { name: 'upload' } | { name: 'review'; runId: string }

export const UPLOAD_ADDRESS = '#/'

export function reviewAddress(runId: string): string {
  return `#/review/${encodeURIComponent(runId)}`
}

/** An address that makes no sense is the upload page. */
export function pageAt(hash: string): Page {
  const runId = /^#\/review\/([^/]+)$/.exec(hash)?.[1]
  if (!runId) return { name: 'upload' }
  try {
    return { name: 'review', runId: decodeURIComponent(runId) }
  } catch (error) {
    if (error instanceof URIError) return { name: 'upload' }
    throw error
  }
}
