import type { ExportContents, ExportFormat } from '../api/types'
import styles from './ExportChoices.module.css'
import { LETTER_OPTION_HINT } from './exportText'

interface Props {
  contents: ExportContents
  format: ExportFormat
  hasLetter: boolean
  disabled: boolean
  onContents: (contents: ExportContents) => void
  onFormat: (format: ExportFormat) => void
}

const CONTENT_OPTIONS: { value: ExportContents; label: string; needsLetter: boolean }[] = [
  { value: 'resume', label: 'Resume', needsLetter: false },
  { value: 'cover_letter', label: 'Cover letter', needsLetter: true },
  { value: 'both', label: 'Resume and cover letter (one .zip)', needsLetter: true },
]

const FORMAT_OPTIONS: { value: ExportFormat; label: string }[] = [
  { value: 'docx', label: 'DOCX' },
  { value: 'pdf', label: 'PDF' },
]

/** Decision 1 and 6: native labelled radios, keyboard-operable (NFR-801, NFR-802). */
export function ExportChoices({ contents, format, hasLetter, disabled, onContents, onFormat }: Props) {
  return (
    <div className={styles.choices}>
      <fieldset className={styles.group}>
        <legend>What to export</legend>
        {CONTENT_OPTIONS.map((option) => {
          const off = disabled || (option.needsLetter && !hasLetter)
          return (
            <label key={option.value} className={styles.option}>
              <input
                type="radio"
                name="export-contents"
                value={option.value}
                checked={contents === option.value}
                disabled={off}
                aria-describedby={option.needsLetter && !hasLetter ? 'letter-option-hint' : undefined}
                onChange={() => onContents(option.value)}
              />
              {option.label}
            </label>
          )
        })}
        {!hasLetter && (
          <p id="letter-option-hint" className={styles.hint}>
            {LETTER_OPTION_HINT}
          </p>
        )}
      </fieldset>
      <fieldset className={styles.group}>
        <legend>Format</legend>
        {FORMAT_OPTIONS.map((option) => (
          <label key={option.value} className={styles.option}>
            <input
              type="radio"
              name="export-format"
              value={option.value}
              checked={format === option.value}
              disabled={disabled}
              onChange={() => onFormat(option.value)}
            />
            {option.label}
          </label>
        ))}
      </fieldset>
    </div>
  )
}
