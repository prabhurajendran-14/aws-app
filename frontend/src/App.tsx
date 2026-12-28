import { useEffect, useState, useSyncExternalStore } from 'react'
import { onCodeNeeded } from './api/client'
import { AccessForm } from './components/AccessForm'
import { TourCard } from './components/TourCard'
import { TourClosed } from './components/TourClosed'
import { downloadAddress, pageAt, reportAddress, reviewAddress, UPLOAD_ADDRESS } from './lib/address'
import { Home } from './lib/home'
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
  const address = useSyncExternalStore(onAddressChange, () => window.location.hash)
  const page = pageAt(address)
  const [kept] = useState(keptTour) // from before a refresh
  const [tour, setTour] = useState<{ runId: string; at: number } | undefined>(kept)
  const [chosen, setChosen] = useState<Chosen>(kept?.chosen ?? {}) // on the Upload page, by the user
  // What the user did just now, until they go to another page.
  const [left, setLeft] = useState<{ by: 'finish' | 'home' | 'close'; at: string }>()
  if (left && left.at !== address) setLeft(undefined)
  if (tour && 'runId' in page && page.runId !== tour.runId) setTour(undefined) // another document ends the tour
  useEffect(() => keepTour(tour && { runId: tour.runId, at: tour.at, chosen }), [tour, chosen])
  // Why the server wants the access code. Only the Upload page shows the reason, at its own field.
  const [codeNeeded, setCodeNeeded] = useState<string>()
  useEffect(() => onCodeNeeded((message) => {
    // The tour can be started on the Help page too, which then goes to the Upload page. A question whether the
    // code is needed has no message, and does not take away an earlier one.
    const isShown = ['upload', 'help'].includes(pageAt(window.location.hash).name)
    setCodeNeeded((now) => (isShown && message) || now || '')
  }), [])
  const onEntered = () => setCodeNeeded(undefined)
  // The Upload page asks for the code itself, and the Help page is open for everyone.
  const asking = codeNeeded !== undefined && page.name !== 'upload' && page.name !== 'help'

  /** Goes to a step, and to its page. */
  function show(runId: string, at: number) {
    setTour({ runId, at })
    setLeft(undefined)
    const { page: name } = STEPS[at]
    if (name !== page.name) window.location.hash = ADDRESSES[name](runId)
  }

  /** To the Upload page, without the tour. */
  function leave(by: 'finish' | 'home') {
    setTour(undefined)
    setLeft({ by, at: UPLOAD_ADDRESS })
    window.location.hash = UPLOAD_ADDRESS
  }

  function close() {
    setTour(undefined)
    setLeft({ by: 'close', at: address })
  }

  // The user can go to another page without the card, so the address decides which step it is.
  const at = tour ? stepOn(tour.at, page.name) : -1
  const onTour = (runId: string) => show(runId, 0)

  function opened() {
    if (asking) return <AccessForm onEntered={onEntered} />
    switch (page.name) {
      case 'review': return (
        <ReviewPage
          key={page.runId} runId={page.runId} check={page.check} findingId={page.findingId} wanted={STEPS[at]?.select}
        />
      )
      case 'download': return <DownloadPage key={page.runId} runId={page.runId} />
      case 'report': return <ReportPage key={page.runId} runId={page.runId} />
      case 'help': return <HelpPage onTour={onTour} onCodeNeeded={() => { window.location.hash = UPLOAD_ADDRESS }} />
      case 'upload': return (
        <UploadPage
          chosen={chosen} onChoose={setChosen} touring={at >= 0}
          finished={left?.by === 'finish'} cameHome={left?.by === 'home'}
          codeNeeded={codeNeeded} onEntered={onEntered} onTour={onTour}
        />
      )
    }
  }

  return (
    <Home value={{ touring: at >= 0 && !asking, goHome: () => leave('home'), endTour: () => setTour(undefined) }}>
      {opened()}
      {/* Last on the page, so that Shift+Tab from the card reaches the decision buttons. */}
      {tour && at >= 0 && !asking && (
        <TourCard
          key={`tour of ${tour.runId}`} step={STEPS[at]} number={at + 1} count={STEPS.length}
          onMove={(steps) => show(tour.runId, at + steps)} onClose={close} onFinish={() => leave('finish')}
        />
      )}
      {/* Always there, because a screen reader only reads out what is added to it. */}
      <div aria-live="polite">
        {left?.by === 'close' && (
          <TourClosed
            atHome={page.name === 'upload'}
            onGone={() => setLeft((now) => (now?.by === 'close' ? undefined : now))}
          />
        )}
      </div>
    </Home>
  )
}
