import { useEffect, useState } from 'react'
import { getResult, getReview, type ApiError } from '../api/client'
import type { Result, Review } from '../types/api'

export type Opened = { review: Review; result: Result }

/** Loads the review and the checked copy of one document. The problem is safe to show. */
export function useResult(runId: string): { opened: Opened | undefined; problem: string } {
  const [opened, setOpened] = useState<Opened>()
  const [problem, setProblem] = useState('')
  useEffect(() => {
    let left = false
    Promise.all([getReview(runId), getResult(runId)]).then(
      ([review, result]) => { if (!left) setOpened({ review, result }) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [runId])
  return { opened, problem }
}
