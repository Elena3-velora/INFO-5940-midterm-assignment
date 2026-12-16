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
