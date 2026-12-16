// Text shown on the step 7 and step 8 screens, kept apart so the component
// files export only components (react-refresh) and tests can import the exact
// strings. Unit 4 reuses every helper here.

import type { ConfirmedFact, ResumeItem } from '../api/types'

/** One flag, in words a student can act on (frontend-components.md section 2). */
export function flagText(flag: string): string {
  const [kind, ...rest] = flag.split(':')
  const value = rest.join(':')
  switch (kind) {
    case 'unsupported_number':
      return `Number not in your sources: ${value}`
    case 'verb_inflation':
      return `Stronger verb than your sources: ${value}`
    case 'unsupported_term':
      return `Not in your sources: ${value}`
    // Unit 4 format flags (cover-letter business-rules.md section 8).
    case 'placeholder':
      return `Placeholder to replace: ${value}`
    case 'greeting':
      return 'Remove the greeting. We add "Dear Hiring Manager," for you.'
    case 'sign_off':
      return 'Remove the sign-off. We add "Sincerely," and your name for you.'
    default:
      return flag
  }
}

export const FACT_NOTE = 'Uses your answer. Check that it belongs here.'
export const CONFIRM_HINT = 'Include the tool, number or role itself.'

/**
 * One source ID in words (PR-1.5), or null if it names nothing live.
 *
 * Step 7 passes `resume_items` (a rewrite cites the original line); step 8
 * passes `final_resume_items` (a letter cites the final text, Unit 4 D-7).
 */
export function sourceLine(
  id: string,
  items: ResumeItem[],
  facts: ConfirmedFact[],
): string | null {
  const item = items.find((entry) => entry.id === id)
  if (item) return `From your resume: ${item.text}`
  const fact = facts.find((entry) => entry.id === id)
  return fact ? `Your answer: ${fact.answer}` : null
}
