import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { ConfirmedFact, FollowUpQuestion, RequirementMatch } from '../api/types'
import { makeSession } from '../test/session'
import { FollowUpQuestions, ROUND_SIZE } from './FollowUpQuestions'
import { JDInput, MAX_JD_CHARS } from './JDInput'
import { RequirementChecklist } from './RequirementChecklist'
import { RequirementListReview } from './RequirementListReview'

/** Steps 10-13: the four real screens for wizard steps 3 to 6. */

const ITEMS = [
  {
    id: 'exp1.h',
    entry_id: 'exp1',
    kind: 'heading' as const,
    section: 'experience' as const,
    text: 'Data Analyst Intern, Acme',
  },
  {
    id: 'exp1.b1',
    entry_id: 'exp1',
    kind: 'bullet' as const,
    section: 'experience' as const,
    text: 'Built a Python pipeline',
  },
]

const match = (
  requirement: string,
  status: RequirementMatch['status'],
  evidence_ids: string[] = [],
): RequirementMatch => ({ requirement, status, evidence_ids })

const question = (
  id: string,
  requirement: string,
  state: FollowUpQuestion['state'] = 'unanswered',
  fact_id: string | null = null,
): FollowUpQuestion => ({ id, requirement, question: `Have you used ${requirement}?`, state, fact_id })

// =============================================================== Step 3

describe('JDInput (step 3)', () => {
  it('submits the pasted text', async () => {
    const onSubmit = vi.fn()
    render(<JDInput busy={false} onSubmit={onSubmit} session={makeSession()} />)

    await userEvent.type(screen.getByLabelText(/job description/i), 'Python required.')
    await userEvent.click(screen.getByRole('button', { name: /find the requirements/i }))

    expect(onSubmit).toHaveBeenCalledWith('Python required.')
  })

  it('disables submit while the box is empty', () => {
    render(<JDInput busy={false} onSubmit={vi.fn()} session={makeSession()} />)

    expect(screen.getByRole('button', { name: /find the requirements/i })).toBeDisabled()
  })

  it('disables submit past the character cap and says why', async () => {
    render(
      <JDInput
        busy={false}
        onSubmit={vi.fn()}
        session={makeSession({ jd_text: 'a'.repeat(MAX_JD_CHARS + 1) })}
      />,
    )

    expect(screen.getByRole('button', { name: /find the requirements/i })).toBeDisabled()
    expect(screen.getByText(/too long to submit/i)).toBeInTheDocument()
  })

  it('seeds the box from the stored JD so back-navigation shows it', () => {
    render(
      <JDInput busy={false} onSubmit={vi.fn()} session={makeSession({ jd_text: 'Stored JD' })} />,
    )

    expect(screen.getByLabelText(/job description/i)).toHaveValue('Stored JD')
  })

  it('warns about replacement only once requirements exist', () => {
    const { rerender } = render(
      <JDInput busy={false} onSubmit={vi.fn()} session={makeSession()} />,
    )
    expect(screen.queryByText(/replaces your requirement list/i)).not.toBeInTheDocument()

    rerender(
      <JDInput
        busy={false}
        onSubmit={vi.fn()}
        session={makeSession({ requirements: ['Python'] })}
      />,
    )
    expect(screen.getByText(/replaces your requirement list/i)).toBeInTheDocument()
    expect(screen.getByText(/Facts you have confirmed are kept/i)).toBeInTheDocument()
  })
})

// =============================================================== Step 4

