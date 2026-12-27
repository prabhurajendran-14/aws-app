import type { Review } from '../types/api'

/** Says that the AI results of the tour's sample are saved ones. The API knows which document that is. */
export function SampleNote({ review }: { review: Review }) {
  if (!review.saved_ai_answers) return null
  return (
    <p className="rounded-md bg-panel px-4 py-3 text-[15px]">
      This is the sample document. Its AI results are saved ones from an earlier check, so nothing was sent to the AI.
    </p>
  )
}
