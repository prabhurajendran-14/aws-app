import { cn } from 'cn'
import type { ComponentProps } from 'react'

export function Select({ className, ...props }: ComponentProps<'select'>) {
  return (
    <select
      className={cn('h-11 w-full min-w-0 cursor-pointer rounded-lg border border-edge bg-white px-2.5 text-base text-ink', className)}
      {...props}
    />
  )
}
