import { Dialog as Radix } from 'radix-ui'
import { useState, type ReactNode } from 'react'

type Props = {
  title: string
  busy?: boolean // something is being saved, so it cannot be closed now
  wide?: boolean
  onClose: () => void
  onClosed?: () => void // gives the focus a new place. Without it the button that opened this has it again
  children: ReactNode
}

/** A question or a short text above the page. Escape and a click beside it close it, like its own buttons. */
export function Dialog({ title, busy = false, wide = false, onClose, onClosed, children }: Props) {
  const [opener] = useState(() => document.activeElement)
  return (
    <Radix.Root open onOpenChange={(open) => { if (!open && !busy) onClose() }}>
      <Radix.Portal>
        <Radix.Overlay className="fixed inset-0 z-30 bg-night/60" />
        <Radix.Content
          aria-describedby={undefined}
          onEscapeKeyDown={(event) => event.stopPropagation()} // the next Escape is for the tour
          onCloseAutoFocus={(event) => {
            event.preventDefault()
            if (onClosed) onClosed()
            else if (opener instanceof HTMLElement) opener.focus()
          }}
          className={`card fixed top-1/2 left-1/2 z-30 flex max-h-[calc(100dvh-24px)] w-[calc(100vw-24px)] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto p-[clamp(16px,4vw,26px)] shadow-xl ${wide ? 'max-w-[680px]' : 'max-w-[510px]'}`}
        >
          <Radix.Title className="text-[22px]/tight font-bold tracking-tight wrap-anywhere">{title}</Radix.Title>
          {children}
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  )
}
