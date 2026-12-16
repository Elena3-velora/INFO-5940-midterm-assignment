import { useState } from 'react'
import type { SessionStateResponse, Suggestion, SuggestionDecision } from '../api/types'
import { SuggestionCard } from './SuggestionCard'
import styles from './SuggestionsReview.module.css'

interface Props {
  busy: boolean
  session: SessionStateResponse
  onGenerate: () => void
  onDecide: (suggestionId: string, body: SuggestionDecision) => void
  onConfirm: (suggestionId: string, answer: string) => void
}

export const RESET_WARNING = 'Regenerating replaces all suggestions and clears your decisions.'
export const EMPTY_RESULT = 'No changes suggested. Your lines will be used as they are.'

const GROUPS: { key: Suggestion['group']; title: string }[] = [
  { key: 'jd', title: 'Matches the job' },
  { key: 'wording', title: 'Clearer wording' },
]

/**
 * Step 7 (US-SUGGEST-01 to 05). Holds no copy of the suggestions: every action
 * replaces the session from the server's response.
 *
 * GENERATION STARTS FROM A BUTTON, never from a screen-open effect: StrictMode
 * runs effects twice, which would send a second request and show SESSION_BUSY.
 */
export function SuggestionsReview({ busy, session, onGenerate, onDecide, onConfirm }: Props) {
  const [confirmingReset, setConfirmingReset] = useState(false)
  const generated = session.suggestions_generated
  const anyDecided = session.suggestions.some((s) => s.status !== 'pending')

  const generate = () => {
    if (generated && anyDecided && !confirmingReset) {
      setConfirmingReset(true) // decision 8: ask before clearing decisions
      return
    }
    setConfirmingReset(false)
    onGenerate()
  }

  return (
    <div className={styles.review}>
      <div className={styles.bar}>
        {!generated && (
          <p className={styles.intro}>
            We will suggest clearer wording for your bullets, checked against your resume.
          </p>
        )}
        {confirmingReset ? (
          <div className={styles.confirm} role="alert">
            <p>{RESET_WARNING}</p>
            <button type="button" disabled={busy} onClick={generate}>
              Regenerate anyway
            </button>
            <button type="button" disabled={busy} onClick={() => setConfirmingReset(false)}>
              Cancel
            </button>
          </div>
        ) : (
          <button type="button" className={styles.run} disabled={busy} onClick={generate}>
            {busy ? 'Writing suggestions…' : generated ? 'Regenerate' : 'Generate suggestions'}
          </button>
        )}
      </div>

      {session.withheld_suggestion_count > 0 && (
        <p className={styles.withheld} role="status">
          {session.withheld_suggestion_count === 1
            ? '1 suggestion was withheld because it could not be traced to your resume.'
            : `${session.withheld_suggestion_count} suggestions were withheld because they could not be traced to your resume.`}
        </p>
      )}

      {generated && session.suggestions.length === 0 && (
        <p className={styles.empty}>{EMPTY_RESULT}</p>
      )}

      {GROUPS.map(({ key, title }) => {
        const members = session.suggestions.filter((s) => s.group === key)
        if (members.length === 0) return null
        return (
          <section key={key} className={styles.group} aria-label={title}>
            <h3>{title}</h3>
            <ul className={styles.list}>
              {members.map((suggestion) => (
                <SuggestionCard
                  key={suggestion.id}
                  busy={busy}
                  session={session}
                  suggestion={suggestion}
                  onDecide={onDecide}
                  onConfirm={onConfirm}
                />
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
