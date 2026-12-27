import { expect, test } from 'vitest'
import { downloadAddress, pageAt, reportAddress, reviewAddress } from './address'
import { rememberReviewer, reviewerName } from './reviewer'

test('the address of a review leads back to it', () => {
  expect(reviewAddress('run-1')).toBe('#/review/run-1')
  expect(pageAt(reviewAddress('a/b c'))).toEqual({ name: 'review', runId: 'a/b c' })
  expect(pageAt(downloadAddress('a/b c'))).toEqual({ name: 'download', runId: 'a/b c' })
  expect(pageAt(reportAddress('a/b c'))).toEqual({ name: 'report', runId: 'a/b c' })
})

test.each(['', '#/', '#/review/', '#/something-else', '#/review/%'])('"%s" is the upload page', (hash) => {
  expect(pageAt(hash)).toEqual({ name: 'upload' })
})

test('the reviewer is remembered without spaces around the name', () => {
  expect(reviewerName()).toBe('')
  rememberReviewer('  Asha Example ')
  expect(reviewerName()).toBe('Asha Example')
})
