import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { SessionEndedError, api, messageFor } from '../api/client'
import type {
  AnswerOutcome,
  ContactUpdate,
  ExportContents,
  ExportFormat,
  RequirementEdit,
  ResumeItemEdit,
  SessionStateResponse,
  SuggestionDecision,
} from '../api/types'
import { TOTAL_STEPS, canAdvance, currentStep, initialState, isBusy, reducer } from '../state/reducer'
import { ErrorBanner } from './ErrorBanner'
import { FollowUpQuestions } from './FollowUpQuestions'
import { JDInput } from './JDInput'
import { ParsedResumeReview } from './ParsedResumeReview'
import { PrivacyNotice } from './PrivacyNotice'
import { ProgressIndicator } from './ProgressIndicator'
import { RequirementChecklist } from './RequirementChecklist'
import { RequirementListReview } from './RequirementListReview'
import { ResumeUpload } from './ResumeUpload'
import { SessionEndedScreen } from './SessionEndedScreen'
import { StaleBanner } from './StaleBanner'
import { StepFrame } from './StepFrame'
import { SuggestionsReview } from './SuggestionsReview'
import { CoverLetterStep } from './CoverLetterStep'
import { ExportStep } from './ExportStep'
import styles from './WizardShell.module.css'

/** sessionStorage holds the session ID and nothing else (V-6). */
const SID_KEY = 'storywell.sid'

/** Titles for the steps that have a real screen. Each unit adds its own. */
const STEP_TITLES: Record<number, string> = {
  1: 'Add your resume',
  2: 'Check how we read it',
  3: 'Add the job description',
  4: 'Check the requirements',
  5: 'See how you match',
  6: 'Fill in the gaps',
  7: 'Review suggested rewrites',
  8: 'Cover letter (optional)',
  9: 'Export',
}

interface Attempt {
  operation: () => Promise<SessionStateResponse>
  options: { generating?: boolean }
  /**
   * Unit 6: set when the attempt was a download, so Retry downloads again rather
   * than replaying whatever mutation happened to come before it.
   */
  download?: { contents: ExportContents; format: ExportFormat }
}

