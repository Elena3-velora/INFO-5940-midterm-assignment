// The single write path. Every mutation goes through onMutate, so the lock, the
// timeout and the error path exist in exactly one place -- which is what makes
// US-FOUNDATION-04's "identical message regardless of which step triggered it"
// true by construction rather than by five developers remembering.

import type { SessionStateResponse } from '../api/types'

export const TOTAL_STEPS = 9 // FR-902

export type Status = 'idle' | 'loading' | 'generating' | 'error' | 'session-ended'

export interface AppState {
  sessionId: string | null
  session: SessionStateResponse | null // the server's state, verbatim
  status: Status
  // Uniform for 502; code-specific for STALE_RESULT, SESSION_BUSY and
  // INVALID_INPUT (NFR-804).
  error: string | null
  privacyAcknowledged: boolean
}

export type Action =
  | { type: 'session-created'; sessionId: string }
  | { type: 'session-loaded'; session: SessionStateResponse }
  | { type: 'request-started'; generating?: boolean }
  | { type: 'request-failed'; message: string }
  /** Unit 6: a request that returns no session (a download) ended well. */
  | { type: 'request-finished' }
  | { type: 'session-ended' }
  | { type: 'privacy-acknowledged' }
  | { type: 'error-dismissed' }

export const initialState: AppState = {
  sessionId: null,
  session: null,
  status: 'idle',
  error: null,
  privacyAcknowledged: false,
}

export function reducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case 'session-created':
      return { ...state, sessionId: action.sessionId, status: 'idle', error: null }
    case 'session-loaded':
      // The server's state replaces ours wholesale. The UI never computes
      // anything the server already decided -- export_blocked above all.
      return { ...state, session: action.session, status: 'idle', error: null }
    case 'request-started':
      return { ...state, status: action.generating ? 'generating' : 'loading', error: null }
    case 'request-failed':
      return { ...state, status: 'error', error: action.message }
    case 'request-finished':
      // The session is kept as it is: export changes nothing (EX-11).
      return { ...state, status: 'idle', error: null }
    case 'session-ended':
      return { ...state, status: 'session-ended', session: null }
    case 'privacy-acknowledged':
      return { ...state, privacyAcknowledged: true }
    case 'error-dismissed':
      return { ...state, status: 'idle', error: null }
  }
}

export const isBusy = (status: Status): boolean =>
  status === 'loading' || status === 'generating'

/**
 * What each step requires before Continue is offered (team addition 3,
 * 2026-12-16).
 *
 * One table rather than a guard inside each step body, so Units 2-6 add a row
 * here instead of scattering the rule across six components -- and so a reader
 * can see every gate in the product at once.
 *
 * Each predicate reads the SERVER'S state and nothing else (P-FE-9). The
 * browser never decides whether a resume exists; it asks.
 *
 * A step with no entry is never blocked, so a unit that has not yet added its
 * row behaves exactly as before.
 */
export const STEP_GATES: Record<number, (session: SessionStateResponse) => boolean> = {
  // Steps 1 and 2 share a condition: a resume exists. The FR-120 fallback
  // always produces at least one item, so a fallback parse -- which the user
  // must still check -- correctly lets them continue.
  1: (session) => session.resume_items.length > 0,
  2: (session) => session.resume_items.length > 0,

  // Unit 2, steps 3-6.
  3: (session) => (session.jd_text ?? '').length > 0,
  4: (session) => session.requirements.length > 0,
  // Reads a stale flag deliberately: a stale match list no longer describes the
  // current requirements, and advancing on it would carry a wrong checklist into
  // suggestions. (It was the only such gate until Unit 3 added step 7.)
  5: (session) => session.matches.length > 0 && !session.stale.matches,
  // Step 6 never gates. FR-311 and FR-312 give the user an explicit right to
  // continue with questions unanswered, so a gate here would contradict them.
  6: () => true,

  // Unit 3, step 7 (FR-444, decision 9, D-2). Pending suggestions never block --
  // they export with their original text (FR-412, FR-808). Out-of-date
  // suggestions do, for step 5's reason: the cover letter would refuse them.
  // `suggestions_generated`, not `suggestions.length`: a generation that
  // suggested nothing is a real result and may continue.
  7: (session) => session.suggestions_generated && !session.stale.suggestions,

  // Unit 4, step 8 (decision 7, FR-708, CL-11). The letter is optional: with no
  // letter the user may continue. A letter that exists must be current and have
  // no flagged paragraph -- the same rule the server applies to export (D-4).
  8: (session) =>
    session.cover_letter === null ||
    (!session.stale.cover_letter &&
      session.cover_letter.paragraphs.every((paragraph) => paragraph.flags.length === 0)),
}

export function canAdvance(state: AppState): boolean {
  const step = currentStep(state)
  if (step >= TOTAL_STEPS) return false
  const gate = STEP_GATES[step]
  if (!gate) return true
  return state.session !== null && gate(state.session)
}

export const currentStep = (state: AppState): number => state.session?.current_step ?? 1
