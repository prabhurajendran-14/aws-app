import { useEffect, useState } from 'react'
import { canTryAgain, getResult, getReview, type ApiError } from '../api/client'
import type { Result, Review } from '../types/api'

export type Opened = { review: Review; result: Result }

/** Loads the review and the checked copy of one document. The problem is safe to show. again: when it can help. */
export function useResult(runId: string): { opened?: Opened; problem: string; again?: () => void } {
  const [opened, setOpened] = useState<Opened>()
  const [problem, setProblem] = useState<ApiError>()
  const [round, setRound] = useState(0)
  useEffect(() => {
    let left = false
    Promise.all([getReview(runId), getResult(runId)]).then(
      ([review, result]) => { if (!left) setOpened({ review, result }) },
      (error: ApiError) => { if (!left) setProblem(error) },
    )
    return () => { left = true }
  }, [runId, round])

  function again() {
    setProblem(undefined)
    setRound((number) => number + 1)
  }
  return { opened, problem: problem?.message ?? '', again: problem && canTryAgain(problem) ? again : undefined }
}
