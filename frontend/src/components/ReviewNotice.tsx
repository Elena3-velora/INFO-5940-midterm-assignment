import styles from './ReviewNotice.module.css'

interface Props {
  /** FR-120 §3: the parse fell back, so a second message is shown as well. */
  groupingFailed: boolean
}

/**
 * The step 2 notices (Q6 = A).
 *
 * The first line shows on EVERY visit, with no threshold and no condition. Any
 * threshold would be a number nobody can justify, and getting it wrong means
 * telling a user their correct parse is suspect -- a two-job resume
 * legitimately has few items.
 *
 * When the fallback fired, its message is shown IN ADDITION, not instead: the
 * user still has to check every line, and they also need to know why there are
 * no headings.
 */
export function ReviewNotice({ groupingFailed }: Props) {
  return (
    <div className={styles.notices}>
      <p className={styles.always}>Please check that every line is correct and in the right place.</p>
      {groupingFailed && (
        <p className={styles.fallback} role="alert">
          We could not group your resume automatically. Please check each line, or go back and
          submit it again.
        </p>
      )}
    </div>
  )
}
