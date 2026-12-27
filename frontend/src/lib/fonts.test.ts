import { expect, test } from 'vitest'
import type { FontPiece } from '../types/api'
import { fontName, fontStyle } from './fonts'

const look = (font: string | null, size: number | null = null) => fontStyle({ font, size })

test('every size is drawn at the same scale', () => {
  expect([10, 11, 12].map((size) => look(null, size).fontSize)).toEqual(['16px', '17.6px', '19.2px'])
})

test('a size that would break the page is limited', () => {
  expect(look(null, 1).fontSize).toBe('9.6px')
  expect(look(null, 1638).fontSize).toBe('57.6px')
})

test('an unknown font or size is left to the page', () => {
  expect(look(null)).toEqual({})
})

test('a font name is quoted, with a fallback', () => {
  expect(look('Arial').fontFamily).toBe('"Arial", sans-serif')
  expect(look('Times New Roman').fontFamily).toBe('"Times New Roman", Tinos, serif')
  expect(look('ＭＳ 明朝').fontFamily).toBe('"ＭＳ 明朝", sans-serif')
})

test.each([
  ['x"; } body { display: none } url(//evil.example)'],
  ["x', serif; background: url(https://evil.example/a.png)"],
  ['x\\22 ; color: red'],
  ['x\n} * { color: red'],
  ['</style><script>alert(1)</script>'],
  ['x/* */ !important'],
])('a harmful font name %j stays one quoted name', (name) => {
  const family = look(name).fontFamily as string
  expect(family).toMatch(/^"[^"]*", sans-serif$/)
  expect(family.slice(1, family.lastIndexOf('"'))).not.toMatch(/["'\\;:{}<>/*!\n]/)
})

test('a very long name is cut, and a name of only strange characters is unknown', () => {
  expect((look('a'.repeat(5000)).fontFamily as string).length).toBeLessThan(100)
  expect(look('";{}')).toEqual({})
})

test('the name and size for the reader', () => {
  expect(fontName({ font: 'Calibri', size: 11 })).toBe('Calibri 11 pt')
  expect(fontName({ font: 'Calibri', size: 10.5 })).toBe('Calibri 10.5 pt')
  expect(fontName({ font: null, size: 11 })).toBe('Unknown font 11 pt')
  expect(fontName({ font: 'Arial', size: null })).toBe('Arial, unknown size')
})

const piece = (parts: Partial<FontPiece>): FontPiece =>
  ({ start: 0, end: 1, font: null, size: null, colour: null, bold: false, italic: false, ...parts })

test('bold and italic are drawn, and text that is not bold says so inside a heading', () => {
  expect(fontStyle(piece({ bold: true, italic: true }))).toEqual({ fontWeight: 700, fontStyle: 'italic' })
  expect(fontStyle(piece({}))).toEqual({ fontWeight: 400 })
})

test.each(['C00000', 'ff0000', '365F91', '000000'])('a colour that can be read on white is drawn: %s', (colour) => {
  expect(fontStyle(piece({ colour })).color).toBe(`#${colour}`)
})

test.each(['FFFFFF', 'FFC000', 'ffff00', 'D9D9D9', '92D050'])('a colour that is too pale is left to the page: %s', (colour) => {
  expect(fontStyle(piece({ colour })).color).toBeUndefined()
})

test.each(['red', '#C00000', 'C0000', 'C000000', 'C00000;', 'url(x)', 'C00000\n', '', 'var(--x)'])(
  'anything but six hex digits is not a colour: %j', (colour) => {
    expect(fontStyle(piece({ colour })).color).toBeUndefined()
  })
