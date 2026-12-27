import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from 'cn'
import { Slot } from 'radix-ui'
import type { ComponentProps } from 'react'

const buttonVariants = cva(
  'inline-flex cursor-pointer items-center justify-center rounded-md font-semibold disabled:cursor-not-allowed disabled:opacity-60',
  {
    variants: {
      variant: {
        default: 'bg-primary text-white hover:bg-primary-hover',
        dark: 'bg-ink text-white hover:bg-ink-soft',
        light: 'bg-white text-primary-hover hover:bg-panel',
        danger: 'bg-flag text-white hover:bg-flag-dark',
        outline: 'border border-edge bg-white text-ink hover:bg-panel-light',
      },
      size: {
        default: 'min-h-12 px-4 text-base',
        lg: 'min-h-13 px-7 text-[17px]',
      },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)

type ButtonProps = ComponentProps<'button'> & VariantProps<typeof buttonVariants> & { asChild?: boolean }

/** With asChild the look goes to the element inside, for a link that looks like a button. */
export function Button({ className, variant, size, asChild = false, ...props }: ButtonProps) {
  const Component = asChild ? Slot.Root : 'button'
  return <Component className={cn(buttonVariants({ variant, size }), className)} {...props} />
}
