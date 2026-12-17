import { useState } from 'react'
import type { SessionStateResponse } from '../api/types'
import styles from './CoverLetterStep.module.css'
import { LetterParagraph } from './LetterParagraph'
import {
  COMPANY_HINT,
  LETTER_INTRO,
  NAME_MISSING,
  REMOVE_WARNING,
  REPLACE_WARNING,
  WRITING,
  wordCount,
} from './letterText'

interface Props {
  busy: boolean
  session: SessionStateResponse
  onGenerate: (company: string, roleTitle: string) => void
  onEdit: (paragraphId: string, text: string) => void
  onDiscard: () => void
}

type Confirming = 'replace' | 'remove' | null

/** The 100-character cap on company and role (decision 3). */
const MAX_COMPANY_CHARS = 100

/**
 * Step 8 (US-COVER-01 to 03). Shows the whole letter exactly as the export will
 * print it: the server's greeting, the paragraphs, the server's closing, and the
 * name from ContactInfo (decision 8). Holds no copy of the letter: every action
 * replaces the session from the server's response.
 *
 * GENERATION STARTS FROM A BUTTON, never from a screen-open effect (StrictMode
 * would send a second request and show SESSION_BUSY).
 */
export function CoverLetterStep({ busy, session, onGenerate, onEdit, onDiscard }: Props) {
  const letter = session.cover_letter
  const [company, setCompany] = useState(letter?.company ?? '')
  const [roleTitle, setRoleTitle] = useState(letter?.role_title ?? '')
  const [confirming, setConfirming] = useState<Confirming>(null)
  const edited = letter?.paragraphs.some((p) => p.edited) ?? false
  const name = session.contact.name.trim()

  const generate = () => {
    if (edited && confirming !== 'replace') {
      setConfirming('replace') // decision 6: ask before replacing edits
      return
    }
    setConfirming(null)
    onGenerate(company, roleTitle)
  }

  const remove = () => {
    if (edited && confirming !== 'remove') {
      setConfirming('remove')
      return
    }
    setConfirming(null)
    onDiscard()
  }

  return (
    <div className={styles.step}>
      <p className={styles.intro}>{LETTER_INTRO}</p>

      <div className={styles.form}>
        <label>
          Company name (optional)
          <input
            value={company}
            maxLength={MAX_COMPANY_CHARS}
            disabled={busy}
            onChange={(event) => setCompany(event.target.value)}
          />
        </label>
        <label>
          Role title (optional)
          <input
            value={roleTitle}
            maxLength={MAX_COMPANY_CHARS}
            disabled={busy}
            onChange={(event) => setRoleTitle(event.target.value)}
          />
        </label>
        {confirming === null && (
          <button type="button" className={styles.run} disabled={busy} onClick={generate}>
            {busy ? WRITING : letter ? 'Regenerate letter' : 'Write my cover letter'}
          </button>
        )}
      </div>
      <p className={styles.hint}>{COMPANY_HINT}</p>

      {confirming !== null && (
        <div className={styles.confirm} role="alert">
          <p>{confirming === 'replace' ? REPLACE_WARNING : REMOVE_WARNING}</p>
          <button
            type="button"
            disabled={busy}
            onClick={confirming === 'replace' ? generate : remove}
          >
            {confirming === 'replace' ? 'Replace my letter' : 'Remove my letter'}
          </button>
          <button type="button" disabled={busy} onClick={() => setConfirming(null)}>
            Keep my letter
          </button>
        </div>
      )}

      {letter && (
        <>
          <article className={styles.letter} aria-label="Your cover letter">
            {/* data-letter-text marks exactly the lines the export prints. */}
            <p className={styles.letterLine} data-letter-text>
              {letter.greeting}
            </p>
            <ul className={styles.paragraphs}>
              {letter.paragraphs.map((paragraph) => (
                <LetterParagraph
                  key={paragraph.id}
                  busy={busy}
                  session={session}
                  paragraph={paragraph}
                  onEdit={onEdit}
                />
              ))}
            </ul>
            <div className={styles.closing}>
              <p className={styles.letterLine} data-letter-text>
                {letter.closing}
              </p>
              {name ? (
                <p className={styles.letterLine} data-letter-text>
                  {name}
                </p>
              ) : null}
            </div>
          </article>
          {/* Outside the letter, so it can never be mistaken for letter text (FR-705). */}
          {!name && <p className={styles.nameMissing}>{NAME_MISSING}</p>}
          <p className={styles.count}>
            {wordCount(letter.paragraphs.map((p) => p.text))} words
          </p>
          {confirming === null && (
            <button type="button" className={styles.remove} disabled={busy} onClick={remove}>
              Remove letter
            </button>
          )}
        </>
      )}
    </div>
  )
}
