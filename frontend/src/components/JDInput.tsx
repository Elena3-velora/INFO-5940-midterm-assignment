import { useState } from 'react'
import type { SessionStateResponse } from '../api/types'
import styles from './JDInput.module.css'

/** FR-113. The server enforces this too; the browser only avoids a pointless trip. */
export const MAX_JD_CHARS = 15_000

interface Props {
  busy: boolean
  onSubmit: (text: string) => void
  session: SessionStateResponse | null
}

/**
 * Step 3 (US-MATCH-01): paste a job description.
 *
 * Pasted text only -- scraping job sites is out of scope (FR-201), so there is
 * no URL field to explain away.
 */
export function JDInput({ busy, onSubmit, session }: Props) {
  const [text, setText] = useState(session?.jd_text ?? '')

  const tooLong = text.length > MAX_JD_CHARS
  const empty = text.trim().length === 0
  // Submitting a different JD is destructive (decision 6), and the user should
  // be told before they press the button rather than after.
  const replacing = (session?.requirements.length ?? 0) > 0

  return (
    <div className={styles.jd}>
      <p className={styles.intro}>
        Paste the job description. We will pull out what the job is asking for, and you can
        fix the list before we match it against your resume.
      </p>

      <label className={styles.label} htmlFor="jd-text">
        Job description
      </label>
      <textarea
        id="jd-text"
        rows={16}
        value={text}
        disabled={busy}
        onChange={(event) => setText(event.target.value)}
        placeholder="Paste the full job description here."
      />

      <p
        className={tooLong ? styles.countOver : styles.count}
        aria-live="polite"
      >
        {text.length.toLocaleString()} of {MAX_JD_CHARS.toLocaleString()} characters
        {tooLong ? ' — too long to submit' : ''}
      </p>

      {replacing && (
        <p className={styles.warning} role="status">
          Submitting a different job description replaces your requirement list, matches and
          questions. Facts you have confirmed are kept.
        </p>
      )}

      <button
        type="button"
        className={styles.submit}
        disabled={busy || empty || tooLong}
        onClick={() => onSubmit(text)}
      >
        {busy ? 'Reading the job description…' : 'Find the requirements'}
      </button>
    </div>
  )
}
