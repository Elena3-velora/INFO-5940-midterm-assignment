// Text shown on the step 8 screen (cover-letter frontend-components.md), kept
// apart so the component files export only components (react-refresh) and
// tests can import the exact strings.

export const LETTER_INTRO = 'A cover letter is optional. You can continue to export without one.'
export const COMPANY_HINT = 'Used only if you type them. We never guess them.'
export const REPLACE_WARNING = 'You edited this letter. Regenerating replaces your edits.'
export const REMOVE_WARNING = 'You edited this letter. Removing it deletes your edits.'
export const NAME_MISSING =
  'Add your name on the resume review step. It is needed before export.'
export const FLAGGED_HINT = 'Edit the flagged part, or regenerate the letter.'
export const NO_SOURCES = 'No sources cited. This paragraph should make no claims.'
export const WRITING = 'Writing your letter. This can take up to a minute.'

/** Words in the letter body, as the step 8 screen counts them. */
export function wordCount(texts: string[]): number {
  return texts.reduce((total, text) => total + text.split(/\s+/).filter(Boolean).length, 0)
}
