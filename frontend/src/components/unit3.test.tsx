import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { SessionStateResponse, Suggestion } from '../api/types'
import { makeSession } from '../test/session'
import { CONFIRM_HINT, FACT_NOTE, flagText } from './suggestionText'
import { EMPTY_RESULT, RESET_WARNING, SuggestionsReview } from './SuggestionsReview'

/** Unit 3 Step 8: the step 7 screen (frontend-components.md section 5, tests 1-9). */

const ITEMS: SessionStateResponse['resume_items'] = [
  { id: 'exp1.h', entry_id: 'exp1', kind: 'heading', section: 'experience', text: 'Data Intern, Acme' },
  { id: 'exp1.b1', entry_id: 'exp1', kind: 'bullet', section: 'experience', text: 'Made dashboards' },
  { id: 'exp1.b2', entry_id: 'exp1', kind: 'bullet', section: 'experience', text: 'Cleaned data' },
]

const suggestion = (over: Partial<Suggestion> = {}): Suggestion => ({
  id: 'sug1',
  original_id: 'exp1.b1',
  original_text: 'Made dashboards',
  proposed_text: 'Built dashboards for the sales team',
  source_ids: ['exp1.b1'],
  rationale: 'More specific.',
  group: 'jd',
  status: 'pending',
  flags: [],
  ...over,
})

const FLAGGED = suggestion({
  id: 'sug2',
  original_id: 'exp1.b2',
  original_text: 'Cleaned data',
  proposed_text: 'Cleaned data on AWS',
  source_ids: ['exp1.b2'],
  group: 'wording',
  flags: ['unsupported_term:AWS'],
})

function setup(over: Partial<SessionStateResponse> = {}, busy = false) {
  const handlers = { onGenerate: vi.fn(), onDecide: vi.fn(), onConfirm: vi.fn() }
  const session = makeSession({ resume_items: ITEMS, ...over })
  const view = render(<SuggestionsReview busy={busy} session={session} {...handlers} />)
  return { ...handlers, session, view }
}

const generatedWith = (...suggestions: Suggestion[]) => ({
  suggestions_generated: true,
  suggestions,
})

const card = (id: string) => within(screen.getByTestId(`suggestion-${id}`))

describe('generation', () => {
  it('1: sends one request from the button and nothing on mount', async () => {
    const { onGenerate } = setup()
    expect(onGenerate).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Generate suggestions' }))
    expect(onGenerate).toHaveBeenCalledTimes(1)
  })

  it('2: regenerating with a decided suggestion asks first, and Cancel sends nothing', async () => {
    const { onGenerate } = setup(generatedWith(suggestion({ status: 'accepted' })))
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate' }))
    expect(screen.getByText(RESET_WARNING)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onGenerate).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate' }))
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate anyway' }))
    expect(onGenerate).toHaveBeenCalledTimes(1)
  })

  it('regenerates at once when every suggestion is still pending', async () => {
    const { onGenerate } = setup(generatedWith(suggestion()))
    await userEvent.click(screen.getByRole('button', { name: 'Regenerate' }))
    expect(onGenerate).toHaveBeenCalledTimes(1)
  })
})

describe('groups', () => {
  it('3: puts "Matches the job" above "Clearer wording" and hides an empty group', () => {
    setup(generatedWith(FLAGGED, suggestion()))
    const headings = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)
    expect(headings).toEqual(['Matches the job', 'Clearer wording'])
  })

  it('3: hides a group with no suggestions', () => {
    setup(generatedWith(suggestion()))
    expect(screen.queryByText('Clearer wording')).not.toBeInTheDocument()
  })
})

describe('a flagged suggestion', () => {
  it('4: cannot be accepted, and can once a confirm response clears its flags', () => {
    const { view, session } = setup(generatedWith(FLAGGED))
    expect(card('sug2').getByRole('button', { name: 'Accept' })).toBeDisabled()
    const cleared = { ...FLAGGED, flags: [], source_ids: ['exp1.b2', 'fact1'] }
    view.rerender(
      <SuggestionsReview
        busy={false}
        session={{ ...session, suggestions: [cleared] }}
        onGenerate={vi.fn()}
        onDecide={vi.fn()}
        onConfirm={vi.fn()}
      />,
    )
    expect(card('sug2').getByRole('button', { name: 'Accept' })).toBeEnabled()
  })

  it('5: shows each flag in words', () => {
    expect(flagText('unsupported_number:40%')).toBe('Number not in your sources: 40%')
    expect(flagText('verb_inflation:led')).toBe('Stronger verb than your sources: led')
    expect(flagText('unsupported_term:AWS')).toBe('Not in your sources: AWS')
    expect(flagText('something_new')).toBe('something_new')
    setup(generatedWith(FLAGGED))
    expect(card('sug2').getByText('Not in your sources: AWS')).toBeInTheDocument()
  })
})

