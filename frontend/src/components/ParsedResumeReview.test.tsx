import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { EntryRef, ResumeItem, SessionStateResponse } from '../api/types'
import { ParsedResumeReview } from './ParsedResumeReview'

const ITEMS: ResumeItem[] = [
  { id: 'edu1.h', entry_id: 'edu1', kind: 'heading', section: 'education', text: 'Cornell University' },
  { id: 'edu1.b1', entry_id: 'edu1', kind: 'bullet', section: 'education', text: 'BA in Economics, 2027' },
  { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Research Assistant' },
  { id: 'exp1.b1', entry_id: 'exp1', kind: 'bullet', section: 'experience', text: 'Cleaned 12 datasets' },
  { id: 'skl1', entry_id: null, kind: 'bullet', section: 'skills', text: 'Python, SQL, Stata' },
]

const ENTRIES: EntryRef[] = [
  { id: 'edu1', heading_text: 'Cornell University', section: 'education' },
  { id: 'exp1', heading_text: 'Research Assistant', section: 'experience' },
]

const session = (over: Partial<SessionStateResponse> = {}): SessionStateResponse => ({
  session_id: 'abc',
  current_step: 2,
  contact: {
    name: 'Alex Chen',
    email: 'alex@example.com',
    phone: null,
    location: 'Ithaca, NY',
    links: [],
  },
  resume_items: ITEMS,
  jd_text: null,
  requirements: [],
  matches: [],
  facts: [],
  suggestions: [],
  withheld_suggestion_count: 0,
  cover_letter_body: null,
  style: null,
  stale: { matches: false, suggestions: false, cover_letter: false },
  export_blocked: false,
  export_block_reasons: [],
  entries: ENTRIES,
  grouping_failed: false,
  ...over,
})

function setup(over: Partial<SessionStateResponse> = {}, busy = false) {
  const onEdit = vi.fn()
  const onSaveContact = vi.fn()
  render(
    <ParsedResumeReview
      session={session(over)}
      busy={busy}
      onEdit={onEdit}
      onSaveContact={onSaveContact}
    />,
  )
  return { onEdit, onSaveContact, user: userEvent.setup() }
}

const NOTICE = 'Please check that every line is correct and in the right place.'
const FALLBACK = /We could not group your resume automatically/

describe('the review notices (Q6 = A)', () => {
  // P-RPF-1: no threshold, no condition. Any threshold would be a number
  // nobody can justify, and a two-job resume legitimately has few items.
  it.each([
    ['a full parse', {}],
    ['a single item', { resume_items: [ITEMS[0]], entries: [ENTRIES[0]] }],
    ['no items at all', { resume_items: [], entries: [] }],
    ['a fallback', { grouping_failed: true }],
  ])('renders the standing notice for %s', (_name, over) => {
    setup(over as Partial<SessionStateResponse>)
    expect(screen.getByText(NOTICE)).toBeInTheDocument()
  })

  // P-RPF-2
  it('renders the fallback message only when grouping_failed', () => {
    setup({ grouping_failed: true })
    expect(screen.getByText(FALLBACK)).toBeInTheDocument()
  })

  it('renders no fallback message on a successful parse', () => {
    setup()
    expect(screen.queryByText(FALLBACK)).not.toBeInTheDocument()
  })

  it('shows the fallback message IN ADDITION to the standing notice, not instead', () => {
    setup({ grouping_failed: true })
    expect(screen.getByText(NOTICE)).toBeInTheDocument()
    expect(screen.getByText(FALLBACK)).toBeInTheDocument()
  })
})

describe('the item list', () => {
  // P-RPF-5, AC 1
  it('renders items in the server order, each heading above its own bullets', () => {
    setup()
    const rendered = screen
      .getAllByRole('listitem')
      .map((li) => (li as HTMLElement).dataset.itemId)
    expect(rendered).toEqual(['edu1.h', 'edu1.b1', 'exp1.h', 'exp1.b1', 'skl1'])
  })

  it('says so when there is nothing to show', () => {
    setup({ resume_items: [], entries: [] })
    expect(screen.getByText(/No lines yet/)).toBeInTheDocument()
  })
})

describe('the Move to control (FR-134)', () => {
  // P-RPF-3
  it('offers every entry except the item’s own', () => {
    setup()
    const select = screen.getByLabelText(/^Move Cleaned 12 datasets to$/)
    const options = within(select).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Move to…', 'Cornell University'])
  })

  it('offers both entries to an entry-less item', () => {
    setup()
    const select = screen.getByLabelText(/^Move Python, SQL, Stata to$/)
    const options = within(select).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Move to…', 'Cornell University', 'Research Assistant'])
  })

  // P-RPF-8: every fallback case.
  it('renders no Move control when there are no entries', () => {
    setup({
      resume_items: [{ id: 'oth1', entry_id: null, kind: 'bullet', section: 'other', text: 'A line' }],
      entries: [],
    })
    expect(screen.queryByLabelText(/^Move /)).not.toBeInTheDocument()
  })

  it('renders no Move control on a heading', () => {
    setup()
    expect(screen.queryByLabelText(/^Move Cornell University to$/)).not.toBeInTheDocument()
  })

  it('sends the entry id, not the heading item id', async () => {
    // The two halves of FR-134 must agree on what an entry is called; Step 8
    // found them disagreeing server-side.
    const { onEdit, user } = setup()
    await user.selectOptions(screen.getByLabelText(/^Move Cleaned 12 datasets to$/), 'edu1')
    expect(onEdit).toHaveBeenCalledWith({
      operation: 'move',
      item_ids: ['exp1.b1'],
      to_entry_id: 'edu1',
    })
  })
})

describe('the section control (RI-4)', () => {
  // P-RPF-7: offering it on a bullet inside an entry would promise something
  // the server rejects 422.
  it('renders no section control on a bullet inside an entry', () => {
    setup()
    expect(screen.queryByLabelText(/^Section for Cleaned 12 datasets$/)).not.toBeInTheDocument()
  })

  it('renders a section control on a heading', () => {
    setup()
    expect(screen.getByLabelText(/^Section for Cornell University$/)).toBeInTheDocument()
  })

  it('renders a section control on an entry-less item', () => {
    setup()
    expect(screen.getByLabelText(/^Section for Python, SQL, Stata$/)).toBeInTheDocument()
  })

  it('sends a section change for the heading', async () => {
    const { onEdit, user } = setup()
    await user.selectOptions(screen.getByLabelText(/^Section for Cornell University$/), 'project')
    expect(onEdit).toHaveBeenCalledWith({
      operation: 'section',
      item_ids: ['edu1.h'],
      section: 'project',
    })
  })
})

describe('editing, splitting and deleting (FR-130)', () => {
  it('offers Save only once the text has changed', async () => {
    const { user } = setup()
    const box = screen.getByLabelText('Bullet text', { selector: '#text-exp1\\.b1' })
    expect(within(box.closest('li')!).queryByRole('button', { name: 'Save' })).toBeNull()

    await user.type(box, '!')

    expect(within(box.closest('li')!).getByRole('button', { name: 'Save' })).toBeInTheDocument()
  })

  it('sends an edit with the new text', async () => {
    const { onEdit, user } = setup()
    const box = screen.getByLabelText('Bullet text', { selector: '#text-exp1\\.b1' })
    await user.clear(box)
    await user.type(box, 'Cleaned 40 datasets')
    await user.click(within(box.closest('li')!).getByRole('button', { name: 'Save' }))

    expect(onEdit).toHaveBeenCalledWith({
      operation: 'edit',
      item_ids: ['exp1.b1'],
      text: 'Cleaned 40 datasets',
    })
  })

  it('sends a delete', async () => {
    const { onEdit, user } = setup()
    const row = screen.getByLabelText('Bullet text', { selector: '#text-skl1' }).closest('li')!
    await user.click(within(row).getByRole('button', { name: 'Delete' }))
    expect(onEdit).toHaveBeenCalledWith({ operation: 'delete', item_ids: ['skl1'] })
  })

  it('splits on line breaks', async () => {
    const { onEdit, user } = setup()
    const row = screen.getByLabelText('Bullet text', { selector: '#text-skl1' }).closest('li')!
    await user.click(within(row).getByRole('button', { name: 'Split' }))

    const box = within(row).getByLabelText('One line per new item')
    await user.clear(box)
    await user.type(box, 'Python{Enter}SQL{Enter}Stata')
    await user.click(within(row).getByRole('button', { name: 'Split into these' }))

    expect(onEdit).toHaveBeenCalledWith({
      operation: 'split',
      item_ids: ['skl1'],
      texts: ['Python', 'SQL', 'Stata'],
    })
  })

  // RI-2 (team review 2026-12-16): two fragments would be two headings in one
  // entry. The server rejects it 422; the control is not offered either.
  it('renders no Split button on a heading', () => {
    setup()
    const row = screen
      .getByLabelText('Heading text', { selector: '#text-exp1\\.h' })
      .closest('li')!
    expect(within(row).queryByRole('button', { name: 'Split' })).toBeNull()
  })

  it('still renders Split on a bullet', () => {
    setup()
    const row = screen
      .getByLabelText('Bullet text', { selector: '#text-exp1\\.b1' })
      .closest('li')!
    expect(within(row).getByRole('button', { name: 'Split' })).toBeInTheDocument()
  })

  it('still renders Split on an entry-less item', () => {
    setup()
    const row = screen.getByLabelText('Bullet text', { selector: '#text-skl1' }).closest('li')!
    expect(within(row).getByRole('button', { name: 'Split' })).toBeInTheDocument()
  })

  it('disables every control while busy', () => {
    setup({}, true)
    for (const control of screen.getAllByRole('button')) {
      expect(control).toBeDisabled()
    }
    for (const control of screen.getAllByRole('combobox')) {
      expect(control).toBeDisabled()
    }
  })
})

describe('the contact panel (FR-133)', () => {
  // AC 4, 5: a missing field is EMPTY, not hidden. A hidden one costs the user
  // a resume that exports without a phone number and no sign anything is wrong.
  it('pre-fills found fields and leaves missing ones empty', () => {
    setup()
    expect(screen.getByLabelText(/^Name/)).toHaveValue('Alex Chen')
    expect(screen.getByLabelText('Email')).toHaveValue('alex@example.com')
    expect(screen.getByLabelText('Location')).toHaveValue('Ithaca, NY')
    expect(screen.getByLabelText('Phone')).toHaveValue('')
  })

  it('renders a box for every field even when nothing was found', () => {
    setup({ contact: { name: '', email: null, phone: null, location: null, links: [] } })
    for (const label of [/^Name/, 'Email', 'Phone', 'Location']) {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    }
  })

  it('issues one patchContact with the edited value', async () => {
    const { onSaveContact, user } = setup()
    await user.type(screen.getByLabelText('Phone'), '(607) 555-0199')
    await user.click(screen.getByRole('button', { name: 'Save contact details' }))

    expect(onSaveContact).toHaveBeenCalledTimes(1)
    expect(onSaveContact).toHaveBeenCalledWith({
      name: 'Alex Chen',
      email: 'alex@example.com',
      phone: '(607) 555-0199',
      location: 'Ithaca, NY',
      links: [],
    })
  })

  it('marks the name as required for export', () => {
    setup()
    expect(screen.getByLabelText(/^Name/)).toBeInTheDocument()
    expect(screen.getByText(/required for export/)).toBeInTheDocument()
  })

  it('takes links one per line', async () => {
    const { onSaveContact, user } = setup()
    await user.type(
      screen.getByLabelText('Links (one per line)'),
      'linkedin.com/in/alexchen{Enter}github.com/alexchen',
    )
    await user.click(screen.getByRole('button', { name: 'Save contact details' }))

    expect(onSaveContact.mock.calls[0][0].links).toEqual([
      'linkedin.com/in/alexchen',
      'github.com/alexchen',
    ])
  })
})
