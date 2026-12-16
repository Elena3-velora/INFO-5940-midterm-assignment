import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SessionStateResponse } from '../api/types'
import { WizardShell } from './WizardShell'

const session = (over: Partial<SessionStateResponse> = {}): SessionStateResponse => ({
  session_id: 'abc',
  current_step: 1,
  contact: { name: '', email: null, phone: null, location: null, links: [] },
  resume_items: [],
  jd_text: null,
  requirements: [],
  matches: [],
  facts: [],
  suggestions: [],
  withheld_suggestion_count: 0,
  cover_letter_body: null,
  style: null,
  stale: { matches: false, suggestions: false, cover_letter: false },
  export_blocked: true,
  export_block_reasons: [],
  entries: [],
  grouping_failed: false,
  ...over,
})

function stubFetch(handler: (url: string, init?: RequestInit) => unknown) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const body = handler(url, init)
    return { ok: true, status: 200, json: async () => body }
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

async function mountPastPrivacy() {
  await act(async () => {
    render(<WizardShell />)
  })
  await userEvent.click(await screen.findByRole('button', { name: /understand/i }))
}

describe('session bootstrap', () => {
  // V-6 / P-FE-7: exactly one sessionStorage key.
  it('stores only the session id, under one key', async () => {
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session()))
    await act(async () => {
      render(<WizardShell />)
    })
    await waitFor(() => expect(sessionStorage.getItem('storywell.sid')).toBe('abc'))
    expect(Object.keys(sessionStorage)).toEqual(['storywell.sid'])
  })

  // P-FE-8
  it('writes nothing to localStorage', async () => {
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session()))
    await act(async () => {
      render(<WizardShell />)
    })
    await waitFor(() => expect(sessionStorage.getItem('storywell.sid')).toBe('abc'))
    expect(Object.keys(localStorage)).toHaveLength(0)
  })

  it('resumes a stored session instead of creating a new one', async () => {
    sessionStorage.setItem('storywell.sid', 'existing')
    const fetchMock = stubFetch(() => session({ session_id: 'existing', current_step: 4 }))
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 4 of 9/)).toBeInTheDocument())
    expect(fetchMock.mock.calls.every(([url]) => url !== '/api/sessions')).toBe(true)
  })
})

describe('privacy gate', () => {
  // US-FOUNDATION-03
  it('shows the notice before anything else', async () => {
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session()))
    render(<WizardShell />)
    expect(await screen.findByText(/Nothing is saved/i)).toBeInTheDocument()
    expect(screen.queryByText(/Step 1 of 9/)).not.toBeInTheDocument()
  })

  it('is not persisted anywhere', async () => {
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session()))
    await mountPastPrivacy()
    expect(Object.keys(sessionStorage)).toEqual(['storywell.sid'])
  })
})

describe('navigation', () => {
  // P-FE-15 / FR-905: every navigation issues exactly one PUT .../step.
  it('persists the step on forward navigation', async () => {
    let step = 1
    const fetchMock = stubFetch((url, init) => {
      if (url === '/api/sessions') return { session_id: 'abc' }
      if (init?.method === 'PUT') {
        step = JSON.parse(String(init.body)).step
        return session({ current_step: step })
      }
      return session({ current_step: step })
    })
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())

    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    await waitFor(() => expect(screen.getByText(/Step 2 of 9/)).toBeInTheDocument())

    const puts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'PUT')
    expect(puts).toHaveLength(1)
    expect(puts[0][0]).toBe('/api/sessions/abc/step')
  })

  it('persists the step on back navigation too', async () => {
    let step = 5
    const fetchMock = stubFetch((url, init) => {
      if (url === '/api/sessions') return { session_id: 'abc' }
      if (init?.method === 'PUT') {
        step = JSON.parse(String(init.body)).step
      }
      return session({ current_step: step })
    })
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 5 of 9/)).toBeInTheDocument())

    await userEvent.click(screen.getByRole('button', { name: /back/i }))
    await waitFor(() => expect(screen.getByText(/Step 4 of 9/)).toBeInTheDocument())

    const puts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'PUT')
    expect(JSON.parse(String(puts[0][1]?.body))).toEqual({ step: 4 })
  })

  // P-FE-9: values come from the server's state, never a local cache.
  it('renders the step the server reports, not a locally tracked one', async () => {
    stubFetch((url, init) => {
      if (url === '/api/sessions') return { session_id: 'abc' }
      if (init?.method === 'PUT') return session({ current_step: 9 }) // server wins
      return session({ current_step: 1 })
    })
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    await waitFor(() => expect(screen.getByText(/Step 9 of 9/)).toBeInTheDocument())
  })
})

describe('no polling', () => {
  /**
   * The wizard reads state on mount and after each mutation, at no other time.
   * A background poll would refresh last_touched forever and silently delete
   * FR-103 -- a privacy regression with no visible symptom.
   */
  it('issues no requests while idle', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = stubFetch((url) =>
      url === '/api/sessions' ? { session_id: 'abc' } : session(),
    )
    await act(async () => {
      render(<WizardShell />)
    })
    await vi.waitFor(() => expect(sessionStorage.getItem('storywell.sid')).toBe('abc'))
    const afterMount = fetchMock.mock.calls.length
    await vi.advanceTimersByTimeAsync(120_000)
    expect(fetchMock.mock.calls.length).toBe(afterMount)
    vi.useRealTimers()
  })
})

