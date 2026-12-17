import styles from './SessionEndedScreen.module.css'

/**
 * Replaces the whole tree on any 404 (Q9).
 *
 * Telling the user plainly that nothing was saved turns an error into a
 * confirmation of the privacy promise made in US-FOUNDATION-03, rather than a
 * loss they have to work out for themselves.
 */
export function SessionEndedScreen({ onStartOver }: { onStartOver: () => void }) {
  return (
    <main className={styles.screen}>
      <div className={styles.brand}>
        <span className={styles.mark} aria-hidden="true">
          S
        </span>
        <p className={styles.name}>Storywell</p>
      </div>
      <h1>Your session has ended</h1>
      <p>
        Sessions end after two hours of inactivity. Nothing was saved, which is why there is
        nothing to recover — your resume was never stored.
      </p>
      <button type="button" className="btn-primary" onClick={onStartOver}>
        Start over
      </button>
    </main>
  )
}
