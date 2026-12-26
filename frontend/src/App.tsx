import { useSyncExternalStore } from 'react'
import { pageAt } from './lib/address'
import { ReviewPage } from './pages/ReviewPage'
import { UploadPage } from './pages/UploadPage'

function onAddressChange(update: () => void) {
  window.addEventListener('hashchange', update)
  return () => window.removeEventListener('hashchange', update)
}

export default function App() {
  const page = pageAt(useSyncExternalStore(onAddressChange, () => window.location.hash))
  return page.name === 'review' ? <ReviewPage key={page.runId} runId={page.runId} /> : <UploadPage />
}
