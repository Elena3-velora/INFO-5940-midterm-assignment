// Hand-written from aidlc-docs/.../domain-entities.md, not inferred from
// responses. Keeping the frozen interface explicit is the point: a server change
// that breaks the contract shows up as a type error, not as undefined at runtime.

export type Section = 'education' | 'experience' | 'project' | 'skills' | 'other'
export type ItemKind = 'heading' | 'bullet'
export type MatchStatus = 'found' | 'needs_confirmation' | 'not_found'
export type SuggestionStatus = 'pending' | 'accepted' | 'rejected' | 'edited'
export type StyleChoice = 'natural' | 'professional' | 'keep_my_voice'

export interface ResumeItem {
  id: string
  entry_id: string | null
  kind: ItemKind
  section: Section
  text: string
}

export interface ContactInfo {
  name: string
  email: string | null
  phone: string | null
  location: string | null
  links: string[]
}

export interface ConfirmedFact {
  id: string
  question: string
  answer: string
}

export interface RequirementMatch {
  requirement: string
  status: MatchStatus
  evidence_ids: string[]
}

export interface Suggestion {
  id: string
  original_id: string
  original_text: string
  proposed_text: string
  source_ids: string[]
  rationale: string
  status: SuggestionStatus
  flags: string[]
}

/**
 * One live entry, for the FR-134 "Move to" list.
 *
 * `id` is the ENTRY id (`exp1`), not the heading item's id (`exp1.h`): it is
 * sent back as `to_entry_id`, which the server matches against `entry_id`.
 */
export interface EntryRef {
  id: string
  heading_text: string
  section: Section
}

export type ItemOperation = 'edit' | 'section' | 'merge' | 'split' | 'delete' | 'move'

/** One correction (FR-130, FR-134). The server validates the shape too. */
export interface ResumeItemEdit {
  operation: ItemOperation
  item_ids: string[]
  text?: string
  texts?: string[]
  section?: Section
  to_entry_id?: string
}

/** The contact panel's save payload (FR-133). Every field optional. */
export interface ContactUpdate {
  name?: string
  email?: string | null
  phone?: string | null
  location?: string | null
  links?: string[]
}

export interface StaleFlags {
  matches: boolean
  suggestions: boolean
  cover_letter: boolean
}

// Note: no `writing_sample`. It is accepted on the way in and never echoed back
// (NFR-101).
export interface SessionStateResponse {
  session_id: string
  current_step: number
  contact: ContactInfo
  resume_items: ResumeItem[]
  jd_text: string | null
  requirements: string[]
  matches: RequirementMatch[]
  facts: ConfirmedFact[]
  suggestions: Suggestion[]
  withheld_suggestion_count: number
  cover_letter_body: string | null
  style: StyleChoice | null
  stale: StaleFlags
  export_blocked: boolean
  export_block_reasons: string[]
  /** Live headings, server-computed, so the Move list can never offer a retired one. */
  entries: EntryRef[]
  /** FR-120 §3: the parse fell back, so the review screen shows an extra notice. */
  grouping_failed: boolean
}

export interface ErrorEnvelope {
  error: { code: string; message: string }
}
