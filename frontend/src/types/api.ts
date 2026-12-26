/** The shapes the API sends and accepts, from backend/src/docqa/models.py and review/models.py. */

export type DocumentType = 'us' | 'european'
export type FontChoice = 'arial_10' | 'times_new_roman_12' | 'calibri_11'

export type ParagraphBlock = {
  type: 'paragraph'
  index: number
  text: string
  heading_level: number | null // 0 for the title
}

/** Stands where the document has something that the app does not read. */
export type PlaceholderBlock = {
  type: 'table' | 'not_shown'
  rows: number | null
  columns: number | null
}

export type Block = ParagraphBlock | PlaceholderBlock

export type Review = {
  run_id: string
  document: string
  blocks: Block[]
}
