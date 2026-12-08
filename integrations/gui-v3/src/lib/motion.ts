/** 动效唯一入口：时长只从 index.css 的 --dur-* 读，组件/JS 不写死毫秒数。
 *
 * 三条路径：
 *  1. CSS 过渡/动画：直接用 var(--dur-*)/var(--ease-*)（令牌单源）。
 *  2. Web Animations（开窗/关窗）：motionMs() 读同一 token，避免 JS 与 CSS 两套时长。
 *  3. 主题/视图切换：优先 View Transitions API（旧画面快照 ↔ 新画面交叉淡化，
 *     任何一帧不空白）；实际运行时用非阻塞 DOM 快照（.theme-ghost / .wallpaper-ghost）。
 *     prefers-reduced-motion 下跳过 VT，只保留颜色交叉淡化。
 */

type VTDocument = Document & {
  startViewTransition?: (cb: () => void) => { finished: Promise<void>; skipTransition?: () => void }
}

export function prefersReducedMotion(): boolean {
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches } catch { return false }
}

/** 读 CSS 时长 token → 毫秒。非法/缺失时用 fallback（只作兜底，不参与设计决策）。 */
export function motionMs(token: string, fallback: number): number {
  try {
    const raw = getComputedStyle(document.documentElement).getPropertyValue(token).trim()
    if (!raw) return fallback
    if (raw.endsWith('ms')) return Number.parseFloat(raw) || 0
    if (raw.endsWith('s')) return (Number.parseFloat(raw) || 0) * 1000
    return Number.parseFloat(raw) || 0
  } catch { return fallback }
}

/** 读 CSS 缓动 token；Web Animations API 需要字符串，仍取自同一 token。 */
export function motionEase(token: string, fallback: string): string {
  try {
    const raw = getComputedStyle(document.documentElement).getPropertyValue(token).trim()
    return raw || fallback
  } catch { return fallback }
}

export function isInstant(): boolean {
  return prefersReducedMotion() || document.documentElement.dataset.anim === 'low'
}

export function supportsViewTransition(): boolean {
  const doc = document as VTDocument
  return typeof doc.startViewTransition === 'function' && !prefersReducedMotion()
}

/** 在 View Transition 回调里执行更新。React 状态更新需由调用方 flushSync，
 * 否则 VT 拍到的是更新前的 DOM（ui.navigate 已这样处理）。
 *
 * 实测（2026-12-05，headless Edge + CDP 真点击）：Chromium 的 VT 快照层在过渡
 * 200ms 内会接住 elementFromPoint（命中 html），快速连点标签栏时第二击被吞——
 * 与「不阻塞输入」的验收冲突。因此导航/主题切换当前走下面的非阻塞降级路径；
 * 本函数保留给未来浏览器把快照层做成 pointer-events:none 后可再启用。 */
export function runViewTransition(update: () => void): void {
  if (!supportsViewTransition()) { update(); return }
  const doc = document as VTDocument
  try {
    const vt = doc.startViewTransition!(update)
    vt.finished?.catch(() => { /* 被下一次过渡跳过：正常竞态，不冒泡成页面异常 */ })
  } catch {
    update()
  }
}

/** 视图切换的非阻塞交叉淡化（VT 的降级路径）：
 * 更新前克隆旧 `.appwin-scroll`（纯 DOM 快照，不重跑 React/取数），更新后垫在
 * 新视图上方淡出。克隆层 pointer-events:none，输入从不被挡；旧层首帧不透明，
 * 新层已在底下可见——任何一帧目标区域都不空白。3D 画布克隆会丢帧缓冲，含 canvas
 * 的视图直接切换不克隆（新视图本身立即出画）。 */
