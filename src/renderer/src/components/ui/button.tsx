// shadcn/ui style: variants with cva, merged class names, owned by the project.
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '../../lib/cn'

const variants = cva(
  'inline-flex items-center justify-center gap-1.5 rounded border px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-40',
  {
    variants: {
      variant: {
        default: 'border-line bg-raised text-fg enabled:hover:border-muted',
        // A disabled primary button must not keep the accent color.
        primary:
          'border-accent bg-accent text-accent-fg enabled:hover:brightness-110 disabled:border-line disabled:bg-raised disabled:text-fg',
        danger: 'border-down/60 bg-raised text-down enabled:hover:border-down',
        ghost: 'border-transparent text-fg enabled:hover:bg-raised'
      }
    },
    defaultVariants: { variant: 'default' }
  }
)

type Props = ComponentProps<'button'> & VariantProps<typeof variants>

export const Button = ({ className, variant, type = 'button', ...props }: Props) => (
  <button type={type} className={cn(variants({ variant }), className)} {...props} />
)
