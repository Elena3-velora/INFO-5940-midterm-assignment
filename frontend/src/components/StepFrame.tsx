import type { ReactNode } from 'react'
import styles from './StepFrame.module.css'

interface Props {
  title: string
  children: ReactNode
  busy: boolean
  canGoBack: boolean
  canGoNext: boolean
  onBack: () => void
  onNext: () => void
  nextLabel?: string
}

/**
 * Wraps whichever step body the current step needs. Foundation owns this frame;
 * the nine bodies belong to the units that own them.
 *
 * NFR-801: everything here is keyboard-reachable in a logical tab order --
 * native buttons, no custom focus handling, no tabindex games.
 */
export function StepFrame({
  title,
  children,
  busy,
  canGoBack,
  canGoNext,
  onBack,
  onNext,
  nextLabel = 'Continue',
}: Props) {
  return (
    <section className={styles.frame} aria-labelledby="step-heading" aria-busy={busy}>
      <h2 id="step-heading">{title}</h2>
      <div className={styles.body}>{children}</div>
      <div className={styles.nav}>
        <button type="button" onClick={onBack} disabled={!canGoBack || busy}>
          Back
        </button>
        <button
          type="button"
          className="btn-primary"
          onClick={onNext}
          disabled={!canGoNext || busy}
        >
          {busy ? 'Working…' : nextLabel}
        </button>
      </div>
    </section>
  )
}
