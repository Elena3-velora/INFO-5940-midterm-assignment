// The single fetch path. One parse, one error vocabulary, one timeout.

import type {
  AnswerInput,
  ContactUpdate,
  ExportContents,
  ExportFormat,
  RequirementEdit,
  ResumeItemEdit,
  SessionStateResponse,
  SuggestionDecision,
} from './types'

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
 *   EXPORT_BLOCKED lists the exact reasons export is refused (Unit 6 decision 6)
 *
 * Both 409 codes share a status, which is why this branches on `code` and never
 * on status alone. An UNRECOGNISED code still falls back to the uniform message:
 * a code this client does not know means a client/server version mismatch, and
 * the server's text is not guaranteed to be user-facing in that case.
 */
const CODES_WITH_OWN_MESSAGE = new Set([
  'STALE_RESULT',
  'SESSION_BUSY',
  'INVALID_INPUT',
  'EXPORT_BLOCKED',
])

export function messageFor(error: unknown): string {
  if (error instanceof ApiError && CODES_WITH_OWN_MESSAGE.has(error.code)) {
    return error.message
  }
  return UNIFORM_ERROR
}

/**
 * The one fetch: timeout, 404, and the error envelope. Both the JSON path and the
 * binary export path go through it, so there is still one error vocabulary
 * (Unit 6 frontend-components §6). Returns the response only when it is ok.
 */
async function send(path: string, init?: RequestInit): Promise<Response> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  try {
    // A FormData body must NOT carry an explicit Content-Type: the browser sets
    // it itself, with the multipart boundary the server needs to parse the
    // parts. Sending `application/json` here made every upload unparseable.
    // Corrected at the team's instruction, 2026-12-16.
    const isFormData = init?.body instanceof FormData
    const response = await fetch(path, {
      ...init,
      signal: controller.signal,
      headers: {
        ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
        ...(init?.headers ?? {}),
      },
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

    return response
  } finally {
    clearTimeout(timer)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init)
  return (await response.json()) as T
}

/** A downloaded export: the server's file name and the bytes. */
export interface ExportedFile {
  filename: string
  blob: Blob
}

const FALLBACK_NAMES: Record<ExportContents, string> = {
  resume: 'Resume',
  cover_letter: 'Cover_Letter',
  both: 'Application',
}

/** `attachment; filename="Priya_Natarajan_Resume.pdf"` -> the quoted name, or null. */
export function filenameFrom(disposition: string | null): string | null {
  const match = disposition?.match(/filename="([^"]+)"/)
  return match ? match[1] : null
}

export function fallbackFilename(contents: ExportContents, format: ExportFormat): string {
  return `${FALLBACK_NAMES[contents]}.${contents === 'both' ? 'zip' : format}`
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

  /** FR-110: the file never becomes a string here -- it is streamed as multipart. */
  uploadResume: (sessionId: string, file: File) => {
    const body = new FormData()
    body.append('file', file)
    return request<SessionStateResponse>(`/api/sessions/${sessionId}/resume`, {
      method: 'POST',
      body,
    })
  },

  /** FR-113. Multipart for this too, so the server has one code path. */
  pasteResume: (sessionId: string, text: string) => {
    const body = new FormData()
    body.append('text', text)
    return request<SessionStateResponse>(`/api/sessions/${sessionId}/resume`, {
      method: 'POST',
      body,
    })
  },

  /** FR-130, FR-134. A rejected batch changes nothing server-side. */
  patchItems: (sessionId: string, edits: ResumeItemEdit[]) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/items`, {
      method: 'PATCH',
      body: JSON.stringify(edits),
    }),

  /** FR-133. Marks nothing stale. */
  patchContact: (sessionId: string, update: ContactUpdate) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/contact`, {
      method: 'PATCH',
      body: JSON.stringify(update),
    }),

  // --- Unit 2: JD & Matching, steps 3 to 6 ---------------------------------

  /** FR-201, FR-210. One LLM call. Replaces the requirement list. */
  submitJd: (sessionId: string, text: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/jd`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  /** FR-211. One batch; every index refers to the pre-batch list (R9). */
  patchRequirements: (sessionId: string, edits: RequirementEdit[]) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/requirements`, {
      method: 'PATCH',
      body: JSON.stringify(edits),
    }),

  /** FR-220 to FR-224. One LLM call, started by a button (correction 6). */
  runMatching: (sessionId: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/requirements/match`, {
      method: 'POST',
    }),

  /** FR-301. One LLM call, or none when there are no gaps. */
  generateQuestions: (sessionId: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/questions`, {
      method: 'POST',
    }),

  /** FR-320, FR-321. The answer is stored verbatim and cannot be changed. */
  answerQuestion: (sessionId: string, questionId: string, body: AnswerInput) =>
    request<SessionStateResponse>(
      `/api/sessions/${sessionId}/questions/${questionId}/answer`,
      { method: 'POST', body: JSON.stringify(body) },
    ),

  /**
   * FR-330 to FR-332. CHANGED by Unit 3 (F1, D-1): names the suggestion, so the
   * server creates the fact and re-checks that suggestion in one request. The
   * question is written by the server. No screen called the old signature.
   */
  createFact: (sessionId: string, suggestionId: string, answer: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/facts`, {
      method: 'POST',
      body: JSON.stringify({ suggestion_id: suggestionId, answer }),
    }),

  /** FR-401. One LLM call, started by a button, never on mount. */
  generateSuggestions: (sessionId: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/suggestions`, {
      method: 'POST',
    }),

  /** FR-440, FR-441. Accept, reject or edit; any decision may follow any other. */
  decideSuggestion: (sessionId: string, suggestionId: string, body: SuggestionDecision) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/suggestions/${suggestionId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  /** FR-702 to FR-704. One LLM call, started by a button. Blank means not typed (G5). */
  generateCoverLetter: (sessionId: string, company: string, roleTitle: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/cover-letter`, {
      method: 'POST',
      body: JSON.stringify({
        company: company.trim() || null,
        role_title: roleTitle.trim() || null,
      }),
    }),

  /** FR-706. The edit is the user's own words and clears that paragraph's flags. */
  editLetterParagraph: (sessionId: string, paragraphId: string, text: string) =>
    request<SessionStateResponse>(
      `/api/sessions/${sessionId}/cover-letter/paragraphs/${paragraphId}`,
      { method: 'PATCH', body: JSON.stringify({ text }) },
    ),

  /** FR-708, D-5: "Remove letter". */
  discardCoverLetter: (sessionId: string) =>
    request<SessionStateResponse>(`/api/sessions/${sessionId}/cover-letter`, {
      method: 'DELETE',
    }),

  // --- Unit 6: Export, step 9 -----------------------------------------------

  /**
   * FR-801 to FR-811. Returns the file, never a session: export changes nothing
   * (EX-11). A refusal is the usual envelope -- EXPORT_BLOCKED (409) or
   * INVALID_INPUT (422) -- and arrives as an ApiError with the server's message.
   */
  exportFiles: async (
    sessionId: string,
    contents: ExportContents,
    format: ExportFormat,
  ): Promise<ExportedFile> => {
    const response = await send(`/api/sessions/${sessionId}/export`, {
      method: 'POST',
      body: JSON.stringify({ contents, format }),
    })
    return {
      filename:
        filenameFrom(response.headers.get('Content-Disposition')) ??
        fallbackFilename(contents, format),
      blob: await response.blob(),
    }
  },
}
