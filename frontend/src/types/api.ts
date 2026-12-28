/** The shapes the API sends and accepts, from backend/src/docqa/models.py and review/models.py. */

export type DocumentType = 'us' | 'european'
export type FontChoice = 'arial_10' | 'times_new_roman_12' | 'calibri_11'

/** What has become of the check of a document. */
export type RunStatus = {
  state: 'checking' | 'ready' | 'failed' | 'refused' | 'gone'
  message: string | null // for failed, refused and gone
}

/** deleting: nobody can open the document, but the server still has to delete a part of it. */
export type Deletion = { state: 'gone' | 'deleting' }

/** null: the document does not say, or it could not be read. */
export type FontLook = {
  font: string | null // from the document, so it can hold anything: draw it with lib/fonts only
  size: number | null // in points
}

export type FontPiece = FontLook & {
  start: number
  end: number
  colour: string | null // six hex digits. null: the normal colour, or not known
  bold: boolean
  italic: boolean
}

export type ParagraphBlock = {
  type: 'paragraph'
  index: number
  text: string
  heading_level: number | null // 0 for the title
  fonts: FontPiece[] // the whole text in pieces, as it looks now
}

/** Stands where the document has something that the app does not read. */
export type PlaceholderBlock = {
  type: 'table' | 'not_shown'
  rows: number | null
  columns: number | null
}

export type Block = ParagraphBlock | PlaceholderBlock

export type Action = 'accept' | 'reject' | 'replace' | 'correct_in_word' | 'not_a_problem' | 'undo'

export type Decision = {
  action: Exclude<Action, 'undo'>
  text: string | null // for "replace"
  reviewer: string
  at: string
}

/** What the document now says instead of its original text from start to end. */
export type TextChange = {
  start: number
  end: number // equal to start when text was added
  text: string
}

/** Positions count UTF-16 units, as text.slice does. */
export type ReviewFinding = {
  id: number
  skill: string
  severity: 'low' | 'medium' | 'high'
  quote: string
  issue: string
  suggested_fix: string
  uncertain: boolean // the AI was not sure
  paragraph_index: number
  start: number
  end: number
  exact: boolean // false: the words were not found, so the whole paragraph is highlighted
  highlight_start: number // the same place, with the words around it when it is only spaces
  highlight_end: number
  kind: 'fix' | 'flag'
  after: string | null // the quote after the fix
  font_before: FontLook | null // for a font fix only
  font_after: FontLook | null
  changes: TextChange[] // what the accepted fix or typed text changed, empty for anything else
  reason: string | null
  actions: Action[] // what the user can do now
  conflicts_with: number[]
  decision: Decision | null
}

export type CheckState = {
  skill: string
  name: string
  by_ai: boolean
  status: 'passed' | 'to_fix' | 'needs_you' | 'not_checked'
  total: number
  left: number
}

export type Review = {
  run_id: string
  checked_at: string // ISO 8601, with its time zone
  document: string
  document_type: DocumentType
  font: FontChoice
  saved_ai_answers: boolean // the sample document of the tour
  checks: CheckState[]
  blocks: Block[]
  findings: ReviewFinding[]
}

export type DecisionRequest = {
  action: Action
  finding_ids: number[]
  reviewer: string
  text?: string // the typed text, for "replace" only
}

/** The parts of the report that a review does not have. */
export type Report = {
  partial: boolean // a check did not run
  not_checked: string[] // one sentence each
  font_groups: { findings: { id: number }[] }[] // findings with the same wrong font
}

type SafetyCheckName = 'same_words' | 'same_document' | 'checklist_again'

/** Why the corrected document cannot be downloaded. */
export type Problem = {
  check: SafetyCheckName
  message: string
  finding_id: number | null // the accepted change that caused it
  paragraph_index: number | null
  start: number | null // in original_text
  end: number | null
  original_text: string | null // of the whole paragraph
  new_text: string | null
}

export type SafetyCheck = { check: SafetyCheckName; status: 'passed' | 'failed' | 'not_run' }

/** A place in the text of the result. */
export type Mark = { finding_id: number | null; paragraph_index: number; start: number; end: number }

/** One check on the Help page. */
export type CheckHelp = {
  skill: string
  name: string
  by_ai: boolean
  finds: string
  example: string
  example_fixed: string | null
  in_app: 'fix' | 'type' | 'word' // corrected by the app, by typing in the app, or in Word only
}

export type Help = {
  checks: CheckHelp[]
  known_limits: { title: string; text: string }[]
  max_file_mb: number
  max_paragraphs: number
}

/** The uploaded document as it was, with its own fonts. */
export type Original = { blocks: Block[] }

export type Result = {
  result: 'ready' | 'draft' | 'blocked'
  problems: Problem[]
  undecided: number[]
  correct_in_word: number[]
  checks_not_run: Record<string, string>
  not_checked: string[]
  safety_checks: SafetyCheck[]
  blocks: Block[] // the corrected copy, or the original when there is no complete copy
  marks: Mark[]
}
