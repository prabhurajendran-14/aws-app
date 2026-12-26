/** Stands in for the API in tests. Each address gets one answer, or a promise of one. */
import { vi } from 'vitest'

export function apiAnswers(answers: Record<string, () => Response | Promise<Response>>) {
  const fetch = vi.fn<typeof globalThis.fetch>(async (address) => {
    const answer = answers[String(address)]
    if (!answer) throw new Error(`The test has no answer for ${String(address)}`)
    return answer()
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}
