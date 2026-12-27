import { useRef, useState } from 'react'
import { enterCode, type ApiError } from '../api/client'

/** The field for the access code, and sending what is in it. The code is only ever in the field itself. */
export function useAccessCode(onEntered: () => void) {
  const field = useRef<HTMLInputElement>(null)
  const [problem, setProblem] = useState('')

  /** Whether the code was right. When it was not, the field says why. */
  async function send(): Promise<boolean> {
    if (!field.current?.reportValidity()) return false // the browser says that it is empty
    setProblem('')
    try {
      await enterCode(field.current.value)
    } catch (error) {
      setProblem((error as ApiError).message)
      return false
    }
    onEntered()
    return true
  }
  return { field, problem, send }
}
