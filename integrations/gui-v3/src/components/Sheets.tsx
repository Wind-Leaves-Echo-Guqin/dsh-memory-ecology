import { useEffect, useRef, useState } from 'react'
import { Ico } from '../lib/icons'
import { ui, useUi } from '../lib/ui'
import { OBSERVATORY_VERSION_TAG } from '../lib/version'

/** iOS 底部卡片（sheet）：替代 v2.2 侧抽屉。拖动把手下滑可关闭；背后的应用会缩小退后。 */
export function Sheet() {
  const s = useUi()
  const [drag, setDrag] = useState(0)
  const start = useRef<number | null>(null)
  useEffect(() => { setDrag(0) }, [s.drawer])
  if (!s.drawer) return null
  const end = (y: number) => {
    const d = start.current == null ? 0 : y - start.current
    start.current = null
    if (d > 120) ui.closeDrawer()
    setDrag(0)
  }
  return (
    <>
      <div className="sheet-mask" onClick={() => ui.closeDrawer()} />
      <aside className={'sheet' + (drag ? ' dragging' : '')} style={drag ? { transform: `translateX(-50%) translateY(${drag}px)` } : undefined} role="dialog" aria-label={s.drawer.title}>
        <div className="sheet-grab"
          onPointerDown={e => { start.current = e.clientY; (e.target as HTMLElement).setPointerCapture(e.pointerId) }}
          onPointerMove={e => { if (start.current != null) setDrag(Math.max(0, e.clientY - start.current)) }}
          onPointerUp={e => end(e.clientY)}>
          <i />
        </div>
        <header className="sheet-head">
          <span className="sheet-head-l" />
          <div className="sheet-title">
            <b>{s.drawer.title}</b>
            {s.drawer.sub && <small>{s.drawer.sub}</small>}
          </div>
          <button className="sheet-done" onClick={() => ui.closeDrawer()} title="完成（Esc）">完成</button>
        </header>
        <div className="sheet-body drawer-body">{s.drawer.node}</div>
      </aside>
    </>
  )
}

/** iOS 式确认弹窗：居中面板 + 取消/确认双按钮；遮罩拦截底层输入。
 * 语义单源在 ui.requestConfirm（Promise<boolean>），这里只渲染并把按钮结果交回。
 * Enter=确认、Esc=取消；焦点在按钮上时交给按钮原生行为。 */
export function ConfirmDialog() {
  const s = useUi()
  const open = !!s.confirm
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); ui.resolveConfirm(false) }
      else if (e.key === 'Enter' && (e.target as HTMLElement | null)?.tagName !== 'BUTTON') { e.preventDefault(); ui.resolveConfirm(true) }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [open])
  const c = s.confirm
  if (!c) return null
  return (
    <>
      <div className="alert-mask" />
      <div className="ios-alert" role="alertdialog" aria-modal="true" aria-label={c.title}>
        <div className="ios-alert-body">
          <b>{c.title}</b>
          <p>{c.message}</p>
        </div>
        <div className="ios-alert-acts">
          <button className="ios-alert-btn" onClick={() => ui.resolveConfirm(false)}>{c.cancelLabel}</button>
          <button className="ios-alert-btn strong" onClick={() => ui.resolveConfirm(true)}>{c.okLabel}</button>
        </div>
      </div>
    </>
  )
}

/** 「vX.Y.Z 新增」清单（2026-12-04 用户裁决改写）：**只写已交付且可示人的内容**——
 * 四个升格为一级应用的账面、四门 SLO、版本身份。不写任何底牌能力，不写未公开数字
 * （旧版这里是 v3.2 的旧闻，用户手验：「v3.5.0 新增一个都没看见，像旧版套壳」）。
 * 2026-12-04 底牌边界裁决：只列入阉割版的能力——四个升格账面 + 附件管线（M9 观测面
 * 已于 2026-12-07 整面摘除，登记见 README/CHANGELOG）；
 * 未获允许的引擎面**不进阉割版**，本清单（及全站任何文案）不出现（禁词表见 B5）。 */
