import type { ConfirmedFact, RequirementMatch } from '../api/types'
import styles from './ChecklistRow.module.css'

interface Props {
  match: RequirementMatch
  /** Resolved evidence text, by item or fact id. An ID means nothing to a user. */
  textFor: (id: string) => string | null
  /** The fact confirming this requirement, if any. See the note below. */
  confirmation: ConfirmedFact | null
}

const BADGE: Record<RequirementMatch['status'], string> = {
  found: 'Found',
  needs_confirmation: 'Needs confirmation',
  not_found: 'Not found',
}

/**
 * The two evidence labels are required by FR-222 and are NOT interchangeable:
 * "evidence" asserts the resume shows it, "partial evidence" asserts only that
 * something related is there.
 */
const EVIDENCE_LABEL: Record<RequirementMatch['status'], string> = {
  found: 'Evidence',
  needs_confirmation: 'Partial evidence',
  not_found: '',
}

export function ChecklistRow({ match, textFor, confirmation }: Props) {
  const resolved = match.evidence_ids
    .map((id) => ({ id, text: textFor(id) }))
    .filter((item): item is { id: string; text: string } => item.text !== null)

  return (
    <li className={styles.row}>
      <div className={styles.head}>
        <span className={styles.requirement}>{match.requirement}</span>
        {/* Text, never colour alone (NFR-502). */}
        <span className={styles[match.status]}>{BADGE[match.status]}</span>
      </div>

      {resolved.length > 0 && (
        <div className={styles.evidence}>
          <p className={styles.evidenceLabel}>{EVIDENCE_LABEL[match.status]}</p>
          <ul className={styles.evidenceList}>
            {resolved.map((item) => (
              <li key={item.id} title={item.id}>
                {item.text}
              </li>
            ))}
          </ul>
        </div>
      )}

      {confirmation && (
        <div className={styles.confirmed}>
          <p className={styles.confirmedLabel}>You confirmed</p>
          <p className={styles.confirmedText}>{confirmation.answer}</p>
        </div>
      )}
    </li>
  )
}
