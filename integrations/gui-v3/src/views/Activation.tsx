import type { InjectData } from '../lib/api_v3_2_0'
import { Ico } from '../lib/icons'

/** activation 账面（M8-G3-1 · 观测舱 v5 · 上限表㉖/㊝）—— 激活层的账面投影。
 *
 * 链路：写入（inject_event 激活进上下文）→ 使用（hit 命中）→ 复用（reload_rate）
 * → 沉没（dead_rate）。数据全出自账本既有表（C2）：inject_event/hit/hit_agg，
 * 经 /api/v3.2.0/inject 只读下发；两个率的定义在核心 inject_summary 里，
 * 本面板不自算、不外推——样本不足显示「不可算」。
 * 红线：过半激活从未被用（dead_rate ≥ 0.5）→ 账面必红。
 *
 * 宿主：注入观测（Inject.tsx 传账）。无 useUi，纯渲染组件——
 * tests/test_views_contract.mjs 的故障注入 e2e 直接喂 fixture（SSR 渲染）。
 */

/** 指标源契约（契约测试解析本对象：tables ⊆ 账本表白名单、endpoints ⊆ 服务端路由） */
export const VIEWS_CONTRACT = {
  id: 'activation', host: 'inject', title: 'activation 账面',
  endpoints: ['/api/v3.2.0/inject'],
  tables: ['inject_event', 'hit', 'hit_agg'],
} as const

const DEAD_RED = 0.5 // 过半激活从未被用 = 账面烂，必红

const rate = (x: number | null) => (x == null ? null : (x * 100).toFixed(1) + '%')
const n = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('zh-CN'))

export default function Activation({ inj }: { inj?: InjectData | null }) {
  if (!inj) return null // 宿主账本未到：不占位、不渲染空壳
  const srcs = inj.sources ?? []
  const tokens = srcs.reduce((a, s) => a + (s.tokens || 0), 0)
  const dead = inj.dead_rate
  const violated = dead != null && dead >= DEAD_RED

  return (
    <section className="panel" data-panel="activation" data-violated={violated ? '1' : '0'}>
      <div className="vh" style={{ fontSize: 13 }}>
        <Ico name="inject" size={14} /> activation 账面
        <small>激活层四件套的账：写入 → 使用 → 复用 → 沉没 · 判定在核心，这里只画红</small>
      </div>
      {violated ? (
        <div className="eco-alarm">
          <b>激活沉没 {rate(dead)}</b> —— 过半注入从未被任何检索命中，激活层在记死账；
          先收紧目录准入，再看 dead_rate 是否回落。
        </div>
      ) : null}
      <div className="eco-stats">
        <div className="eco-stat">
          <b className="num">{n(inj.total_events)}</b>
          <small>激活写入（inject_event）</small>
        </div>
        <div className="eco-stat">
          <b className="num">{n(tokens)}</b>
          <small>token 成本（估）</small>
        </div>
        <div className="eco-stat">
          <b className={'num ' + (inj.reload_rate != null && inj.reload_rate > 0.3 ? 'ok' : 'warn')}>
            {rate(inj.reload_rate) ?? '—'}
          </b>
          <small>复用 reload_rate</small>
          <div className="faint" style={{ fontSize: 11, marginTop: 4 }}>注入过、之后又被检索拉回</div>
        </div>
        <div className="eco-stat">
          <b className={'num ' + (violated ? 'bad' : dead == null ? '' : 'ok')}>
            {rate(dead) ?? '—'}
          </b>
          <small>沉没 dead_rate</small>
          <div className="faint" style={{ fontSize: 11, marginTop: 4 }}>
            {dead == null ? '样本不足，不可算——绝不填 0' : `≥ ${DEAD_RED * 100}% 必红`}
          </div>
        </div>
      </div>
      {srcs.length ? (
        <div className="table">
          <div className="tr head"><span>激活源</span><span>写入</span><span>条目</span><span>token（估）</span></div>
          {srcs.map(s => (
            <div key={s.source} className="tr">
              <span><b>{s.source}</b></span>
              <span className="num">{n(s.events)}</span>
              <span className="num">{n(s.items)}</span>
              <span className="num faint">{n(s.tokens)}</span>
            </div>
          ))}
        </div>
      ) : (
        <div className="empty">还没有激活账——会话里用到 memory_load / memory_search 后开始记账。</div>
      )}
      <div className="faint" style={{ fontSize: 11, marginTop: 6 }}>
        指标源：账本既有表（inject_event / hit / hit_agg）· GUI 只读，不自算率。
      </div>
    </section>
  )
}
