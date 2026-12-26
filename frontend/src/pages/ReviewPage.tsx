import { useEffect, useRef, useState } from 'react'
import { getReview, type ApiError } from '../api/client'
import { Message } from '../components/Message'
import { Paper } from '../components/Paper'
import { UPLOAD_ADDRESS } from '../lib/address'
import { reviewerName } from '../lib/reviewer'
import type { Review } from '../types/api'

export function ReviewPage({ runId }: { runId: string }) {
  const [review, setReview] = useState<Review>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let left = false
    getReview(runId).then(
      (answer) => { if (!left) setReview(answer) },
      (error: ApiError) => { if (!left) setProblem(error.message) },
    )
    return () => { left = true }
  }, [runId])

  if (review) return <OpenReview review={review} />
  return (
    <main className="flex flex-col items-start gap-5 px-[clamp(20px,5vw,72px)] py-10">
      <title>Review - AI Document QA</title>
      {problem ? (
        <>
          <Message>{problem}</Message>
          <a href={UPLOAD_ADDRESS} className="text-primary underline hover:text-primary-hover">Check another document</a>
        </>
      ) : (
        <p role="status">Opening your document…</p>
      )}
    </main>
  )
}

function OpenReview({ review }: { review: Review }) {
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => title.current?.focus(), []) // the button that led here is gone
  const reviewer = reviewerName()
  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${review.document} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3.5 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <h1 ref={title} tabIndex={-1} className="min-w-0 text-2xl font-semibold wrap-anywhere outline-none">
          {review.document}
        </h1>
        {reviewer && <p className="text-[15px]">Reviewing as {reviewer}</p>}
      </header>
      <main className="flex flex-1 flex-col items-center bg-desk px-[clamp(14px,2vw,28px)] pt-7 pb-10">
        <div className="flex w-full max-w-4xl flex-col gap-3.5">
          <p className="text-[15px] text-ink-soft">This view shows the text, not the exact page layout.</p>
          <Paper blocks={review.blocks} />
        </div>
      </main>
    </div>
  )
}
