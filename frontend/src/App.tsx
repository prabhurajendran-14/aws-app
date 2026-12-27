import { useEffect, useState, useSyncExternalStore } from 'react'
import { TourCard } from './components/TourCard'
import { downloadAddress, pageAt, reportAddress, reviewAddress, UPLOAD_ADDRESS } from './lib/address'
import { keepTour, keptTour, STEPS, stepOn, type Chosen, type Step } from './lib/tour'
import { DownloadPage } from './pages/DownloadPage'
import { HelpPage } from './pages/HelpPage'
import { ReportPage } from './pages/ReportPage'
import { ReviewPage } from './pages/ReviewPage'
import { UploadPage } from './pages/UploadPage'

function onAddressChange(update: () => void) {
  window.addEventListener('hashchange', update)
  return () => window.removeEventListener('hashchange', update)
}

const ADDRESSES: Record<Step['page'], (runId: string) => string> = {
  upload: () => UPLOAD_ADDRESS, review: reviewAddress, download: downloadAddress, report: reportAddress,
}

export default function App() {
  const page = pageAt(useSyncExternalStore(onAddressChange, () => window.location.hash))
  const [kept] = useState(keptTour) // from before a refresh
  const [tour, setTour] = useState<{ runId: string; at: number } | undefined>(kept)
  const [chosen, setChosen] = useState<Chosen>(kept?.chosen ?? {}) // on the Upload page, by the user
  const [finished, setFinished] = useState(false) // the tour, just now
  if (finished && page.name !== 'upload') setFinished(false)
  if (tour && 'runId' in page && page.runId !== tour.runId) setTour(undefined) // another document ends the tour
  useEffect(() => keepTour(tour && { runId: tour.runId, at: tour.at, chosen }), [tour, chosen])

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
  const onTour = (runId: string) => show(runId, 0)

  function opened() {
    switch (page.name) {
      case 'review': return <ReviewPage key={page.runId} runId={page.runId} wanted={STEPS[at]?.select} />
      case 'download': return <DownloadPage key={page.runId} runId={page.runId} />
      case 'report': return <ReportPage key={page.runId} runId={page.runId} />
      case 'help': return <HelpPage onTour={onTour} />
      case 'upload': return (
        <UploadPage chosen={chosen} onChoose={setChosen} touring={at >= 0} finished={finished} onTour={onTour} />
      )
    }
  }

  return (
    <>
      {opened()}
      {/* Last on the page, so that Shift+Tab from the card reaches the decision buttons. */}
      {tour && at >= 0 && (
        <TourCard
          key={`tour of ${tour.runId}`} step={STEPS[at]} number={at + 1} count={STEPS.length}
          onMove={(steps) => show(tour.runId, at + steps)} onClose={() => setTour(undefined)} onFinish={finish}
        />
      )}
    </>
  )
}
