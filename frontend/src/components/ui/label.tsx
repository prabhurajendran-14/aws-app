import { cn } from 'cn'
import { Label as LabelPrimitive } from 'radix-ui'
import type { ComponentProps } from 'react'

export function Label({ className, ...props }: ComponentProps<typeof LabelPrimitive.Root>) {
  return <LabelPrimitive.Root className={cn('text-[15px] font-semibold', className)} {...props} />
}
