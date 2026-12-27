import { cleanup, configure } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'

// How long findBy and waitFor keep looking. The usual second is short on a busy computer.
configure({ asyncUtilTimeout: 5000 })

// jsdom draws nothing, so it cannot scroll.
Element.prototype.scrollIntoView = vi.fn()

// Nor does it know when something changes size.
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

/** Whether the person has "reduce motion" switched on. The tests do, unless they are about movement. */
export function reduceMotion(on: boolean) {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: on && query.includes('reduce') }))
}

beforeEach(() => reduceMotion(true))

afterEach(() => {
  cleanup()
  localStorage.clear()
  sessionStorage.clear()
  window.location.hash = ''
  vi.unstubAllGlobals()
})
