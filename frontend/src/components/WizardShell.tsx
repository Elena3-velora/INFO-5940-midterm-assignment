import { useCallback, useEffect, useReducer, useRef } from 'react'
import { SessionEndedError, api, messageFor } from '../api/client'
import type { ContactUpdate, ResumeItemEdit, SessionStateResponse } from '../api/types'
import { TOTAL_STEPS, canAdvance, currentStep, initialState, isBusy, reducer } from '../state/reducer'
import { ErrorBanner } from './ErrorBanner'
import { ParsedResumeReview } from './ParsedResumeReview'
import { PrivacyNotice } from './PrivacyNotice'
import { ProgressIndicator } from './ProgressIndicator'
import { ResumeUpload } from './ResumeUpload'
import { SessionEndedScreen } from './SessionEndedScreen'
import { StaleBanner } from './StaleBanner'
import { StepFrame } from './StepFrame'
import styles from './WizardShell.module.css'

/** sessionStorage holds the session ID and nothing else (V-6). */
const SID_KEY = 'storywell.sid'

/** Titles for the steps that have a real screen. Each unit adds its own. */
const STEP_TITLES: Record<number, string> = {
  1: 'Add your resume',
  2: 'Check how we read it',
}

interface Attempt {
  operation: () => Promise<SessionStateResponse>
  options: { generating?: boolean }
}

