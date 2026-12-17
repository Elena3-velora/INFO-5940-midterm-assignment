import { useState } from 'react'
import type { ExportContents, ExportFormat, SessionStateResponse } from '../api/types'
import { ExportChoices } from './ExportChoices'
import { ExportPreview } from './ExportPreview'
import styles from './ExportStep.module.css'
import { BLOCKED_HEADING, PREPARING, pendingNotice, reasonsFor, savedLine } from './exportText'

interface Props {
  busy: boolean
  session: SessionStateResponse
  /** Resolves to the saved file name, or null when the server refused (the shell shows why). */
  onDownload: (contents: ExportContents, format: ExportFormat) => Promise<string | null>
}

/**
 * Step 9 (US-EXPORT-01 to 04). Shows the server's preview, the pending notice,
 * the choices, the reasons export is blocked for the current selection and one
 * Download button (decision 8). Every reason and every error text is the
 * server's; this screen decides nothing about whether export is allowed.
 */
export function ExportStep({ busy, session, onDownload }: Props) {
  const hasLetter = session.cover_letter !== null
  const [chosen, setChosen] = useState<ExportContents>('resume') // D-10
  const [format, setFormat] = useState<ExportFormat>('docx') // D-10
  const [savedAs, setSavedAs] = useState<string | null>(null)

  // If the letter was removed after a letter option was chosen, fall back.
  const contents: ExportContents = hasLetter ? chosen : 'resume'
  const reasons = reasonsFor(session, contents)
  const pending = pendingNotice(session.suggestions.filter((s) => s.status === 'pending').length)

  const download = async () => {
    setSavedAs(null)
    const filename = await onDownload(contents, format)
    if (filename !== null) setSavedAs(filename)
  }

  return (
    <div className={styles.step}>
      {pending && (
        <p className={styles.pending} role="status">
          {pending}
        </p>
      )}

      <ExportPreview
        resume={session.export_preview.resume}
        coverLetter={session.export_preview.cover_letter}
      />

      <ExportChoices
        contents={contents}
        format={format}
        hasLetter={hasLetter}
        disabled={busy}
        onContents={(value) => {
          setChosen(value)
          setSavedAs(null)
        }}
        onFormat={(value) => {
          setFormat(value)
          setSavedAs(null)
        }}
      />

      {reasons.length > 0 && (
        <div className={styles.blocked} role="alert">
          <p className={styles.blockedHeading}>{BLOCKED_HEADING}</p>
          <ul>
            {reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.download}
          disabled={busy || reasons.length > 0}
          onClick={() => void download()}
        >
          {busy ? PREPARING : 'Download'}
        </button>
        {savedAs && (
          <p className={styles.saved} role="status">
            {savedLine(savedAs)}
          </p>
        )}
      </div>
    </div>
  )
}
