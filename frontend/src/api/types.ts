// Hand-written from aidlc-docs/.../domain-entities.md, not inferred from
// responses. Keeping the frozen interface explicit is the point: a server change
// that breaks the contract shows up as a type error, not as undefined at runtime.

export type Section = 'education' | 'experience' | 'project' | 'skills' | 'other'
export type ItemKind = 'heading' | 'bullet'
export type MatchStatus = 'found' | 'needs_confirmation' | 'not_found'
export type SuggestionStatus = 'pending' | 'accepted' | 'rejected' | 'edited'
/** Set by code, never by the model (FR-411). */
export type SuggestionGroup = 'jd' | 'wording'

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
  /**
   * The requirement this fact was raised against, or null.
   *
   * Null for a fact created from a flagged suggestion (FR-330), which is linked
   * to a suggestion rather than a requirement. The checklist reads "You
   * confirmed" from THIS field, not from the question, because questions are
   * cleared on a new JD, a requirement edit or a successful re-run while the
   * facts survive.
   */
  requirement: string | null
}

export type QuestionState = 'unanswered' | 'answered' | 'no' | 'skipped'

/** A follow-up question about a requirement the resume does not evidence. */
export interface FollowUpQuestion {
  id: string
  requirement: string
  question: string
  state: QuestionState
  /** An audit link to the fact this produced. Not what the checklist reads. */
  fact_id: string | null
}

export type AnswerOutcome = 'answer' | 'no' | 'skip'

export interface AnswerInput {
  outcome: AnswerOutcome
  /** Required for 'answer', and forbidden otherwise (A3, A5). */
  answer?: string
}

export interface RequirementEdit {
  op: 'add' | 'edit' | 'delete'
  /**
   * The row's position in the list as currently rendered.
   *
   * EVERY index in a batch refers to that same pre-batch list (R9). The screen
   * must not renumber after a delete: the server resolves them all against the
   * list the user was looking at.
   */
  index?: number
  text?: string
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
  /** Set by code (FR-411): `jd` when the bullet is evidence for a requirement. */
  group: SuggestionGroup
  status: SuggestionStatus
  flags: string[]
}

/** One cover letter paragraph (Unit 4). An edited paragraph has no flags (CL-4). */
export interface CoverLetterParagraph {
  id: string
  text: string
  source_ids: string[]
  flags: string[]
  edited: boolean
}

/**
 * The letter (Unit 4, decision 5). `greeting` and `closing` come from the
 * server's constants, so the screen shows exactly what the export prints. The
 * name is NOT here: it is read from `contact`.
 */
export interface CoverLetter {
  paragraphs: CoverLetterParagraph[]
  company: string | null
  role_title: string | null
  greeting: string
  closing: string
}

/** PATCH /suggestions/{id} (FR-440, FR-441). `text` is used only for `edit`. */
export interface SuggestionDecision {
  decision: 'accept' | 'reject' | 'edit'
  text?: string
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

// --- Unit 6: Export (domain-entities.md) ---------------------------------

export type LineKind = 'name' | 'contact' | 'section' | 'entry' | 'bullet' | 'line' | 'paragraph'

/** One printed line. A bullet's "•" is added by the renderer, never stored. */
export interface DocLine {
  kind: LineKind
  text: string
}

/** The exact lines both renderers draw (D-9, EX-12). */
export interface ExportPreview {
  resume: DocLine[]
  cover_letter: DocLine[] | null
}

export type ExportContents = 'resume' | 'cover_letter' | 'both'
export type ExportFormat = 'docx' | 'pdf'

export interface StaleFlags {
  matches: boolean
  suggestions: boolean
  cover_letter: boolean
}

export interface SessionStateResponse {
  session_id: string
  current_step: number
  contact: ContactInfo
  resume_items: ResumeItem[]
  jd_text: string | null
  requirements: string[]
  matches: RequirementMatch[]
  facts: ConfirmedFact[]
  /** Added with the team's approval (Unit 2, decision 3) so a reload keeps them. */
  questions: FollowUpQuestion[]
  suggestions: Suggestion[]
  withheld_suggestion_count: number
  /** Replaced `cover_letter_body` (Unit 4 F1). */
  cover_letter: CoverLetter | null
  /** Final resume content, so the letter's sources show final text (Unit 4 D-7). */
  final_resume_items: ResumeItem[]
  stale: StaleFlags
  /** What blocks EVERY export: name, matches, suggestions (Unit 6 decision 6). */
  export_blocked: boolean
  export_block_reasons: string[]
  /** What blocks only exports that include the letter (Unit 6 F2). */
  letter_export_block_reasons: string[]
  /** The lines the files will print (Unit 6 D-9). */
  export_preview: ExportPreview
  /** Live headings, server-computed, so the Move list can never offer a retired one. */
  entries: EntryRef[]
  /** FR-120 §3: the parse fell back, so the review screen shows an extra notice. */
  grouping_failed: boolean
  /** Unit 3 F3: tells "generated, nothing suggested" from "never generated". */
  suggestions_generated: boolean
}

export interface ErrorEnvelope {
  error: { code: string; message: string }
}
