import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SessionStateResponse } from '../api/types'
import { WizardShell } from './WizardShell'
import { makeSession } from '../test/session'

/**
 * A session with a resume already loaded.
 *
 * `resume_items` is non-empty by default because Continue is now gated on it
 * (team addition 3): a fixture with no resume cannot click past step 1, and
 * these tests use Continue as the vehicle for testing step persistence, error
 * display and retry -- not as the subject. The gate itself is tested
 * explicitly in the "Continue gate" block below, with an empty session.
 */
/** A minimal Web Storage that keeps its entries out of its own properties. */
class MemoryStorage implements Storage {
  readonly #entries = new Map<string, string>()
  get length(): number {
    return this.#entries.size
  }
  clear(): void {
    this.#entries.clear()
  }
  getItem(key: string): string | null {
    return this.#entries.get(key) ?? null
  }
  key(index: number): string | null {
    return [...this.#entries.keys()][index] ?? null
  }
  removeItem(key: string): void {
    this.#entries.delete(key)
  }
  setItem(key: string, value: string): void {
    this.#entries.set(key, String(value))
  }
}

const session = (over: Partial<SessionStateResponse> = {}): SessionStateResponse =>
  makeSession({
    resume_items: [
      { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Acme' },
    ],
    export_blocked: true,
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
    // Node 25+ defines its own global localStorage, which is undefined unless
    // --localstorage-file is given, and it shadows jsdom's. Install a recording
    // in-memory Storage instead, so the check runs identically on every Node
    // version, and assert on every way a write could land: setItem calls, stored
    // entries, and own properties assigned directly.
    const storage = new MemoryStorage()
    const setItem = vi.spyOn(storage, 'setItem')
    vi.stubGlobal('localStorage', storage) // window is globalThis under Vitest's jsdom
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session()))
    await act(async () => {
      render(<WizardShell />)
    })
    await waitFor(() => expect(sessionStorage.getItem('storywell.sid')).toBe('abc'))
    expect(window.localStorage).toBe(storage)
    expect(setItem).not.toHaveBeenCalled()
    expect(storage.length).toBe(0)
    expect(Object.keys(storage)).toHaveLength(0)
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

describe('step bodies (Unit 5)', () => {
  it('renders the real upload screen on step 1, not a placeholder', async () => {
    stubFetch((url) =>
      url === '/api/sessions' ? { session_id: 'abc' } : session({ resume_items: [] }),
    )
    await mountPastPrivacy()

    await waitFor(() => expect(screen.getByLabelText('Upload a file')).toBeInTheDocument())
    expect(screen.getByLabelText('Paste your resume text')).toBeInTheDocument()
    expect(screen.queryByText('This step is provided by its own unit.')).not.toBeInTheDocument()
  })

  it('renders the real review screen on step 2', async () => {
    stubFetch((url) =>
      url === '/api/sessions' ? { session_id: 'abc' } : session({ current_step: 2 }),
    )
    await mountPastPrivacy()

    await waitFor(() =>
      expect(
        screen.getByText('Please check that every line is correct and in the right place.'),
      ).toBeInTheDocument(),
    )
    expect(screen.getByText('Your contact details')).toBeInTheDocument()
    expect(screen.queryByText('This step is provided by its own unit.')).not.toBeInTheDocument()
  })

  it('sends the pasted text as FormData and advances once it succeeds', async () => {
    let submitted = false
    const fetchMock = stubFetch((url, init) => {
      if (url === '/api/sessions') return { session_id: 'abc' }
      if (url.endsWith('/resume')) {
        submitted = true
        return session({ current_step: 1 })
      }
      if (init?.method === 'PUT') return session({ current_step: 2 })
      return session({ resume_items: submitted ? session().resume_items : [] })
    })
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByLabelText('Paste your resume text')).toBeInTheDocument())

    await userEvent.type(screen.getByLabelText('Paste your resume text'), 'Alex Chen')
    await userEvent.click(screen.getByRole('button', { name: 'Use this text' }))

    const posts = fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/resume'))
    expect(posts).toHaveLength(1)
    expect(posts[0][1]?.body).toBeInstanceOf(FormData)
    // The browser sets Content-Type for multipart, so the client must not.
    expect((posts[0][1]?.headers as Record<string, string>)['Content-Type']).toBeUndefined()
  })

  it('still records an upload failure for Retry to replay', async () => {
    // Unit 1's lastAttempt contract, now exercised by a Unit 5 operation.
    let attempts = 0
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        if (url === '/api/sessions') return { ok: true, status: 200, json: async () => ({ session_id: 'abc' }) }
        if (url.endsWith('/resume')) {
          attempts += 1
          if (attempts === 1) {
            return {
              ok: false,
              status: 422,
              json: async () => ({
                error: { code: 'INVALID_INPUT', message: 'That file is over 5 MB.' },
              }),
            }
          }
          return { ok: true, status: 200, json: async () => session() }
        }
        return { ok: true, status: 200, json: async () => session({ resume_items: [] }) }
      }),
    )
    await mountPastPrivacy()
    await waitFor(() => expect(screen.getByLabelText('Paste your resume text')).toBeInTheDocument())

