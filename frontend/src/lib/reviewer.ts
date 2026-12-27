/** The reviewer's name, remembered in this browser. It is not checked, because there is no sign-in. */
import type { Review } from '../types/api'
import { read, write } from './storage'

const KEY = 'docqa.reviewer'
const GUEST = 'Tour guest'

export function reviewerName(): string {
  return read('localStorage', KEY) ?? ''
}

/** The sample document of the tour needs no name. The guest's name is never remembered. */
export function reviewerOf(review: Review): string {
  return reviewerName() || (review.saved_ai_answers ? GUEST : '')
}

export function rememberReviewer(name: string): void {
  write('localStorage', KEY, name.trim())
}
