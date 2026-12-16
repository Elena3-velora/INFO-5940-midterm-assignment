import { useState } from 'react'
import type { AnswerOutcome, FollowUpQuestion } from '../api/types'
import styles from './QuestionCard.module.css'

/** A6 / SECURITY-05. */
export const MAX_ANSWER_CHARS = 1_000

interface Props {
  question: FollowUpQuestion
  busy: boolean
  onAnswer: (outcome: AnswerOutcome, answer?: string) => void
}

const SETTLED: Record<string, string> = {
  answered: 'Answered',
  no: 'You answered no',
  skipped: 'Skipped',
}

export function QuestionCard({ question, busy, onAnswer }: Props) {
  const [answer, setAnswer] = useState('')
  const settled = question.state !== 'unanswered'
  const tooLong = answer.length > MAX_ANSWER_CHARS
  const inputId = `answer-${question.id}`

  return (
    <li className={settled ? styles.cardSettled : styles.card}>
      <p className={styles.requirement}>{question.requirement}</p>
      {/* The textarea is labelled by the QUESTION, not by a generic "Answer", so
          a user tabbing through hears what they are answering. */}
      <label className={styles.question} htmlFor={inputId}>
        {question.question}
      </label>

      {settled ? (
        <p className={styles.settled}>{SETTLED[question.state]}</p>
      ) : (
        <>
          <textarea
            id={inputId}
            rows={3}
            value={answer}
            disabled={busy}
            aria-invalid={tooLong}
            onChange={(event) => setAnswer(event.target.value)}
            placeholder="In your own words."
          />
          {answer.length > 800 && (
            <p className={tooLong ? styles.countOver : styles.count} aria-live="polite">
              {answer.length} of {MAX_ANSWER_CHARS} characters
            </p>
          )}
          <div className={styles.actions}>
            <button
              type="button"
              className={styles.save}
              disabled={busy || !answer.trim() || tooLong}
              onClick={() => onAnswer('answer', answer)}
            >
              Save answer
            </button>
            <button type="button" disabled={busy} onClick={() => onAnswer('no')}>
              No
            </button>
            <button type="button" disabled={busy} onClick={() => onAnswer('skip')}>
              Skip
            </button>
          </div>
        </>
      )}
    </li>
  )
}
