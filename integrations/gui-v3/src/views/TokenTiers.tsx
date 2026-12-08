import type { ReactNode } from 'react'
import { fetchInject, type CostData, type InjectData, type InjectSource } from '../lib/api_v3_2_0'
import { useAsync } from '../hooks/useAsync'
import { Ico } from '../lib/icons'

/** token 三层下钻（M8-G3-1 · 观测舱 v5 · 上限表㉖/㉔）—— 总账 / 常驻 / 按需 同表分列。
 *
 * 口径（写死在核心注入账，避免双口径漂移）：`inject_event.source` 里
 *   - `eco-catalog` = 常驻（目录进系统提示词前缀，每个请求都付）
 *   - `eco-load` / `eco-search` = 按需（工具调用触发，用一次付一次）
 * 数据全出自账本既有表（C2）：inject_event（/api/v3.2.0/inject，token 是核心侧
 * chars//2 的记账估算）+ cost（/api/v3.2.0/cost，常驻 KPI 判定 over_kpi 在核心算好，
 * 锚点对表 ㉔ ≤522.7 的读数通道）。
 * 红线：常驻层超 KPI 必红；其余来源样本不足时显示「不可算」，绝不填 0。
 *
 * 宿主：成本面板（Cost.tsx 传 cost 账）；inject 账由本面板自取（useAsync 挂
 * refreshTick，App 级刷新时与宿主账同拍重取）。
 */

/** 指标源契约（契约测试解析本对象：tables ⊆ 账本表白名单、endpoints ⊆ 服务端路由） */
export const VIEWS_CONTRACT = {
  id: 'token-tiers', host: 'cost', title: 'token 三层下钻',
  endpoints: ['/api/v3.2.0/cost', '/api/v3.2.0/inject'],
  tables: ['cost', 'inject_event'],
} as const

const n = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('zh-CN'))

const RESIDENT = 'eco-catalog' // 常驻注入唯一来源（目录段进前缀）

type Tier = { events: number; chars: number; tokens: number }
const sum = (rows: InjectSource[]): Tier => rows.reduce(
  (a, s) => ({ events: a.events + s.events, chars: a.chars + s.chars, tokens: a.tokens + (s.tokens || 0) }),
  { events: 0, chars: 0, tokens: 0 })

export default function TokenTiers({ cost, inj, tick = 0 }: {
  cost?: CostData | null
  inj?: InjectData | null
  tick?: number
}) {
  const live = useAsync<InjectData>(() => fetchInject(), [tick])
  const data = inj ?? live.data
  // inject 账未到（宿主未传 ∧ 自取未返回）：不占位、不渲染 0 值空壳——与
  // Activation/AuditChain/SloPanel 的 `!data return null` 同姿势（头注红线
  // 「样本不足绝不填 0」）；自取失败时消费 live.err 画错误行，不静默冒充账面。
  if (!data) {
    if (!live.err) return null
    return (
      <section className="panel" data-panel="token-tiers" data-violated="0">
        <div className="vh" style={{ fontSize: 13 }}><Ico name="cost" size={14} /> token 三层下钻</div>
        <div className="eco-alarm"><b>inject 账取数失败</b> —— {live.err}。账面未渲染，绝不当 0 处理。</div>
      </section>
    )
  }
  const srcs = data?.sources ?? []
  const resident = sum(srcs.filter(s => s.source === RESIDENT))
  const onDemand = sum(srcs.filter(s => s.source !== RESIDENT))
  const total: Tier = {
    events: resident.events + onDemand.events,
    chars: resident.chars + onDemand.chars,
    tokens: resident.tokens + onDemand.tokens,
  }
  const violated = !!cost?.over_kpi
  const kpi = cost?.kpi

  const tierRow = (name: string, note: string, t: Tier, tag?: ReactNode) => (
    <div className="tr">
      <span><b>{name}</b></span>
      <span className="faint">{note}</span>
      <span className="num">{n(t.tokens)}</span>
      <span className="num">{n(t.chars)}</span>
      <span className="num">{n(t.events)}</span>
      <span>{tag}</span>
    </div>
  )

  return (
    <section className="panel" data-panel="token-tiers" data-violated={violated ? '1' : '0'}>
      <div className="vh" style={{ fontSize: 13 }}>
        <Ico name="cost" size={14} /> token 三层下钻
        <small>总账 = 常驻 + 按需 · 记账在核心 inject_event/cost 表，这里只分列</small>
      </div>
      {violated ? (
        <div className="eco-alarm">
          <b>常驻层超 KPI</b> —— {n(cost?.worst_messages)} 条 / {n(cost?.worst_chars)} 字符，
          上限 {n(kpi?.max_messages)} 条 / {n(kpi?.max_chars)} 字符（{kpi?.applies_to ?? '本插件注入源'}）。
        </div>
      ) : null}
      <div className="table">
        <div className="tr head"><span>层</span><span>口径</span><span>token（估）</span><span>字符</span><span>事件</span><span>判定</span></div>
        {tierRow('总账', 'inject_event 全部来源合计', total,
          <span className="tag">账面</span>)}
        {tierRow('常驻', `${RESIDENT}（目录进前缀，每请求都付）`, resident,
          violated ? <span className="tag bad">超 KPI</span>
            : cost?.kpi_known ? <span className="tag ok">KPI 内</span>
            : <span className="tag">不可算</span>)}
        {tierRow('按需', 'eco-load / eco-search（工具触发，用一次付一次）', onDemand,
          <span className="tag">计量</span>)}
      </div>
      <div className="faint" style={{ fontSize: 11, marginTop: 6 }}>
        token 为核心侧 chars//2 记账估算，非 tokenizer 实测；样本不足的层显示 0 事件，
        不外推。{cost && !cost.kpi_known ? '成本账还没有带 eco_* 字段的新行——常驻 KPI 判定不可算。' : ''}
      </div>
    </section>
  )
}