export function crossfadeViewUpdate(update: () => void): void {
  if (isInstant()) { update(); return }
  const scroll = document.querySelector<HTMLElement>('.appwin-content > .appwin-scroll')
  const host = scroll?.parentElement
  if (!scroll || !host || scroll.querySelector('canvas')) { update(); return }
  document.querySelectorAll('.view-ghost').forEach(n => n.remove())
  const snap = scroll.cloneNode(true) as HTMLElement
  snap.querySelectorAll('[id]').forEach(el => el.removeAttribute('id'))
  snap.querySelectorAll('input, textarea, select').forEach(el => el.setAttribute('tabindex', '-1'))
  snap.classList.add('view-ghost')
  snap.style.pointerEvents = 'none'
  // 快照是静态帧：子树的动画/过渡全部冻结，避免克隆后重播把「过渡结束」拖长
  snap.querySelectorAll<HTMLElement>('*').forEach(el => { el.style.animation = 'none'; el.style.transition = 'none' })
  const keepTop = scroll.scrollTop
  update()
  snap.scrollTop = keepTop
  host.appendChild(snap)
  const ms = motionMs('--dur-base', 200)
  requestAnimationFrame(() => { snap.style.opacity = '0' })
  window.setTimeout(() => snap.remove(), ms + 60)
}

/** 主题切换的非阻塞全程交叉淡化（替代 `.theme-fading *` 的逐元素颜色过渡）。
 *
 * 评审 F 实测：逐元素颜色过渡会生成 643 条 color/background-color 动画，互切
 * 376–467ms、单帧 137ms。这里改为**一次 DOM 快照**：更新前克隆 #root（旧主题、
 * 冻结全部 token 与壁纸色），更新后旧快照整体 200ms 淡出。只有 1 条 opacity
 * 动画、1 个合成层；快照 pointer-events:none，输入不被挡。
 *
 * 为什么不直接用 View Transitions：其快照层实测会接住 elementFromPoint 200ms，
 * 快速连点会被吞（见 runViewTransition 注释）；DOM 快照层可显式 pointer-events:none。
 */
const THEME_TEXT_TOKENS = [
  '--label', '--label2', '--label3', '--text-primary', '--text-secondary', '--text-tertiary',
  '--accent-text', '--success-ink', '--warning-ink', '--danger-ink', '--info-ink', '--gold-ink',
  '--clock-a', '--clock-b', '--chart-label',
]
const WALL_TEXT_TOKENS = ['--label', '--label2', '--label3']
let themeTextTimer = 0
let themeEndTimer = 0

function clearThemeFreeze(): void {
  const root = document.documentElement
  for (const k of THEME_TEXT_TOKENS) root.style.removeProperty(k)
  for (const el of document.querySelectorAll<HTMLElement>('.home, .lock, .center-mask, .cruise-ctl')) {
    for (const k of WALL_TEXT_TOKENS) el.style.removeProperty(k)
  }
}

/** 主题切换：两段式非阻塞交叉淡化。
 *  0–120ms：表面/材质 token 用 @property 插值（背景、玻璃、卡片、墙纸）；
 *  文字墨色先冻结旧值（避免白字落浅底），80ms 时在已大半变暗/变亮的表面上切新值；
 *  文字色过渡同走 --dur-theme（.theme-anim 局部覆盖 --dur-color），约 200ms 收尾。
 *  2026-12-06 R1 ⑦ 实测：旧实现文字 150ms 放行 + 200ms 颜色过渡 = 端到端
 *  256–358ms 破 250ms 线；计时改为按 --dur-theme 120ms 派生（文字 80ms、
 *  收尾 210ms），墙钟在最慢窗仍 ≤250ms。无整树克隆、无逐元素 color 过渡、
 *  无全屏快照层，输入不被挡。评审 F 旧方案：643 条颜色动画、端到端 376-467ms、单帧 137ms。 */
