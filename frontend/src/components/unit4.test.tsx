import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { CoverLetter, CoverLetterParagraph, SessionStateResponse } from '../api/types'
import { makeSession } from '../test/session'
import { CoverLetterStep } from './CoverLetterStep'
import {
  FLAGGED_HINT,
  LETTER_INTRO,
  NAME_MISSING,
  NO_SOURCES,
  REMOVE_WARNING,
  REPLACE_WARNING,
} from './letterText'
import { FACT_NOTE, flagText } from './suggestionText'

/** Unit 4 Step 7: the step 8 screen (cover-letter frontend-components.md). */

const ORIGINAL: SessionStateResponse['resume_items'] = [
  { id: 'exp1.b1', entry_id: 'exp1', kind: 'bullet', section: 'experience', text: 'Worked on a dashboard' },
  { id: 'skl1', entry_id: null, kind: 'bullet', section: 'skills', text: 'Python, SQL' },
]
// The accepted rewrite: the letter's sources must show THIS text (D-7).
const FINAL: SessionStateResponse['resume_items'] = [
  { ...ORIGINAL[0], text: 'Helped build an Excel dashboard for the office' },
  ORIGINAL[1],
]

const paragraph = (over: Partial<CoverLetterParagraph> = {}): CoverLetterParagraph => ({
  id: 'para1',
  text: 'I am applying because my data work fits this role.',
  source_ids: [],
  flags: [],
  edited: false,
  ...over,
})

const LETTER: CoverLetter = {
  paragraphs: [
    paragraph(),
    paragraph({ id: 'para2', text: 'I helped build a dashboard.', source_ids: ['exp1.b1'] }),
    paragraph({ id: 'para3', text: 'I use Python and SQL.', source_ids: ['skl1', 'fact1'] }),
  ],
  company: 'Lakeside',
  role_title: null,
  greeting: 'Dear Hiring Manager,',
  closing: 'Sincerely,',
}

const withParagraphs = (...paragraphs: CoverLetterParagraph[]): CoverLetter => ({
  ...LETTER,
  paragraphs,
})

function setup(over: Partial<SessionStateResponse> = {}, busy = false) {
  const handlers = { onGenerate: vi.fn(), onEdit: vi.fn(), onDiscard: vi.fn() }
  const session = makeSession({
    resume_items: ORIGINAL,
    final_resume_items: FINAL,
    facts: [{ id: 'fact1', question: 'SQL?', answer: 'I wrote SQL weekly', requirement: null }],
    contact: { name: 'Priya Natarajan', email: null, phone: null, location: null, links: [] },
    ...over,
  })
  const view = render(<CoverLetterStep busy={busy} session={session} {...handlers} />)
  return { ...handlers, session, view }
}

const para = (id: string) => within(screen.getByTestId(`paragraph-${id}`))

describe('before a letter exists', () => {
  it('says the letter is optional and sends one request from the button, none on mount', async () => {
    const { onGenerate } = setup()
    expect(screen.getByText(LETTER_INTRO)).toBeInTheDocument()
    expect(onGenerate).not.toHaveBeenCalled()
    await userEvent.type(screen.getByLabelText('Company name (optional)'), 'Lakeside')
    await userEvent.click(screen.getByRole('button', { name: 'Write my cover letter' }))
    expect(onGenerate).toHaveBeenCalledOnce()
    expect(onGenerate).toHaveBeenCalledWith('Lakeside', '')
  })

  it('caps company and role at 100 characters', () => {
    setup()
    expect(screen.getByLabelText('Company name (optional)')).toHaveAttribute('maxLength', '100')
    expect(screen.getByLabelText('Role title (optional)')).toHaveAttribute('maxLength', '100')
  })
})

describe('the letter as it will be exported (decision 8)', () => {
  it('shows greeting, paragraphs in order, closing and the name', () => {
    setup({ cover_letter: LETTER })
    const letter = screen.getByRole('article', { name: 'Your cover letter' })
    const lines = Array.from(letter.querySelectorAll('[data-letter-text]')).map(
      (p) => p.textContent,
    )
    expect(lines).toEqual([
      'Dear Hiring Manager,',
      'I am applying because my data work fits this role.',
      'I helped build a dashboard.',
      'I use Python and SQL.',
      'Sincerely,',
      'Priya Natarajan',
    ])
  })

  it('pre-fills company and role from the letter (D-8)', () => {
    setup({ cover_letter: LETTER })
    expect(screen.getByLabelText('Company name (optional)')).toHaveValue('Lakeside')
    expect(screen.getByLabelText('Role title (optional)')).toHaveValue('')
  })

  it('puts the missing-name note outside the letter, never as letter text (FR-705)', () => {
    setup({
      cover_letter: LETTER,
      contact: { name: '', email: null, phone: null, location: null, links: [] },
    })
    const letter = screen.getByRole('article', { name: 'Your cover letter' })
    expect(within(letter).queryByText(NAME_MISSING)).not.toBeInTheDocument()
    const lines = Array.from(letter.querySelectorAll('[data-letter-text]')).map(
      (p) => p.textContent,
    )
    expect(lines.at(-1)).toBe('Sincerely,') // no placeholder where the name goes
    expect(screen.getByText(NAME_MISSING)).toBeInTheDocument()
  })

  it('counts the words of the body', () => {
    setup({ cover_letter: LETTER })
    expect(screen.getByText('20 words')).toBeInTheDocument()
  })
})

