import { TOTAL_STEPS } from '../state/reducer'
import styles from './ProgressIndicator.module.css'

const STEP_LABELS = [
  'Upload resume',
  'Review parsed resume',
  'Job description',
  'Review requirements',
  'Requirement checklist',
  'Follow-up questions',
  'Suggestions',
  'Cover letter',
  'Export',
] // FR-902, nine steps

export function ProgressIndicator({ current }: { current: number }) {
  return (
    <nav className={styles.progress} aria-label="Progress">
      <p className={styles.counter}>
        Step {current} of {TOTAL_STEPS}: {STEP_LABELS[current - 1]}
      </p>
      <ol className={styles.steps}>
        {STEP_LABELS.map((label, index) => {
          const step = index + 1
          const state = step < current ? 'done' : step === current ? 'current' : 'todo'
          return (
            <li
              key={label}
              className={styles[state]}
              aria-current={step === current ? 'step' : undefined}
            >
              <span className={styles.srOnly}>{`Step ${step}: `}</span>
              {label}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
