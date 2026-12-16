import type { ContactUpdate, ResumeItemEdit, SessionStateResponse } from '../api/types'
import { ContactPanel } from './ContactPanel'
import { ItemList } from './ItemList'
import { ReviewNotice } from './ReviewNotice'
import styles from './ParsedResumeReview.module.css'

interface Props {
  session: SessionStateResponse
  busy: boolean
  onEdit: (edit: ResumeItemEdit) => void
  onSaveContact: (update: ContactUpdate) => void
}

/** Step 2 (US-RESUME-02): check how the resume was read, and fix it. */
export function ParsedResumeReview({ session, busy, onEdit, onSaveContact }: Props) {
  return (
    <div className={styles.review}>
      <ReviewNotice groupingFailed={session.grouping_failed} />
      <ContactPanel contact={session.contact} busy={busy} onSave={onSaveContact} />
      <section aria-labelledby="items-heading">
        <h3 id="items-heading">Your resume, as we read it</h3>
        <ItemList
          items={session.resume_items}
          entries={session.entries}
          busy={busy}
          onEdit={onEdit}
        />
      </section>
    </div>
  )
}