describe('sources and warnings per paragraph', () => {
  it('shows sources open, resolved to the FINAL text, and facts by their answer', () => {
    setup({ cover_letter: LETTER })
    expect(para('para2').getByText('Sources').closest('details')).toHaveAttribute('open')
    expect(
      para('para2').getByText('From your resume: Helped build an Excel dashboard for the office'),
    ).toBeInTheDocument()
    expect(para('para2').queryByText(/Worked on a dashboard/)).not.toBeInTheDocument()
    expect(para('para3').getByText('Your answer: I wrote SQL weekly')).toBeInTheDocument()
    expect(para('para3').getByText(FACT_NOTE)).toBeInTheDocument()
    expect(para('para1').getByText(NO_SOURCES)).toBeInTheDocument()
  })

  it('shows each flag in words on its own paragraph only', () => {
    const flags = ['unsupported_number:40%', 'placeholder:[Company]', 'greeting', 'sign_off']
    setup({ cover_letter: withParagraphs(paragraph(), paragraph({ id: 'para2', flags }),
                                         paragraph({ id: 'para3' })) })  // prettier-ignore
    for (const flag of flags) {
      expect(para('para2').getByText(flagText(flag))).toBeInTheDocument()
    }
    expect(para('para1').queryByRole('status')).not.toBeInTheDocument()
    expect(flagText('placeholder:[Company]')).toBe('Placeholder to replace: [Company]')
    expect(flagText('greeting')).toBe('Remove the greeting. We add "Dear Hiring Manager," for you.')
    expect(flagText('sign_off')).toBe(
      'Remove the sign-off. We add "Sincerely," and your name for you.',
    )
  })
})

describe('editing a paragraph', () => {
  it('sends the typed text and keeps the draft open until the server changes it', async () => {
    const flagged = paragraph({ id: 'para2', text: 'I led 12 analysts.', flags: ['verb_inflation:led'] })
    const letter = withParagraphs(paragraph(), flagged, paragraph({ id: 'para3' }))
    const { onEdit, view, session } = setup({ cover_letter: letter })
    await userEvent.click(para('para2').getByRole('button', { name: 'Edit' }))
    expect(para('para2').getByText(FLAGGED_HINT)).toBeInTheDocument()
    const box = para('para2').getByLabelText('Your version of this paragraph')
    expect(box).toHaveAttribute('maxLength', '1000')
    await userEvent.clear(box)
    await userEvent.type(box, 'I helped a team of analysts.')
    await userEvent.click(para('para2').getByRole('button', { name: 'Save' }))
    expect(onEdit).toHaveBeenCalledOnce()
    expect(onEdit).toHaveBeenCalledWith('para2', 'I helped a team of analysts.')

    // Refused: the server returns the same session, so the draft stays.
    view.rerender(
      <CoverLetterStep busy={false} session={session} onGenerate={vi.fn()} onEdit={onEdit}
                       onDiscard={vi.fn()} />,  // prettier-ignore
    )
    expect(para('para2').getByLabelText('Your version of this paragraph')).toHaveValue(
      'I helped a team of analysts.',
    )

    // Accepted: a changed paragraph closes the form and shows the tag.
    const saved = { ...flagged, text: 'I helped a team of analysts.', flags: [], edited: true }
    view.rerender(
      <CoverLetterStep busy={false}
        session={{ ...session, cover_letter: withParagraphs(paragraph(), saved, paragraph({ id: 'para3' })) }}
        onGenerate={vi.fn()} onEdit={onEdit} onDiscard={vi.fn()} />,  // prettier-ignore
    )
    expect(para('para2').queryByLabelText('Your version of this paragraph')).not.toBeInTheDocument()
    expect(para('para2').getByText('Edited')).toBeInTheDocument()
  })
})

describe('regenerate and remove (decision 6, D-5)', () => {
  it('regenerates at once when nothing was edited', async () => {
    const { onGenerate } = setup({ cover_letter: LETTER })
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate letter' }))
    expect(screen.queryByText(REPLACE_WARNING)).not.toBeInTheDocument()
    expect(onGenerate).toHaveBeenCalledOnce()
    expect(onGenerate).toHaveBeenCalledWith('Lakeside', '')
  })

  it('asks before replacing an edited letter, and Keep sends nothing', async () => {
    const edited = withParagraphs(paragraph({ edited: true }), paragraph({ id: 'para2' }),
                                  paragraph({ id: 'para3' }))  // prettier-ignore
    const { onGenerate } = setup({ cover_letter: edited })
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate letter' }))
    expect(screen.getByRole('alert')).toHaveTextContent(REPLACE_WARNING)
    await userEvent.click(screen.getByRole('button', { name: 'Keep my letter' }))
    expect(onGenerate).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate letter' }))
    await userEvent.click(screen.getByRole('button', { name: 'Replace my letter' }))
    expect(onGenerate).toHaveBeenCalledTimes(1)
  })

  it('removes at once when nothing was edited, and asks first when something was', async () => {
    const first = setup({ cover_letter: LETTER })
    await userEvent.click(screen.getByRole('button', { name: 'Remove letter' }))
    expect(first.onDiscard).toHaveBeenCalledTimes(1)
    first.view.unmount()

    const edited = withParagraphs(paragraph({ edited: true }), paragraph({ id: 'para2' }),
                                  paragraph({ id: 'para3' }))  // prettier-ignore
    const second = setup({ cover_letter: edited })
    await userEvent.click(screen.getByRole('button', { name: 'Remove letter' }))
    expect(screen.getByRole('alert')).toHaveTextContent(REMOVE_WARNING)
    expect(second.onDiscard).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Remove my letter' }))
    expect(second.onDiscard).toHaveBeenCalledTimes(1)
  })
})
