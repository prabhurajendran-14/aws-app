import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from 'cn'
import { Slot } from 'radix-ui'
import type { ComponentProps } from 'react'

// wrap-normal: long words of a document may break anywhere, but never those of a button inside it.
const buttonVariants = cva(
  'inline-flex cursor-pointer items-center justify-center gap-2 rounded-lg font-semibold wrap-normal disabled:cursor-not-allowed disabled:opacity-60',
  {
    variants: {
      variant: {
        default: 'bg-primary text-white hover:bg-primary-hover',
        light: 'bg-white text-primary-hover hover:bg-panel',
        // Not ready yet: it can be pressed, and then says what is missing.
        pale: 'border border-primary/40 bg-panel text-primary-hover hover:border-primary',
        quiet: 'text-primary underline underline-offset-4 hover:text-primary-hover',
        bar: 'text-white underline-offset-4 hover:underline', // on a dark bar
        remove: 'border border-stop/50 bg-white text-stop hover:bg-stop-pale',
        danger: 'bg-stop text-white hover:bg-stop-dark',
        outline: 'border border-edge bg-white text-ink hover:bg-panel-light',
      },
      size: {
        default: 'min-h-11 px-4 text-[15px]',
        lg: 'min-h-12 px-5 text-base',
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
