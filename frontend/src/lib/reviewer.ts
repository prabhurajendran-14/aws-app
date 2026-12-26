/** The reviewer's name, remembered in this browser. It is not checked, because there is no sign-in. */

const KEY = 'docqa.reviewer'

export function reviewerName(): string {
  return localStorage.getItem(KEY) ?? ''
}

export function rememberReviewer(name: string): void {
  localStorage.setItem(KEY, name.trim())
}
