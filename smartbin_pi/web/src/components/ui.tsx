import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Loader2, type LucideIcon } from 'lucide-react'

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(' ')
}

export function Card({ children, className, flush, as: As = 'section' }: { children: ReactNode; className?: string; flush?: boolean; as?: 'section' | 'div' | 'article' }) {
  return <As className={cx('rounded-2xl border border-line bg-surface', flush ? 'overflow-hidden' : 'p-5 sm:p-6', className)}>{children}</As>
}

export function PageTitle({ title, kicker, children }: { title: string; kicker?: string; children?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4 sm:mb-8">
      <div>
        {kicker && <p className="mb-1 text-sm font-medium text-muted">{kicker}</p>}
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-balance sm:text-4xl">{title}</h1>
      </div>
      {children}
    </header>
  )
}

export function CardTitle({ children, icon: Icon, right }: { children: ReactNode; icon?: LucideIcon; right?: ReactNode }) {
  return (
    <div className="mb-4 flex items-center justify-between gap-3">
      <h2 className="flex items-center gap-2 text-sm font-semibold text-muted">
        {Icon && <Icon aria-hidden size={16} />}
        {children}
      </h2>
      {right}
    </div>
  )
}

type Tone = 'neutral' | 'good' | 'warn' | 'bad'
const TONE: Record<Tone, string> = {
  neutral: 'bg-sunken text-muted',
  good: 'bg-moss-soft text-moss',
  warn: 'bg-warn-soft text-warn',
  bad: 'bg-bad-soft text-bad',
}

export function Badge({ tone = 'neutral', children, dot }: { tone?: Tone; children: ReactNode; dot?: boolean }) {
  return (
    <span className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium', TONE[tone])}>
      {dot && <span aria-hidden className="size-1.5 rounded-full bg-current" />}
      {children}
    </span>
  )
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'ghost' | 'danger' | 'outline'
  loading?: boolean
  icon?: LucideIcon
}

export function Button({ variant = 'outline', loading, icon: Icon, children, className, disabled, ...rest }: BtnProps) {
  const v = {
    primary: 'bg-moss text-moss-ink hover:opacity-90',
    outline: 'border border-line bg-surface hover:bg-sunken',
    ghost: 'hover:bg-sunken',
    danger: 'bg-bad text-white hover:opacity-90 dark:text-bg',
  }[variant]
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        'inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-xl px-4 text-sm font-medium transition-[background-color,opacity] duration-150 disabled:cursor-not-allowed disabled:opacity-50',
        v,
        className,
      )}
    >
      {loading ? <Loader2 aria-hidden size={16} className="animate-spin" /> : Icon && <Icon aria-hidden size={16} />}
      {children}
    </button>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx('animate-pulse rounded-lg bg-sunken', className)} />
}

export function Empty({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
      <Icon aria-hidden size={28} className="text-muted" />
      <p className="font-medium">{title}</p>
      {children && <p className="max-w-sm text-sm text-muted">{children}</p>}
    </div>
  )
}

export function Segmented<T extends string>({ value, onChange, options, label }: {
  value: T
  onChange: (v: T) => void
  options: { value: T; label: string }[]
  label: string
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl bg-sunken p-1">
      {options.map((o) => (
        <button
          key={o.value}
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cx(
            'min-h-9 cursor-pointer rounded-lg px-3 text-sm font-medium transition-colors duration-150',
            value === o.value ? 'bg-surface shadow-sm' : 'text-muted hover:text-ink',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

/** Hộp xác nhận cho thao tác có thể làm thay đổi máy. */
export function Confirm({ open, title, children, confirmLabel, danger, onConfirm, onClose }: {
  open: boolean
  title: string
  children: ReactNode
  confirmLabel: string
  danger?: boolean
  onConfirm: () => void
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      className="m-auto w-[min(92vw,28rem)] rounded-2xl border border-line bg-surface p-6 text-ink backdrop:bg-black/40"
    >
      <h2 className="font-serif text-xl font-semibold">{title}</h2>
      <div className="mt-2 text-sm text-muted">{children}</div>
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>
          Huỷ
        </Button>
        <Button
          variant={danger ? 'danger' : 'primary'}
          onClick={() => {
            onConfirm()
            onClose()
          }}
        >
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  )
}

export function Field({ label, hint, children, htmlFor }: { label: string; hint?: string; children: ReactNode; htmlFor: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  )
}

export const inputCls =
  'min-h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm tabular outline-none transition-colors focus:border-moss'
