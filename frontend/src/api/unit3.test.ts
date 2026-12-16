import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'
import { makeSession } from '../test/session'

/**
 * Unit 3 Step 7: the three suggestion calls. Each test asserts the method, path
 * and body the server receives, not just that the call resolved.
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

describe('generateSuggestions', () => {
  it('posts to the suggestions route with no body', async () => {
    await api.generateSuggestions('s1')
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/suggestions')
    expect(call.init.method).toBe('POST')
    expect(call.init.body).toBeUndefined()
  })
})

describe('decideSuggestion', () => {
  it('patches the named suggestion with the decision', async () => {
    await api.decideSuggestion('s1', 'sug2', { decision: 'edit', text: 'My words' })
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/suggestions/sug2')
    expect(call.init.method).toBe('PATCH')
    expect(body(call)).toEqual({ decision: 'edit', text: 'My words' })
  })

  it('sends no text for accept', async () => {
    await api.decideSuggestion('s1', 'sug2', { decision: 'accept' })
    expect(body(only())).toEqual({ decision: 'accept' })
  })
})

describe('createFact', () => {
  it('names the suggestion and sends the answer, never a question (F1)', async () => {
    await api.createFact('s1', 'sug3', 'I used AWS at my internship')
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/facts')
    expect(call.init.method).toBe('POST')
    expect(body(call)).toEqual({ suggestion_id: 'sug3', answer: 'I used AWS at my internship' })
  })
})
