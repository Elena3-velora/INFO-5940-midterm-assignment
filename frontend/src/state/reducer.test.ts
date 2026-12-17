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
import { makeSession } from '../test/session'

const session = (over: Partial<SessionStateResponse> = {}): SessionStateResponse =>
  makeSession({
    export_blocked: true,
    export_block_reasons: ['Your name is required before export.'],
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

  // P-RPF-11 held until Unit 4: every step that can advance now has a row
  // (step 9 is last and never advances), so there is no ungated step left to test.

  it('blocks the last step, which has nowhere to advance to', () => {
    expect(canAdvance(at(TOTAL_STEPS, WITH_RESUME))).toBe(false)
  })

  it('keeps every gate in one table, so Units 2-6 add a row rather than a guard', () => {
    // Foundation 1-2, Unit 2 3-6. The assertion is the table's CONTENTS, so a
    // guard smuggled into a step body instead of a row here is still visible as
    // a missing key.
    expect(Object.keys(STEP_GATES)).toEqual(['1', '2', '3', '4', '5', '6', '7', '8'])
  })

  // --- Unit 3's gate (test 10, FR-444) --------------------------------------

  it('blocks step 7 before suggestions have been generated', () => {
    expect(canAdvance(at(7, { suggestions_generated: false }))).toBe(false)
  })

  it('allows step 7 after generation, with suggestions still pending', () => {
    const pending = {
      id: 'sug1',
      original_id: 'exp1.b1',
      original_text: 'a',
      proposed_text: 'b',
      source_ids: ['exp1.b1'],
      rationale: 'r',
      group: 'jd' as const,
      status: 'pending' as const,
      flags: [],
    }
    expect(canAdvance(at(7, { suggestions_generated: true, suggestions: [pending] }))).toBe(true)
  })

  it('allows step 7 after a generation that suggested nothing', () => {
    expect(canAdvance(at(7, { suggestions_generated: true, suggestions: [] }))).toBe(true)
  })

  it('blocks step 7 when suggestions are out of date', () => {
    const stale = { matches: false, suggestions: true, cover_letter: false }
    expect(canAdvance(at(7, { suggestions_generated: true, stale }))).toBe(false)
  })

  // --- Unit 2's four gates ------------------------------------------------

  it('blocks step 3 until a job description has been submitted', () => {
    expect(canAdvance(at(3, { jd_text: null }))).toBe(false)
    expect(canAdvance(at(3, { jd_text: 'A job description.' }))).toBe(true)
  })

  it('blocks step 4 until a requirement list exists', () => {
    expect(canAdvance(at(4, { requirements: [] }))).toBe(false)
    expect(canAdvance(at(4, { requirements: ['Python'] }))).toBe(true)
  })

  it('blocks step 5 until matching has run', () => {
    expect(canAdvance(at(5, { matches: [] }))).toBe(false)
    expect(
      canAdvance(at(5, { matches: [{ requirement: 'Python', status: 'found', evidence_ids: ['exp1.b1'] }] })),
    ).toBe(true)
  })

  it('blocks step 5 while the matches are stale, the only gate that reads a flag', () => {
    // A stale list no longer describes the current requirements, so advancing
    // would carry a wrong checklist into suggestions.
    const state = at(5, {
      matches: [{ requirement: 'Python', status: 'found', evidence_ids: ['exp1.b1'] }],
      stale: { matches: true, suggestions: false, cover_letter: false },
    })
    expect(canAdvance(state)).toBe(false)
  })

  it('never blocks step 6, because FR-311 and FR-312 grant the right to continue', () => {
    expect(canAdvance(at(6, { questions: [] }))).toBe(true)
  })

  // --- Unit 4's gate (decision 7, FR-708, CL-11) ----------------------------

  describe('step 8', () => {
    const letter = (flags: string[] = []): SessionStateResponse['cover_letter'] => ({
      paragraphs: [
        { id: 'para1', text: 'One.', source_ids: [], flags: [], edited: false },
        { id: 'para2', text: 'Two.', source_ids: [], flags, edited: false },
        { id: 'para3', text: 'Three.', source_ids: [], flags: [], edited: false },
      ],
      company: null,
      role_title: null,
      greeting: 'Dear Hiring Manager,',
      closing: 'Sincerely,',
    })
    const stale = { matches: false, suggestions: false, cover_letter: true }

    it('lets the user continue with no letter, because it is optional', () => {
      expect(canAdvance(at(8, { cover_letter: null }))).toBe(true)
    })

    it('lets the user continue with a current letter that has no flags', () => {
      expect(canAdvance(at(8, { cover_letter: letter() }))).toBe(true)
    })

    it('blocks a letter with a flagged paragraph', () => {
      expect(canAdvance(at(8, { cover_letter: letter(['greeting']) }))).toBe(false)
    })

    it('blocks an out-of-date letter', () => {
      expect(canAdvance(at(8, { cover_letter: letter(), stale }))).toBe(false)
    })
  })
})

describe('request-finished (Unit 6)', () => {
  it('ends a request without touching the session: export changes nothing (EX-11)', () => {
    const session = makeSession({ current_step: 9 })
    const loaded = reducer(initialState, { type: 'session-loaded', session })
    const busy = reducer(loaded, { type: 'request-started' })
    expect(isBusy(busy.status)).toBe(true)
    const done = reducer(busy, { type: 'request-finished' })
    expect(done.status).toBe('idle')
    expect(done.error).toBeNull()
    expect(done.session).toBe(session)
  })
})