describe('RequirementListReview (step 4)', () => {
  const session = (requirements: string[], over = {}) =>
    makeSession({ requirements, ...over })

  it('sends two deletes as pre-batch indices (R9)', async () => {
    const onSave = vi.fn()
    render(
      <RequirementListReview
        busy={false}
        onSave={onSave}
        session={session(['Python', 'SQL', 'Docker'])}
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /delete requirement 1/i }))
    await userEvent.click(screen.getByRole('button', { name: /delete requirement 2/i }))
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))

    // 0 and 1, NOT 0 and 0: the screen must not renumber after a delete.
    expect(onSave).toHaveBeenCalledWith([
      { op: 'delete', index: 0 },
      { op: 'delete', index: 1 },
    ])
  })

  it('sends an edit at its original index', async () => {
    const onSave = vi.fn()
    render(
      <RequirementListReview busy={false} onSave={onSave} session={session(['Python', 'SQL'])} />,
    )

    await userEvent.clear(screen.getByLabelText('2'))
    await userEvent.type(screen.getByLabelText('2'), 'PostgreSQL')
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))

    expect(onSave).toHaveBeenCalledWith([{ op: 'edit', index: 1, text: 'PostgreSQL' }])
  })

  it('blocks saving a duplicate and says so (R8)', async () => {
    const onSave = vi.fn()
    render(
      <RequirementListReview busy={false} onSave={onSave} session={session(['Python', 'SQL'])} />,
    )

    await userEvent.clear(screen.getByLabelText('2'))
    await userEvent.type(screen.getByLabelText('2'), 'python')

    expect(screen.getAllByText(/already have that requirement/i).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /save changes/i })).toBeDisabled()
  })

  it('disables Add at twenty requirements (R5)', () => {
    render(
      <RequirementListReview
        busy={false}
        onSave={vi.fn()}
        session={session(Array.from({ length: 20 }, (_, n) => `R${n}`))}
      />,
    )

    expect(screen.getByRole('button', { name: /add a requirement/i })).toBeDisabled()
    expect(screen.getByText('20 of 20')).toBeInTheDocument()
  })

  it('disables Delete on the last remaining row (R6)', () => {
    render(<RequirementListReview busy={false} onSave={vi.fn()} session={session(['Python'])} />)

    expect(screen.getByRole('button', { name: /delete requirement 1/i })).toBeDisabled()
  })

  it('explains the order and offers no way to reorder', () => {
    render(<RequirementListReview busy={false} onSave={vi.fn()} session={session(['Python'])} />)

    expect(screen.getByText(/emphasises each one/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /move up|move down/i })).not.toBeInTheDocument()
  })

  it('warns that matching will re-run, once there are matches and a change', async () => {
    render(
      <RequirementListReview
        busy={false}
        onSave={vi.fn()}
        session={session(['Python'], { matches: [match('Python', 'found', ['exp1.b1'])] })}
      />,
    )
    expect(screen.queryByText(/matching runs again/i)).not.toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('1'), '3')

    expect(screen.getByText(/matching runs again/i)).toBeInTheDocument()
  })

  it('keeps Save disabled until something actually changes', () => {
    render(<RequirementListReview busy={false} onSave={vi.fn()} session={session(['Python'])} />)

    expect(screen.getByRole('button', { name: /save changes/i })).toBeDisabled()
  })

  it('resets from the server list after a save, so a second click cannot delete more', async () => {
    // TEAM FIX 1, 2026-12-16, found by clicking through step 4 in a real browser.
    // THIS IS A DATA-LOSS TEST, not a tidiness one. The screen used to keep its
    // pre-save drafts and deletions, so Save stayed enabled and a second click
    // re-sent index 0 and index 1 against the SHORTER list the server had just
    // returned -- silently deleting a third requirement the user never selected.
    const onSave = vi.fn()
    const { rerender } = render(
      <RequirementListReview
        busy={false}
        onSave={onSave}
        session={session(['Python', 'SQL', 'Docker', 'AWS'])}
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /delete requirement 1/i }))
    await userEvent.click(screen.getByRole('button', { name: /delete requirement 2/i }))
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))
    expect(onSave).toHaveBeenCalledWith([
      { op: 'delete', index: 0 },
      { op: 'delete', index: 1 },
    ])

    // What the shell does on success: a freshly parsed session, new list.
    rerender(
      <RequirementListReview
        busy={false}
        onSave={onSave}
        session={session(['Docker', 'AWS'])}
      />,
    )

    // The screen now shows the server's list, and nothing else.
    expect(screen.getByLabelText('1')).toHaveValue('Docker')
    expect(screen.getByLabelText('2')).toHaveValue('AWS')
    expect(screen.queryByLabelText('3')).not.toBeInTheDocument()

    // And Save is disabled again, because there is nothing left to save.
    expect(screen.getByRole('button', { name: /save changes/i })).toBeDisabled()
  })

  it('sends nothing on a second click, the data loss itself', async () => {
    // Deliberately separate from the test above, which fails on the stale render
    // BEFORE it can reach this point. Without its own test, the actual harm --
    // a second batch of pre-batch indices hitting the shorter list -- would have
    // no assertion that names it, and a future change could restore the data
    // loss while leaving the rendering correct.
    const onSave = vi.fn()
    const { rerender } = render(
      <RequirementListReview
        busy={false}
        onSave={onSave}
        session={session(['Python', 'SQL', 'Docker', 'AWS'])}
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /delete requirement 1/i }))
    await userEvent.click(screen.getByRole('button', { name: /delete requirement 2/i }))
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))

    rerender(
      <RequirementListReview busy={false} onSave={onSave} session={session(['Docker', 'AWS'])} />,
    )

    // In the shipped bug this sent [delete 0, delete 1] a second time, against a
    // list where those indices mean Docker and AWS -- wiping both.
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))
    expect(onSave).toHaveBeenCalledTimes(1)
  })

  it('keeps the edits after a FAILED save, so the retry has something to send', async () => {
    // The other half of the identity rule. A failed request never dispatches
    // session-loaded, so the same session object comes back and the user's work
    // must survive -- a reset here would wipe the edits the retry button exists
    // to replay.
    const onSave = vi.fn()
    const unchanged = session(['Python', 'SQL'])
    const { rerender } = render(
      <RequirementListReview busy={false} onSave={onSave} session={unchanged} />,
    )

    await userEvent.click(screen.getByRole('button', { name: /delete requirement 1/i }))
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))

    rerender(<RequirementListReview busy={false} onSave={onSave} session={unchanged} />)

    expect(screen.getByRole('button', { name: /save changes/i })).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))
    expect(onSave).toHaveBeenNthCalledWith(2, [{ op: 'delete', index: 0 }])
  })
})

