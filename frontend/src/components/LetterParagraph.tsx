import { useState } from 'react'
import type { CoverLetterParagraph, SessionStateResponse } from '../api/types'
import styles from './LetterParagraph.module.css'
import { FACT_NOTE, flagText, sourceLine } from './suggestionText'
import { FLAGGED_HINT, NO_SOURCES } from './letterText'

interface Props {
  busy: boolean
  session: SessionStateResponse
  paragraph: CoverLetterParagraph
  onEdit: (paragraphId: string, text: string) => void
}

/**
 * One letter paragraph with its warnings and sources (decision 8, PR-1.5).
 *
 * As in step 7, the edit form closes only when the server's answer changes this
 * paragraph. A refused save (E3, E4) leaves it as it was, so the draft stays
 * open; the server's message is shown by the shell's error banner.
 */
export function LetterParagraph({ busy, session, paragraph, onEdit }: Props) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(paragraph.text)
  const [seen, setSeen] = useState(paragraph)

  if (seen !== paragraph) {
    setSeen(paragraph)
    setEditing(false)
    setDraft(paragraph.text)
  }

  const flagged = paragraph.flags.length > 0
  const factIds = new Set(session.facts.map((fact) => fact.id))
  const usesFact = paragraph.source_ids.some((id) => factIds.has(id))
  const lines = paragraph.source_ids
    .map((id) => ({ id, line: sourceLine(id, session.final_resume_items, session.facts) }))
    .filter((entry): entry is { id: string; line: string } => entry.line !== null)

  return (
    <li className={styles.paragraph} data-testid={`paragraph-${paragraph.id}`}>
      {editing ? (
        <form
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault()
            onEdit(paragraph.id, draft)
          }}
        >
          <label>
            Your version of this paragraph
            <textarea
              value={draft}
              maxLength={1000}
              rows={5}
              onChange={(event) => setDraft(event.target.value)}
            />
          </label>
          {flagged && <p className={styles.hint}>{FLAGGED_HINT}</p>}
          <div className={styles.actions}>
            <button type="submit" disabled={busy}>
              Save
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setEditing(false)
                setDraft(paragraph.text)
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <p className={styles.text} data-letter-text>
          {paragraph.text}
        </p>
      )}

      {flagged && (
        <ul className={styles.flags} aria-label="Warnings" role="status">
          {paragraph.flags.map((flag) => (
            <li key={flag} className={styles.flag}>
              {flagText(flag)}
            </li>
          ))}
        </ul>
      )}
      {usesFact && <p className={styles.factNote}>{FACT_NOTE}</p>}

      {/* Open by default: PR-1.5 says every claim shows its source. */}
      <details className={styles.sources} open>
        <summary>Sources</summary>
        {lines.length > 0 ? (
          <ul>
            {lines.map(({ id, line }) => (
              <li key={id}>{line}</li>
            ))}
          </ul>
        ) : (
          <p className={styles.none}>{NO_SOURCES}</p>
        )}
      </details>

      <div className={styles.actions}>
        {paragraph.edited && <span className={styles.tag}>Edited</span>}
        {!editing && (
          <button type="button" disabled={busy} onClick={() => setEditing(true)}>
            Edit
          </button>
        )}
      </div>
    </li>
  )
}