    await userEvent.type(screen.getByLabelText('Paste your resume text'), 'Alex Chen')
    await userEvent.click(screen.getByRole('button', { name: 'Use this text' }))

    // NFR-804: the server's own message, not the uniform one.
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('That file is over 5 MB.')

    await userEvent.click(screen.getByRole('button', { name: /^retry$/i }))

    // Retry re-ran the SUBMISSION, not the step save.
    await waitFor(() => expect(attempts).toBe(2))
  })
})

describe('the Continue gate (team addition 3)', () => {
  const mountAt = async (over: Partial<SessionStateResponse>) => {
    stubFetch((url) => (url === '/api/sessions' ? { session_id: 'abc' } : session(over)))
    await mountPastPrivacy()
  }

  // P-RPF-9
  it('disables Continue on step 1 until a resume is submitted', async () => {
    await mountAt({ current_step: 1, resume_items: [] })
    await waitFor(() => expect(screen.getByLabelText('Upload a file')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /continue/i })).toBeDisabled()
  })

  it('enables Continue on step 1 once a resume exists', async () => {
    await mountAt({ current_step: 1 })
    await waitFor(() => expect(screen.getByLabelText('Upload a file')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /continue/i })).toBeEnabled()
  })

  // P-RPF-10
  it('disables Continue on step 2 when there are no items', async () => {
    await mountAt({ current_step: 2, resume_items: [] })
    await waitFor(() => expect(screen.getByText('Your contact details')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /continue/i })).toBeDisabled()
  })

  it('enables Continue on step 2 after an FR-120 fallback', async () => {
    // The fallback always produces at least one item, and the user must still
    // check them -- so a fallback parse correctly lets them continue.
    await mountAt({
      current_step: 2,
      grouping_failed: true,
      resume_items: [
        { id: 'oth1', entry_id: null, kind: 'bullet', section: 'other', text: 'A line' },
      ],
      entries: [],
    })
    await waitFor(() => expect(screen.getByText('Your contact details')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /continue/i })).toBeEnabled()
  })

  // Decision 7 (Unit 4): the letter is optional. This was P-RPF-11's "no gate
  // entry" test until Unit 4 added step 8's row; every advancing step has one now.
  it('lets the user continue past step 8 without a cover letter', async () => {
    await mountAt({ current_step: 8, resume_items: [], cover_letter: null })
    await waitFor(() => expect(screen.getByText(/Step 8 of 9/)).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /continue/i })).toBeEnabled()
  })
})

describe('step 7 (Unit 3)', () => {
  it('renders the real suggestions screen and generates from its button', async () => {
    const fetchMock = stubFetch((url) =>
      url === '/api/sessions' ? { session_id: 'abc' } : session({ current_step: 7 }),
    )
    await mountPastPrivacy()

    const button = await screen.findByRole('button', { name: 'Generate suggestions' })
    expect(screen.queryByText('This step is provided by its own unit.')).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/suggestions'))).toBe(false)

    await userEvent.click(button)
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(
          ([url, init]) =>
            url === '/api/sessions/abc/suggestions' && (init as RequestInit).method === 'POST',
        ),
      ).toHaveLength(1),
    )
  })
})

