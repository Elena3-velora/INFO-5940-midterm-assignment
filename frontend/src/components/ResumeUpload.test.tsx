import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { SessionStateResponse } from '../api/types'
import { ResumeUpload } from './ResumeUpload'

const session = (over: Partial<SessionStateResponse> = {}): SessionStateResponse =>
  ({
    session_id: 'abc',
    current_step: 1,
    contact: { name: '', email: null, phone: null, location: null, links: [] },
    resume_items: [],
    jd_text: null,
    requirements: [],
    matches: [],
    facts: [],
    suggestions: [],
    withheld_suggestion_count: 0,
    cover_letter: null,
    final_resume_items: [],
    stale: { matches: false, suggestions: false, cover_letter: false },
    export_blocked: true,
    export_block_reasons: [],
    entries: [],
    grouping_failed: false,
    suggestions_generated: false,
    ...over,
  }) as SessionStateResponse

function setup(over: { busy?: boolean; session?: SessionStateResponse | null } = {}) {
  const onUpload = vi.fn()
  const onPaste = vi.fn()
  render(
    <ResumeUpload
      busy={over.busy ?? false}
      onUpload={onUpload}
      onPaste={onPaste}
      session={over.session ?? null}
    />,
  )
  return { onUpload, onPaste, user: userEvent.setup() }
}

describe('ResumeUpload (step 1, US-RESUME-01)', () => {
  it('calls onUpload once with the chosen file', async () => {
    const { onUpload, user } = setup()
    const file = new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })

    await user.upload(screen.getByLabelText('Upload a file'), file)

    expect(onUpload).toHaveBeenCalledTimes(1)
    expect(onUpload).toHaveBeenCalledWith(file)
  })

  it('calls onPaste once with the typed text', async () => {
    const { onPaste, user } = setup()

    await user.type(screen.getByLabelText('Paste your resume text'), 'Alex Chen')
    await user.click(screen.getByRole('button', { name: 'Use this text' }))

    expect(onPaste).toHaveBeenCalledTimes(1)
    expect(onPaste).toHaveBeenCalledWith('Alex Chen')
  })

  it('does not offer to submit empty text', () => {
    setup()
    expect(screen.getByRole('button', { name: 'Use this text' })).toBeDisabled()
  })

  it('does not offer to submit whitespace-only text', async () => {
    const { user } = setup()
    await user.type(screen.getByLabelText('Paste your resume text'), '    ')
    expect(screen.getByRole('button', { name: 'Use this text' })).toBeDisabled()
  })

  it('disables both inputs while busy', () => {
    setup({ busy: true })
    expect(screen.getByLabelText('Upload a file')).toBeDisabled()
    expect(screen.getByLabelText('Paste your resume text')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Use this text' })).toBeDisabled()
  })

  it('offers both routes at once, not behind a toggle', () => {
    // A user whose PDF was rejected as a scan is told to paste instead, and
    // that advice is useless if the paste box is two clicks away.
    setup()
    expect(screen.getByLabelText('Upload a file')).toBeInTheDocument()
    expect(screen.getByLabelText('Paste your resume text')).toBeInTheDocument()
  })

  it('accepts only .pdf and .docx in the file picker', () => {
    setup()
    expect(screen.getByLabelText('Upload a file')).toHaveAttribute('accept', '.pdf,.docx')
  })

  // Team review 2026-12-16: the message said "Select Next" while the button
  // says "Continue". A message naming a button that is not on screen is worse
  // than no message.
  it('names the button the user can actually see', () => {
    setup({
      session: session({
        resume_items: [
          { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Acme' },
        ],
      }),
    })
    expect(screen.getByRole('status')).toHaveTextContent('Select Continue')
    expect(screen.getByRole('status')).not.toHaveTextContent('Select Next')
  })

  it('confirms once a resume has been submitted', () => {
    setup({
      session: session({
        resume_items: [
          { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Acme' },
        ],
      }),
    })
    expect(screen.getByRole('status')).toHaveTextContent('Your resume is loaded')
  })

  it('says nothing about a loaded resume before one is submitted', () => {
    setup({ session: session() })
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('shows the character count against the server limit', async () => {
    const { user } = setup()
    await user.type(screen.getByLabelText('Paste your resume text'), 'abcde')
    expect(screen.getByText('5 of 20,000 characters.')).toBeInTheDocument()
  })

  // NFR-802: every field has an associated label.
  it('labels every field', () => {
    setup()
    expect(screen.getByLabelText('Upload a file')).toBeInTheDocument()
    expect(screen.getByLabelText('Paste your resume text')).toBeInTheDocument()
  })

  // NFR-801: keyboard reachable, in document order.
  it('reaches every control by keyboard', async () => {
    const { user } = setup()
    await user.tab()
    expect(screen.getByLabelText('Upload a file')).toHaveFocus()
    await user.tab()
    expect(screen.getByLabelText('Paste your resume text')).toHaveFocus()
  })

  it('lets the same file be chosen twice after a failure', async () => {
    // The input is cleared after each change, or a user retrying would have to
    // pick a DIFFERENT file to get any response at all.
    const { onUpload, user } = setup()
    const file = new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })
    const input = screen.getByLabelText('Upload a file')

    await user.upload(input, file)
    await user.upload(input, file)

    expect(onUpload).toHaveBeenCalledTimes(2)
  })
})
