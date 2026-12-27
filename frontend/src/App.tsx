import { useState, useSyncExternalStore } from 'react'
import { TourCard } from './components/TourCard'
import { downloadAddress, pageAt, reportAddress, reviewAddress, UPLOAD_ADDRESS, type Page } from './lib/address'
import { STEPS, stepOn, type Step } from './lib/tour'
import { DownloadPage } from './pages/DownloadPage'
import { HelpPage } from './pages/HelpPage'
import { ReportPage } from './pages/ReportPage'
import { ReviewPage } from './pages/ReviewPage'
import { UploadPage } from './pages/UploadPage'

function onAddressChange(update: () => void) {
  window.addEventListener('hashchange', update)
  return () => window.removeEventListener('hashchange', update)
}

type OpenedProps = { page: Page; wanted: Step['select']; finished: boolean; onTour: (runId: string) => void }

function Opened({ page, wanted, finished, onTour }: OpenedProps) {
  switch (page.name) {
    case 'review': return <ReviewPage key={page.runId} runId={page.runId} wanted={wanted} />
    case 'download': return <DownloadPage key={page.runId} runId={page.runId} />
    case 'report': return <ReportPage key={page.runId} runId={page.runId} />
    case 'help': return <HelpPage onTour={onTour} />
    case 'upload': return <UploadPage onTour={onTour} finished={finished} />
  }
}

const ADDRESSES: Record<Step['page'], (runId: string) => string> = {
  upload: () => UPLOAD_ADDRESS, review: reviewAddress, download: downloadAddress, report: reportAddress,
}

export default function App() {
  const page = pageAt(useSyncExternalStore(onAddressChange, () => window.location.hash))
  const [tour, setTour] = useState<{ runId: string; at: number }>()
  const [finished, setFinished] = useState(false) // the tour, just now
  if (finished && page.name !== 'upload') setFinished(false)
  if (tour && 'runId' in page && page.runId !== tour.runId) setTour(undefined) // another document ends the tour

  /** Goes to a step, and to its page. */
  function show(runId: string, at: number) {
    setTour({ runId, at })
    setFinished(false)
    const { page: name } = STEPS[at]
    if (name !== page.name) window.location.hash = ADDRESSES[name](runId)
  }

  function finish() {
    setTour(undefined)
    setFinished(true)
    window.location.hash = UPLOAD_ADDRESS
  }

  // The user can go to another page without the card, so the address decides which step it is.
  const at = tour ? stepOn(tour.at, page.name) : -1
  return (
    <>
      <Opened page={page} wanted={STEPS[at]?.select} finished={finished} onTour={(runId) => show(runId, 0)} />
      {/* Last on the page, so that Shift+Tab from the card reaches the decision buttons. */}
      {tour && at >= 0 && (
        <TourCard
          key={tour.runId} step={STEPS[at]} number={at + 1} count={STEPS.length}
          onMove={(steps) => show(tour.runId, at + steps)} onClose={() => setTour(undefined)} onFinish={finish}
        />
      )}
    </>
  )
}
