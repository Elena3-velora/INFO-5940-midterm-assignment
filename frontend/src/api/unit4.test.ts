import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'
import { makeSession } from '../test/session'

/**
 * Unit 4 Step 6: the three cover letter calls. Each test asserts the method,
 * path and body the server receives, not just that the call resolved.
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

describe('generateCoverLetter', () => {
  it('posts company and role, trimmed', async () => {
    await api.generateCoverLetter('s1', '  Lakeside  ', 'Data Analyst')
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/cover-letter')
    expect(call.init.method).toBe('POST')
    expect(body(call)).toEqual({ company: 'Lakeside', role_title: 'Data Analyst' })
  })

  it('sends blank fields as null, meaning not typed (G5)', async () => {
    await api.generateCoverLetter('s1', '   ', '')
    expect(body(only())).toEqual({ company: null, role_title: null })
  })
})

describe('editLetterParagraph', () => {
  it('patches the paragraph with the typed text, unchanged', async () => {
    await api.editLetterParagraph('s1', 'para2', '  My own words.  ')
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/cover-letter/paragraphs/para2')
    expect(call.init.method).toBe('PATCH')
    expect(body(call)).toEqual({ text: '  My own words.  ' })
  })
})

describe('discardCoverLetter', () => {
  it('deletes the letter with no body', async () => {
    await api.discardCoverLetter('s1')
    const call = only()
    expect(call.url).toBe('/api/sessions/s1/cover-letter')
    expect(call.init.method).toBe('DELETE')
    expect(call.init.body).toBeUndefined()
  })
})
