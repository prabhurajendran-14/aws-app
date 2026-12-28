/** Page addresses come after the #, so they never clash with the API's own /runs/... addresses. */

export type Page = { name: 'upload' | 'help' } | { name: 'download' | 'report'; runId: string } | {
  name: 'review'
  runId: string
  check?: string // the opened check. Without one the page shows all checks
  findingId?: number
}

export const UPLOAD_ADDRESS = '#/'
export const HELP_ADDRESS = '#/help'

/** All checks, one opened check, or one finding in it. */
export function reviewAddress(runId: string, check?: string, findingId?: number): string {
  return ['#/review', runId, check, findingId].filter((part) => part !== undefined)
    .map((part, at) => (at ? encodeURIComponent(part) : part)).join('/')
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
  const [, name, runId] = /^#\/(download|report)\/([^/]+)$/.exec(hash) ?? []
  const [, reviewed, check, id] = /^#\/review\/([^/]+)(?:\/([^/]+)(?:\/(\d+))?)?$/.exec(hash) ?? []
  try {
    if (runId) return { name: name as 'download' | 'report', runId: decodeURIComponent(runId) }
    if (!reviewed) return { name: 'upload' }
    return {
      name: 'review', runId: decodeURIComponent(reviewed), check: check && decodeURIComponent(check),
      findingId: id === undefined ? undefined : Number(id),
    }
  } catch (error) {
    if (error instanceof URIError) return { name: 'upload' }
    throw error
  }
}

/** Goes to an address of the same page without a new entry for the browser's Back button. */
export function replaceAddress(address: string): void {
  if (window.location.hash === address) return
  window.history.replaceState(window.history.state, '', address)
  window.dispatchEvent(new HashChangeEvent('hashchange')) // the browser says this only for a link
}
