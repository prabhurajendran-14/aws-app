import { cn } from 'cn'
import type { ComponentProps } from 'react'

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return (
    <input
      className={cn(
        'h-12 w-full min-w-0 rounded-md border border-edge bg-white px-3.5 text-base text-ink placeholder:text-ink-soft',
        className,
      )}
      {...props}
    />
  )
}
