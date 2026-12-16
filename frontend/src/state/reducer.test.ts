import { describe, expect, it } from 'vitest'
import type { SessionStateResponse } from '../api/types'
import {
  type AppState,
  STEP_GATES,
  TOTAL_STEPS,
  canAdvance,
  currentStep,
  initialState,
  isBusy,
  reducer,
} from './reducer'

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
  export_block_reasons: ['Your name is required before export.'],
  entries: [],
  grouping_failed: false,
  ...over,
})

describe('reducer', () => {
  it('stores the session id', () => {
    const next = reducer(initialState, { type: 'session-created', sessionId: 'abc' })
    expect(next.sessionId).toBe('abc')
  })

  it('replaces session state wholesale and clears the error', () => {
    const errored: AppState = { ...initialState, status: 'error', error: 'boom' }
    const next = reducer(errored, { type: 'session-loaded', session: session({ current_step: 4 }) })
    expect(next.session?.current_step).toBe(4)
    expect(next.error).toBeNull()
    expect(next.status).toBe('idle')
  })

  // P-FE-5
  it('marks busy while a request is in flight', () => {
    expect(isBusy(reducer(initialState, { type: 'request-started' }).status)).toBe(true)
    expect(
      isBusy(reducer(initialState, { type: 'request-started', generating: true }).status),
    ).toBe(true)
  })

  it('clears the session when it ends', () => {
    const loaded = reducer(initialState, { type: 'session-loaded', session: session() })
    const ended = reducer(loaded, { type: 'session-ended' })
    expect(ended.session).toBeNull()
    expect(ended.status).toBe('session-ended')
  })

  it('records a failure message', () => {
    const next = reducer(initialState, { type: 'request-failed', message: 'nope' })
    expect(next).toMatchObject({ status: 'error', error: 'nope' })
  })

  it('dismisses an error', () => {
    const errored = reducer(initialState, { type: 'request-failed', message: 'nope' })
    expect(reducer(errored, { type: 'error-dismissed' })).toMatchObject({
      status: 'idle',
      error: null,
    })
  })

  // P-FE-1: the UI never computes export_blocked.
  it('takes export_blocked from the server verbatim', () => {
    const next = reducer(initialState, {
      type: 'session-loaded',
      session: session({ export_blocked: false, export_block_reasons: [] }),
    })
    expect(next.session?.export_blocked).toBe(false)
  })

  // P-FE-9: back navigation reads from session, never a local cache.
  it('reads the current step from server state only', () => {
    expect(currentStep(initialState)).toBe(1)
    const loaded = reducer(initialState, {
      type: 'session-loaded',
      session: session({ current_step: 6 }),
    })
    expect(currentStep(loaded)).toBe(6)
  })
})

describe('canAdvance (the Continue gate, team addition 3)', () => {
  const at = (step: number, over: Partial<SessionStateResponse> = {}): AppState => ({
    ...initialState,
    sessionId: 'abc',
    session: session({ current_step: step, ...over }),
  })

  const WITH_RESUME: Partial<SessionStateResponse> = {
    resume_items: [
      { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Acme' },
    ],
  }

  it('blocks step 1 with no resume', () => {
    expect(canAdvance(at(1, { resume_items: [] }))).toBe(false)
  })

  it('allows step 1 with a resume', () => {
    expect(canAdvance(at(1, WITH_RESUME))).toBe(true)
  })

  it('blocks step 2 with no items', () => {
    expect(canAdvance(at(2, { resume_items: [] }))).toBe(false)
  })

  it('allows step 2 with items', () => {
    expect(canAdvance(at(2, WITH_RESUME))).toBe(true)
  })

  it('blocks every gated step before the session has loaded', () => {
    expect(canAdvance({ ...initialState, sessionId: 'abc', session: null })).toBe(false)
  })

  // P-RPF-11: a unit that has not added its row behaves exactly as before.
  it.each([3, 4, 5, 6, 7, 8])('never blocks ungated step %i', (step) => {
    expect(canAdvance(at(step, { resume_items: [] }))).toBe(true)
  })

  it('blocks the last step, which has nowhere to advance to', () => {
    expect(canAdvance(at(TOTAL_STEPS, WITH_RESUME))).toBe(false)
  })

  it('keeps every gate in one table, so Units 2-6 add a row rather than a guard', () => {
    expect(Object.keys(STEP_GATES)).toEqual(['1', '2'])
  })
})
