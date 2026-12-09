import { useState } from 'react'
import { Monitor, Moon, Sun } from 'lucide-react'
import { getTheme, setTheme, type Theme } from '../lib/theme'
import { cx } from './ui'

const THEMES = [
  { value: 'light', label: 'Sáng', icon: Sun },
  { value: 'dark', label: 'Tối', icon: Moon },
  { value: 'system', label: 'Theo máy', icon: Monitor },
] as const

/** Nút chọn giao diện sáng / tối / theo máy, chỉ có biểu tượng (tên hiện khi rê chuột và cho trình đọc màn hình). */
export function ThemeToggle() {
  const [theme, set] = useState<Theme>(getTheme)
  return (
    <div role="radiogroup" aria-label="Giao diện" className="inline-flex rounded-xl bg-sunken p-1">
      {THEMES.map((t) => (
        <button
          key={t.value}
          type="button"
          role="radio"
          aria-checked={theme === t.value}
          aria-label={t.label}
          title={t.label}
          onClick={() => { set(t.value); setTheme(t.value) }}
          className={cx('grid size-9 cursor-pointer place-items-center rounded-lg transition-colors duration-150', theme === t.value ? 'bg-surface text-moss shadow-sm' : 'text-muted hover:text-ink')}
        >
          <t.icon aria-hidden size={16} />
        </button>
      ))}
    </div>
  )
}
