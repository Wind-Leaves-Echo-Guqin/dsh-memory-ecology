import { useEffect, useLayoutEffect, useRef, useState, type ComponentType, type ReactNode } from 'react'
import { invalidate } from '../lib/api'
import { Ico } from '../lib/icons'
import { copyDiagnostic } from '../lib/sys'
import { motionEase, motionMs, prefersReducedMotion } from '../lib/motion'
import { exportView, ui, useUi, APP_PANELS, VIEW_TITLE, type ViewId } from '../lib/ui'
import { APP, AppGlyph, DOCK, Glass, appRect } from './kit'
import { useBadges } from './HomeScreen'

/** 22 个视图全部按需加载（R8 拆包；v3.5.0 起 = 18 基础 + 4 升格账面 + 1 引擎观测面，
 * Dashboard 唯一静态）：视图静态 import 会把 three.js 和所有图表
 * 拖进首屏单一 chunk（实测 1009KB）。Dashboard 仍是首屏默认视图，保持静态引入
 * 以免打开应用时多一跳白屏；其余视图点开才拉。
 * 约定：**任何视图都不要再被外壳静态 import 回来**，否则拆包失效（chunk 合并）。 */
import Dashboard from '../views/Dashboard'

/** 懒视图装载（**无 Suspense** 版，第 2 轮实测 2026-12-03）：React.lazy+Suspense 的
 * 首轮「挂起→重试」要付两轮提交，每轮都背着玻璃壳的 backdrop-filter 布局/光栅——
 * 实测冷开 300-400ms 里 286ms 主线程纯空转、JS 总共 ~30ms（0ms 模块缓存、0.1ms
 * 调度原语、零网络），双提交才是元凶。这里改为 effect 里 load()（boot 预热后命中
 * 模块表 ≈0ms）+ setState 挂载，**单次提交**；装载间隙仍显示 ViewLoading 占位。
 * chunk 拆分口径不变：每个视图仍是一个独立动态 import（契约测试 A2 同口径钉住）。 */
const LOAD: Partial<Record<ViewId, () => Promise<{ default: ComponentType }>>> = {
  memories: () => import('../views/Memories'),
  experiences: () => import('../views/Experiences'),
  starmap: () => import('../views/Nebula'),
  lineage: () => import('../views/Lineage'),
  candidates: () => import('../views/Candidates'),
  timeline: () => import('../views/Timeline'),
  health: () => import('../views/Health'),
  actions: () => import('../views/ActionsView'),
  settings: () => import('../views/Settings'),
  gates: () => import('../views/Gates'),
  circles: () => import('../views/Circles'),
  bubbles: () => import('../views/CircleDetail'),
  inject: () => import('../views/Inject'),
  packs: () => import('../views/Packs'),
  manage: () => import('../views/Manage'),
  cost: () => import('../views/Cost'),
  firstaid: () => import('../views/Firstaid'),
  // v3.5.0 新增：账面升格一级视图（薄壳 = 取数 + 账面组件，与宿主共用 chunk 依赖）
  slo: () => import('../views/SloView'),
  attachments: () => import('../views/Attachments'),
  activation: () => import('../views/ActivationView'),
  audit: () => import('../views/AuditView'),
  tiers: () => import('../views/TiersView'),
}

/** 预热（R8 拆包的补全，第 2 轮实测）：把视图 chunk 的 fetch/parse/eval 挪到开机
 * 窗口（锁屏/解锁期间），并把全部视图的取数通道先走一遍——预热 = 替用户把第一
 * 次慢请求先付掉，此后打开任何视图都命中内存缓存（cached() 自带并发去重与 SWR）。
 * 数据分两波：快通道（小端点）即时、慢通道（账本/候选/水位/技能）+600ms——一次性
 * 9 连发会互相抢盘（collector 走磁盘），错峰更稳。
 * three 三视图（技能星图 / 血缘 / 时间线星系）的 chunk 背着 552KB 的 three：
 * R8 铁律 = **首屏入口/预载不带 three**（A4 钉住，不变）——开机 +600ms 后台 import
 * （锁屏阅读期，无逐帧动画可被打断）；悬停意图预取保留（更早开始拉）。 */
