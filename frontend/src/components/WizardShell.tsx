import { useCallback, useEffect, useReducer } from 'react'
import { SessionEndedError, api, messageFor } from '../api/client'
import type { SessionStateResponse } from '../api/types'
import { TOTAL_STEPS, currentStep, initialState, isBusy, reducer } from '../state/reducer'
import { ErrorBanner } from './ErrorBanner'
import { PrivacyNotice } from './PrivacyNotice'
import { ProgressIndicator } from './ProgressIndicator'
import { SessionEndedScreen } from './SessionEndedScreen'
import { StaleBanner } from './StaleBanner'
import { StepFrame } from './StepFrame'
import styles from './WizardShell.module.css'

/** sessionStorage holds the session ID and nothing else (V-6). */
const SID_KEY = 'storywell.sid'

export function WizardShell() {
  const [state, dispatch] = useReducer(reducer, initialState)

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

  // On mount: resume the stored session, or create one. The wizard reads state
  // on mount and after each mutation, and AT NO OTHER TIME -- a background poll
  // would refresh last_touched forever and silently delete FR-103.
  useEffect(() => {
    let cancelled = false
    const start = async () => {
      const stored = sessionStorage.getItem(SID_KEY)
      try {
        if (stored) {
          const session = await api.getSession(stored)
          if (!cancelled) {
            dispatch({ type: 'session-created', sessionId: stored })
            dispatch({ type: 'session-loaded', session })
          }
          return
        }
        const { session_id } = await api.createSession()
        sessionStorage.setItem(SID_KEY, session_id)
        const session = await api.getSession(session_id)
        if (!cancelled) {
          dispatch({ type: 'session-created', sessionId: session_id })
          dispatch({ type: 'session-loaded', session })
        }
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
    void start()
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
          onRetry={() => goToStep(step)}
          onDismiss={() => dispatch({ type: 'error-dismissed' })}
        />
      )}
      <StepFrame
        title={`Step ${step}`}
        busy={busy}
        canGoBack={step > 1}
        canGoNext={step < TOTAL_STEPS}
        onBack={() => goToStep(step - 1)}
        onNext={() => goToStep(step + 1)}
      >
        {/* Step bodies are owned by their units; Foundation ships the frame. */}
        <p>This step is provided by its own unit.</p>
      </StepFrame>
    </main>
  )
}