// =============================================================== Step 5

describe('RequirementChecklist (step 5)', () => {
  const matched = (matches: RequirementMatch[], over = {}) =>
    makeSession({ resume_items: ITEMS, matches, ...over })

  it('does not fetch on mount: matching is behind a button (correction 6)', () => {
    const onMatch = vi.fn()
    render(
      <RequirementChecklist busy={false} onMatch={onMatch} session={makeSession()} />,
    )

    expect(onMatch).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: /match my resume/i })).toBeInTheDocument()
  })

  it('runs matching when the button is pressed', async () => {
    const onMatch = vi.fn()
    render(<RequirementChecklist busy={false} onMatch={onMatch} session={makeSession()} />)

    await userEvent.click(screen.getByRole('button', { name: /match my resume/i }))

    expect(onMatch).toHaveBeenCalledTimes(1)
  })

  it('labels found evidence "Evidence" and partial evidence "Partial evidence"', () => {
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([
          match('Python', 'found', ['exp1.b1']),
          match('SQL', 'needs_confirmation', ['exp1.h']),
        ])}
      />,
    )

    // FR-222: the two labels are not interchangeable.
    expect(screen.getByText('Evidence')).toBeInTheDocument()
    expect(screen.getByText('Partial evidence')).toBeInTheDocument()
  })

  it('shows each status as text, not colour alone', () => {
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([
          match('Python', 'found', ['exp1.b1']),
          match('SQL', 'needs_confirmation'),
          match('AWS', 'not_found'),
        ])}
      />,
    )

    expect(screen.getByText('Found')).toBeInTheDocument()
    expect(screen.getByText('Needs confirmation')).toBeInTheDocument()
    expect(screen.getByText('Not found')).toBeInTheDocument()
  })

  it('resolves evidence IDs to their text', () => {
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('Python', 'found', ['exp1.b1'])])}
      />,
    )

    expect(screen.getByText('Built a Python pipeline')).toBeInTheDocument()
    expect(screen.queryByText('exp1.b1')).not.toBeInTheDocument()
  })

  it('does not show an evidence ID that resolves to nothing', () => {
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('Python', 'needs_confirmation', ['ghost1'])])}
      />,
    )

    expect(screen.queryByText(/ghost1/)).not.toBeInTheDocument()
  })

  it('shows "You confirmed" from the fact, beside an unchanged status', () => {
    const fact: ConfirmedFact = {
      id: 'fact1',
      question: 'Have you used AWS?',
      answer: 'Yes, at my internship.',
      requirement: 'AWS',
    }
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('AWS', 'not_found')], { facts: [fact] })}
      />,
    )

    expect(screen.getByText('You confirmed')).toBeInTheDocument()
    expect(screen.getByText('Yes, at my internship.')).toBeInTheDocument()
    // Decision 5: the status is NOT promoted by an answer.
    expect(screen.getByText('Not found')).toBeInTheDocument()
  })

  it('still shows the confirmation after the questions are cleared', () => {
    // CORRECTION 1, the test that proves it: a re-run clears `questions` while
    // the facts survive. Reading from the question would blank this row.
    const fact: ConfirmedFact = {
      id: 'fact1',
      question: 'Have you used AWS?',
      answer: 'Yes, at my internship.',
      requirement: 'AWS',
    }
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('AWS', 'not_found')], { facts: [fact], questions: [] })}
      />,
    )

    expect(screen.getByText('You confirmed')).toBeInTheDocument()
  })

  it('does not show a confirmation for a fact with no requirement', () => {
    // An FR-330 fact from the suggestions screen belongs to a suggestion.
    const fact: ConfirmedFact = {
      id: 'fact1',
      question: 'Is this true?',
      answer: 'Yes',
      requirement: null,
    }
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('AWS', 'not_found')], { facts: [fact] })}
      />,
    )

    expect(screen.queryByText('You confirmed')).not.toBeInTheDocument()
  })

  it('shows the stale banner and a re-run button', () => {
    render(
      <RequirementChecklist
        busy={false}
        onMatch={vi.fn()}
        session={matched([match('Python', 'found', ['exp1.b1'])], {
          stale: { matches: true, suggestions: false, cover_letter: false },
        })}
      />,
    )

    expect(screen.getByText(/requirements changed since this was matched/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /re-run matching/i })).toBeInTheDocument()
  })
})

