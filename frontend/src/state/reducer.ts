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

export const currentStep = (state: AppState): number => state.session?.current_step ?? 1