const WARMUP_VIEWS: ViewId[] = ['memories', 'experiences', 'candidates', 'health', 'actions',
  'settings', 'gates', 'circles', 'bubbles', 'inject', 'packs', 'manage', 'cost', 'firstaid',
  'slo', 'activation', 'audit', 'tiers',
  // v3.5.0 引擎观测面（2026-12-04 裁决：附件管线允许进阉割版）
  'attachments']
const PRELOAD_3D: Partial<Record<ViewId, () => Promise<unknown>>> = {
  starmap: LOAD.starmap, lineage: LOAD.lineage, timeline: LOAD.timeline,
}

/** chunk + 数据预热编排（**定时器触发**，不用 rAF——rAF 在遮挡窗口/headless 里
 * 帧不产就不回调，预热会整个饿死不跑，实测教训 2026-12-03）。import 自带模块级去重。
 *
 * 2026-12-05 第 2 轮精磨（评审 A：移动端 18 视图首开 p95=114ms）：预热不能再
 * 用「120ms 一次性 18 个 import + 12 个 fetch」的突发波——它恰好压在用户第一次
 * 点图标上，主线程被占 ~100ms。改为**逐条队列**：小 chunk 一条 80ms、数据一条
 * 120ms、3D 大块 500ms；首条从 1200ms 起，把开机窗口让给用户的第一屏。 */
function useWarmup(): void {
  useEffect(() => {
    let alive = true
    const timers: number[] = []
    const later = (fn: () => void, ms: number) => {
      timers.push(window.setTimeout(() => { if (alive) fn() }, ms))
    }
    // 数据预热（2026-12-06 评审口径：点击 →「视图内容 + 无加载 + **本次点击触发的
    // /api/* 全部落定**」——点开才取数会把服务端首击成本算进用户等待。这里只把各视图
    // 首开的数据端点提前进 SWR 缓存：**只写缓存、不触 store、不碰 UI**。两慢读端点
    // （circles/detail ~240ms、firstaid ~220ms）最先前置，其余分两波错峰。
    later(() => { void import('../lib/api_v3_2_0').then(m => m.fetchCoreFirstaid()).catch(() => { /* 点开时再取 */ }) }, 500)
    later(() => { void import('../lib/api_v3_2_0').then(m => m.fetchCircleDetail('global')).catch(() => { /* 点开时再取 */ }) }, 550)
    const warm = (delay: number, fns: Array<() => unknown>) => later(() => {
      for (const f of fns) Promise.resolve().then(f).catch(() => { /* 点开时再取 */ })
    }, delay)
    void import('../lib/api').then(m => {
      warm(700, [m.fetchMeta, m.fetchOverview, m.fetchL1, m.fetchL2, m.fetchAux, m.fetchSkills, m.fetchLineage])
    }).catch(() => { /* 同上 */ })
    void import('../lib/api_v3_2_0').then(m => {
      warm(700, [m.fetchCoreMeta, m.fetchCoreStats, m.fetchGates, m.fetchCircles, m.fetchCirclesStats, m.fetchInject, m.fetchPacks, m.fetchCost])
    }).catch(() => { /* 同上 */ })
    void import('../lib/api').then(m => {
      warm(1100, [m.fetchExperiences, m.fetchCandidates, m.fetchLogs, m.fetchHealth, m.fetchActionLog, m.fetchCron, m.fetchAttachments])
    }).catch(() => { /* 同上 */ })
    // 多任务/巡航浮层最小，200ms 就热身（评审 B：多任务内容可见 382ms 的元凶是懒 chunk）
    later(() => { void import('../components/Switcher').catch(() => { /* 点开时再取 */ }) }, 200)
    // 视图 chunk：900ms 起，一条 40ms。2026-12-06 评审口径把「点开时拉 chunk」也算进
    // 点击等待（本地几 KB，但仍是点击链上的一跳）——提前拉完，点开即命中模块表；
    // 首屏首帧（<900ms）不受扰。数据预热见上（只写 SWR 缓存，不触 store）。
    const views = [...WARMUP_VIEWS]
    let vi = 0
    const stepView = () => {
      const id = views[vi++]
      if (id) void LOAD[id]?.().catch(() => { /* 预热失败静默，点开时再取 */ })
      if (vi < views.length) later(stepView, 100)
    }
    later(stepView, 900)
    // 3D 大块不再预热：three 552KB 的 parse 是 100-350ms 长任务，放在任何时刻都会
    // 打断用户正在做的视图；改为 3D 视图自己延迟 1200ms 懒加载（Nebula/Lineage/Timeline），
    // 悬停图标仍可提前热身（onOver）。
    const onOver = (e: PointerEvent) => {
      const el = (e.target as HTMLElement).closest?.<HTMLElement>('[data-app-icon]')
      if (el?.dataset.appIcon) void PRELOAD_3D[el.dataset.appIcon as ViewId]?.().catch(() => { /* 同上 */ })
    }
    document.addEventListener('pointerover', onOver)
    return () => {
      alive = false
      for (const t of timers) window.clearTimeout(t)
      document.removeEventListener('pointerover', onOver)
    }
  }, [])
}

