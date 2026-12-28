/** What each check looks for, in one short sentence for its card. Help has the full words, from the API. */
export const ABOUT: Record<string, string> = {
  non_breaking_spaces: 'Keep dates, clause references and quantities together.',
  spacing: 'Match the spacing rules for this document type.',
  placeholders: 'Find placeholder text left in the document.',
  font_and_size: 'Match the chosen body font and size.',
  heading_styles: 'Find headings that have no heading style.',
  numbering_gaps: 'Find gaps and repeats in the main clause numbers.',
  leftover_markup: 'Find tracked changes, comments and highlighting.',
  defined_terms: 'Check that defined terms are used in the same way.',
  cross_references: 'Check references to other parts of the document.',
  party_names: 'Find names of a party that are written differently.',
}
