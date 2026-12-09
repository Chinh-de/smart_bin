import { useId, type HTMLAttributes, type ReactNode } from 'react'
import { Apple, CupSoda, Cylinder, Newspaper, Package, Recycle, Shirt, Trash2, Wine, type LucideIcon } from 'lucide-react'
import { classVi } from '../lib/format'
import { cx } from './ui'

/** Biểu tượng cho từng loại rác của model. Lớp lạ dùng biểu tượng tái chế. */
const CLASS_ICON: Record<string, LucideIcon> = {
  paper: Newspaper,
  cardboard: Package,
  plastic: CupSoda,
  metal: Cylinder,
  biological: Apple,
  glass: Wine,
  trash: Trash2,
  clothes: Shirt,
}
export const classIcon = (c: string): LucideIcon => CLASS_ICON[c] ?? Recycle

/** Mỗi thùng một màu theo thứ tự (dùng màu biểu đồ của app nên tự đổi theo chế độ sáng/tối). */
export const binAccent = (id: number) => `var(--color-chart-${((Math.max(id, 1) - 1) % 4) + 1})`

/** Nhãn loại rác: biểu tượng + tên tiếng Việt. */
export function ClassTag({ cls, className }: { cls: string; className?: string }) {
  const Icon = classIcon(cls)
  return (
    <span className={cx('inline-flex items-center gap-1.5', className)}>
      <Icon aria-hidden size={16} className="shrink-0" />
      {classVi(cls)}
    </span>
  )
}

type Level = 'ok' | 'warn' | 'full' | null | undefined

/** Hình thùng rác: nắp, thân có gân, mức rác dâng lên có sóng nhẹ. Chưa lắp cảm biến thì vẽ nét đứt và dấu "_". */
export function BinIllustration({
  pct,
  level,
  installed = true,
  accent,
  className,
}: {
  pct: number | null | undefined
  level?: Level
  installed?: boolean
  accent: string
  className?: string
}) {
  const id = useId()
  const known = installed && pct != null
  const v = known ? Math.max(0, Math.min(100, pct!)) : 0
  const fillColor = level === 'full' ? 'var(--color-bad)' : level === 'warn' ? 'var(--color-warn)' : 'var(--color-moss)'
  const top = 116 - (82 * v) / 100
  const body = 'M18 36 H82 L76 112 Q75.5 117 70 117 H30 Q24.5 117 24 112 Z'
  return (
    <svg
      viewBox="0 0 100 124"
      role="img"
      aria-label={known ? `Thùng rác đầy ${Math.round(v)}%` : installed ? 'Thùng rác, chưa có số đo' : 'Thùng rác chưa lắp cảm biến'}
      className={cx('shrink-0', className)}
    >
      <defs>
        <clipPath id={`${id}-body`}>
          <path d={body} />
        </clipPath>
      </defs>
      {/* nắp: hé mở khi thùng đã lắp, đóng khi chưa lắp */}
      <g style={{ transformOrigin: '18px 30px', transform: installed ? 'rotate(-9deg)' : 'none', transition: 'transform 300ms' }}>
        <rect x="12" y="24" width="76" height="9" rx="4.5" fill={installed ? accent : 'none'} stroke={installed ? 'none' : accent} strokeWidth="2" strokeDasharray={installed ? undefined : '4 3'} />
        <rect x="40" y="17" width="20" height="8" rx="4" fill="none" stroke={accent} strokeWidth="3" />
      </g>
      <path d={body} fill="var(--color-sunken)" stroke={accent} strokeWidth="3" strokeLinejoin="round" strokeDasharray={installed ? undefined : '5 4'} />
      {installed && (
        <g clipPath={`url(#${id}-body)`}>
          <g style={{ transform: `translateY(${top}px)`, transition: 'transform 700ms ease-out' }}>
            <path
              className="bin-wave"
              fill={fillColor}
              opacity="0.9"
              d="M-40 0 q10 -5 20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 V130 H-40 Z"
            />
          </g>
        </g>
      )}
      {/* gân thùng */}
      <g stroke={accent} strokeWidth="2" strokeLinecap="round" opacity="0.45">
        <path d="M38 46 L39.5 106" />
        <path d="M50 46 V106" />
        <path d="M62 46 L60.5 106" />
      </g>
      {/* vạch ngưỡng sắp đầy: 80% */}
      {installed && <path d="M20 50.4 H80" stroke="var(--color-ink)" strokeOpacity="0.3" strokeWidth="1.2" strokeDasharray="3 3" />}
      {!installed && (
        <text x="50" y="92" textAnchor="middle" fontSize="40" fontWeight="600" fill="var(--color-muted)">
          _
        </text>
      )}
    </svg>
  )
}

