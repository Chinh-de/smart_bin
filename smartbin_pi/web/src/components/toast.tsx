import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'
import { CheckCircle2, XCircle } from 'lucide-react'
import { cx } from './ui'

type Toast = { id: number; ok: boolean; text: string }
const Ctx = createContext<(ok: boolean, text: string) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([])
  const push = useCallback((ok: boolean, text: string) => {
    const id = Date.now() + Math.random()
    setItems((x) => [...x.slice(-2), { id, ok, text }])
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), ok ? 3500 : 7000)
  }, [])
  return (
    <Ctx.Provider value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-center gap-2 px-4 lg:bottom-6">
        {items.map((t) => (
          <div
            key={t.id}
            role={t.ok ? 'status' : 'alert'}
            className={cx(
              'pointer-events-auto flex max-w-md items-start gap-2 rounded-xl border px-4 py-3 text-sm shadow-lg',
              t.ok ? 'border-line bg-surface' : 'border-bad/30 bg-bad-soft text-bad',
            )}
          >
            {t.ok ? <CheckCircle2 aria-hidden size={18} className="mt-0.5 shrink-0 text-moss" /> : <XCircle aria-hidden size={18} className="mt-0.5 shrink-0" />}
            <span>{t.text}</span>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  )
}

export const useToast = () => useContext(Ctx)
