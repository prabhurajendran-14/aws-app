import { useRef, useState } from 'react'
import { enterCode, type ApiError } from '../api/client'

export const ENTER_CODE = 'Enter the access code.'

/** The field for the access code, and sending what is in it. The code is only ever in the field itself. */
export function useAccessCode(onEntered: () => void) {
  const field = useRef<HTMLInputElement>(null)
  const [problem, setProblem] = useState('')

  /** The field says this and takes the focus, also when it already said the same. */
  function say(words: string) {
    setProblem(words)
    if (words) field.current?.focus()
  }

  /** Whether the code was right. When it was not, the field says why. */
  async function send(): Promise<boolean> {
    const code = field.current?.value.trim()
    if (!code) {
      say(ENTER_CODE)
      return false
    }
    setProblem('')
    try {
      await enterCode(code)
    } catch (error) {
      say((error as ApiError).message)
      return false
    }
    onEntered()
    return true
  }
  return { field, problem, send }
}
