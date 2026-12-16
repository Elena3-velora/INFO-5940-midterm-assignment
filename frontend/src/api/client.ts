// The single fetch path. One parse, one error vocabulary, one timeout.

import type { SessionStateResponse } from './types'

// NFR-404: the server's own deadline is 120s, so the client waits longer and the
// server always fails first. Raised from 90s at the team's instruction after the
// NFR Requirements review found that 90s would have let the browser abandon a
// request the server was still serving.
export const REQUEST_TIMEOUT_MS = 150_000

export const UNIFORM_ERROR = 'We could not generate that. Please retry.'

/** A 404: the session is gone. The shell replaces the whole tree. */
export class SessionEndedError extends Error {}

/** Any other deliberate server error, carrying its code so callers can branch. */
export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

/**
 * Which codes show the server's own message rather than the uniform one.
 *
 * The uniform message exists to stop internal detail leaking through five
 * different failure paths (US-FOUNDATION-04). It was never meant to suppress a
 * message written FOR the user:
 *
 *   STALE_RESULT   needs a different action first
 *   SESSION_BUSY   needs only time
 *   INVALID_INPUT  names something the user can fix (NFR-804)
 *
 * Both 409 codes share a status, which is why this branches on `code` and never
 * on status alone. An UNRECOGNISED code still falls back to the uniform message:
 * a code this client does not know means a client/server version mismatch, and
 * the server's text is not guaranteed to be user-facing in that case.
 */
const CODES_WITH_OWN_MESSAGE = new Set(['STALE_RESULT', 'SESSION_BUSY', 'INVALID_INPUT'])

export function messageFor(error: unknown): string {
  if (error instanceof ApiError && CODES_WITH_OWN_MESSAGE.has(error.code)) {
    return error.message
  }
  return UNIFORM_ERROR
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  try {
    const response = await fetch(path, {
      ...init,
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    })

    if (response.status === 404) throw new SessionEndedError('session ended')

    if (!response.ok) {
      // Every error body is the envelope - including FastAPI's own validation
      // failures, which the server remaps.
      let code = 'INTERNAL_ERROR'
      let message = UNIFORM_ERROR
      try {
        const body = (await response.json()) as { error?: { code?: string; message?: string } }
        code = body.error?.code ?? code
        message = body.error?.message ?? message
      } catch {
        // A body that is not the envelope is treated as an unknown failure.
      }
      throw new ApiError(code, message, response.status)
    }

    return (await response.json()) as T
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  createSession: () => request<{ session_id: string }>('/api/sessions', { method: 'POST' }),

  getSession: (sessionId: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}`),

  /** FR-905: called on every forward and back navigation. */
  setStep: (sessionId: string, step: number) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/step`, {
      method: 'PUT',
      body: JSON.stringify({ step }),
    }),
}
