import { useEffect, useRef, type ReactNode } from 'react'

/** Something went wrong. It takes the focus, so that nobody misses it. */
export function Message({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => box.current?.focus(), [])
  return (
    <div ref={box} role="alert" tabIndex={-1} className="max-w-[520px] rounded-md bg-stop-pale px-4 py-3 text-base">
      {children}
    </div>
  )
}
