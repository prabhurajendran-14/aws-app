/** The sample document says that its AI results are saved ones. No other document does. */
import { render, screen } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import App from '../App'
import { apiAnswers, madeUpResult, REPORT } from '../test-api'
import { REVIEW } from '../test-review'

const NOTE = 'This is the sample document. Its AI results are saved ones from an earlier check, so nothing was sent to the AI.'

beforeEach(() => localStorage.setItem('docqa.reviewer', 'Asha Example'))

test.each(['review', 'download', 'report'])('the %s page has the note for the sample only', async (page) => {
  let saved = true
  apiAnswers({
    '/runs/run-1/review': () => Response.json({ ...REVIEW, saved_ai_answers: saved }),
    '/runs/run-1/result': () => Response.json(madeUpResult()),
    '/runs/run-1': () => Response.json(REPORT),
  })
  window.location.hash = `#/${page}/run-1`
  const { unmount } = render(<App />)
  const note = await screen.findByText(NOTE)
  expect(note.closest('[class*="print:hidden"]')).toBeNull()
  unmount()

  saved = false
  render(<App />)
  await screen.findByRole('heading', { level: 1 })
  expect(screen.queryByText(NOTE)).toBeNull()
})
