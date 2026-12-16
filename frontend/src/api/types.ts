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
}

export interface ErrorEnvelope {
  error: { code: string; message: string }
}