export function WizardShell() {
  const [state, dispatch] = useReducer(reducer, initialState)

  /**
   * The operation that failed, so Retry can re-run THAT and not something else.
   * A ref, not reducer state: it holds a closure, it is never rendered, and
   * writing it must not itself cause a render.
   */
  const lastAttempt = useRef<Attempt | null>(null)

  /**
   * The single write path. Putting the lock, the timeout and the error mapping
   * here is what makes the uniform-message guarantee hold by construction.
   */
  const onMutate = useCallback(
    async (
      operation: () => Promise<SessionStateResponse>,
      options: { generating?: boolean } = {},
    ) => {
      if (isBusy(state.status)) return // the client-side lock; the server has its own (NFR-310)
      // Recorded BEFORE the await, so a failure always has an attempt to replay.
      lastAttempt.current = { operation, options }
      dispatch({ type: 'request-started', generating: options.generating })
      try {
        dispatch({ type: 'session-loaded', session: await operation() })
      } catch (error) {
        if (error instanceof SessionEndedError) {
          sessionStorage.removeItem(SID_KEY)
          dispatch({ type: 'session-ended' })
          return
        }
        dispatch({ type: 'request-failed', message: messageFor(error) })
      }
    },
    [state.status],
  )

  /**
   * Re-runs the operation that failed, with its original options so a retried
   * generation still shows the generating state.
   *
   * The first implementation called goToStep(step) here: Retry re-saved the
   * wizard position and reported success while the upload or generation the
   * user was waiting on had never been retried at all.
   *
   * Passed unconditionally. Both paths that can set state.error -- onMutate's
   * catch and the bootstrap's -- record the attempt before awaiting, so an
   * error on screen always has something to replay. Gating the prop on
   * lastAttempt.current would mean reading a ref during render, which React
   * rightly forbids; the guard lives in ErrorBanner for callers that genuinely
   * have nothing to retry.
   */
  const retry = useCallback(() => {
    const attempt = lastAttempt.current
    if (!attempt) return
    void onMutate(attempt.operation, attempt.options)
  }, [onMutate])

  // On mount: resume the stored session, or create one. The wizard reads state
  // on mount and after each mutation, and AT NO OTHER TIME -- a background poll
  // would refresh last_touched forever and silently delete FR-103.
  useEffect(() => {
    let cancelled = false

    // Resume or create, returning the loaded session. Written as an operation of
    // the same shape onMutate takes, so a failure here is retryable like any
    // other. Before, Retry on a failed mount called goToStep with no sessionId
    // and returned immediately -- the button did literally nothing.
    const start = async (): Promise<SessionStateResponse> => {
      const stored = sessionStorage.getItem(SID_KEY)
      if (stored) {
        const session = await api.getSession(stored)
        dispatch({ type: 'session-created', sessionId: stored })
        return session
      }
      const { session_id } = await api.createSession()
      sessionStorage.setItem(SID_KEY, session_id)
      dispatch({ type: 'session-created', sessionId: session_id })
      return api.getSession(session_id)
    }

    lastAttempt.current = { operation: start, options: {} }

    const run = async () => {
      try {
        const session = await start()
        if (!cancelled) dispatch({ type: 'session-loaded', session })
      } catch (error) {
        if (cancelled) return
        if (error instanceof SessionEndedError) {
          sessionStorage.removeItem(SID_KEY)
          dispatch({ type: 'session-ended' })
          return
        }
        dispatch({ type: 'request-failed', message: messageFor(error) })
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [])

  const step = currentStep(state)
  const sessionId = state.sessionId

  // FR-905: every forward and back navigation persists the step, so a reload
  // returns the user where they were rather than to step 1.
  const goToStep = useCallback(
    (next: number) => {
      if (!sessionId || next < 1 || next > TOTAL_STEPS) return
      void onMutate(() => api.setStep(sessionId, next))
    },
    [sessionId, onMutate],
  )

  // Unit 5 (FR-110 to FR-134). Each hands onMutate an operation and nothing
  // else, so the lock, the timeout and the error vocabulary stay in one place.
  const uploadResume = useCallback(
    (file: File) => {
      if (!sessionId) return
      void onMutate(() => api.uploadResume(sessionId, file))
    },
    [sessionId, onMutate],
  )

  const pasteResume = useCallback(
    (text: string) => {
      if (!sessionId) return
      void onMutate(() => api.pasteResume(sessionId, text))
    },
    [sessionId, onMutate],
  )

  const editItems = useCallback(
    (edit: ResumeItemEdit) => {
      if (!sessionId) return
      void onMutate(() => api.patchItems(sessionId, [edit]))
    },
    [sessionId, onMutate],
  )

  const saveContact = useCallback(
    (update: ContactUpdate) => {
      if (!sessionId) return
      void onMutate(() => api.patchContact(sessionId, update))
    },
    [sessionId, onMutate],
  )

  if (state.status === 'session-ended') {
    return <SessionEndedScreen onStartOver={() => window.location.reload()} />
  }

  if (!state.privacyAcknowledged) {
    return <PrivacyNotice onAcknowledge={() => dispatch({ type: 'privacy-acknowledged' })} />
  }

  const busy = isBusy(state.status)

  return (
    <main className={styles.shell}>
      <h1>Storywell</h1>
      <ProgressIndicator current={step} />
      {state.session && <StaleBanner stale={state.session.stale} />}
      {state.error && (
        <ErrorBanner
          message={state.error}
          onRetry={retry}
          onDismiss={() => dispatch({ type: 'error-dismissed' })}
        />
      )}
      <StepFrame
        title={STEP_TITLES[step] ?? `Step ${step}`}
        busy={busy}
        canGoBack={step > 1}
        // The gate lives in reducer.ts, not here: one table for the whole
        // product rather than a guard per step body (team addition 3).
        canGoNext={canAdvance(state)}
        onBack={() => goToStep(step - 1)}
        onNext={() => goToStep(step + 1)}
      >
        {step === 1 && (
          <ResumeUpload
            busy={busy}
            onUpload={uploadResume}
            onPaste={pasteResume}
            session={state.session}
          />
        )}
        {step === 2 && state.session && (
          <ParsedResumeReview
            session={state.session}
            busy={busy}
            onEdit={editItems}
            onSaveContact={saveContact}
          />
        )}
        {/* Steps 3-9 are owned by their own units; Foundation ships the frame. */}
        {step > 2 && <p>This step is provided by its own unit.</p>}
      </StepFrame>
    </main>
  )
}
