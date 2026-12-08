/** 外观与墙纸（iOS「显示与亮度」+「墙纸」两项设置）：
 * html[data-appearance] = light | dark（auto 时跟随系统 prefers-color-scheme）；
 * html[data-wallpaper] = 墙纸 id（纯 CSS 渐变光斑，离线可用）。
 * 存储键 eco_v23_* 与 v1 / v2 / v2.1 / v2.2 互不串味。
 *
 * 2026-12-05 精磨：
 *  - 默认 auto（跟随系统），手动选择才持久化覆盖；
 *  - 切换走 ≤250ms 非阻塞交叉过渡（颜色过渡 / 壁纸克隆淡出；VT 快照层实测会挡输入，不用），
 *    无白闪/黑闪/瞬跳/中段干等，不阻塞输入；
 *  - 缩略图颜色来自 CSS token（--wp-thumb-<id>），本文件不再写死色值。 */
import {
  crossfadeThemeUpdate, fadeOutWallpaperGhost, isInstant, snapshotWallpaper,
} from './motion'

export type Appearance = 'auto' | 'light' | 'dark'
export type WallpaperId = 'aurora' | 'dawn' | 'ocean' | 'dusk' | 'graphite'

export type WallpaperDef = { id: WallpaperId; name: string; preview: string }

/** preview 是 CSS 变量引用：深浅两版缩略图由 index.css 的壁纸 token 决定，
 * 这里只登记「哪张壁纸」，不复制色值。 */
export const WALLPAPERS: WallpaperDef[] = [
  { id: 'aurora', name: '极光', preview: 'var(--wp-thumb-aurora)' },
  { id: 'dawn', name: '晨曦', preview: 'var(--wp-thumb-dawn)' },
  { id: 'ocean', name: '深海', preview: 'var(--wp-thumb-ocean)' },
  { id: 'dusk', name: '暮光', preview: 'var(--wp-thumb-dusk)' },
  { id: 'graphite', name: '石墨', preview: 'var(--wp-thumb-graphite)' },
]

const K_APP = 'eco_v23_appearance'
const K_WP = 'eco_v23_wallpaper'

const read = (k: string): string => {
  try { return localStorage.getItem(k) ?? '' } catch { return '' }
}
const write = (k: string, v: string): void => {
  try { localStorage.setItem(k, v) } catch { /* 隐私模式 → 仅当前会话生效 */ }
}

const mq = typeof window !== 'undefined' ? window.matchMedia('(prefers-color-scheme: dark)') : null

export function getAppearance(): Appearance {
  const v = read(K_APP)
  return (v === 'light' || v === 'dark' || v === 'auto') ? v : 'auto'
}
export function getWallpaper(): WallpaperId {
  const v = read(K_WP)
  return (WALLPAPERS.some(w => w.id === v) ? v : 'aurora') as WallpaperId
}

/** 实际生效的明暗（auto 解析后） */
export function resolvedAppearance(a: Appearance = getAppearance()): 'light' | 'dark' {
  if (a === 'auto') return mq?.matches ? 'dark' : 'light'
  return a
}

function applyToken(attr: 'appearance' | 'wallpaper', value: string): void {
  const root = document.documentElement
  root.dataset[attr] = value
  if (attr === 'appearance') root.style.colorScheme = value
}

/** 切换深浅色：非阻塞颜色交叉淡化（VT 快照层实测会接住输入，不采用）。
 * animate=false 用于开机首帧（不播过渡，避免先闪再淡）。 */
export function applyAppearance(a: Appearance, opts: { animate?: boolean } = {}): void {
  write(K_APP, a)
  const next = resolvedAppearance(a)
  const root = document.documentElement
  if (root.dataset.appearance === next) return
  const update = () => applyToken('appearance', next)
  if (opts.animate === false || isInstant()) { update(); return }
  crossfadeThemeUpdate(update)
}

/** 切换墙纸：克隆旧壁纸层淡出（不同渐变之间不瞬跳，不阻塞输入）。 */
export function applyWallpaper(id: WallpaperId, opts: { animate?: boolean } = {}): void {
  write(K_WP, id)
  const root = document.documentElement
  if (root.dataset.wallpaper === id) return
  const update = () => applyToken('wallpaper', id)
  if (opts.animate === false || isInstant()) { update(); return }
  const ghost = snapshotWallpaper()
  update()
  fadeOutWallpaperGhost(ghost)
}

export function initTheme(): void {
  applyAppearance(getAppearance(), { animate: false })
  applyWallpaper(getWallpaper(), { animate: false })
  mq?.addEventListener('change', () => { if (getAppearance() === 'auto') applyAppearance('auto') })
}
