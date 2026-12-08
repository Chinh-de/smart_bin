// Giao diện sáng / tối / theo hệ thống, lưu trên trình duyệt.
export type Theme = 'light' | 'dark' | 'system'

export function getTheme(): Theme {
  return (localStorage.getItem('theme') as Theme) || 'system'
}

export function applyTheme(t: Theme = getTheme()) {
  const dark = t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark)
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#141a15' : '#f6f3ec')
}

export function setTheme(t: Theme) {
  localStorage.setItem('theme', t)
  applyTheme(t)
}