const FEATURES: Array<{ ico: string; color: string; title: string; body: string }> = [
  { ico: 'attach', color: 'var(--tint)', title: '附件管线 · 新应用', body: '跨模态附件只读观测：attachments/ 存储实文件 × attachment 专表对表；账本未接线时如实标注，不假造行。' },
  { ico: 'slo', color: 'var(--green)', title: 'SLO 面板 · 新应用', body: `四门 SLO 升格为一级应用：主屏「${OBSERVATORY_VERSION_TAG} 新增」组里点图标即开。四门实况里的原分区与 ⋯菜单「本页分区」入口保留。` },
  { ico: 'zap', color: 'var(--yellow)', title: 'Activation 账面 · 新应用', body: '注入有没有被用上：写入 → 使用 → 复用 → 沉没 的账面投影。过半激活从未被用即红；样本不足显示「不可算」，不填 0。' },
  { ico: 'tiers', color: 'var(--tint)', title: 'Token 三层 · 新应用', body: '总账 = 常驻 + 按需，同表分列下钻；常驻层超 KPI 必红。' },
  { ico: 'chain', color: 'var(--orange)', title: '审计链 · 新应用', body: '账本四表的追加链完整性：时间戳 / 动作 / 行数对账。读失败与整表归零也必红，绝不长得像空账。' },
  { ico: 'gates', color: 'var(--green)', title: '四门 SLO', body: '每道门一行：SLO 目标、账本实测、核心判定。从未运行 / 空转 / 只出不进 / 停摆，非 ok 即红——判据在核心，界面只画红。' },
  { ico: 'sparkle', color: 'var(--indigo)', title: '版本身份', body: `观测舱 v5 · ${OBSERVATORY_VERSION_TAG}：主屏、关于本机、锁屏与欢迎面同一版本号。/v3/ 是应用代号，不变。` },
]

/** 「新功能介绍」卡片（替代 v2.2 五步引导）：iOS 首次启动的 What's New 页面 */
export function WhatsNew() {
  const s = useUi()
  if (s.guideStep < 0) return null
  return (
    <>
      <div className="sheet-mask" onClick={() => ui.finishGuide()} />
      <aside className="sheet whatsnew" role="dialog" aria-label="新功能介绍">
        <div className="wn-inner">
          <h2>欢迎使用<br /><span>观测舱 v5 · {OBSERVATORY_VERSION_TAG}</span></h2>
          <div className="wn-cap"><Ico name="sparkle" size={12} /><span>{OBSERVATORY_VERSION_TAG} 新增</span><i aria-hidden="true" /></div>
          <ul className="wn-list">
            {FEATURES.map(f => (
              <li key={f.title}>
                <span className="wn-ico" style={{ color: f.color }}><Ico name={f.ico} size={30} /></span>
                <div><b>{f.title}</b><p>{f.body}</p></div>
              </li>
            ))}
          </ul>
          <p className="wn-note">本版为只读观测：数据来自观测舱服务（8788），写操作代理到 v0.3。</p>
          <button className="ios-btn-filled wn-go" onClick={() => ui.finishGuide()}>继续</button>
        </div>
      </aside>
    </>
  )
}

const KBD_REF: Array<[string, string]> = [
  ['g g / g o / g i / g p', '四门实况 / 圈的视角 / 注入观测 / 记忆包'],
  ['g k / g $ / g f', '圈管理 / 成本面板 / 急救箱'],
  ['g d / g m / g e', '驾驶舱 / 记忆库 / 经验笔记'],
  ['g s / g l / g c', '技能星图 / 血缘谱系 / 候选孵化'],
  ['g t / g h / g a', '时间线 / 体检 / 动作日志'],
  ['g ,', '设置'],
  ['/ 或 Ctrl+K', 'Spotlight 搜索（应用 · 操作 · 三模式检索）'],
  ['Ctrl+↑', '多任务（最近使用的应用）'],
  ['r', '重新读取快照（刷新当前应用）'],
  ['?', '本参考表'],
  ['Ctrl+Shift+F', '巡航（轮播应用）'],
  ['Esc', '关闭卡片 / 面板 → 回到主屏幕'],
]

export function KbdSheet() {
  const s = useUi()
  if (s.overlay !== 'kbd') return null
  return (
    <>
      <div className="sheet-mask" onClick={() => ui.closeOverlays()} />
      <aside className="sheet compact" role="dialog" aria-label="快捷键">
        <header className="sheet-head">
          <span className="sheet-head-l" />
          <div className="sheet-title"><b>快捷键</b><small>再按 ? 或 Esc 关闭</small></div>
          <button className="sheet-done" onClick={() => ui.closeOverlays()}>完成</button>
        </header>
        <div className="sheet-body">
          <div className="ios-list">
            {KBD_REF.map(([k, d]) => (
              <div key={k} className="ios-row"><span>{d}</span><kbd className="kbd-key">{k}</kbd></div>
            ))}
          </div>
        </div>
      </aside>
    </>
  )
}
