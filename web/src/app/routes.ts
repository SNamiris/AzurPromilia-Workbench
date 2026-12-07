import { AudioLines, ChartNoAxesColumnIncreasing, Orbit, SlidersHorizontal, Swords } from 'lucide-react'

export const PAGES = [
  { path: '/', name: '角色配装', icon: Swords },
  { path: '/kibo', name: '奇波配置', icon: Orbit },
  { path: '/global', name: '全局增益', icon: SlidersHorizontal },
  { path: '/rotation', name: '轴计算', icon: AudioLines },
  { path: '/compare', name: '伤害对比', icon: ChartNoAxesColumnIncreasing },
] as const

export type PagePath = typeof PAGES[number]['path']

export function currentPath(): PagePath {
  const pathname = window.location.pathname.replace(/\/$/, '')
  return PAGES.find(page => page.path === pathname)?.path ?? '/'
}
