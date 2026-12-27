/** Page addresses come after the #, so they never clash with the API's own /runs/... addresses. */

export type Page = { name: 'upload' | 'help' } | { name: 'review' | 'download' | 'report'; runId: string }

export const UPLOAD_ADDRESS = '#/'
export const HELP_ADDRESS = '#/help'

export function reviewAddress(runId: string): string {
  return `#/review/${encodeURIComponent(runId)}`
}

export function downloadAddress(runId: string): string {
  return `#/download/${encodeURIComponent(runId)}`
}

export function reportAddress(runId: string): string {
  return `#/report/${encodeURIComponent(runId)}`
}

/** An address that makes no sense is the upload page. */
export function pageAt(hash: string): Page {
  if (hash === HELP_ADDRESS) return { name: 'help' }
  const [, name, runId] = /^#\/(review|download|report)\/([^/]+)$/.exec(hash) ?? []
  if (!runId) return { name: 'upload' }
  try {
    return { name: name as 'review' | 'download' | 'report', runId: decodeURIComponent(runId) }
  } catch (error) {
    if (error instanceof URIError) return { name: 'upload' }
    throw error
  }
}