/** Saves a downloaded file through a temporary object URL (frontend-components §6). */
function saveFile(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export function WizardShell() {
  const [state, dispatch] = useReducer(reducer, initialState)
  const [questionsRequested, setQuestionsRequested] = useState(false)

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

  // --- Unit 2, steps 3 to 6 -------------------------------------------------

  const submitJd = useCallback(
    (text: string) => {
      if (!sessionId) return
      void onMutate(() => api.submitJd(sessionId, text), { generating: true })
    },
    [sessionId, onMutate],
  )

  const saveRequirements = useCallback(
    (edits: RequirementEdit[]) => {
      if (!sessionId) return
      void onMutate(() => api.patchRequirements(sessionId, edits))
    },
    [sessionId, onMutate],
  )

  const runMatching = useCallback(() => {
    if (!sessionId) return
    void onMutate(() => api.runMatching(sessionId), { generating: true })
  }, [sessionId, onMutate])

  // `questionsRequested` is what lets step 6 tell "not asked yet" from "asked,
  // and there was nothing to ask" -- both are an empty list (correction 3).
  const generateQuestions = useCallback(() => {
    if (!sessionId) return
    setQuestionsRequested(true)
    void onMutate(() => api.generateQuestions(sessionId), { generating: true })
  }, [sessionId, onMutate])

  const answerQuestion = useCallback(
    (questionId: string, outcome: AnswerOutcome, answer?: string) => {
      if (!sessionId) return
      void onMutate(() =>
        api.answerQuestion(sessionId, questionId, answer ? { outcome, answer } : { outcome }),
      )
    },
    [sessionId, onMutate],
  )

  // --- Unit 3, step 7 ---------------------------------------------------------

  const generateSuggestions = useCallback(() => {
    if (!sessionId) return
    void onMutate(() => api.generateSuggestions(sessionId), { generating: true })
  }, [sessionId, onMutate])

  const decideSuggestion = useCallback(
    (suggestionId: string, body: SuggestionDecision) => {
      if (!sessionId) return
      void onMutate(() => api.decideSuggestion(sessionId, suggestionId, body))
    },
    [sessionId, onMutate],
  )

  const confirmSuggestion = useCallback(
    (suggestionId: string, answer: string) => {
      if (!sessionId) return
      void onMutate(() => api.createFact(sessionId, suggestionId, answer))
    },
    [sessionId, onMutate],
  )

  // --- Unit 4, step 8 ---------------------------------------------------------

  const generateCoverLetter = useCallback(
    (company: string, roleTitle: string) => {
      if (!sessionId) return
      void onMutate(() => api.generateCoverLetter(sessionId, company, roleTitle), {
        generating: true,
      })
    },
    [sessionId, onMutate],
  )

  const editLetterParagraph = useCallback(
    (paragraphId: string, text: string) => {
      if (!sessionId) return
      void onMutate(() => api.editLetterParagraph(sessionId, paragraphId, text))
    },
    [sessionId, onMutate],
  )

  const discardCoverLetter = useCallback(() => {
    if (!sessionId) return
    void onMutate(() => api.discardCoverLetter(sessionId))
  }, [sessionId, onMutate])

  // Unit 6 (FR-801 to FR-811). NOT through onMutate: export returns a file, not a
  // session, and changes nothing, so the session is never reloaded (EX-11). It
  // still uses the same busy state, error mapping and session-ended path.
  const downloadExport = useCallback(
    async (contents: ExportContents, format: ExportFormat): Promise<string | null> => {
      if (!sessionId || isBusy(state.status)) return null
      lastAttempt.current = {
        operation: () => api.getSession(sessionId),
        options: {},
        download: { contents, format },
      }
      dispatch({ type: 'request-started' })
      try {
        const file = await api.exportFiles(sessionId, contents, format)
        saveFile(file.filename, file.blob)
        dispatch({ type: 'request-finished' })
        return file.filename
      } catch (error) {
        if (error instanceof SessionEndedError) {
          sessionStorage.removeItem(SID_KEY)
          dispatch({ type: 'session-ended' })
          return null
        }
        dispatch({ type: 'request-failed', message: messageFor(error) })
        return null
      }
    },
    [sessionId, state.status],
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
    if (attempt.download) {
      void downloadExport(attempt.download.contents, attempt.download.format)
      return
    }
    void onMutate(attempt.operation, attempt.options)
  }, [onMutate, downloadExport])

  if (state.status === 'session-ended') {
    return <SessionEndedScreen onStartOver={() => window.location.reload()} />
  }

  if (!state.privacyAcknowledged) {
    return <PrivacyNotice onAcknowledge={() => dispatch({ type: 'privacy-acknowledged' })} />
  }

  const busy = isBusy(state.status)

  return (
    <main className={styles.shell}>
      <aside className={styles.sidebar}>
        <div className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            S
          </span>
          <h1 className={styles.name}>Storywell</h1>
        </div>
        <ProgressIndicator current={step} />
      </aside>
      <div className={styles.content}>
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
        {step === 3 && (
          <JDInput busy={busy} onSubmit={submitJd} session={state.session} />
        )}
        {step === 4 && state.session && (
          <RequirementListReview
            busy={busy}
            onSave={saveRequirements}
            session={state.session}
          />
        )}
        {step === 5 && state.session && (
          <RequirementChecklist busy={busy} onMatch={runMatching} session={state.session} />
        )}
        {step === 6 && state.session && (
          <FollowUpQuestions
            busy={busy}
            generated={questionsRequested || state.session.questions.length > 0}
            onGenerate={generateQuestions}
            onAnswer={answerQuestion}
            onContinue={() => goToStep(step + 1)}
            session={state.session}
          />
        )}
        {step === 7 && state.session && (
          <SuggestionsReview
            busy={busy}
            session={state.session}
            onGenerate={generateSuggestions}
            onDecide={decideSuggestion}
            onConfirm={confirmSuggestion}
          />
        )}
        {step === 8 && state.session && (
          <CoverLetterStep
            busy={busy}
            session={state.session}
            onGenerate={generateCoverLetter}
            onEdit={editLetterParagraph}
            onDiscard={discardCoverLetter}
          />
        )}
        {step === 9 && state.session && (
          <ExportStep busy={busy} session={state.session} onDownload={downloadExport} />
        )}
      </StepFrame>
      </div>
    </main>
  )
}
