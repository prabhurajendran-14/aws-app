/** The browser's storage. It can be switched off or full, and then nothing is remembered and the app
 * still works. localStorage is for this browser, sessionStorage for this tab. */

type Kind = 'localStorage' | 'sessionStorage'

function attempt<Value>(work: () => Value): Value | null {
  try {
    return work()
  } catch (error) {
    if (error instanceof DOMException) return null // refused, for example by a privacy setting
    throw error
  }
}

export const read = (kind: Kind, key: string): string | null => attempt(() => window[kind].getItem(key))
export const write = (kind: Kind, key: string, value: string) => attempt(() => window[kind].setItem(key, value))
export const remove = (kind: Kind, key: string) => attempt(() => window[kind].removeItem(key))
