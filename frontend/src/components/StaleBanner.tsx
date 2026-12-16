import type { StaleFlags } from '../api/types'
import styles from './StaleBanner.module.css'

const LABELS: Record<keyof StaleFlags, string> = {
  matches: 'Your requirement matches are out of date.',
  suggestions: 'Your suggestions are out of date.',
  cover_letter: 'Your cover letter is out of date.',
}

/** One banner per stale flag (US-FOUNDATION-02). NFR-803: role="alert". */
export function StaleBanner({ stale }: { stale: StaleFlags }) {
  const flags = (Object.keys(LABELS) as (keyof StaleFlags)[]).filter((f) => stale[f])
  if (flags.length === 0) return null
  return (
    <>
      {flags.map((flag) => (
        <div key={flag} className={styles.banner} role="alert" data-flag={flag}>
          {LABELS[flag]} Regenerate it before exporting.
        </div>
      ))}
    </>
  )
}
