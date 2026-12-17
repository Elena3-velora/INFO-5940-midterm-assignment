import { useRef, useState } from 'react'
import type { SessionStateResponse } from '../api/types'
import styles from './ResumeUpload.module.css'

interface Props {
  busy: boolean
  onUpload: (file: File) => void
  onPaste: (text: string) => void
  /** Non-null once a resume has been submitted; shown so the user can confirm. */
  session: SessionStateResponse | null
}

/**
 * Step 1 (US-RESUME-01): upload a PDF/DOCX or paste text.
 *
 * Both routes are offered at once rather than behind a toggle, because a user
 * whose PDF was rejected as a scan is told to paste instead -- and that advice
 * is useless if the paste box is two clicks away.
 *
 * Validation lives on the server (business-rules.md V1-V6). The browser checks
 * only `accept` on the file input, which is a convenience, not a gate: the
 * server re-checks the extension AND the signature (FR-111).
 */
export function ResumeUpload({ busy, onUpload, onPaste, session }: Props) {
  const [text, setText] = useState('')
  const fileInput = useRef<HTMLInputElement>(null)

  const submitted = (session?.resume_items.length ?? 0) > 0

  return (
    <div className={styles.upload}>
      <p className={styles.intro}>
        Add your resume. You can upload a PDF or Word file, or paste the text.
      </p>

      <div className={styles.route}>
        <label className={styles.label} htmlFor="resume-file">
          Upload a file
        </label>
        <input
          id="resume-file"
          ref={fileInput}
          className={styles.fileInput}
          type="file"
          accept=".pdf,.docx"
          disabled={busy}
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) onUpload(file)
            // Clear the input so choosing the SAME file again still fires a
            // change event -- otherwise a user retrying after a server error
            // would have to pick a different file to get any response.
            event.target.value = ''
          }}
        />
        {/* The visible picker. The input above stays focusable and labelled; this
            second label only gives it a larger target (frontend-components §8). */}
        <label className={styles.drop} htmlFor="resume-file">
          <span className={styles.dropIcon} aria-hidden="true">
            ↑
          </span>
          <span className={styles.dropTitle}>Choose a PDF or Word file</span>
        </label>
        <p className={styles.hint}>PDF or Word (.docx), up to 5 MB and 4 pages.</p>
      </div>

      <p className={styles.or}>or</p>

      <div className={styles.route}>
        <label className={styles.label} htmlFor="resume-text">
          Paste your resume text
        </label>
        <textarea
          id="resume-text"
          rows={12}
          value={text}
          disabled={busy}
          onChange={(event) => setText(event.target.value)}
          placeholder="Paste the full text of your resume here."
        />
        <p className={styles.hint}>{text.length.toLocaleString()} of 20,000 characters.</p>
        <button
          type="button"
          disabled={busy || text.trim().length === 0}
          onClick={() => onPaste(text)}
        >
          Use this text
        </button>
      </div>

      {submitted && (
        <p className={styles.done} role="status">
          Your resume is loaded. Select Continue to check how it was read.
        </p>
      )}
    </div>
  )
}
