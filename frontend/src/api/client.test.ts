import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  REQUEST_TIMEOUT_MS,
  SessionEndedError,
  UNIFORM_ERROR,
  api,
  messageFor,
} from './client'

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => vi.unstubAllGlobals())

describe('error message selection', () => {
  // P-FE-3: the uniform message, identical across all nine steps.
  it('uses the uniform message for LLM_UNAVAILABLE', () => {
    expect(messageFor(new ApiError('LLM_UNAVAILABLE', 'internal detail', 502))).toBe(UNIFORM_ERROR)
  })

  // P-FE-11
  it('shows the server message for SESSION_BUSY', () => {
    const text = 'Your last request is still running. Please wait a moment and try again.'
    expect(messageFor(new ApiError('SESSION_BUSY', text, 409))).toBe(text)
  })

  // P-FE-13 / NFR-804
  it('shows the server message for INVALID_INPUT', () => {
    const text = 'That file is not a PDF or DOCX.'
    expect(messageFor(new ApiError('INVALID_INPUT', text, 422))).toBe(text)
  })

  it('shows the server message for STALE_RESULT', () => {
    const text = 'Please regenerate matches first.'
    expect(messageFor(new ApiError('STALE_RESULT', text, 409))).toBe(text)
  })

  // P-FE-12: both are 409, so status alone is not enough to tell them apart.
  it('renders different text for the two 409 codes', () => {
    const busy = messageFor(new ApiError('SESSION_BUSY', 'still running', 409))
    const stale = messageFor(new ApiError('STALE_RESULT', 'regenerate first', 409))
    expect(busy).not.toBe(stale)
  })

  // P-FE-14: the fallback rule NFR-804 does NOT relax.
  it('falls back to the uniform message for an unrecognised code', () => {
    expect(messageFor(new ApiError('SOMETHING_NEW', 'server text', 400))).toBe(UNIFORM_ERROR)
  })

  it('falls back to the uniform message for a non-API error', () => {
    expect(messageFor(new TypeError('network down'))).toBe(UNIFORM_ERROR)
  })
})

describe('response handling', () => {
  it('parses the envelope and carries the code', async () => {
    mockFetch(422, { error: { code: 'INVALID_INPUT', message: 'Step must be 1 to 9.' } })
    await expect(api.setStep('abc', 42)).rejects.toMatchObject({
      code: 'INVALID_INPUT',
      message: 'Step must be 1 to 9.',
      status: 422,
    })
  })

  // P-FE-4
  it('throws SessionEndedError on 404', async () => {
    mockFetch(404, { error: { code: 'SESSION_NOT_FOUND', message: 'gone' } })
    await expect(api.getSession('abc')).rejects.toBeInstanceOf(SessionEndedError)
  })

  it('survives an error body that is not the envelope', async () => {
    mockFetch(500, 'plain text, not json')
    await expect(api.getSession('abc')).rejects.toBeInstanceOf(ApiError)
  })

  it('returns the parsed body on success', async () => {
    mockFetch(200, { session_id: 'abc', current_step: 3 })
    await expect(api.getSession('abc')).resolves.toMatchObject({ current_step: 3 })
  })
})

describe('requests', () => {
  // FR-905
  it('PUTs the step to the step endpoint', async () => {
    const fetchMock = mockFetch(200, { current_step: 7 })
    await api.setStep('abc', 7)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/sessions/abc/step')
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body)).toEqual({ step: 7 })
  })

  it('POSTs to create a session', async () => {
    const fetchMock = mockFetch(200, { session_id: 'abc' })
    await api.createSession()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/sessions')
    expect(fetchMock.mock.calls[0][1].method).toBe('POST')
  })

  // NFR-404: 150s, so the server's 120s deadline always fires first.
  it('waits longer than the server deadline', () => {
    expect(REQUEST_TIMEOUT_MS).toBe(150_000)
    expect(REQUEST_TIMEOUT_MS).toBeGreaterThan(120_000)
  })

  it('passes an abort signal', async () => {
    const fetchMock = mockFetch(200, {})
    await api.getSession('abc')
    expect(fetchMock.mock.calls[0][1].signal).toBeInstanceOf(AbortSignal)
  })
})

describe('resume routes (Unit 5)', () => {
  // Team addition 2, 2026-12-16. request() set Content-Type: application/json
  // unconditionally, which made every multipart upload unparseable: the browser
  // must set that header itself so it carries the boundary.
  it('sends no Content-Type for a FormData body', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })
    const file = new File(['%PDF-1.4 ...'], 'resume.pdf', { type: 'application/pdf' })

    await api.uploadResume('abc', file)

    const headers = fn.mock.calls[0][1].headers as Record<string, string>
    expect(headers['Content-Type']).toBeUndefined()
  })

  it('still sends Content-Type: application/json for a JSON body', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })

    await api.patchContact('abc', { phone: '(607) 555-0199' })

    const headers = fn.mock.calls[0][1].headers as Record<string, string>
    expect(headers['Content-Type']).toBe('application/json')
  })

  it('uploadResume sends FormData carrying the file, not JSON', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })
    const file = new File(['%PDF-1.4 ...'], 'resume.pdf', { type: 'application/pdf' })

    await api.uploadResume('abc', file)

    const body = fn.mock.calls[0][1].body as FormData
    expect(body).toBeInstanceOf(FormData)
    expect(body.get('file')).toBe(file)
    expect(fn.mock.calls[0][0]).toBe('/api/sessions/abc/resume')
    expect(fn.mock.calls[0][1].method).toBe('POST')
  })

  it('pasteResume sends the text as FormData', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })

    await api.pasteResume('abc', 'Alex Chen\nEDUCATION\nCornell')

    const body = fn.mock.calls[0][1].body as FormData
    expect(body).toBeInstanceOf(FormData)
    expect(body.get('text')).toBe('Alex Chen\nEDUCATION\nCornell')
  })

  it('patchItems sends the edits as a JSON array', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })

    await api.patchItems('abc', [{ operation: 'delete', item_ids: ['exp1.b1'] }])

    expect(fn.mock.calls[0][1].method).toBe('PATCH')
    expect(JSON.parse(fn.mock.calls[0][1].body as string)).toEqual([
      { operation: 'delete', item_ids: ['exp1.b1'] },
    ])
  })

  // NFR-804: an intake rejection names something the user can fix, so its
  // message must survive rather than become the uniform one.
  it('keeps the server message on a 422', async () => {
    mockFetch(422, {
      error: { code: 'INVALID_INPUT', message: 'That file is over 5 MB. Please upload a smaller file.' },
    })

    await expect(api.pasteResume('abc', 'x')).rejects.toThrow(
      'That file is over 5 MB. Please upload a smaller file.',
    )
    await expect(api.pasteResume('abc', 'x')).rejects.toBeInstanceOf(ApiError)
  })

  it('raises SessionEndedError on a 404 from an upload', async () => {
    mockFetch(404, {})
    const file = new File(['%PDF'], 'resume.pdf', { type: 'application/pdf' })
    await expect(api.uploadResume('gone', file)).rejects.toBeInstanceOf(SessionEndedError)
  })

  it('applies the 150s timeout to the upload call', async () => {
    const fn = mockFetch(200, { session_id: 'abc' })
    const file = new File(['%PDF'], 'resume.pdf', { type: 'application/pdf' })

    await api.uploadResume('abc', file)

    // NFR-404: longer than the server's 120s, so the server always fails first.
    expect(REQUEST_TIMEOUT_MS).toBe(150_000)
    expect(fn.mock.calls[0][1].signal).toBeInstanceOf(AbortSignal)
  })
})