// =============================================================== Step 6

describe('FollowUpQuestions (step 6)', () => {
  const props = {
    busy: false,
    onGenerate: vi.fn(),
    onAnswer: vi.fn(),
    onContinue: vi.fn(),
  }

  it('does not fetch on mount: generation is behind a button (correction 6)', () => {
    const onGenerate = vi.fn()
    render(
      <FollowUpQuestions {...props} onGenerate={onGenerate} generated={false} session={makeSession()} />,
    )

    expect(onGenerate).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: /find my gaps/i })).toBeInTheDocument()
  })

  it('shows "No follow-up questions." once asked and nothing came back', () => {
    // Correction 3: the server made no LLM call at all.
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions: [] })} />)

    expect(screen.getByText('No follow-up questions.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /find my gaps/i })).not.toBeInTheDocument()
  })

  it('shows exactly three questions per round', () => {
    const questions = ['A', 'B', 'C', 'D', 'E'].map((r, n) => question(`q${n}`, r))
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getAllByRole('listitem')).toHaveLength(ROUND_SIZE)
    expect(screen.getByText('A')).toBeInTheDocument()
    expect(screen.queryByText('D')).not.toBeInTheDocument()
  })

  it('advances a round on "Answer more"', async () => {
    const questions = ['A', 'B', 'C', 'D'].map((r, n) => question(`q${n}`, r))
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    await userEvent.click(screen.getByRole('button', { name: /answer more/i }))

    expect(screen.getByText('D')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /answer more/i })).not.toBeInTheDocument()
  })

  it('sends the answer with its question id', async () => {
    const onAnswer = vi.fn()
    render(
      <FollowUpQuestions
        {...props}
        onAnswer={onAnswer}
        generated
        session={makeSession({ questions: [question('q1', 'AWS')] })}
      />,
    )

    await userEvent.type(screen.getByLabelText(/have you used AWS/i), 'Yes, briefly.')
    await userEvent.click(screen.getByRole('button', { name: /save answer/i }))

    expect(onAnswer).toHaveBeenCalledWith('q1', 'answer', 'Yes, briefly.')
  })

  it('sends no and skip without any text (A5)', async () => {
    const onAnswer = vi.fn()
    render(
      <FollowUpQuestions
        {...props}
        onAnswer={onAnswer}
        generated
        session={makeSession({ questions: [question('q1', 'AWS')] })}
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /^no$/i }))
    expect(onAnswer).toHaveBeenCalledWith('q1', 'no', undefined)

    await userEvent.click(screen.getByRole('button', { name: /skip/i }))
    expect(onAnswer).toHaveBeenCalledWith('q1', 'skip', undefined)
  })

  it('renders a settled question without its actions (A2)', () => {
    render(
      <FollowUpQuestions
        {...props}
        generated
        session={makeSession({ questions: [question('q1', 'AWS', 'answered', 'fact1')] })}
      />,
    )

    expect(screen.getByText('Answered')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /save answer/i })).not.toBeInTheDocument()
  })

  it('warns once that an answer cannot be changed, not once per card', () => {
    const questions = ['A', 'B', 'C'].map((r, n) => question(`q${n}`, r))
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getAllByText(/cannot be changed afterwards/i)).toHaveLength(1)
  })

  it('drops the warning once every question is settled', () => {
    render(
      <FollowUpQuestions
        {...props}
        generated
        session={makeSession({ questions: [question('q1', 'AWS', 'skipped')] })}
      />,
    )

    expect(screen.queryByText(/cannot be changed afterwards/i)).not.toBeInTheDocument()
  })

  it('opens on the first round holding an unanswered question', () => {
    // A reload with 4 of 7 answered must resume at round 2, not round 1. The
    // round is computed from the questions, so nothing has to store it.
    const questions = [
      question('q0', 'A', 'answered', 'f1'),
      question('q1', 'B', 'no'),
      question('q2', 'C', 'skipped'),
      question('q3', 'D'),
      question('q4', 'E'),
    ]
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getByText('D')).toBeInTheDocument()
    expect(screen.queryByText('A')).not.toBeInTheDocument()
  })

  it('counts progress', () => {
    const questions = [
      question('q0', 'A', 'answered', 'f1'),
      question('q1', 'B', 'skipped'),
      question('q2', 'C'),
    ]
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getByText(/1 of 3 answered · 1 skipped/)).toBeInTheDocument()
  })

  it('counts answered, no and skipped SEPARATELY', () => {
    // TEAM FIX 2, 2026-12-16, found in a real browser: "no" was counted as
    // skipped. It is not -- "no" is a deliberate answer that Unit 3 acts on,
    // while "skipped" is declining to say. Decision 4 keeps them as separate
    // states, so the footer must too.
    const questions = [
      question('q0', 'A', 'answered', 'f1'),
      question('q1', 'B', 'no'),
      question('q2', 'C', 'skipped'),
      question('q3', 'D'),
    ]
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getByText(/1 of 4 answered · 1 no · 1 skipped/)).toBeInTheDocument()
  })

  it('names only the outcomes that occurred', () => {
    const questions = [question('q0', 'A', 'no'), question('q1', 'B')]
    render(<FollowUpQuestions {...props} generated session={makeSession({ questions })} />)

    expect(screen.getByText(/0 of 2 answered · 1 no/)).toBeInTheDocument()
    expect(screen.queryByText(/skipped/)).not.toBeInTheDocument()
  })

  it('always offers Continue, because FR-312 grants the right to move on', () => {
    render(
      <FollowUpQuestions
        {...props}
        generated
        session={makeSession({ questions: [question('q1', 'AWS')] })}
      />,
    )

    expect(screen.getByRole('button', { name: /continue to suggestions/i })).toBeEnabled()
  })
})
