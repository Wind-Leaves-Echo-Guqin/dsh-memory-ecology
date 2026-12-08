/** gui-v2.3 全局 UI 状态仓库（对齐 v1 core.js 的 S 状态 + toast/抽屉/浮层语义），
 * 在 v2.2 基础上加 iOS 外壳状态：主屏/前台应用、启动动画原点、最近使用（多任务）、锁屏。
 * 用 useSyncExternalStore 的极简实现——不引第三方状态库（v2 红线：零新依赖）。 */
import { useSyncExternalStore, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { crossfadeViewUpdate } from './motion'
import { applyWallpaper, getWallpaper, type WallpaperId } from './palette'
import { OBSERVATORY_VERSION } from './version'

export type ViewId =
  | 'dashboard' | 'memories' | 'experiences' | 'starmap' | 'lineage'
  | 'candidates' | 'timeline' | 'health' | 'actions' | 'settings'
  // v3.2.0 新增（dsh 根口径；与上面九个旧根视图**并存，不混算**）
  | 'gates' | 'circles' | 'inject' | 'packs' | 'manage' | 'cost' | 'firstaid'
  // 多生态圈（副圈详情：简单页面式，逐圈看详细信息）
  | 'bubbles'
  // v3.5.0 新增：四个账面升格一级视图（宿主内嵌账面与「本页分区」抽屉入口保留，
  // 两处共用同一账面组件与同一取数通道，口径不分支）
  | 'slo' | 'activation' | 'audit' | 'tiers'
  // v3.5.0 引擎观测面（2026-12-04 用户裁决：附件管线允许进阉割版；M9 观测面
  // 已于 2026-12-07 整面摘除。未获允许的引擎面全站无入口、
  // 无图标、无文案——禁词表见 B5 契约测试）
  | 'attachments'

export const VIEW_TITLE: Record<ViewId, string> = {
  dashboard: '驾驶舱', memories: '记忆库', experiences: '经验笔记本', starmap: '技能星图',
  lineage: '血缘谱系', candidates: '候选孵化台', timeline: '时间线', health: '体检评测',
  actions: '动作日志', settings: '设置',
  gates: '四门实况', circles: '圈的视角', inject: '注入观测', packs: '记忆包',
  manage: '圈管理', cost: '成本面板', firstaid: '急救箱',
  bubbles: '副圈详情',
  slo: 'SLO 面板', activation: 'Activation 账面', audit: '审计链', tiers: 'Token 三层',
  attachments: '附件管线',
}

export type Focus =
  | { kind: 'detail'; slug: string }
  | { kind: 'exp'; id: string }
  | { kind: 'panel'; anchor: string } // 宿主视图内的子账面锚点（data-panel 值）
  | null

/** 宿主视图内的子账面注册表（SLO 面板 / 审计链 / token 三层 / activation 账面）。
 *
 * v3.5.0 起四个账面**升格为一级应用**（`app` = 升格后的独立视图，主屏「v3.5.0 新增」
 * 组里有图标 + 标签；用户裁决 2026-12-04）；宿主里的内嵌分区原样保留，这里登记的是
 * 「宿主 → 分区 → 升格应用」的对应关系，单源：
 *   anchor = 面板的 data-panel 值（⋯菜单「本页分区」滚动锚点，契约测试 B 节钉）；
 *   app    = 独立应用（⋯菜单「独立应用」入口、Spotlight 命令都从这里取）。 */
export const APP_PANELS: Partial<Record<ViewId, Array<{ anchor: string; name: string; ico: string; app: ViewId }>>> = {
  gates: [{ anchor: 'slo', name: 'SLO 面板', ico: 'slo', app: 'slo' }],
  timeline: [{ anchor: 'audit-chain', name: '审计链', ico: 'chain', app: 'audit' }],
  inject: [{ anchor: 'activation', name: 'Activation 账面', ico: 'zap', app: 'activation' }],
  cost: [{ anchor: 'token-tiers', name: 'Token 三层', ico: 'tiers', app: 'tiers' }],
}

export type ExportRow = { k: string; v: string }
export type DrawerState = { title: string; sub?: string; node: ReactNode } | null
/** cc=控制中心 · nc=通知中心 · spot=Spotlight 搜索 · switcher=多任务 · kbd=快捷键表 */
export type Overlay = '' | 'cc' | 'nc' | 'spot' | 'switcher' | 'kbd'
export type AnimLevel = 'low' | 'medium' | 'full'
export const ANIM_ZH: Record<AnimLevel, string> = { low: '轻度', medium: '中度', full: '满载' }
export type Rect = { x: number; y: number; w: number; h: number }

/** iOS 式确认弹窗（居中 + 取消/确认双按钮）。同一时刻只保留一个，旧弹窗按取消结算。 */
export type ConfirmState = {
  title: string
  message: string
  okLabel: string
  cancelLabel: string
  resolve: (ok: boolean) => void
} | null

export type UiState = {
  view: ViewId
  home: boolean // true = 主屏幕在前台（应用已退到后台）
  launch: Rect | null // 应用图标位置：启动/返回主屏的缩放动画原点
  recents: ViewId[] // 最近使用（多任务卡片），新的在前
  locked: boolean
  focus: Focus
  drawer: DrawerState
  toast: { msg: string; ok: boolean; key: number } | null
  overlay: Overlay
  guideStep: number // -1 = 关闭
  cruise: null | 'rotate' | 'big'
  animLevel: AnimLevel
  wallpaper: WallpaperId // 墙纸选中态单源：控制中心圆点与设置卡片都订阅它
  confirm: ConfirmState
  fontStep: number
  patrol: number // >0 表示巡检灯亮的轮次
  bellCount: number
  exportRows: ExportRow[]
  refreshTick: number // 手动刷新/轮询触发视图重取的信号
}

const FONT_SIZES = [13, 14, 15, 16.5]

const readLS = (k: string, dflt: string) => {
  try { return localStorage.getItem(k) ?? dflt } catch { return dflt }
}
const writeLS = (k: string, v: string) => {
  try { localStorage.setItem(k, v) } catch { /* 隐私模式 */ }
}

const hashView = (): ViewId | null => {
  const h = location.hash.replace(/^#\/?/, '')
  return h && h in VIEW_TITLE ? (h as ViewId) : null
}

const bootView = hashView()

let state: UiState = {
  view: bootView ?? 'dashboard',
  home: bootView === null,
  launch: null,
  recents: bootView ? [bootView] : [],
  locked: readLS('eco_v23_lock_boot', '1') === '1',
  focus: null,
  drawer: null,
  toast: null,
  overlay: '',
  guideStep: -1,
  cruise: null,
  // 默认档 = 轻度（用户 2026-12-06 裁定：速度严格线由默认档负责；轻度无开窗
  // 动画、即时开）。无存储或值非法才落默认；已有 localStorage 显式档位的用户
  // 原样尊重。开机只应用不写回（见 main.tsx：不把「没选过」变成「选过 low」）。
  // 控制中心/设置/Spotlight 切 medium/full 要过确认闸（其过渡打磨登记 v3.5.1 攻关债）。
  animLevel: (['low', 'medium', 'full'].includes(readLS('eco_v23_anim', 'low')) ? readLS('eco_v23_anim', 'low') : 'low') as AnimLevel,
  wallpaper: getWallpaper(),
  confirm: null,
  fontStep: Math.min(3, Math.max(0, Number(readLS('eco_v23_font_step', '1')) || 1)),
  patrol: 0,
  bellCount: 0,
  exportRows: [],
  refreshTick: 0,
}

const listeners = new Set<() => void>()
const emit = () => { for (const l of listeners) l() }
const set = (patch: Partial<UiState>) => { state = { ...state, ...patch }; emit() }

export const useUi = (): UiState => useSyncExternalStore(
  (cb) => { listeners.add(cb); return () => listeners.delete(cb) },
  () => state,
)

const pushRecent = (v: ViewId) => [v, ...state.recents.filter(x => x !== v)].slice(0, 12)

export const ui = {
  /** 打开应用（origin = 被点的图标位置，用于 iOS 缩放启动动画；无 origin = 经
   * 标签栏/Spotlight/快捷键启动，动画原点交给 appRect() 回退） */
  navigate(view: ViewId, focus: Focus = null, origin: Rect | null = null) {
    // pushState 不触发 hashchange：状态更新只走一次，避免 hashchange 再起一跳。
    // 交叉淡化用非阻塞 DOM 快照（见 motion.crossfadeViewUpdate）：VT 快照层实测
    // 会接住 elementFromPoint，快速连点会被吞，不满足「不阻塞输入」。
    try { history.pushState(null, '', location.pathname + location.search + '#/' + view) } catch { /* ignore */ }
    crossfadeViewUpdate(() => flushSync(() => {
      set({ view, focus, home: false, launch: origin, recents: pushRecent(view), drawer: null })
    }))
  },
  /** 回到主屏幕（应用缩回图标） */
  goHome() {
    try { history.replaceState(null, '', location.pathname + location.search) } catch { /* */ }
    flushSync(() => {
      set({ home: true, drawer: null, overlay: state.overlay === 'switcher' ? '' : state.overlay })
    })
  },
  /** hash 回退/前进时同步（App 里挂 hashchange） */
  syncFromHash() {
    const v = hashView()
    if (v === null) { if (!state.home) flushSync(() => set({ home: true })); return }
    if (v !== state.view || state.home) crossfadeViewUpdate(() => flushSync(() => {
      set({ view: v, home: false, focus: null, recents: pushRecent(v) })
    }))
  },
  closeRecent(v: ViewId) {
    const recents = state.recents.filter(x => x !== v)
    set(v === state.view && !state.home ? { recents, home: true } : { recents })
  },
  unlock() { set({ locked: false }) },
  lock() { set({ locked: true, overlay: '', drawer: null }) },
  setLockOnBoot(on: boolean) { writeLS('eco_v23_lock_boot', on ? '1' : '0') },
  lockOnBoot: () => readLS('eco_v23_lock_boot', '1') === '1',
  openDrawer(drawer: NonNullable<DrawerState>) { set({ drawer }) },
  closeDrawer() { set({ drawer: null }) },
  toast(msg: string, ok = true) {
    set({ toast: { msg, ok, key: Date.now() } })
  },
  clearToast() { set({ toast: null }) },
  setOverlay(overlay: Overlay) { set({ overlay: state.overlay === overlay ? '' : overlay }) },
  closeOverlays() { set({ overlay: '' }) },
  setGuideStep(guideStep: number) {
    set({ guideStep })
  },
  /** 结束引导（跳过或完成都算）——已读标记按**版本**记：存的是已读的版本号。 */
  finishGuide() {
    writeLS('eco_v23_guide_done', OBSERVATORY_VERSION)
    set({ guideStep: -1 })
  },
  /** 「新功能介绍」是否已读。v3.5.0 起清单改写为「v3.5.0 新增」——老用户存的是旧标记
   * '1'，≠ 当前版本号，升版后自然重弹一次（新增能力必须显影，用户裁决 2026-12-04）。 */
  guideDone: () => readLS('eco_v23_guide_done', '') === OBSERVATORY_VERSION,
  setCruise(cruise: UiState['cruise']) { set({ cruise }) },
  /** 应用动效档。persist=false 只用于开机首帧：没显式选过的用户不落存储，
   * 之后若默认档位再变，仍按「未选过」处理。 */
  setAnimLevel(animLevel: AnimLevel, opts: { persist?: boolean } = {}) {
    if (opts.persist !== false) writeLS('eco_v23_anim', animLevel)
    document.documentElement.dataset.anim = animLevel
    set({ animLevel })
  },
  /** 用户主动切档：中度/满载先过 iOS 式确认（已知卡顿，文案如实），确认才生效；
   * 轻度即时生效。取消/关闭不动当前档。设置页、控制中心、Spotlight 三处统一走这里。 */
  async requestAnimLevel(animLevel: AnimLevel) {
    if (animLevel === state.animLevel) return
    if (animLevel === 'low') { ui.setAnimLevel('low'); return }
    const ok = await ui.requestConfirm({
      title: `开启「${ANIM_ZH[animLevel]}」动效？`,
      message: '该档位动画较重，可能明显卡顿（已知问题，v3.5.1 攻关）。仍要开启？',
      ok: '仍要开启',
      cancel: '取消',
    })
    if (ok) ui.setAnimLevel(animLevel)
  },
  /** 墙纸选中态单源：落存储 + 换 DOM 主题 + 广播（控制中心圆点 / 设置卡片订阅）。 */
  setWallpaper(wallpaper: WallpaperId) {
    applyWallpaper(wallpaper)
    set({ wallpaper })
  },
  /** 打开确认弹窗；返回 Promise<boolean>（确认=true / 取消=false）。 */
  requestConfirm(spec: { title: string; message: string; ok?: string; cancel?: string }): Promise<boolean> {
    state.confirm?.resolve(false)
    return new Promise(resolve => {
      set({
        confirm: {
          title: spec.title,
          message: spec.message,
          okLabel: spec.ok ?? '确定',
          cancelLabel: spec.cancel ?? '取消',
          resolve,
        },
      })
    })
  },
  resolveConfirm(ok: boolean) {
    const confirm = state.confirm
    if (!confirm) return
    set({ confirm: null })
    confirm.resolve(ok)
  },
  setFontStep(fontStep: number) {
    const step = Math.min(3, Math.max(0, fontStep))
    writeLS('eco_v23_font_step', String(step))
    document.body.style.fontSize = FONT_SIZES[step] + 'px'
    set({ fontStep: step })
  },
  applyFont() { document.body.style.fontSize = FONT_SIZES[state.fontStep] + 'px' },
  pingPatrol() { set({ patrol: state.patrol + 1 }) },
  setBellCount(bellCount: number) { if (bellCount !== state.bellCount) set({ bellCount }) },
  setExportRows(exportRows: ExportRow[]) { set({ exportRows }) },
  bumpRefresh() { set({ refreshTick: state.refreshTick + 1 }) },
  get: () => state,
}

/** 复制（三级兜底：clipboard → execCommand → 手动全选弹层，保证一定复制得到）。 */
export async function copyText(text: string, okMsg = '已复制到剪贴板'): Promise<void> {
  const done = () => ui.toast(okMsg, true)
  const manual = () => {
    ui.openDrawer({
      title: '请手动复制',
      sub: '窗口剪贴板不可用——文本已全选，按 Ctrl+C 复制',
      node: (
        <textarea className="manual-copy" readOnly onFocus={e => e.target.select()} autoFocus
          value={text} onChange={() => { /* readOnly */ }} />
      ),
    })
  }
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      done()
      return
    }
  } catch { /* 走兜底 */ }
  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.cssText = 'position:fixed;left:-999px;top:0'
    document.body.appendChild(ta)
    ta.focus(); ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    if (ok) { done(); return }
  } catch { /* 走兜底 */ }
  manual()
}

