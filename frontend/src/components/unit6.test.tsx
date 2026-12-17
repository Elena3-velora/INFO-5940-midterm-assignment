import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type {
  CoverLetter,
  DocLine,
  SessionStateResponse,
  Suggestion,
  SuggestionStatus,
} from '../api/types'
import { makeSession } from '../test/session'
import { ExportStep } from './ExportStep'
import { LETTER_OPTION_HINT, NO_LETTER_PREVIEW, pendingNotice, reasonsFor } from './exportText'

/** Unit 6 Step 9: the step 9 screen (export frontend-components.md). */

const RESUME: DocLine[] = [
  { kind: 'name', text: 'Priya Natarajan' },
  { kind: 'contact', text: 'priya@example.com | Syracuse, NY' },
  { kind: 'section', text: 'Experience' },
  { kind: 'entry', text: 'Student Assistant, Admissions Office' },
  { kind: 'bullet', text: 'Wrote SQL queries for weekly reports' },
  { kind: 'section', text: 'Skills' },
  { kind: 'line', text: 'Python, SQL, Excel' },
]
const LETTER_LINES: DocLine[] = [
  RESUME[0],
  RESUME[1],
  { kind: 'line', text: 'Dear Hiring Manager,' },
  { kind: 'paragraph', text: 'I am applying for this role.' },
  { kind: 'paragraph', text: 'I wrote SQL queries for weekly reports.' },
  { kind: 'paragraph', text: 'I would welcome the chance to talk.' },
  { kind: 'line', text: 'Sincerely,' },
  { kind: 'line', text: 'Priya Natarajan' },
]
const LETTER: CoverLetter = {
  paragraphs: [],
  company: null,
  role_title: null,
  greeting: 'Dear Hiring Manager,',
  closing: 'Sincerely,',
}

const suggestion = (id: string, status: SuggestionStatus): Suggestion => ({
  id,
  original_id: id,
  original_text: 'x',
  proposed_text: 'y',
  source_ids: [],
  rationale: 'r',
  group: 'wording',
  status,
  flags: [],
})

function setup(over: Partial<SessionStateResponse> = {}, busy = false, result: string | null = 'Priya_Natarajan_Resume.docx') {
  const onDownload = vi.fn(() => Promise.resolve(result))
  const session = makeSession({
    current_step: 9,
    export_preview: { resume: RESUME, cover_letter: null },
    ...over,
  })
  render(<ExportStep busy={busy} session={session} onDownload={onDownload} />)
  return { onDownload, user: userEvent.setup() }
}

const withLetter = (over: Partial<SessionStateResponse> = {}) => ({
  cover_letter: LETTER,
  export_preview: { resume: RESUME, cover_letter: LETTER_LINES },
  ...over,
})

const download = () => screen.getByRole('button', { name: 'Download' })
const radio = (name: string | RegExp) => screen.getByRole('radio', { name })

describe('preview (decision 8)', () => {
  it('shows every resume line in order, with kinds distinguishable', () => {
    setup()
    const resume = screen.getByRole('region', { name: 'Resume' })
    const lines = within(resume).getByTestId('preview-lines').children
    expect([...lines].map((el) => el.textContent)).toEqual([
      'Priya Natarajan',
      'priya@example.com | Syracuse, NY',
      'Experience',
      'Student Assistant, Admissions Office',
      '• Wrote SQL queries for weekly reports',
      'Skills',
      'Python, SQL, Excel',
    ])
    expect([...lines].map((el) => el.getAttribute('data-kind'))).toEqual(RESUME.map((l) => l.kind))
    expect(within(resume).getByRole('heading', { name: 'Experience' })).toBeInTheDocument()
  })

  it('shows the letter lines when a letter exists', () => {
    setup(withLetter())
    const letter = screen.getByRole('region', { name: 'Cover letter' })
    const texts = [...within(letter).getByTestId('preview-lines').children].map((el) => el.textContent)
    expect(texts).toEqual(LETTER_LINES.map((l) => l.text))
  })

  it('says there is no letter otherwise', () => {
    setup()
    expect(within(screen.getByRole('region', { name: 'Cover letter' })).getByText(NO_LETTER_PREVIEW))
      .toBeInTheDocument()
  })
})

describe('choices (decisions 1 and 6)', () => {
  it('defaults to Resume and DOCX (D-10)', () => {
    setup(withLetter())
    expect(radio('Resume')).toBeChecked()
    expect(radio('DOCX')).toBeChecked()
  })

  it('disables both letter options with the hint when no letter exists', () => {
    setup()
    for (const name of ['Cover letter', /Resume and cover letter/]) {
      expect(radio(name)).toBeDisabled()
      expect(radio(name)).toHaveAccessibleDescription(LETTER_OPTION_HINT)
    }
    expect(radio('Resume')).toBeEnabled()
  })

  it('enables them when a letter exists', () => {
    setup(withLetter())
    expect(radio('Cover letter')).toBeEnabled()
    expect(screen.queryByText(LETTER_OPTION_HINT)).not.toBeInTheDocument()
  })
})

