import styles from './PrivacyNotice.module.css'

/**
 * FR-110, NFR-104, US-FOUNDATION-03. Shown before the first submit.
 *
 * Acknowledgement lives in component state only, never in browser storage:
 * persisting it would itself be saved history, which is the thing this notice
 * promises not to keep.
 */
export function PrivacyNotice({ onAcknowledge }: { onAcknowledge: () => void }) {
  return (
    <section className={styles.notice} aria-labelledby="privacy-heading">
      <div className={styles.brand}>
        <span className={styles.mark} aria-hidden="true">
          S
        </span>
        <p className={styles.name}>Storywell</p>
      </div>
      <h2 id="privacy-heading">Before you start</h2>
      <p>
        Your resume text is sent to the Anthropic API for processing. Nothing is saved — your
        session ends after two hours of inactivity, and there are no accounts or history.
      </p>
      <button type="button" className="btn-primary" onClick={onAcknowledge}>
        I understand
      </button>
    </section>
  )
}
