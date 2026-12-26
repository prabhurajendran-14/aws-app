import type { CSSProperties } from 'react'
import type { FontLook } from '../types/api'

const PIXELS_PER_POINT = 1.6 // one scale for all text: larger than in Word, so that 10 pt is easy to read
const SMALLEST = 6 // points; sizes outside these limits would be unreadable or break the page
const LARGEST = 36
const LONGEST_NAME = 64

/**
 * The font family for CSS. The name comes from the document, so it can hold anything: only letters,
 * digits and a few harmless signs are kept, inside quotes. A font that is not on the computer is never
 * downloaded, the fallback is drawn instead.
 */
function family(font: string | null): string | undefined {
  const safe = font?.replace(/[^\p{L}\p{M}\p{N} ._&+-]/gu, '').slice(0, LONGEST_NAME).trim()
  if (!safe) return undefined
  return `"${safe}", ${safe === 'Times New Roman' ? 'Tinos, serif' : 'sans-serif'}`
}

/** How to draw text in a font of the document. What is not known is left to the page. */
export function fontStyle({ font, size }: FontLook): CSSProperties {
  const style: CSSProperties = {}
  const fontFamily = family(font)
  if (fontFamily) style.fontFamily = fontFamily
  if (size !== null) {
    const pixels = Math.min(Math.max(size, SMALLEST), LARGEST) * PIXELS_PER_POINT
    style.fontSize = `${Math.round(pixels * 10) / 10}px`
  }
  return style
}

/** For the reader, such as "Calibri 11 pt". */
export function fontName({ font, size }: FontLook): string {
  const name = font ?? 'Unknown font'
  return size === null ? `${name}, unknown size` : `${name} ${size} pt`
}