describe('the fact note', () => {
  it('6: appears exactly when a source is a confirmed fact', () => {
    const fact = { id: 'fact1', question: 'Presented?', answer: 'To the director', requirement: null }
    setup({
      ...generatedWith(suggestion({ source_ids: ['exp1.b1', 'fact1'] }), FLAGGED),
      facts: [fact],
    })
    expect(card('sug1').getByText(FACT_NOTE)).toBeInTheDocument()
    expect(card('sug2').queryByText(FACT_NOTE)).not.toBeInTheDocument()
    expect(card('sug1').getByText('Your answer: To the director')).toBeInTheDocument()
  })
})

describe('sources', () => {
  it('are shown open by default (PR-1.5)', () => {
    setup(generatedWith(suggestion()))
    const details = card('sug1').getByText('Sources').closest('details')
    expect(details).toHaveAttribute('open')
  })
})

describe('editing', () => {
  it('7: sends the typed text, and keeps the draft when the server refuses it', async () => {
    const { onDecide } = setup(generatedWith(FLAGGED))
    await userEvent.click(card('sug2').getByRole('button', { name: 'Edit' }))
    const box = card('sug2').getByRole('textbox')
    await userEvent.clear(box)
    await userEvent.type(box, 'Cleaned survey data')
    await userEvent.click(card('sug2').getByRole('button', { name: 'Save' }))
    expect(onDecide).toHaveBeenCalledWith('sug2', { decision: 'edit', text: 'Cleaned survey data' })
    // A refusal leaves the suggestion unchanged, so the form and draft stay.
    expect(card('sug2').getByRole('textbox')).toHaveValue('Cleaned survey data')
  })

  it('accept and reject send their decision', async () => {
    const { onDecide } = setup(generatedWith(suggestion()))
    await userEvent.click(card('sug1').getByRole('button', { name: 'Accept' }))
    await userEvent.click(card('sug1').getByRole('button', { name: 'Reject' }))
    expect(onDecide.mock.calls).toEqual([
      ['sug1', { decision: 'accept' }],
      ['sug1', { decision: 'reject' }],
    ])
  })
})

describe('confirming', () => {
  it('8: shows the hint and sends the answer', async () => {
    const { onConfirm } = setup(generatedWith(FLAGGED))
    await userEvent.click(card('sug2').getByRole('button', { name: 'This is true, let me confirm it' }))
    expect(card('sug2').getByText(CONFIRM_HINT)).toBeInTheDocument()
    await userEvent.type(card('sug2').getByRole('textbox'), 'I used AWS S3')
    await userEvent.click(card('sug2').getByRole('button', { name: 'Confirm' }))
    expect(onConfirm).toHaveBeenCalledWith('sug2', 'I used AWS S3')
  })

  it('offers no confirm control on a clean suggestion', () => {
    setup(generatedWith(suggestion()))
    expect(card('sug1').queryByRole('button', { name: /confirm it/ })).not.toBeInTheDocument()
  })
})

describe('notices', () => {
  it('9: shows the withheld count only when it is above zero', () => {
    setup({ ...generatedWith(suggestion()), withheld_suggestion_count: 2 })
    expect(
      screen.getByText('2 suggestions were withheld because they could not be traced to your resume.'),
    ).toBeInTheDocument()
  })

  it('9: shows no withheld notice at zero', () => {
    setup(generatedWith(suggestion()))
    expect(screen.queryByText(/withheld/)).not.toBeInTheDocument()
  })

  it('9: shows the empty result only after a generation that suggested nothing', () => {
    setup()
    expect(screen.queryByText(EMPTY_RESULT)).not.toBeInTheDocument()
  })

  it('9: shows the empty result when generated with no suggestions', () => {
    setup(generatedWith())
    expect(screen.getByText(EMPTY_RESULT)).toBeInTheDocument()
  })
})