const TAPER = 'polygon(0 0, 100% 0, 95% 100%, 5% 100%)'
const mix = (c: string, p: number) => `color-mix(in srgb, ${c} ${p}%, transparent)`

/** Khung hình thùng rác bao quanh nội dung: quai + nắp ở trên, thân thon dần xuống đáy, mức rác dâng bên trong thân.
    pct = null: không vẽ mức rác. installed = false: màu nhạt, không có mức. */
export function BinShell({
  accent,
  pct,
  level,
  installed = true,
  active = false,
  children,
  className,
  ...rest
}: {
  accent: string
  pct?: number | null
  level?: Level
  installed?: boolean
  active?: boolean
  children: ReactNode
} & Omit<HTMLAttributes<HTMLDivElement>, 'children'>) {
  const v = installed && pct != null ? Math.max(0, Math.min(100, pct)) : null
  const fillColor = level === 'full' ? 'var(--color-bad)' : level === 'warn' ? 'var(--color-warn)' : 'var(--color-moss)'
  const edge = installed ? accent : 'var(--color-line)'
  return (
    <div
      {...rest}
      className={cx('relative flex h-full flex-col pt-5 transition-[filter] duration-200', className)}
      style={{ filter: active ? `drop-shadow(0 0 10px ${accent})` : undefined }}
    >
      {/* quai nắp */}
      <div aria-hidden className="absolute left-1/2 top-0 h-4 w-20 -translate-x-1/2 rounded-t-xl border-[3px] border-b-0" style={{ borderColor: edge }} />
      {/* nắp: hé mở khi đã lắp */}
      <div
        aria-hidden
        className="absolute -inset-x-1 top-3 z-10 h-4 rounded-full transition-transform duration-300"
        style={{ background: edge, transform: installed ? 'rotate(-1.5deg)' : 'none', transformOrigin: 'left center' }}
      />
      {/* thân: lớp ngoài là viền, lớp trong là nền */}
      <div className="relative mt-2 flex flex-1 flex-col" style={{ clipPath: TAPER, background: edge, padding: 3, borderRadius: '0 0 22px 22px' }}>
        <div className="relative flex flex-1 flex-col overflow-hidden bg-surface" style={{ clipPath: TAPER, borderRadius: '0 0 20px 20px' }}>
          {/* gân thùng */}
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0"
            style={{ backgroundImage: `repeating-linear-gradient(90deg, transparent 0 calc(25% - 1px), ${mix(edge, 18)} calc(25% - 1px) 25%)` }}
          />
          {/* mức rác */}
          {v !== null && (
            <div
              aria-hidden
              className="pointer-events-none absolute inset-x-0 bottom-0 transition-[height] duration-700 ease-out"
              style={{ height: `${v}%`, background: mix(fillColor, 26) }}
            >
              <svg viewBox="0 0 80 8" preserveAspectRatio="none" className="bin-wave-x absolute -top-2 left-0 h-2 w-[200%]" fill={mix(fillColor, 26)}>
                <path d="M0 4 q10 -4 20 0 t20 0 t20 0 t20 0 V8 H0 Z" />
              </svg>
            </div>
          )}
          <div className="relative flex flex-1 flex-col px-5 pb-6 pt-4">{children}</div>
        </div>
      </div>
    </div>
  )
}
