import styles from './RequirementRow.module.css'

/** R7 / SECURITY-05. */
export const MAX_REQUIREMENT_CHARS = 300

interface Props {
  index: number
  text: string
  busy: boolean
  /** R8: this row's text matches another row's. Outlined, and Save is blocked. */
  duplicate: boolean
  deleted: boolean
  canDelete: boolean
  onChange: (text: string) => void
  onToggleDelete: () => void
}

export function RequirementRow({
  index,
  text,
  busy,
  duplicate,
  deleted,
  canDelete,
  onChange,
  onToggleDelete,
}: Props) {
  const tooLong = text.length > MAX_REQUIREMENT_CHARS
  const inputId = `requirement-${index}`

  return (
    <li className={deleted ? styles.rowDeleted : styles.row}>
      <label className={styles.ordinal} htmlFor={inputId}>
        {index + 1}
      </label>
      <div className={styles.field}>
        <input
          id={inputId}
          type="text"
          value={text}
          disabled={busy || deleted}
          aria-invalid={duplicate || tooLong}
          className={duplicate || tooLong ? styles.inputInvalid : styles.input}
          onChange={(event) => onChange(event.target.value)}
        />
        {duplicate && <p className={styles.error}>You already have that requirement.</p>}
        {tooLong && (
          <p className={styles.error}>
            Please keep each requirement under {MAX_REQUIREMENT_CHARS} characters.
          </p>
        )}
        {!duplicate && !tooLong && text.length > 250 && (
          <p className={styles.count} aria-live="polite">
            {text.length} of {MAX_REQUIREMENT_CHARS} characters
          </p>
        )}
      </div>
      <button
        type="button"
        className={styles.delete}
        disabled={busy || (!deleted && !canDelete)}
        aria-label={deleted ? `Keep requirement ${index + 1}` : `Delete requirement ${index + 1}`}
        onClick={onToggleDelete}
      >
        {deleted ? 'Undo' : 'Delete'}
      </button>
    </li>
  )
}
