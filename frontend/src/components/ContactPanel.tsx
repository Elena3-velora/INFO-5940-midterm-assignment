import { useState } from 'react'
import type { ContactInfo, ContactUpdate } from '../api/types'
import styles from './ContactPanel.module.css'

interface Props {
  contact: ContactInfo
  busy: boolean
  onSave: (update: ContactUpdate) => void
}

/** Value identity of a contact block, for the render-time reset below. */
const signature = (contact: ContactInfo): string =>
  JSON.stringify([contact.name, contact.email, contact.phone, contact.location, contact.links])

const FIELDS = [
  { key: 'name', label: 'Name', required: true },
  { key: 'email', label: 'Email', required: false },
  { key: 'phone', label: 'Phone', required: false },
  { key: 'location', label: 'Location', required: false },
] as const

/**
 * FR-133: the contact block, extracted deterministically and editable.
 *
 * Fields the extractor did not find are rendered EMPTY rather than hidden. A
 * missing phone number costs the user one typed box; a hidden one costs them a
 * resume that exports without a phone number and no sign anything is wrong
 * (AC 4, 5).
 *
 * Saving marks nothing stale (P-RP-12): contact details never reach the LLM, so
 * no generated result depends on them.
 */
export function ContactPanel({ contact, busy, onSave }: Props) {
  const [draft, setDraft] = useState(contact)
  const [seen, setSeen] = useState(signature(contact))
  // The links box holds RAW TEXT, parsed only on save. Deriving its value from
  // the parsed array (`draft.links.join('\n')`) meant a trailing newline was
  // stripped on every render, so the user could never start a second line.
  const [linksText, setLinksText] = useState(contact.links.join('\n'))

  // The server's value wins whenever it CHANGES IN VALUE -- after a
  // re-submission the panel must show the new resume's contact block, not the
  // old draft. Compared by value, not by reference: every response is a fresh
  // object, so a reference check would discard a half-typed contact edit every
  // time the user corrected an item.
  //
  // Adjusted during render rather than in an effect, which React documents and
  // `react-hooks/set-state-in-effect` requires. The same rule caught a real bug
  // in Unit 1's Retry button.
  const current = signature(contact)
  if (current !== seen) {
    setSeen(current)
    setDraft(contact)
    setLinksText(contact.links.join('\n'))
  }

  return (
    <section className={styles.panel} aria-labelledby="contact-heading">
      <h3 id="contact-heading">Your contact details</h3>
      <p className={styles.hint}>
        These were read from the top of your resume. Add anything that is missing.
      </p>

      {FIELDS.map(({ key, label, required }) => (
        <div className={styles.field} key={key}>
          <label htmlFor={`contact-${key}`}>
            {label}
            {required && <span className={styles.required}> (required for export)</span>}
          </label>
          <input
            id={`contact-${key}`}
            type="text"
            value={draft[key] ?? ''}
            disabled={busy}
            onChange={(event) =>
              setDraft({ ...draft, [key]: event.target.value })
            }
          />
        </div>
      ))}

      <div className={styles.field}>
        <label htmlFor="contact-links">Links (one per line)</label>
        <textarea
          id="contact-links"
          rows={3}
          value={linksText}
          disabled={busy}
          onChange={(event) => setLinksText(event.target.value)}
        />
      </div>

      <button
        type="button"
        disabled={busy}
        onClick={() =>
          onSave({
            name: draft.name,
            email: draft.email,
            phone: draft.phone,
            location: draft.location,
            links: linksText.split('\n').filter((line) => line.trim()),
          })
        }
      >
        Save contact details
      </button>
    </section>
  )
}
