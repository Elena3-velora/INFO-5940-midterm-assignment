// Text shown on the step 7 screen, kept apart so the card file exports only a
// component (react-refresh) and tests can import the exact strings.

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
    default:
      return flag
  }
}

export const FACT_NOTE = 'Uses your answer. Check that it belongs here.'
export const CONFIRM_HINT = 'Include the tool, number or role itself.'