function ViewRouter({ view }: { view: ViewId }) {
  switch (view) {
    case 'memories': return <LazyView id="memories" />
    case 'experiences': return <LazyView id="experiences" />
    case 'starmap': return <LazyView id="starmap" />
    case 'lineage': return <LazyView id="lineage" />
    case 'candidates': return <LazyView id="candidates" />
    case 'timeline': return <LazyView id="timeline" />
    case 'health': return <LazyView id="health" />
    case 'actions': return <LazyView id="actions" />
    case 'gates': return <LazyView id="gates" />
    case 'circles': return <LazyView id="circles" />
    case 'bubbles': return <LazyView id="bubbles" />
    case 'inject': return <LazyView id="inject" />
    case 'packs': return <LazyView id="packs" />
    case 'manage': return <LazyView id="manage" />
    case 'cost': return <LazyView id="cost" />
    case 'firstaid': return <LazyView id="firstaid" />
    case 'slo': return <LazyView id="slo" />
    case 'activation': return <LazyView id="activation" />
    case 'audit': return <LazyView id="audit" />
    case 'tiers': return <LazyView id="tiers" />
    case 'attachments': return <LazyView id="attachments" />
    case 'settings': return <LazyView id="settings" />
    default: return <Dashboard />
  }
}

/** 懒视图装载位：load()（模块表命中 ≈0ms，boot 预热后永远命中）→ setState 挂载。
 * 装载间隙显示 ViewLoading 占位；卸载即丢弃（回主屏），下次进入重走 load（仍 ≈0ms）。
 *
 * 模块缓存（2026-12-05 评审口径复测）：预热过的视图第二次打开时，若仍走
 * 「effect → import().then → setState」，要白付一次提交 + 一个 rAF 的空转
 * （点击 → 视图内容可见多 ~16-40ms）。把已解析模块记在模块级表里，命中时
 * 首提交直接渲染视图本体，装载间隙只在真冷启动（首开、预热未到）出现。 */
const LOADED: Partial<Record<ViewId, ComponentType>> = {}
function LazyView({ id }: { id: ViewId }) {
  const load = LOAD[id]!
  // 记住模块属于哪个视图：热切换时 LazyView 实例被复用、id 变了但 state 还是旧视图——
  // 首帧宁可显示占位，也不能把上一视图的组件渲染到新 id 下（错视图一帧都不许有）。
  const [st, setSt] = useState<{ id: ViewId; Comp: ComponentType } | null>(() => {
    const c = LOADED[id]
    return c ? { id, Comp: c } : null
  })
  useEffect(() => {
    let alive = true
    const cachedComp = LOADED[id]
    setSt(cachedComp ? { id, Comp: cachedComp } : null)
    if (!cachedComp) load().then(m => { LOADED[id] = m.default; if (alive) setSt({ id, Comp: m.default }) })
    return () => { alive = false }
  }, [load, id])
  return st && st.id === id ? <st.Comp /> : <ViewLoading />
}

