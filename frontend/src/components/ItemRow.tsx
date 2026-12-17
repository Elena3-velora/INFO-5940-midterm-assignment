import { useState } from 'react'
import type { EntryRef, ResumeItem, ResumeItemEdit, Section } from '../api/types'
import styles from './ItemRow.module.css'

interface Props {
  item: ResumeItem
  /** Live entries, server-computed. Empty in every fallback case. */
  entries: EntryRef[]
  busy: boolean
  onEdit: (edit: ResumeItemEdit) => void
}

const SECTIONS: { value: Section; label: string }[] = [
  { value: 'education', label: 'Education' },
  { value: 'experience', label: 'Experience' },
  { value: 'project', label: 'Projects' },
  { value: 'skills', label: 'Skills' },
  { value: 'other', label: 'Other' },
]

/**
 * One resume line, with the corrections FR-130 and FR-134 allow.
 *
 * Which controls appear is decided by RI-4, not by taste:
 *
 *   section   on headings (changes the whole entry) and on entry-less items.
 *             NOT on a bullet inside an entry -- it takes its section from its
 *             heading, and offering the control would promise something the
 *             server rejects 422.
 *   move      on bullets only, and only when a destination exists. After a
 *             fallback there are no headings at all, so the control is absent.
 */
export function ItemRow({ item, entries, busy, onEdit }: Props) {
  const [text, setText] = useState(item.text)
  const [splitting, setSplitting] = useState(false)
  const [fragments, setFragments] = useState('')

  const [seen, setSeen] = useState(item.text)

  // The server's text wins when it changes -- after a merge or a split this row
  // is a different item. Adjusted during render, not in an effect
  // (react-hooks/set-state-in-effect).
  if (item.text !== seen) {
    setSeen(item.text)
    setText(item.text)
  }

  const isHeading = item.kind === 'heading'
  const inEntry = item.entry_id !== null
  const canChangeSection = isHeading || !inEntry
  const destinations = entries.filter((entry) => entry.id !== item.entry_id)
  const canMove = !isHeading && destinations.length > 0

  return (
    <li className={isHeading ? styles.heading : styles.bullet} data-item-id={item.id}>
      <div className={styles.textRow}>
        <label className={styles.srOnly} htmlFor={`text-${item.id}`}>
          {isHeading ? 'Heading text' : 'Bullet text'}
        </label>
        <textarea
          id={`text-${item.id}`}
          rows={2}
          value={text}
          disabled={busy}
          onChange={(event) => setText(event.target.value)}
        />
        {text !== item.text && (
          <button
            type="button"
            disabled={busy}
            onClick={() => onEdit({ operation: 'edit', item_ids: [item.id], text })}
          >
            Save
          </button>
        )}
      </div>

      <div className={styles.controls}>
        {canChangeSection && (
          <>
            <label className={styles.srOnly} htmlFor={`section-${item.id}`}>
              Section for {item.text.slice(0, 40)}
            </label>
            <select
              id={`section-${item.id}`}
              value={item.section}
              disabled={busy}
              onChange={(event) =>
                onEdit({
                  operation: 'section',
                  item_ids: [item.id],
                  section: event.target.value as Section,
                })
              }
            >
              {SECTIONS.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </>
        )}

        {canMove && (
          <>
            <label className={styles.srOnly} htmlFor={`move-${item.id}`}>
              Move {item.text.slice(0, 40)} to
            </label>
            <select
              id={`move-${item.id}`}
              value=""
              disabled={busy}
              onChange={(event) => {
                if (!event.target.value) return
                onEdit({
                  operation: 'move',
                  item_ids: [item.id],
                  to_entry_id: event.target.value,
                })
              }}
            >
              <option value="">Move to…</option>
              {destinations.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.heading_text}
                </option>
              ))}
            </select>
          </>
        )}

        {/*
          No Split on a heading: RI-2 allows exactly one heading per entry, so
          two fragments would be two headings in one entry. The server rejects
          it 422; the control is not offered either (Cross-Unit Constraint 2).
        */}
        {!isHeading && (
          <button
            type="button"
            disabled={busy}
            onClick={() => {
            // Seed the box on OPEN rather than falling back to item.text during
            // render. With `value={fragments || item.text}` the box could not be
            // cleared: clearing set fragments to '', and the render then put the
            // original text straight back.
              if (!splitting) setFragments(item.text)
              setSplitting(!splitting)
            }}
          >
            Split
          </button>
        )}

        <button
          className="btn-quiet"
          type="button"
          disabled={busy}
          onClick={() => onEdit({ operation: 'delete', item_ids: [item.id] })}
        >
          Delete
        </button>
      </div>

      {splitting && (
        <div className={styles.split}>
          <label htmlFor={`split-${item.id}`}>One line per new item</label>
          <textarea
            id={`split-${item.id}`}
            rows={3}
            value={fragments}
            disabled={busy}
            onChange={(event) => setFragments(event.target.value)}
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              const texts = fragments.split('\n').filter((line) => line.trim())
              onEdit({ operation: 'split', item_ids: [item.id], texts })
              setSplitting(false)
              setFragments('')
            }}
          >
            Split into these
          </button>
        </div>
      )}
    </li>
  )
}
