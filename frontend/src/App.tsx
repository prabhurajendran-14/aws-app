import { useSyncExternalStore } from 'react'
import { pageAt } from './lib/address'
import { DownloadPage } from './pages/DownloadPage'
import { HelpPage } from './pages/HelpPage'
import { ReportPage } from './pages/ReportPage'
import { ReviewPage } from './pages/ReviewPage'
import { UploadPage } from './pages/UploadPage'

function onAddressChange(update: () => void) {
  window.addEventListener('hashchange', update)
  return () => window.removeEventListener('hashchange', update)
}

export default function App() {
  const page = pageAt(useSyncExternalStore(onAddressChange, () => window.location.hash))
  switch (page.name) {
    case 'review': return <ReviewPage key={page.runId} runId={page.runId} />
    case 'download': return <DownloadPage key={page.runId} runId={page.runId} />
    case 'report': return <ReportPage key={page.runId} runId={page.runId} />
    case 'help': return <HelpPage />
    case 'upload': return <UploadPage />
  }
}