/** 懒加载视图的占位：保持与视图同级布局，避免切视图时外壳跳动 */
function ViewLoading() {
  return (
    <div className="view-loading" role="status" aria-live="polite">
      <span className="view-loading-dot" aria-hidden="true" />
      正在加载…
    </div>
  )
}

/** 图标矩形 → 全屏窗口的 transform 起止帧（只动 transform/opacity，合成器动画）。
 * 旧实现用 clip-path 逐帧裁剪全屏玻璃，数据面板挂载/卸载时会触发整层重栅格，
 * 实测 close 首帧 172ms；换成居中缩放后不再重算裁剪形状。 */
function zoomFrom(r: DOMRect | { x: number; y: number; w: number; h: number } | null): { transform: string; opacity: number } {
  const W = window.innerWidth, H = window.innerHeight
  if (!r) return { transform: 'scale(0.62)', opacity: 0.4 }
  const x = 'left' in r ? r.left : r.x, y = 'top' in r ? r.top : r.y
  const w = 'width' in r ? r.width : r.w, h = 'height' in r ? r.height : r.h
  const sx = Math.max(0.06, w / W), sy = Math.max(0.06, h / H)
  const dx = x + w / 2 - W / 2, dy = y + h / 2 - H / 2
  return { transform: `translate(${dx}px, ${dy}px) scale(${sx}, ${sy})`, opacity: 0.32 }
}

/** 前台应用宿主：负责「从图标放大启动 / 缩回图标」的生命周期 */
export function AppHost() {
  const s = useUi()
  useWarmup()
  const [gen, setGen] = useState(0)
  const [mounted, setMounted] = useState(!s.home)
  const [closing, setClosing] = useState(false)
  useEffect(() => {
    if (!s.home) {
      // 缩回途中又被打开：换一个新窗口重新走启动动画，避免停在半缩回的裁剪帧
      if (closing) setGen(g => g + 1)
      setMounted(true); setClosing(false)
    } else if (mounted) setClosing(true)
  }, [s.home]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!mounted) return null
  return <AppWindow key={gen} closing={closing} onClosed={() => {
    // 缩回动画收尾时已被重新打开（home=false）：这次收尾作废。此刻 [s.home] 副作用
    // 排着 gen+1 换新窗口；若照常卸载，React 先冲刷副作用再应用本批更新，会把刚挂上
    // 的新窗口一并卸掉——留下「主屏在背后、无窗口」的卡死态（图标点了没反应）。
    // 2026-12-05 竞态探针实证：时间线 3D 长任务压住副作用冲刷时，Esc 后 750ms 点
    // 图标重开 6 遍中 3 遍卡死。
    if (!ui.get().home) return
    setMounted(false); setClosing(false)
  }} />
}

type Menu = '' | 'share' | 'more'

