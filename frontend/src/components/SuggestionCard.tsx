import { useState } from 'react'
import type { SessionStateResponse, Suggestion, SuggestionDecision } from '../api/types'
import styles from './SuggestionCard.module.css'
import { CONFIRM_HINT, FACT_NOTE, flagText } from './suggestionText'

const STATUS_LABEL: Record<Suggestion['status'], string> = {
  pending: 'Pending',
  accepted: 'Accepted',
  rejected: 'Rejected',
  edited: 'Edited',
}

type Mode = 'view' | 'edit' | 'confirm'

interface Props {
  busy: boolean
  session: SessionStateResponse
  suggestion: Suggestion
  onDecide: (suggestionId: string, body: SuggestionDecision) => void
  onConfirm: (suggestionId: string, answer: string) => void
}

/**
 * One suggestion beside its original line, with its sources (PR-1.5).
 *
 * The edit and confirm forms close only when the server's answer changes this
 * suggestion. A refused save (E3, E4) leaves the suggestion as it was, so the
 * form stays open with the user's draft; the server's message is shown by the
 * shell's ErrorBanner, like every other refusal in the product.
 */
export function SuggestionCard({ busy, session, suggestion, onDecide, onConfirm }: Props) {
  const [mode, setMode] = useState<Mode>('view')
  const [draft, setDraft] = useState(suggestion.proposed_text)
  const [detail, setDetail] = useState('')
  const [seen, setSeen] = useState(suggestion)

  // A new suggestion object arrives only when the server changed it: close the
  // form. Done during render, as React recommends for state derived from props.
  if (seen !== suggestion) {
    setSeen(suggestion)
    setMode('view')
    setDraft(suggestion.proposed_text)
    setDetail('')
  }

  const flagged = suggestion.flags.length > 0
  const factIds = new Set(session.facts.map((fact) => fact.id))
  const usesFact = suggestion.source_ids.some((id) => factIds.has(id))

  const sourceLine = (id: string): string | null => {
    const item = session.resume_items.find((entry) => entry.id === id)
    if (item) return `From your resume: ${item.text}`
    const fact = session.facts.find((entry) => entry.id === id)
    return fact ? `Your answer: ${fact.answer}` : null
  }

  return (
    <li className={styles.card} data-testid={`suggestion-${suggestion.id}`}>
      <div className={styles.pair}>
        <div>
          <span className={styles.label}>Original</span>
          <p className={styles.original}>{suggestion.original_text}</p>
        </div>
        <div>
          <span className={styles.label}>Suggested</span>
          <p className={styles.proposed}>{suggestion.proposed_text}</p>
        </div>
      </div>

      {flagged && (
        <ul className={styles.flags} aria-label="Warnings">
          {suggestion.flags.map((flag) => (
            <li key={flag} className={styles.flag}>
              {flagText(flag)}
            </li>
          ))}
        </ul>
      )}
      {usesFact && <p className={styles.factNote}>{FACT_NOTE}</p>}

      {/* Open by default: PR-1.5 says every suggestion shows its source. */}
      <details className={styles.sources} open>
        <summary>Sources</summary>
        <ul>
          {suggestion.source_ids.map((id) => {
            const line = sourceLine(id)
            return line ? <li key={id}>{line}</li> : null
          })}
        </ul>
      </details>
      {suggestion.rationale && <p className={styles.reason}>{suggestion.rationale}</p>}

      <p className={styles.status}>Status: {STATUS_LABEL[suggestion.status]}</p>

      {mode === 'view' && (
        <div className={styles.actions}>
          <button
            type="button"
            disabled={busy || flagged}
            onClick={() => onDecide(suggestion.id, { decision: 'accept' })}
          >
            Accept
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => onDecide(suggestion.id, { decision: 'reject' })}
          >
            Reject
          </button>
          <button type="button" disabled={busy} onClick={() => setMode('edit')}>
            Edit
          </button>
          {flagged && (
            <button type="button" disabled={busy} onClick={() => setMode('confirm')}>
              This is true, let me confirm it
            </button>
          )}
          {flagged && <span className={styles.hint}>Edit this first.</span>}
        </div>
      )}

      {mode === 'edit' && (
        <form
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault()
            onDecide(suggestion.id, { decision: 'edit', text: draft })
          }}
        >
          <label>
            Your version of this line
            <textarea
              value={draft}
              maxLength={1000}
              rows={3}
              onChange={(event) => setDraft(event.target.value)}
            />
          </label>
          <div className={styles.actions}>
            <button type="submit" disabled={busy}>
              Save
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setMode('view')
                setDraft(suggestion.proposed_text)
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === 'confirm' && (
        <form
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault()
            onConfirm(suggestion.id, detail)
          }}
        >
          <label>
            Tell us in your own words what makes this true.
            <textarea
              value={detail}
              maxLength={1000}
              rows={3}
              onChange={(event) => setDetail(event.target.value)}
            />
          </label>
          <p className={styles.hint}>{CONFIRM_HINT}</p>
          <div className={styles.actions}>
            <button type="submit" disabled={busy}>
              Confirm
            </button>
            <button type="button" disabled={busy} onClick={() => setMode('view')}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </li>
  )
}