describe('error display', () => {
  // P-FE-13 / NFR-804: the server's own 422 message reaches the user.
  it('shows the server message for INVALID_INPUT', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url === '/api/sessions') return { ok: true, status: 200, json: async () => ({ session_id: 'abc' }) }
        if (init?.method === 'PUT') {
          return {
            ok: false,
            status: 422,
            json: async () => ({
              error: { code: 'INVALID_INPUT', message: 'That step does not exist.' },
            }),
          }
        }
        return { ok: true, status: 200, json: async () => session() }
      }),
    )
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('That step does not exist.')
    expect(alert).not.toHaveTextContent('We could not generate that')
  })

  // P-FE-3: the uniform message for a 502.
  it('shows the uniform message for LLM_UNAVAILABLE', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url === '/api/sessions') return { ok: true, status: 200, json: async () => ({ session_id: 'abc' }) }
        if (init?.method === 'PUT') {
          return {
            ok: false,
            status: 502,
            json: async () => ({
              error: { code: 'LLM_UNAVAILABLE', message: 'We could not generate that. Please retry.' },
            }),
          }
        }
        return { ok: true, status: 200, json: async () => session() }
      }),
    )
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'We could not generate that. Please retry.',
    )
  })

  // P-FE-4: a 404 replaces the whole tree and clears storage.
  it('replaces the tree with SessionEndedScreen on 404', async () => {
    sessionStorage.setItem('storywell.sid', 'gone')
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: false,
        status: 404,
        json: async () => ({ error: { code: 'SESSION_NOT_FOUND', message: 'gone' } }),
      })),
    )
    render(<WizardShell />)
    expect(await screen.findByRole('heading', { name: /session has ended/i })).toBeInTheDocument()
    expect(sessionStorage.getItem('storywell.sid')).toBeNull()
  })
})

describe('retry', () => {
  /**
   * Reported defect: Retry called goToStep(step), which re-saved the wizard
   * position the server already had. It reported success while the operation
   * the user was waiting on had never been retried.
   *
   * The discriminating assertion is the BODY of the second PUT. The failed
   * operation was setStep(2); the server never advanced, so state.current_step
   * is still 1. Old behaviour retried {step: 1}; correct behaviour retries
   * {step: 2}.
   */
  it('re-runs the operation that failed, not the current step', async () => {
    let failNext = true
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url === '/api/sessions') {
        return { ok: true, status: 200, json: async () => ({ session_id: 'abc' }) }
      }
      if (init?.method === 'PUT') {
        if (failNext) {
          failNext = false
          return {
            ok: false,
            status: 502,
            json: async () => ({
              error: { code: 'LLM_UNAVAILABLE', message: 'We could not generate that. Please retry.' },
            }),
          }
        }
        return { ok: true, status: 200, json: async () => session({ current_step: 2 }) }
      }
      return { ok: true, status: 200, json: async () => session({ current_step: 1 }) }
    })
    vi.stubGlobal('fetch', fetchMock)

    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    await screen.findByRole('alert')

    await userEvent.click(screen.getByRole('button', { name: /^retry$/i }))
    await waitFor(() => expect(screen.getByText(/Step 2 of 9/)).toBeInTheDocument())

    const puts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'PUT')
    expect(puts).toHaveLength(2)
    expect(JSON.parse(String(puts[1][1]?.body))).toEqual({ step: 2 })
  })

  /**
   * Before, a failure during bootstrap left Retry inert: goToStep returned
   * immediately because there was no sessionId yet.
   */
  it('retries the bootstrap when the session failed to load', async () => {
    sessionStorage.setItem('storywell.sid', 'existing')
    let failNext = true
    const fetchMock = vi.fn(async () => {
      if (failNext) {
        failNext = false
        return {
          ok: false,
          status: 502,
          json: async () => ({
            error: { code: 'LLM_UNAVAILABLE', message: 'We could not generate that. Please retry.' },
          }),
        }
      }
      return { ok: true, status: 200, json: async () => session({ current_step: 3 }) }
    })
    vi.stubGlobal('fetch', fetchMock)

    await mountPastPrivacy()
    await screen.findByRole('alert')
    const before = fetchMock.mock.calls.length

    await userEvent.click(screen.getByRole('button', { name: /^retry$/i }))
    await waitFor(() => expect(screen.getByText(/Step 3 of 9/)).toBeInTheDocument())
    expect(fetchMock.mock.calls.length).toBeGreaterThan(before)
  })

  it('clears the banner once the retry succeeds', async () => {
    let failNext = true
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url === '/api/sessions') {
          return { ok: true, status: 200, json: async () => ({ session_id: 'abc' }) }
        }
        if (init?.method === 'PUT') {
          if (failNext) {
            failNext = false
            return {
              ok: false,
              status: 502,
              json: async () => ({ error: { code: 'LLM_UNAVAILABLE', message: 'nope' } }),
            }
          }
          return { ok: true, status: 200, json: async () => session({ current_step: 2 }) }
        }
        return { ok: true, status: 200, json: async () => session({ current_step: 1 }) }
      }),
    )
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByText(/Step 1 of 9/)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))
    await screen.findByRole('alert')
    await userEvent.click(screen.getByRole('button', { name: /^retry$/i }))
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })
})

describe('staleness', () => {
  // US-FOUNDATION-02 / P-FE-2
  it('renders one banner per stale flag from server state', async () => {
    stubFetch((url) =>
      url === '/api/sessions'
        ? { session_id: 'abc' }
        : session({ stale: { matches: true, suggestions: true, cover_letter: false } }),
    )
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getAllByRole('alert')).toHaveLength(2))
  })
})
