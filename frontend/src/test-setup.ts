import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom draws nothing, so it cannot scroll.
Element.prototype.scrollIntoView = vi.fn()

afterEach(() => {
  cleanup()
  localStorage.clear()
  window.location.hash = ''
  vi.unstubAllGlobals()
})