export function crossfadeThemeUpdate(update: () => void): void {
  if (isInstant()) { update(); return }
  // 二次切主题：清掉上一轮的冻结/定时器，从当前实时值重新开始，
  // 最终状态以最后一次点击为准（不丢点击、不叠两层过渡）。
  // 第 4 轮：不再使用 View Transitions 做主题切换。Chromium 的 VT 快照层在
  // 过渡期间会让 elementFromPoint 命中 html（评审 F：+20ms 第二次 pointerdown
  // 被接住），且 40ms 只落 2–3 帧、亮度跳变 −73.7，观感是快切。改为下方的
  // 两段式 token 交叉：表面/材质/墙纸 token 由 @property 插值 --dur-theme
  // （120ms），文字墨色在 80ms 时切换；无整树克隆、无逐元素 color 过渡、
  // 无快照层，输入全程可点。
  window.clearTimeout(themeTextTimer)
  window.clearTimeout(themeEndTimer)
  clearThemeFreeze()
  const themeMs = motionMs('--dur-theme', 120)
  const textAt = Math.max(40, Math.round(themeMs * 2 / 3))   // 120 → 80ms
  const root = document.documentElement
  const cs = getComputedStyle(root)
  const rootText = new Map(THEME_TEXT_TOKENS.map(k => [k, cs.getPropertyValue(k).trim()]))
  const walls = [...document.querySelectorAll<HTMLElement>('.home, .lock, .center-mask, .cruise-ctl')]
  const wallText = walls.map(el => {
    const w = getComputedStyle(el)
    return { el, vals: new Map(WALL_TEXT_TOKENS.map(k => [k, w.getPropertyValue(k).trim()])) }
  })
  for (const [k, v] of rootText) if (v) root.style.setProperty(k, v)
  for (const { el, vals } of wallText) for (const [k, v] of vals) if (v) el.style.setProperty(k, v)
  root.classList.add('theme-anim')
  update()
  themeTextTimer = window.setTimeout(() => {
    for (const k of THEME_TEXT_TOKENS) root.style.removeProperty(k)
    for (const { el } of wallText) for (const k of WALL_TEXT_TOKENS) el.style.removeProperty(k)
  }, textAt)
  themeEndTimer = window.setTimeout(() => {
    root.classList.remove('theme-anim')
    // 收尾时 token 已到终值；用一帧 theme-snap 阻止元素级 background 过渡再起
    // 一段（移除 class 会让 --dur-color 回到 200ms）。
    root.classList.add('theme-snap')
    requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('theme-snap')))
  }, textAt + themeMs + 10)   // 文字放行 + 120ms 颜色过渡 + 10ms 余量 = 210ms
}

/** 壁纸降级交叉淡化：克隆旧壁纸层（冻结旧调色板变量）→ 应用新壁纸 → 克隆层淡出。
 * View Transitions 可用时整页交叉淡化已覆盖壁纸，不需要克隆。 */
export function snapshotWallpaper(): HTMLElement | null {
  document.querySelectorAll('.wallpaper-ghost').forEach(n => n.remove())
  const wp = document.querySelector<HTMLElement>('.wallpaper')
  if (!wp) return null
  const ghost = wp.cloneNode(true) as HTMLElement
  const cs = getComputedStyle(document.documentElement)
  for (const v of ['--wp0', '--wp1', '--wp2', '--wp3', '--wp4', '--wp-scrim-color']) {
    ghost.style.setProperty(v, cs.getPropertyValue(v).trim())
  }
  ghost.classList.add('wallpaper-ghost')
  ghost.setAttribute('aria-hidden', 'true')
  document.body.appendChild(ghost)
  return ghost
}

export function fadeOutWallpaperGhost(ghost: HTMLElement | null): void {
  if (!ghost) return
  const ms = motionMs('--dur-theme', 120)   // 墙纸与主题同口径 ≤250ms 墙钟
  // 直接强制样式落地后起淡出，不隔 rAF（评审 F：墙纸互切 end 265/275ms 的启动延迟）
  void ghost.offsetWidth
  ghost.style.opacity = '0'
  window.setTimeout(() => ghost.remove(), ms + 20)
}
