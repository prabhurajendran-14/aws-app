import type { CSSProperties } from 'react'
import type { Block, FontLook, FontPiece, ReviewFinding } from '../types/api'

const PIXELS_PER_POINT = 1.6 // one scale for all text: larger than in Word, so that 10 pt is easy to read
const SMALLEST = 6 // points; sizes outside these limits would be unreadable or break the page
const LARGEST = 36
const LONGEST_NAME = 64
// Fonts that the app brings along. Their letters are as wide as those of the real ones.
const SPARE = new Map([['Times New Roman', 'Tinos, serif'], ['Calibri', 'Carlito, sans-serif']])
const LOWEST_CONTRAST = 3 // against white; below this, text is too pale to read

/**
 * The font family for CSS. The name comes from the document, so it can hold anything: only letters,
 * digits and a few harmless signs are kept, inside quotes. A font that is not on the computer is never
 * downloaded, the fallback is drawn instead.
 */
function family(font: string | null): string | undefined {
  const safe = font?.replace(/[^\p{L}\p{M}\p{N} ._&+-]/gu, '').slice(0, LONGEST_NAME).trim()
  if (!safe) return undefined
  return `"${safe}", ${SPARE.get(safe) ?? 'sans-serif'}`
}

/** How much a colour stands out from white, from 1 to 21, as the web accessibility rules (WCAG) measure it. */
function contrastWithWhite(hex: string): number {
  const [red, green, blue] = [0, 2, 4].map((at) => {
    const part = parseInt(hex.slice(at, at + 2), 16) / 255
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4
  })
  return 1.05 / (0.2126 * red + 0.7152 * green + 0.0722 * blue + 0.05)
}

/** The colour for CSS. It comes from the document, so anything but six hex digits is refused. */
function textColour(colour: string | null): string | undefined {
  if (!colour || !/^[0-9a-f]{6}$/i.test(colour)) return undefined
  return contrastWithWhite(colour) < LOWEST_CONTRAST ? undefined : `#${colour}`
}

/** How to draw text as it looks in the document. What is not known is left to the page. Underlines are
 * never drawn, because a line under the text means something else here. */
export function fontStyle(look: FontLook | FontPiece): CSSProperties {
  const { font, size } = look
  const style: CSSProperties = {}
  if ('bold' in look) {
    style.fontWeight = look.bold ? 700 : 400 // both, because a heading on the page is bold by itself
    if (look.italic) style.fontStyle = 'italic'
    const color = textColour(look.colour)
    if (color) style.color = color
  }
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

/** The font of a finding's words in the document. The size stays that of the page, so that a heading fits too. */
export function fontOfWords(blocks: Block[], { paragraph_index, start }: ReviewFinding): CSSProperties {
  const block = blocks.find((one) => one.type === 'paragraph' && one.index === paragraph_index)
  const look = block?.type === 'paragraph' && block.fonts.find((piece) => piece.start <= start && start < piece.end)
  return look ? { fontFamily: family(look.font) } : {}
}
