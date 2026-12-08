import type { GateRow, GatesData } from '../lib/api_v3_2_0'
import { Ico } from '../lib/icons'

/** SLO 面板（M8-G3-1 · 观测舱 v5 · 上限表㉖「18 视图 + SLO 面板 + 三层下钻」）。
 *
 * 数据全出自账本既有表（C2）：核心 `ledger.gate_status()` 读 gate_log/quota_log/
 * distill_log/review_log 四账，经 /api/v3.2.0/gates 只读下发。SLO 判据在核心
 * （gate_status），本面板不自判、不另立口径——判定列逐门画核心 kind
 * （ok ＋ dead/idle-spin/starved/stale 四档非 ok 病因，非 ok 即红，停摆/空转/
 * 只出不进/过期病因直接可读）。
 *
 * 宿主：四门实况（Gates.tsx）。无自取数、无 useUi，纯渲染组件——
 * tests/test_views_contract.mjs 的故障注入 e2e 直接喂账本 fixture（SSR 渲染）。
 */

/** 指标源契约（契约测试解析本对象：tables ⊆ 账本表白名单、endpoints ⊆ 服务端路由） */
export const VIEWS_CONTRACT = {
  id: 'slo-panel', host: 'gates', title: 'SLO 面板',
  endpoints: ['/api/v3.2.0/gates'],
  tables: ['gate_log', 'quota_log', 'distill_log', 'review_log'],
} as const

const fmtAge = (d: number | null): string => {
  if (d == null) return '从未'
  if (d < 1) return (d * 24).toFixed(1) + ' 小时'
  return d.toFixed(1) + ' 天'
}

/** 判定红绿：与判定列同源走 kind（核心 gate_status 不变式 dead ⟺ kind ≠ ok）；
 * kind 缺席的旧载荷回退 dead 位——红通道永远跟判定列一致，不出现「行画红、
 * 面板不响」的劈叉。 */
const isViolated = (g: GateRow): boolean =>
  g.kind != null ? g.kind !== 'ok' : g.dead

function SloRow({ g, stale }: { g: GateRow; stale: number | null }) {
  return (
    <div className="tr">
      <span><b>{g.name}</b></span>
      <span className="faint">最后有效动作距今 ≤ {stale ?? '—'} 天 ∧ 期望动作（{g.expect}）&gt; 0</span>
      <span className="num">{fmtAge(g.age_days)}</span>
      <span><span className={'tag ' + (isViolated(g) ? 'bad' : 'ok')}>{g.kind === 'ok' ? '达标' : g.kind}</span></span>
    </div>
  )
}

export default function SloPanel({ data }: { data?: GatesData | null }) {
  if (!data) return null // 宿主账本未到：不占位、不渲染空壳
  const gates = data.gates ?? []
  const violated = gates.some(isViolated)
  return (
    <section className="panel" data-panel="slo" data-violated={violated ? '1' : '0'}>
      <div className="vh" style={{ fontSize: 13 }}>
        <Ico name="gates" size={14} /> SLO 面板
        <small>门活性 目标 / 实测 / 判定 · 判据在核心 gate_status，这里只画红</small>
      </div>
      {violated ? (
        <div className="eco-alarm">
          <b>SLO 违反 {gates.filter(isViolated).length}/{gates.length} 门</b>
          —— 生命周期账面出现停摆/空转/只出不进，处置见上方各门卡片。
        </div>
      ) : null}
      {gates.length ? (
        <div className="table">
          <div className="tr head"><span>门</span><span>SLO 目标</span><span>实测</span><span>判定</span></div>
          {gates.map(g => <SloRow key={g.gate} g={g} stale={data.stale_days ?? null} />)}
        </div>
      ) : (
        <div className="empty">还没有四门账本——SLO 无从对表。</div>
      )}
      <div className="faint" style={{ fontSize: 11, marginTop: 6 }}>
        指标源：账本既有四表（gate/quota/distill/review log）· GUI 只读，不自算、不另立口径。
      </div>
    </section>
  )
}
