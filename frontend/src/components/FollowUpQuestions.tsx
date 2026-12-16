import { useState } from 'react'
import type { AnswerOutcome, SessionStateResponse } from '../api/types'
import { QuestionCard } from './QuestionCard'
import styles from './FollowUpQuestions.module.css'

/** FR-310. Named, not a literal in two files. */
export const ROUND_SIZE = 3

interface Props {
  busy: boolean
  /** True once the server has been asked, so "none" is distinguishable from "not yet". */
  generated: boolean
  onGenerate: () => void
  onAnswer: (questionId: string, outcome: AnswerOutcome, answer?: string) => void
  onContinue: () => void
  session: SessionStateResponse
}

/**
 * Step 6 (US-MATCH-04, US-MATCH-05): answer gaps in rounds of three.
 *
 * Generation starts FROM A BUTTON (correction 6), like matching.
 *
 * The opening round on return is COMPUTED, not stored: the first round holding
 * an unanswered question. A reload therefore resumes where the user left off
 * without the server having to remember a round index.
 */
export function FollowUpQuestions({
  busy,
  generated,
  onGenerate,
  onAnswer,
  onContinue,
  session,
}: Props) {
  const questions = session.questions
  const firstUnanswered = questions.findIndex((q) => q.state === 'unanswered')
  const [round, setRound] = useState(
    firstUnanswered < 0 ? 0 : Math.floor(firstUnanswered / ROUND_SIZE),
  )

  // Three counts, not two (team, 2026-12-16). Lumping "no" in with "skipped"
  // misreported a deliberate answer as one the user never gave: "no" means "I do
  // not have this experience", which is information Unit 3 acts on, while
  // "skipped" means they declined to say either way. Decision 4 keeps them as
  // separate states for that reason, so the footer must keep them separate too.
  const answered = questions.filter((q) => q.state === 'answered').length
  const saidNo = questions.filter((q) => q.state === 'no').length
  const skipped = questions.filter((q) => q.state === 'skipped').length
  const shown = questions.slice(round * ROUND_SIZE, (round + 1) * ROUND_SIZE)
  const more = (round + 1) * ROUND_SIZE < questions.length

  if (!generated && questions.length === 0) {
    return (
      <div className={styles.questions}>
        <p className={styles.intro}>
          We will ask about the requirements your resume does not already show, so your answers
          can be used later in your own words.
        </p>
        <button type="button" className={styles.generate} disabled={busy} onClick={onGenerate}>
          {busy ? 'Finding your gaps…' : 'Find my gaps'}
        </button>
      </div>
    )
  }

  if (questions.length === 0) {
    // Correction 3: the server made no call because there was nothing to ask.
    return (
      <div className={styles.questions}>
        <p className={styles.none}>No follow-up questions.</p>
        <p className={styles.intro}>
          Your resume already shows evidence for every requirement, so there is nothing to
          confirm.
        </p>
      </div>
    )
  }

  return (
    <div className={styles.questions}>
      <p className={styles.intro}>
        Answer in your own words. We store your answer exactly as you type it.
      </p>

      {/* Correction 8, shown once per screen rather than per card. */}
      {firstUnanswered >= 0 && (
        <p className={styles.warning} role="status">
          Your answer is saved exactly as you type it and cannot be changed afterwards.
        </p>
      )}

      <ul className={styles.list}>
        {shown.map((question) => (
          <QuestionCard
            key={question.id}
            question={question}
            busy={busy}
            onAnswer={(outcome, answer) => onAnswer(question.id, outcome, answer)}
          />
        ))}
      </ul>

      <div className={styles.actions}>
        {more && (
          <button type="button" disabled={busy} onClick={() => setRound((n) => n + 1)}>
            Answer more
          </button>
        )}
        <button type="button" className={styles.continue} disabled={busy} onClick={onContinue}>
          Continue to suggestions
        </button>
      </div>

      <p className={styles.progress} aria-live="polite">
        {answered} of {questions.length} answered
        {saidNo > 0 ? ` · ${saidNo} no` : ''}
        {skipped > 0 ? ` · ${skipped} skipped` : ''}
      </p>
    </div>
  )
}
