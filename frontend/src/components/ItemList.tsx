import type { EntryRef, ResumeItem, ResumeItemEdit } from '../api/types'
import { ItemRow } from './ItemRow'
import styles from './ItemList.module.css'

interface Props {
  items: ResumeItem[]
  entries: EntryRef[]
  busy: boolean
  onEdit: (edit: ResumeItemEdit) => void
}

/**
 * The parsed resume, in the server's order.
 *
 * The order is NOT recomputed here. The server returns items in document order
 * with each heading above its own bullets (RI-6), and re-sorting in the browser
 * would be a second opinion about a question the server has already answered --
 * the one way to make the two disagree.
 */
export function ItemList({ items, entries, busy, onEdit }: Props) {
  if (items.length === 0) {
    return <p className={styles.empty}>No lines yet. Go back and add your resume.</p>
  }

  return (
    <ul className={styles.list}>
      {items.map((item) => (
        <ItemRow key={item.id} item={item} entries={entries} busy={busy} onEdit={onEdit} />
      ))}
    </ul>
  )
}
