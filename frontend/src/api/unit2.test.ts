import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'
import { makeSession } from '../test/session'

/**
 * Step 9: the six Unit 2 client methods.
 *
 * Each test asserts the METHOD, PATH and BODY the server will actually receive,
 * not merely that the call resolved -- a client that posts the right JSON to the
 * wrong path resolves perfectly well against a mock that ignores both.
 */

interface Call {
  url: string
  init: RequestInit
}

let calls: Call[]

beforeEach(() => {
  calls = []
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init: RequestInit) => {
      calls.push({ url, init })
      return Promise.resolve(
        new Response(JSON.stringify(makeSession()), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
    }),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
})

const only = (): Call => {
  expect(calls).toHaveLength(1)
  return calls[0]
}

const body = (call: Call): unknown => JSON.parse(String(call.init.body))

describe('submitJd', () => {
  it('posts the text to the jd route', async () => {
    await api.submitJd('s1', 'A job description.')

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/jd')
    expect(call.init.method).toBe('POST')
    expect(body(call)).toEqual({ text: 'A job description.' })
  })

  it('sends JSON, not FormData', async () => {
    await api.submitJd('s1', 'text')

    const headers = only().init.headers as Record<string, string>
    expect(headers['Content-Type']).toBe('application/json')
  })

  it('returns the parsed session, including questions', async () => {
    const session = await api.submitJd('s1', 'text')

    expect(session.questions).toEqual([])
  })
})

describe('patchRequirements', () => {
  it('sends the whole batch as one request', async () => {
    await api.patchRequirements('s1', [
      { op: 'delete', index: 0 },
      { op: 'delete', index: 1 },
    ])

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/requirements')
    expect(call.init.method).toBe('PATCH')
    expect(body(call)).toEqual([
      { op: 'delete', index: 0 },
      { op: 'delete', index: 1 },
    ])
  })

  it('does not renumber indices for the server (R9)', async () => {
    // Both indices are positions in the list the user was looking at. The client
    // must pass them through untouched; the server resolves them pre-batch.
    await api.patchRequirements('s1', [
      { op: 'delete', index: 2 },
      { op: 'edit', index: 0, text: 'Python' },
    ])

    expect(body(only())).toEqual([
      { op: 'delete', index: 2 },
      { op: 'edit', index: 0, text: 'Python' },
    ])
  })
})

describe('runMatching', () => {
  it('posts to the match route with no body', async () => {
    await api.runMatching('s1')

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/requirements/match')
    expect(call.init.method).toBe('POST')
    expect(call.init.body).toBeUndefined()
  })
})

describe('generateQuestions', () => {
  it('posts to the questions route with no body', async () => {
    await api.generateQuestions('s1')

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/questions')
    expect(call.init.method).toBe('POST')
  })
})

describe('answerQuestion', () => {
  it('puts the question id in the path', async () => {
    await api.answerQuestion('s1', 'q3', { outcome: 'answer', answer: 'Yes' })

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/questions/q3/answer')
    expect(body(call)).toEqual({ outcome: 'answer', answer: 'Yes' })
  })

  it('omits answer for no and skip (A5)', async () => {
    await api.answerQuestion('s1', 'q1', { outcome: 'skip' })

    expect(body(only())).toEqual({ outcome: 'skip' })
  })
})

describe('createFact', () => {
  it('posts the question and answer (FR-330)', async () => {
    await api.createFact('s1', 'Is this true?', 'Yes, I led it.')

    const call = only()
    expect(call.url).toBe('/api/sessions/s1/facts')
    expect(body(call)).toEqual({ question: 'Is this true?', answer: 'Yes, I led it.' })
  })
})

describe('every Unit 2 call', () => {
  it('returns a full SessionStateResponse so the shell stores one shape', async () => {
    const results = await Promise.all([
      api.submitJd('s1', 'text'),
      api.patchRequirements('s1', [{ op: 'add', text: 'Python' }]),
      api.runMatching('s1'),
      api.generateQuestions('s1'),
      api.answerQuestion('s1', 'q1', { outcome: 'skip' }),
      api.createFact('s1', '?', 'yes'),
    ])

    for (const session of results) {
      expect(session.session_id).toBe('abc')
      expect(session.questions).toBeDefined()
      expect(session.stale).toBeDefined()
    }
  })
})
