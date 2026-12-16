import { useState } from 'react'
import type { RequirementEdit, SessionStateResponse } from '../api/types'
import { RequirementRow, MAX_REQUIREMENT_CHARS } from './RequirementRow'
import styles from './RequirementListReview.module.css'

/** R5. */
export const MAX_REQUIREMENTS = 20

interface Props {
  busy: boolean
  onSave: (edits: RequirementEdit[]) => void
  session: SessionStateResponse
}

const key = (text: string) => text.replace(/\s+/g, ' ').trim().toLowerCase()

/**
 * Step 4 (US-MATCH-02): review and edit the extracted requirements.
 *
 * The screen collects ONE batch and every index in it refers to the list as
 * rendered (R9). It deliberately does not renumber after marking a row deleted:
 * the server resolves all indices against the pre-batch list, so renumbering
 * here would make the second index mean a row the user never selected.
 */
export function RequirementListReview({ busy, onSave, session }: Props) {
  const original = session.requirements
  const [drafts, setDrafts] = useState<string[]>(original)
  const [deleted, setDeleted] = useState<Set<number>>(new Set())
  const [added, setAdded] = useState<string[]>([])

  const kept = [
    ...drafts.filter((_, index) => !deleted.has(index)),
    ...added.filter((text) => text.trim()),
  ]
  const duplicates = new Set(
    kept.map(key).filter((value, index, all) => value && all.indexOf(value) !== index),
  )
  const tooLong = kept.some((text) => text.length > MAX_REQUIREMENT_CHARS)
  const dirty =
    deleted.size > 0 ||
    added.some((text) => text.trim()) ||
    drafts.some((text, index) => text !== original[index])
  const blocked = duplicates.size > 0 || tooLong || kept.length === 0 || kept.length > MAX_REQUIREMENTS

  const save = () => {
    const edits: RequirementEdit[] = []
    // Indices are positions in `original`, untouched by anything above.
    original.forEach((text, index) => {
      if (deleted.has(index)) edits.push({ op: 'delete', index })
      else if (drafts[index] !== text) edits.push({ op: 'edit', index, text: drafts[index] })
    })
    added
      .filter((text) => text.trim())
      .forEach((text) => edits.push({ op: 'add', text: text.trim() }))
    onSave(edits)
  }

  return (
    <div className={styles.review}>
      <p className={styles.intro}>
        These are the requirements we found. Fix anything that is wrong, then save.
      </p>
      <p className={styles.order}>
        Ordered by how strongly the job description emphasises each one. Questions come in this
        order too.
      </p>

      {session.matches.length > 0 && dirty && (
        <p className={styles.warning} role="status">
          You have already matched. Saving changes means matching runs again.
        </p>
      )}

      <ul className={styles.list}>
        {drafts.map((text, index) => (
          <RequirementRow
            key={index}
            index={index}
            text={text}
            busy={busy}
            duplicate={duplicates.has(key(text)) && !deleted.has(index)}
            deleted={deleted.has(index)}
            canDelete={kept.length > 1}
            onChange={(next) =>
              setDrafts((current) => current.map((item, i) => (i === index ? next : item)))
            }
            onToggleDelete={() =>
              setDeleted((current) => {
                const next = new Set(current)
                if (next.has(index)) next.delete(index)
                else next.add(index)
                return next
              })
            }
          />
        ))}
      </ul>

      {added.map((text, index) => (
        <div className={styles.addRow} key={`added-${index}`}>
          <label className={styles.addLabel} htmlFor={`added-${index}`}>
            New requirement
          </label>
          <input
            id={`added-${index}`}
            type="text"
            value={text}
            disabled={busy}
            aria-invalid={duplicates.has(key(text))}
            onChange={(event) =>
              setAdded((current) => current.map((item, i) => (i === index ? event.target.value : item)))
            }
          />
          {duplicates.has(key(text)) && (
            <p className={styles.error}>You already have that requirement.</p>
          )}
        </div>
      ))}

      <div className={styles.actions}>
        <button
          type="button"
          disabled={busy || kept.length >= MAX_REQUIREMENTS}
          onClick={() => setAdded((current) => [...current, ''])}
        >
          Add a requirement
        </button>
        <button type="button" className={styles.save} disabled={busy || !dirty || blocked} onClick={save}>
          {busy ? 'Saving…' : 'Save changes'}
        </button>
        <p className={styles.counter} aria-live="polite">
          {kept.length} of {MAX_REQUIREMENTS}
        </p>
      </div>
    </div>
  )
}