describe('pending notice (decision 7, FR-808)', () => {
  it('is singular for one and plural for more, and absent at zero', () => {
    expect(pendingNotice(0)).toBeNull()
    expect(pendingNotice(1)).toBe(
      '1 suggestion has not been reviewed. It will export with its original text.',
    )
    expect(pendingNotice(3)).toBe(
      '3 suggestions have not been reviewed. They will export with their original text.',
    )
  })

  it('counts only pending suggestions and never disables Download', () => {
    setup({
      suggestions: [suggestion('a', 'pending'), suggestion('b', 'accepted'), suggestion('c', 'pending')],
    })
    expect(screen.getByRole('status')).toHaveTextContent(
      '2 suggestions have not been reviewed. They will export with their original text.',
    )
    expect(download()).toBeEnabled()
  })

  it('is not shown when nothing is pending', () => {
    setup({ suggestions: [suggestion('a', 'rejected')] })
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})

describe('block reasons (decision 6)', () => {
  it('shows the common reasons word for word and disables Download', () => {
    setup({ export_blocked: true, export_block_reasons: ['Your name is required before export.'] })
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('You cannot export yet:')
    expect(within(alert).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Your name is required before export.',
    ])
    expect(download()).toBeDisabled()
  })

  it('shows a letter reason only once a letter option is chosen', async () => {
    const { user } = setup(withLetter({ letter_export_block_reasons: ['Your cover letter is out of date.'] }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(download()).toBeEnabled()
    await user.click(radio(/Resume and cover letter/))
    expect(screen.getByRole('alert')).toHaveTextContent('Your cover letter is out of date.')
    expect(download()).toBeDisabled()
    await user.click(radio('Resume'))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('reasonsFor lists common reasons first, then the letter reasons', () => {
    const session = makeSession({
      export_block_reasons: ['Matches are out of date.'],
      letter_export_block_reasons: ['Your cover letter has warnings to resolve.'],
    })
    expect(reasonsFor(session, 'resume')).toEqual(['Matches are out of date.'])
    expect(reasonsFor(session, 'both')).toEqual([
      'Matches are out of date.',
      'Your cover letter has warnings to resolve.',
    ])
  })
})

describe('download', () => {
  it('sends the chosen contents and format and shows the saved name', async () => {
    const { onDownload, user } = setup(withLetter(), false, 'Priya_Natarajan_Application.zip')
    await user.click(radio(/Resume and cover letter/))
    await user.click(radio('PDF'))
    await user.click(download())
    expect(onDownload).toHaveBeenCalledTimes(1)
    expect(onDownload).toHaveBeenCalledWith('both', 'pdf')
    expect(await screen.findByText('Saved Priya_Natarajan_Application.zip.')).toBeInTheDocument()
  })

  it('keeps the selection and shows no saved line after a refusal', async () => {
    const { onDownload, user } = setup({}, false, null)
    await user.click(radio('PDF'))
    await user.click(download())
    expect(onDownload).toHaveBeenCalledTimes(1)
    expect(onDownload).toHaveBeenCalledWith('resume', 'pdf')
    expect(screen.queryByText(/^Saved /)).not.toBeInTheDocument()
    expect(radio('PDF')).toBeChecked()
  })

  it('shows the busy text and disables everything while busy', () => {
    setup({}, true)
    expect(screen.getByRole('button', { name: 'Preparing your file…' })).toBeDisabled()
    expect(radio('Resume')).toBeDisabled()
    expect(radio('PDF')).toBeDisabled()
  })

  it('falls back to Resume if the letter disappears after a letter option was chosen', async () => {
    const onDownload = vi.fn(() => Promise.resolve('x'))
    const user = userEvent.setup()
    const { rerender } = render(
      <ExportStep busy={false} session={makeSession(withLetter())} onDownload={onDownload} />,
    )
    await user.click(radio('Cover letter'))
    rerender(<ExportStep busy={false} session={makeSession()} onDownload={onDownload} />)
    expect(radio('Resume')).toBeChecked()
    await user.click(download())
    expect(onDownload).toHaveBeenCalledWith('resume', 'docx')
  })
})

describe('keyboard (NFR-801)', () => {
  it('reaches the radios and Download by Tab and downloads with Enter', async () => {
    const { onDownload, user } = setup()
    await user.tab()
    expect(radio('Resume')).toHaveFocus()
    await user.tab()
    expect(radio('DOCX')).toHaveFocus()
    await user.keyboard('{ArrowRight}')
    expect(radio('PDF')).toBeChecked()
    await user.tab()
    expect(download()).toHaveFocus()
    await user.keyboard('{Enter}')
    expect(onDownload).toHaveBeenCalledWith('resume', 'pdf')
  })
})
