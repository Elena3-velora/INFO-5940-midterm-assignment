import type { SessionStateResponse } from '../api/types'
import { ChecklistRow } from './ChecklistRow'
import styles from './RequirementChecklist.module.css'

interface Props {
  busy: boolean
  onMatch: () => void
  session: SessionStateResponse
}

/**
 * Step 5 (US-MATCH-03): every requirement checked against the resume.
 *
 * MATCHING STARTS FROM A BUTTON, never from a screen-open effect (correction 6).
 * React StrictMode runs effects twice in development, so an auto-start would
 * send a second request, hit the per-session lock and show SESSION_BUSY on a
 * screen that is working correctly.
 */
export function RequirementChecklist({ busy, onMatch, session }: Props) {
  const stale = session.stale.matches
  const hasMatches = session.matches.length > 0

  // Evidence IDs are resolved to their text here: `exp1.b1` means nothing to a
  // user. An ID that no longer resolves is simply not shown -- though M3 means
  // one should never reach the browser.
  const textFor = (id: string): string | null =>
    session.resume_items.find((item) => item.id === id)?.text ??
    session.facts.find((fact) => fact.id === id)?.answer ??
    null

  /**
   * CORRECTION 1: the confirmation is read from the FACT, not from the question.
   *
   * Questions are cleared on a new JD, a requirement edit and a successful
   * re-run, while the facts survive. A question-sourced confirmation would
   * vanish from this screen exactly when the user re-runs matching and most
   * needs to see what they have already told us.
   */
  const confirmationFor = (requirement: string) =>
    session.facts.find((fact) => fact.requirement === requirement) ?? null

  if (!hasMatches) {
    return (
      <div className={styles.checklist}>
        <p className={styles.intro}>
          We will check each requirement against your resume and show you the lines that
          support it.
        </p>
        <button type="button" className={styles.run} disabled={busy} onClick={onMatch}>
          {busy ? 'Checking your resume…' : 'Match my resume'}
        </button>
      </div>
    )
  }

  return (
    <div className={styles.checklist}>
      <p className={styles.intro}>
        Every requirement from the job description, checked against your resume.
      </p>

      {stale && (
        <div className={styles.stale} role="status">
          <p className={styles.staleText}>
            Your requirements changed since this was matched. Run it again before continuing.
          </p>
          <button type="button" disabled={busy} onClick={onMatch}>
            {busy ? 'Checking…' : 'Re-run matching'}
          </button>
        </div>
      )}

      <ul className={stale ? styles.listStale : styles.list}>
        {session.matches.map((match) => (
          <ChecklistRow
            key={match.requirement}
            match={match}
            textFor={textFor}
            confirmation={confirmationFor(match.requirement)}
          />
        ))}
      </ul>

      {!stale && (
        <button type="button" className={styles.rerun} disabled={busy} onClick={onMatch}>
          {busy ? 'Checking…' : 'Match again'}
        </button>
      )}
    </div>
  )
}
