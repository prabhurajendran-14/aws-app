/** Moves the focus to the title of a page that has just opened, unless the user is in the tour card. */
export function focusTitle(title: HTMLElement | null): void {
  if (!document.activeElement?.closest('[data-tour-card]')) title?.focus()
}
