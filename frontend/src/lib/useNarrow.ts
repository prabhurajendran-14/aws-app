import { useSyncExternalStore } from 'react'

const NARROW = '(max-width: 1029px)' // no room for a panel beside the document

function onChange(update: () => void) {
  const query = window.matchMedia(NARROW)
  query.addEventListener?.('change', update)
  return () => query.removeEventListener?.('change', update)
}

export const useNarrow = () => useSyncExternalStore(onChange, () => window.matchMedia(NARROW).matches)