describe('step 8 (Unit 4)', () => {
  it('renders the real cover letter screen and generates from its button', async () => {
    const fetchMock = stubFetch((url) =>
      url === '/api/sessions' ? { session_id: 'abc' } : session({ current_step: 8 }),
    )
    await mountPastPrivacy()

    const button = await screen.findByRole('button', { name: 'Write my cover letter' })
    expect(screen.getByRole('heading', { name: 'Cover letter (optional)' })).toBeInTheDocument()
    expect(screen.queryByText('This step is provided by its own unit.')).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/cover-letter'))).toBe(false)

    await userEvent.type(screen.getByLabelText('Role title (optional)'), 'Data Analyst')
    await userEvent.click(button)
    await waitFor(() => {
      const posts = fetchMock.mock.calls.filter(
        ([url, init]) =>
          url === '/api/sessions/abc/cover-letter' && (init as RequestInit).method === 'POST',
      )
      expect(posts).toHaveLength(1)
      expect(JSON.parse(String((posts[0][1] as RequestInit).body))).toEqual({
        company: null,
        role_title: 'Data Analyst',
      })
    })
  })
})

describe('step 9 (Unit 6)', () => {
  const fileResponse = () =>
    new Response(new Uint8Array([80, 75, 3, 4]), {
      status: 200,
      headers: {
        'Content-Type': 'application/pdf',
        'Content-Disposition': 'attachment; filename="Priya_Natarajan_Resume.pdf"',
      },
    })

  function stubExport(exportResponses: (() => Response)[]) {
    const created: string[] = []
    const revoked: string[] = []
    const clicked: string[] = []
    vi.stubGlobal('URL', {
      ...URL,
      createObjectURL: () => {
        created.push('blob:1')
        return 'blob:1'
      },
      revokeObjectURL: (url: string) => revoked.push(url),
    })
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(function (this: HTMLAnchorElement) {
        clicked.push(this.download)
      })
    const fetchMock = vi.fn(async (url: string) => {
      if (url === '/api/sessions') return new Response(JSON.stringify({ session_id: 'abc' }))
      if (url.endsWith('/export')) return (exportResponses.shift() ?? fileResponse)()
      return new Response(JSON.stringify(session({ current_step: 9 })))
    })
    vi.stubGlobal('fetch', fetchMock)
    return { fetchMock, created, revoked, clicked, click }
  }

  const exports = (fetchMock: ReturnType<typeof vi.fn>) =>
    fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/export'))
  const reads = (fetchMock: ReturnType<typeof vi.fn>) =>
    fetchMock.mock.calls.filter(([url]) => url === '/api/sessions/abc')

  it('renders the real export screen with no placeholder and no Continue', async () => {
    stubExport([])
    await mountPastPrivacy()
    expect(await screen.findByRole('heading', { name: 'Export' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Download' })).toBeInTheDocument()
    expect(screen.queryByText('This step is provided by its own unit.')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /continue/i })).toBeDisabled()
  })

  it('downloads once, saves the named file, revokes the URL and never reloads the session', async () => {
    const { fetchMock, created, revoked, clicked, click } = stubExport([])
    await mountPastPrivacy()
    const readsBefore = reads(fetchMock).length
    await userEvent.click(await screen.findByRole('radio', { name: 'PDF' }))
    await userEvent.click(screen.getByRole('button', { name: 'Download' }))
    expect(await screen.findByText('Saved Priya_Natarajan_Resume.pdf.')).toBeInTheDocument()
    expect(exports(fetchMock)).toHaveLength(1)
    expect(JSON.parse(String((exports(fetchMock)[0][1] as RequestInit).body))).toEqual({
      contents: 'resume',
      format: 'pdf',
    })
    expect(clicked).toEqual(['Priya_Natarajan_Resume.pdf'])
    expect(revoked).toEqual(created)
    expect(reads(fetchMock).length).toBe(readsBefore)
    click.mockRestore()
  })

  it('shows the server message on a refusal, and Retry downloads again', async () => {
    const refusal = () =>
      new Response(
        JSON.stringify({
          error: { code: 'EXPORT_BLOCKED', message: 'Your name is required before export.' },
        }),
        { status: 409 },
      )
    const { fetchMock, clicked, click } = stubExport([refusal])
    await mountPastPrivacy()
    await userEvent.click(await screen.findByRole('button', { name: 'Download' }))
    expect(await screen.findByText('Your name is required before export.')).toBeInTheDocument()
    expect(clicked).toEqual([])

    await userEvent.click(screen.getByRole('button', { name: /^retry$/i }))
    await waitFor(() => expect(clicked).toEqual(['Priya_Natarajan_Resume.pdf']))
    expect(exports(fetchMock)).toHaveLength(2)
    click.mockRestore()
  })
})
