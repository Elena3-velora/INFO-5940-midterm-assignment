import styles from './ErrorBanner.module.css'

interface Props {
  message: string
  /**
   * Re-runs the operation that failed. Omitted when there is nothing recorded
   * to retry, in which case no Retry button is rendered -- a button that cannot
   * do what it says is worse than no button.
   */
  onRetry?: () => void
  onDismiss: () => void
}

/**
 * NFR-803: role="alert", so a screen reader announces a failure that appears
 * without a page change.
 *
 * The message is chosen by api/client.ts: uniform for 502, the server's own text
 * for STALE_RESULT, SESSION_BUSY and INVALID_INPUT. Nothing partial is ever
 * shown alongside it (tech-env section 3).
 */
export function ErrorBanner({ message, onRetry, onDismiss }: Props) {
  return (
    <div className={styles.banner} role="alert">
      <p className={styles.message}>{message}</p>
      <div className={styles.actions}>
        {onRetry && (
          <button type="button" onClick={onRetry}>
            Retry
          </button>
        )}
        <button type="button" onClick={onDismiss}>
          Dismiss
        </button>
      </div>
    </div>
  )
}
