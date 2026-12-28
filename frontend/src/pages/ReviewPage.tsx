import { useContext, useEffect, useState } from 'react'
import { checkAgain, getReport, getReview, isClearNo, whenReady, type ApiError } from '../api/client'
import { Checking } from '../components/Checking'
import { Deleted } from '../components/DeleteDocument'
import { Opening } from '../components/Opening'
import { Button } from '../components/ui/button'
import { Home } from '../lib/home'
import type { Shown } from '../lib/tour'
import type { Deletion, Report, Review } from '../types/api'
import { OpenReview } from './OpenReview'

/** Why the document is not shown, and what the button under it does. */
type Problem = { message: string; next?: 'wait' | 'check again' }

type Props = {
  runId: string
  check?: string // the opened one
  findingId?: number
  wanted?: Shown // what the tour talks about
}

/** Waits for the check of the document, and then opens it. */
export function ReviewPage({ runId, check, findingId, wanted }: Props) {
  const [opened, setOpened] = useState<{ review: Review; report: Report }>()
  const [checking, setChecking] = useState(false)
  const [silent, setSilent] = useState(false)
  const [problem, setProblem] = useState<Problem>()
  const [deleted, setDeleted] = useState<Deletion['state']>()
  const { endTour } = useContext(Home)
  const [round, setRound] = useState(0) // of waiting. Both buttons start a new one

  useEffect(() => {
    const leaving = new AbortController()
    async function open() {
      const { state, message } = await whenReady(runId, leaving.signal, (now) => {
        setSilent(now === 'silent')
        if (now === 'checking') setChecking(true)
      })
      if (state !== 'ready') {
        setProblem({
          message: message ?? 'This document could not be checked.', next: state === 'failed' ? 'check again' : undefined,
        })
        return
      }
      const [review, report] = await Promise.all([getReview(runId), getReport(runId)])
      if (!leaving.signal.aborted) setOpened({ review, report })
    }
    open().catch((error: ApiError) => {
      if (!leaving.signal.aborted) setProblem({ message: error.message, next: isClearNo(error) ? undefined : 'wait' })
    })
    return () => leaving.abort()
  }, [runId, round])

  function wait() {
    setProblem(undefined)
    setSilent(false)
    setChecking(true)
    setRound((number) => number + 1)
  }

  async function startAgain() {
    setProblem(undefined)
    setSilent(false)
    setChecking(true)
    try {
      await checkAgain(runId)
    } catch (reason) {
      const error = reason as ApiError
      if (error.status !== 409) { // 409: someone else was first, so wait for their check
        const isOver = isClearNo(error) && error.status !== 429 // 429: too many checks now, so try again later
        setProblem({ message: error.message, next: isOver ? undefined : 'check again' })
        return
      }
    }
    wait()
  }

  if (deleted) return <Deleted state={deleted} />
  if (opened) {
    return (
      <OpenReview
        first={opened.review} report={opened.report} check={check} findingId={findingId} wanted={wanted}
        onDeleted={(state) => { setDeleted(state); endTour() }}
      />
    )
  }
  return (
    <Opening
      page="Review" waiting="Opening your document…" silent={silent} problem={problem?.message ?? ''}
      action={problem?.next && (problem.next === 'wait'
        ? <Button type="button" onClick={wait}>Try again</Button>
        : <Button type="button" onClick={startAgain}>Check again</Button>)}
    >
      {checking && <Checking />}
    </Opening>
  )
}
