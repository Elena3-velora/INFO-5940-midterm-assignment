// Step 9's user-facing text (Unit 6 frontend-components.md, business-rules §5).

import type { ExportContents, SessionStateResponse } from '../api/types'

export const NO_LETTER_PREVIEW = 'No cover letter. You can write one on step 8.'
export const LETTER_OPTION_HINT = 'Write a cover letter on step 8 to include it.'
export const BLOCKED_HEADING = 'You cannot export yet:'
export const PREPARING = 'Preparing your file…'

/** FR-808, decision 7, D-11. Never blocks. */
export function pendingNotice(count: number): string | null {
  if (count <= 0) return null
  return count === 1
    ? '1 suggestion has not been reviewed. It will export with its original text.'
    : `${count} suggestions have not been reviewed. They will export with their original text.`
}

/** The reasons that apply to what is selected (decision 6, frontend-components §5). */
export function reasonsFor(session: SessionStateResponse, contents: ExportContents): string[] {
  return [
    ...session.export_block_reasons,
    ...(contents === 'resume' ? [] : session.letter_export_block_reasons),
  ]
}

export const savedLine = (filename: string): string => `Saved ${filename}.`