/** 当前视图数据导出（JSON 下载 / MD、文本走剪贴板）——对齐 v1 exportView。 */
export function exportView(format: 'json' | 'md' | 'text', view: ViewId): void {
  const rows = ui.get().exportRows
  if (!rows.length) { ui.toast('当前应用暂无可导出的数据', false); return }
  const stamp = new Date().toLocaleString('sv-SE').slice(0, 16).replace(/[ :]/g, '-')
  const name = VIEW_TITLE[view]
  if (format === 'json') {
    const payload = { view, view_name: name, exported: new Date().toISOString(), data: rows }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `eco-${view}-${stamp}.json`
    document.body.appendChild(a); a.click(); document.body.removeChild(a)
    setTimeout(() => URL.revokeObjectURL(a.href), 4000)
    ui.toast('已导出 JSON 文件', true)
    return
  }
  if (format === 'md') {
    let mdText = `# 记忆生态 · ${name}\n\n导出时间：${new Date().toLocaleString()}\n\n`
    mdText += '| 字段 | 值 |\n|---|---|\n' + rows.map(r => `| ${r.k} | ${String(r.v).replace(/\|/g, '\\|')} |`).join('\n')
    void copyText(mdText, '已复制 Markdown')
    return
  }
  const text = `记忆生态 · ${name}（${new Date().toLocaleString()}）\n` + rows.map(r => `${r.k}：${r.v}`).join('\n')
  void copyText(text, '已复制纯文本')
}
