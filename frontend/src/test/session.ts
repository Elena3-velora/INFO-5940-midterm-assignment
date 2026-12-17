import type { SessionStateResponse } from '../api/types'

/**
 * One empty session, for tests to layer their own defaults onto.
 *
 * Three test files had byte-identical copies of this object, so every addition
 * to SessionStateResponse meant editing three fixtures -- Unit 5 did it for
 * `entries` and `grouping_failed`, Unit 2 for `questions`. The duplication was
 * not expressing anything: the files differed only in the values they
 * overrode, which they still do, by passing them in.
 */
export const makeSession = (
  over: Partial<SessionStateResponse> = {},
): SessionStateResponse => ({
  session_id: 'abc',
  current_step: 1,
  contact: { name: '', email: null, phone: null, location: null, links: [] },
  resume_items: [],
  jd_text: null,
  requirements: [],
  matches: [],
  facts: [],
  questions: [],
  suggestions: [],
  withheld_suggestion_count: 0,
  cover_letter: null,
  final_resume_items: [],
  stale: { matches: false, suggestions: false, cover_letter: false },
  export_blocked: false,
  export_block_reasons: [],
  letter_export_block_reasons: [],
  export_preview: { resume: [], cover_letter: null },
  entries: [],
  grouping_failed: false,
  suggestions_generated: false,
  ...over,
})
