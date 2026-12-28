import { cn } from 'cn'
import type { ComponentProps } from 'react'

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return (
    <input
      className={cn(
        'h-11 w-full min-w-0 rounded-lg border border-edge bg-white px-3 text-base text-ink placeholder:text-ink-soft',
        className,
      )}
      {...props}
    />
  )
}
