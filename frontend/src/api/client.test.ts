import { afterEach, describe, expect, test, vi } from 'vitest'
import {
  ApiError, checkAgain, checkDocument, decide, getReport, getReview, openSample, previewReplacement, whenReady,
} from './client'

const file = new File(['made up'], 'letter.docx')

function serverAnswers(body: unknown, status = 200) {
  const fetch = vi.fn<typeof globalThis.fetch>(async () => Response.json(body, { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

async function errorFrom(call: Promise<unknown>): Promise<ApiError> {
  const error = await call.then(() => null, (reason: unknown) => reason)
  expect(error).toBeInstanceOf(ApiError)
  return error as ApiError
}

test('a check sends the file and both choices, and gives the run ID', async () => {
  const fetch = serverAnswers({ run_id: 'run-1' }, 202)

  expect(await checkDocument(file, 'us', 'arial_10')).toBe('run-1')

  const [address, options] = fetch.mock.calls[0]
  expect(address).toBe('/check')
  expect(options?.method).toBe('POST')
  const form = options?.body as FormData
  expect(form.get('document_type')).toBe('us')
  expect(form.get('font')).toBe('arial_10')
  expect((form.get('file') as File).name).toBe('letter.docx')
})

test('a review is asked for by run ID, which cannot change the address', async () => {
  const fetch = serverAnswers({ run_id: 'a/../b', document: 'letter.docx', blocks: [] })

  expect((await getReview('a/../b')).document).toBe('letter.docx')
  expect(fetch.mock.calls[0][0]).toBe('/runs/a%2F..%2Fb/review')
})

test('a decision is sent as it is, once, and gives the whole review', async () => {
  const fetch = serverAnswers({ run_id: 'run-1', document: 'letter.docx' })
  const request = { action: 'accept', finding_ids: [3], reviewer: 'Asha Example' } as const

  expect((await decide('run-1', { ...request, finding_ids: [3] })).document).toBe('letter.docx')

  expect(fetch).toHaveBeenCalledTimes(1)
  const [address, options] = fetch.mock.calls[0]
  expect(address).toBe('/runs/run-1/decisions')
  expect(options?.method).toBe('POST')
  expect(new Headers(options?.headers).get('Content-Type')).toBe('application/json')
  expect(JSON.parse(options?.body as string)).toEqual(request)
})

test('a preview sends the typed text and gives the final text', async () => {
  const fetch = serverAnswers({ final_text: 'the Supplier' })
  expect(await previewReplacement('run-1', 3, 'the  Supplier')).toBe('the Supplier')
  const [address, options] = fetch.mock.calls[0]
  expect(address).toBe('/runs/run-1/preview')
  expect(options?.method).toBe('POST')
  expect(JSON.parse(options?.body as string)).toEqual({ finding_id: 3, text: 'the  Supplier' })
})

test('the report of a run', async () => {
  const fetch = serverAnswers({ partial: true, not_checked: [], font_groups: [] })
  expect((await getReport('run-1')).partial).toBe(true)
  expect(fetch.mock.calls[0][0]).toBe('/runs/run-1')
})

test('a refused upload gives the message of the API', async () => {
  serverAnswers({ detail: "Only .docx files are accepted, not '.pdf'." }, 400)

  const error = await errorFrom(checkDocument(file, 'us', 'arial_10'))
  expect(error.message).toBe("Only .docx files are accepted, not '.pdf'.")
  expect(error.status).toBe(400)
})

test('an error gives its message and the findings it is about', async () => {
  serverAnswers({ detail: 'This has already been decided.', finding_ids: [3, 4] }, 409)

  const error = await errorFrom(getReview('run-1'))
  expect(error.message).toBe('This has already been decided.')
  expect(error.status).toBe(409)
  expect(error.findingIds).toEqual([3, 4])
})

const NO_ANSWER = 'The server did not answer. Check that it is running, then try again.'

test.each([
  ['the connection fails', async () => { throw new TypeError('Failed to fetch') }],
  ['the answer is empty', async () => new Response('', { status: 500 })],
  ['the answer is a web page', async () => new Response('<h1>Bad gateway</h1>', { status: 502 })],
  ['the error has no message', async () => Response.json({}, { status: 500 })],
])('a plain sentence when %s', async (_name, fetch) => {
  vi.stubGlobal('fetch', fetch)
  expect((await errorFrom(getReview('run-1'))).message).toBe(NO_ANSWER)
})

test('a plain sentence when the time limit is reached', async () => {
  vi.stubGlobal('fetch', async () => { throw new DOMException('timed out', 'TimeoutError') })
  expect((await errorFrom(getReview('run-1'))).message).toBe('This is taking too long. Try again later.')
})

test('an upload gets 2 minutes and everything else 30 seconds', async () => {
  const limit = vi.spyOn(AbortSignal, 'timeout')
  const fetch = serverAnswers({ run_id: 'run-1' })

  await checkDocument(file, 'us', 'arial_10')
  await getReview('run-1')

  expect(limit.mock.calls).toEqual([[120_000], [30_000]])
  expect(fetch.mock.calls[0][1]?.signal).toBe(limit.mock.results[0].value)
  expect(fetch.mock.calls[1][1]?.signal).toBe(limit.mock.results[1].value)
  limit.mockRestore()
})

test('the sample is opened without sending a file, a name or anything else', async () => {
  const fetch = serverAnswers({ run_id: 'run-7' })
  expect(await openSample()).toBe('run-7')
  const [address, options] = fetch.mock.calls[0]
  expect([address, options?.method, options?.body]).toEqual(['/sample', 'POST', undefined])
})

describe('waiting for a check', () => {
  const checking = () => Response.json({ state: 'checking', message: null })
  const ready = () => Response.json({ state: 'ready', message: null })
  const broken = () => new Response('<h1>Bad gateway</h1>', { status: 502 })
  const noConnection = () => { throw new TypeError('Failed to fetch') }

  /** Gives these answers one after the other, and the last one for ever. */
  function wait(...answers: (() => Response | Promise<Response>)[]) {
    vi.useFakeTimers()
    let asked = 0
    const fetch = vi.fn<typeof globalThis.fetch>(async () => answers[Math.min(asked++, answers.length - 1)]())
    vi.stubGlobal('fetch', fetch)
    const left = new AbortController()
    const told: string[] = [] // what the page is told, without repeats
    const end = whenReady('run-1', left.signal, (now) => { if (told.at(-1) !== now) told.push(now) })
      .then((status) => status, (error: unknown) => error)
    return { fetch, left, told, end }
  }
  const seconds = (count: number) => vi.advanceTimersByTimeAsync(count * 1000)
  afterEach(() => { vi.useRealTimers() })

  test('a document that is ready is asked about once', async () => {
    const { fetch, told, end } = wait(ready)
    expect(await end).toEqual({ state: 'ready', message: null })
    expect(fetch.mock.calls.map(([address]) => address)).toEqual(['/runs/run-1/status'])
    await seconds(60)
    expect(told).toEqual([])
  })

  test('it asks every two seconds until the check has ended', async () => {
    const { fetch, told, end } = wait(checking, checking, ready)
    await seconds(0)
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(told).toEqual(['checking'])
    await seconds(1.9)
    expect(fetch).toHaveBeenCalledTimes(1)
    await seconds(0.1)
    expect(fetch).toHaveBeenCalledTimes(2)
    await seconds(2)
    expect(await end).toEqual({ state: 'ready', message: null })
    await seconds(10)
    expect(fetch).toHaveBeenCalledTimes(3)
  })

  test.each(['failed', 'refused'])('%s ends the waiting, with the message', async (state) => {
    const { end } = wait(() => Response.json({ state, message: 'This is why.' }))
    expect(await end).toEqual({ state, message: 'This is why.' })
  })

  test('a short time without an answer is not mentioned', async () => {
    const { told, end } = wait(checking, noConnection, broken, ready)
    await seconds(6)
    expect(await end).toEqual({ state: 'ready', message: null })
    expect(told).toEqual(['checking'])
  })

  test('after six seconds without an answer it says so, until the server answers again', async () => {
    const { told } = wait(checking, noConnection, broken, broken, noConnection, noConnection, checking)
    await seconds(2 + 5.9)
    expect(told).toEqual(['checking'])
    await seconds(0.2)
    expect(told).toEqual(['checking', 'silent'])
    await seconds(4)
    expect(told).toEqual(['checking', 'silent', 'checking'])
    await seconds(60)
    expect(told).toEqual(['checking', 'silent', 'checking'])
  })

  test('a request that hangs is no answer either', async () => {
    const { fetch, told } = wait(checking, () => new Promise(() => {}))
    await seconds(2 + 6.1)
    expect(fetch).toHaveBeenCalledTimes(2)
    expect(told).toEqual(['checking', 'silent'])
  })

  test('it gives up after 60 seconds without an answer, not before', async () => {
    const { fetch, end } = wait(checking, noConnection)
    let ended = false
    void end.then(() => { ended = true })
    await seconds(2 + 59)
    expect(ended).toBe(false)
    await seconds(2)
    expect(ended).toBe(true)
    expect((await end as ApiError).message).toBe(NO_ANSWER)
    expect(fetch).toHaveBeenCalledTimes(1 + 31) // every two seconds, from 0 to 60
  })

  test('each answer starts the 60 seconds again', async () => {
    const silent = Array<() => Response>(25).fill(broken)
    const { end } = wait(...silent, checking, ...silent, ready)
    await seconds(110)
    expect(await end).toEqual({ state: 'ready', message: null })
  })

  test('one question about the status waits at most 10 seconds for its answer', async () => {
    const limit = vi.spyOn(AbortSignal, 'timeout')
    await wait(ready).end
    expect(limit.mock.calls).toEqual([[10_000]])
    limit.mockRestore()
  })

  test('a document that the server does not know ends it at once', async () => {
    const { fetch, end } = wait(() => Response.json({ detail: 'Run not found.' }, { status: 404 }))
    expect((await end as ApiError).message).toBe('Run not found.')
    expect(fetch).toHaveBeenCalledTimes(1)
  })

  test('nothing is asked any more after the person has left', async () => {
    const { fetch, left, told } = wait(checking, noConnection)
    await seconds(2)
    left.abort()
    await seconds(60)
    expect(fetch).toHaveBeenCalledTimes(2)
    expect(told).toEqual(['checking'])
  })
})

test('checking again sends only the run ID', async () => {
  const fetch = serverAnswers({ run_id: 'a/b' }, 202)
  await checkAgain('a/b')
  const [address, options] = fetch.mock.calls[0]
  expect([address, options?.method, options?.body]).toEqual(['/runs/a%2Fb/check', 'POST', undefined])
})