function AppWindow({ closing, onClosed }: { closing: boolean; onClosed: () => void }) {
  const s = useUi()
  const winRef = useRef<HTMLDivElement>(null)
  const splashRef = useRef<HTMLDivElement>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const lastTop = useRef(0)
  const openedAt = useRef(0)
  const [scrolled, setScrolled] = useState(false)
  const [tabMin, setTabMin] = useState(false)
  const [menu, setMenu] = useState<Menu>('')
  const [openView, setOpenView] = useState<ViewId>(s.view)
  const low = s.animLevel === 'low'

  // 启动动画：从图标位置 clip-path 展开（≤ --dur-slow，240ms）。
  // 内容已就绪（预热命中/首屏 Dashboard）时**不显示启动画面、不人为等待**；
  // 只有真冷 chunk 才用启动画面盖住装载间隙，且直接开始淡出，不做 35% 停留。
  useLayoutEffect(() => {
    openedAt.current = performance.now()
    const el = winRef.current, sp = splashRef.current
    if (!el) return
    if (low || prefersReducedMotion()) { if (sp) sp.style.opacity = '0'; return }
    // 2026-12-06 R1 ⑦：开窗动画从 --dur-base（200ms）收到 --dur-state（150ms）
    // ——冷开 React 挂载/调度延迟叠加 200ms 后墙钟 318–449ms 破 300ms 线；
    // 150ms + 两个平稳帧给调度留 120ms 余量（设计仍 ≥ --dur-fast，观感不变）。
    const dur = motionMs('--dur-state', 150)
    const ease = motionEase('--ease-standard', 'cubic-bezier(.2,0,0,1)')
    const ready = s.view === 'dashboard' || !!LOADED[s.view]
    if (ready && sp) sp.style.opacity = '0'
    // 原点优先用真正被点击的图标（Dock 启动从 Dock 图标放大），回退到主屏网格图标
    const from = zoomFrom(s.launch ?? appRect(s.view))
    el.classList.add('win-morphing')
    el.animate([{ transform: from.transform, opacity: from.opacity }, { transform: 'none', opacity: 1 }], { duration: dur, easing: ease, fill: 'backwards' })
    el.querySelector('.appwin-content')?.animate([{ transform: 'scale(.94)' }, { transform: 'none' }], { duration: dur, easing: ease })
    window.setTimeout(() => el.classList.remove('win-morphing'), dur + 20)
    if (!ready && sp) sp.animate([{ opacity: 1 }, { opacity: 0 }], { duration: Math.min(motionMs('--dur-fast', 120), dur), easing: motionEase('--ease-out', 'ease-out'), fill: 'forwards' })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // 返回主屏：缩回当前应用图标（≤ --dur-base，200ms）。
  // 状态切换由定时器驱动，**不被 animation.onfinish 阻塞**——页面被遮挡/合成器
  // 停摆时动画可能永不 finish，窗口会卡在前台（2026-12-05 实测教训）。
  useEffect(() => {
    if (!closing) return
    const el = winRef.current, sp = splashRef.current
    if (!el || low || prefersReducedMotion()) { if (el) el.style.display = 'none'; onClosed(); return }
    const dur = motionMs('--dur-state', 150)
    const ease = motionEase('--ease-standard', 'cubic-bezier(.2,0,0,1)')
    const to = zoomFrom(appRect(s.view))
    if (sp) sp.style.opacity = '0'
    el.classList.add('win-morphing')
    const anims = [
      el.querySelector('.appwin-content')?.animate([{ transform: 'none' }, { transform: 'scale(.96)' }], { duration: dur, easing: ease, fill: 'forwards' }),
      el.animate([{ transform: 'none', opacity: 1 }, { transform: to.transform, opacity: to.opacity }], { duration: dur, easing: ease, fill: 'forwards' }),
    ]
    // 状态切换早于/独立于动画完成：先让下一帧有机会绘制，再切；动画继续作为
    // 视觉收尾（窗口已卸载则一起丢弃）。
    const t = window.setTimeout(() => { el.style.display = 'none'; onClosed() }, dur)
    return () => { window.clearTimeout(t); for (const x of anims) x?.cancel() }
  }, [closing]) // eslint-disable-line react-hooks/exhaustive-deps

  // 切换应用（标签栏 / Spotlight）：回顶、恢复标签栏
  useEffect(() => {
    if (s.view === openView) return
    setOpenView(s.view)
    openedAt.current = performance.now()
    scrollRef.current?.scrollTo({ top: 0 })
    setScrolled(false); setTabMin(false)
  }, [s.view, openView])

  useEffect(() => {
    if (!menu) return
    const onDown = (e: MouseEvent) => { if (!(e.target as HTMLElement).closest('.ctx-menu, .nav-group')) setMenu('') }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [menu])

  const onScroll = () => {
    // 首开数据面板挂载时内容高度变化可能触发一次程序化 scrollTop；不要让它
    // 把 navbar 推进「滚动标题」态（会多出 200ms opacity/transform 收尾）。
    if (performance.now() - openedAt.current < 600) return
    const t = scrollRef.current?.scrollTop ?? 0
    setScrolled(t > 46)
    if (t > lastTop.current + 6 && t > 80) setTabMin(true)
    else if (t < lastTop.current - 6 || t < 40) setTabMin(false)
    lastTop.current = t
  }

  const refresh = () => { invalidate(); ui.bumpRefresh(); ui.toast('已重新读取快照', true) }
  const app = APP[s.view]
  const sheetBehind = !!s.drawer || s.guideStep >= 0

  return (
    <div ref={winRef} className={'appwin' + (sheetBehind ? ' sheet-behind' : '') + (closing ? ' closing' : '')} data-app={s.view}>
      <div className="appwin-content">
        <div className="appwin-scroll" ref={scrollRef} onScroll={onScroll}>
          <main className="view" key={s.view}>
            <ViewRouter view={s.view} />
          </main>
        </div>
        <div className="appwin-scrim" aria-hidden="true" />
        <div className="scroll-edge top" aria-hidden="true" />
        <div className="scroll-edge bottom" aria-hidden="true" />
        <nav className="navbar">
          <Glass as="button" interactive className="nav-btn circle" title="返回主屏幕（Esc）" onClick={() => ui.goHome()}>
            <Ico name="back" size={17} />
          </Glass>
          <div className={'nav-title' + (scrolled ? ' show' : '')}>{VIEW_TITLE[s.view]}</div>
          <Glass className="nav-group">
            <button title="重新读取快照（r）" onClick={refresh}><Ico name="refresh" size={16} /></button>
            <button title="导出当前应用数据" className={menu === 'share' ? 'on' : ''} onClick={() => setMenu(m => (m === 'share' ? '' : 'share'))}><Ico name="share" size={16} /></button>
            <button title="更多" className={menu === 'more' ? 'on' : ''} onClick={() => setMenu(m => (m === 'more' ? '' : 'more'))}><Ico name="more" size={16} /></button>
          </Glass>
          {menu === 'share' && (
            <CtxMenu onPick={() => setMenu('')} items={[
              { label: '导出 JSON 文件', ico: 'share', run: () => exportView('json', s.view) },
              { label: '拷贝为 Markdown', ico: 'copy', run: () => exportView('md', s.view) },
              { label: '拷贝为纯文本', ico: 'text', run: () => exportView('text', s.view) },
            ]} />
          )}
          {menu === 'more' && <MoreMenu onPick={() => setMenu('')} />}
        </nav>
        <TabBar min={tabMin} />
        <HomeIndicator />
      </div>
      <div ref={splashRef} className="appwin-splash" style={{ background: app.bg }} aria-hidden="true">
        <AppGlyph app={app} size={96} />
      </div>
    </div>
  )
}

type CtxItem = { label: string; ico: string; run: () => void; danger?: boolean; sep?: boolean }

export function CtxMenu({ items, onPick }: { items: CtxItem[]; onPick: () => void }) {
  return (
    <Glass className="ctx-menu">
      {items.map(it => (
        <button key={it.label} className={'ctx-item' + (it.danger ? ' danger' : '') + (it.sep ? ' sep' : '')}
          onClick={() => { onPick(); it.run() }}>
          <span>{it.label}</span><Ico name={it.ico} size={15} />
        </button>
      ))}
    </Glass>
  )
}

function MoreMenu({ onPick }: { onPick: () => void }) {
  const s = useUi()
  const panels = APP_PANELS[s.view] ?? []
  return (
    <CtxMenu onPick={onPick} items={[
      { label: '多任务', ico: 'grid', run: () => ui.setOverlay('switcher') },
      { label: '巡航 · 轮播应用', ico: 'play', run: () => ui.setCruise('rotate') },
      { label: '待机 · StandBy 大屏', ico: 'standby', run: () => ui.setCruise('big') },
      // 本页账面分区：四门 SLO / 审计链 / token 三层 / activation 账面自 v3.5.0 起升格为
      // 一级应用（主屏「v3.5.0 新增」组，p.app）。宿主内的分区与这条「本页分区」滚动
      // 入口原样保留（用户令：原抽屉入口保留）；下一条「独立应用」从宿主直达升格应用。
      ...panels.flatMap(p => [
        {
          label: '本页分区 · ' + p.name, ico: APP[s.view].ico, // 带当前应用图标 = 本应用里的分区
          run: () => ui.navigate(s.view, { kind: 'panel', anchor: p.anchor }),
        },
        {
          label: '独立应用 · ' + VIEW_TITLE[p.app], ico: p.ico, // 带升格应用自己的图标
          run: () => ui.navigate(p.app),
        },
      ]),
      { label: '拷贝诊断信息', ico: 'diag', run: () => void copyDiagnostic(s.bellCount), sep: !!panels.length },
      { label: '快捷键', ico: 'kbd', run: () => ui.setOverlay('kbd') },
      { label: '新功能介绍', ico: 'help', run: () => ui.setGuideStep(0) },
      { label: '在 v0.3 观测舱打开', ico: 'external', run: () => window.open('http://127.0.0.1:8788/static/index.html', '_blank'), sep: true },
    ]} />
  )
}

/** iOS 26 悬浮液态玻璃标签栏：Dock 应用常驻 + 当前非常驻应用临时追加；下滑时收缩为单个胶囊 */
function TabBar({ min }: { min: boolean }) {
  const s = useUi()
  const badges = useBadges()
  const tabs: ViewId[] = DOCK.includes(s.view) ? DOCK : [...DOCK, s.view]
  const idx = tabs.indexOf(s.view)
  return (
    <div className={'tabbar-wrap' + (min ? ' min' : '')}>
      <Glass className="tabbar" style={{ ['--n' as string]: tabs.length, ['--i' as string]: idx }}>
        <span className="tab-lens" aria-hidden="true" />
        {tabs.map(id => (
          <button key={id} className={'tab' + (id === s.view ? ' on' : '')}
            // 按下即预取目标视图 chunk（R1 ⑦：切标签冷 chunk import 的 50–80ms
            // 长任务曾压在过渡窗内；pointerdown 比 click 早一个按压间隔）。
            onPointerDown={() => { if (id !== s.view) void LOAD[id]?.().catch(() => { /* 点开时再取 */ }) }}
            onClick={() => ui.navigate(id)} title={APP[id].hint}>
            <span className="tab-ico"><Ico name={APP[id].ico} size={21} />{badges[id] ? <i className="tab-badge">{badges[id]}</i> : null}</span>
            <span className="tab-label">{APP[id].name}</span>
          </button>
        ))}
      </Glass>
      <Glass as="button" interactive className="tab-search" title="搜索（/）" onClick={() => ui.setOverlay('spot')}>
        <Ico name="search" size={19} />
      </Glass>
    </div>
  )
}

/** Home 指示条：单击 / 上滑 = 回主屏；双击 = 多任务 */
export function HomeIndicator({ onHome }: { onHome?: () => void }): ReactNode {
  const start = useRef<number | null>(null)
  const [lift, setLift] = useState(0)
  const home = onHome ?? (() => ui.goHome())
  return (
    <div className="home-ind" title="单击 / 上滑：回到主屏幕 · 双击：多任务"
      style={{ transform: `translateX(-50%) translateY(${-lift}px)` }}
      onPointerDown={e => { start.current = e.clientY; (e.target as HTMLElement).setPointerCapture(e.pointerId) }}
      onPointerMove={e => { if (start.current != null) setLift(Math.max(0, Math.min(80, start.current - e.clientY))) }}
      onPointerUp={e => {
        const d = start.current == null ? 0 : start.current - e.clientY
        start.current = null; setLift(0)
        if (d > 50 || Math.abs(d) < 4) home()
      }}
      onDoubleClick={() => ui.setOverlay('switcher')}>
      <i />
    </div>
  )
}
