import type { LogRow } from '../lib/api'
import { Ico } from '../lib/icons'

/** 审计链视图（M8-G3-1 · 观测舱 v5 · 上限表㉖）—— 账本既有四表的追加链完整性一屏看。
 *
 * 数据全出自账本既有表（C2）：/api/logs（collector.eco_logs 只读直查 eco.db 的
 * gate_log/quota_log/distill_log/review_log 四账），按 ts 倒序下发。
 *
 * 红通道七条，任一命中即 data-violated=1 + eco-alarm（红=有人绕核心改账的可信
 * 信号，所以每条都报因，且不许长得像正常空账）：
 *   ① dbUp=false：eco.db 打不开（不存在/被锁/损坏）——读失败不是空账，
 *     对齐 metrics.py eco_ledger_up=0 必红姿势（组修必改 2026-11-26）；
 *   ② readErr：建连后读失败（被锁超时/损坏）——与①分列，缺一不可；
 *   ③ 空 ts 链环 / ④ 空动作链环：append-only 被破坏；
 *   ⑤ 行数对账：展示行数 > 账面行数（仅全量窗可判，截尾窗恒假跳过）；
 *   ⑥ 对账锚：窗口装得下全量（total ≤ limit）时，窗口内最早链环 ts 必须等于
 *     SQL min(ts) 直查值（collector.eco_logs earliest）——count 看得见、select
 *     交不出不来 = 下发链路丢行；锚只拦最早链环（中/末段丢行 min(ts) 不变，
 *     不可检，口径如实收窄）；截尾窗没有全量可比，锚跳过（设计边界非漏报）；
 *   ⑦ vanished：账面行数会话内曾 >0 而今归零——DROP 整表与「还没建账」单次
 *     响应同形，高水位对比补位（组修第 3 轮必改 2026-12-02；局限：观测舱进程
 *     内存态，重启后首轮无法追溯）。
 * 断档（相邻链环时间差）只 warn，长静默可能是真没动作，不判违反。
 * v3.5 哈希链列属核心侧验收，本视图不自算哈希、不另立账。
 *
 * 宿主：时间线（Timeline.tsx，四表本就是它取的数——直接喂，不二次请求）。
 */

/** 指标源契约（契约测试解析本对象：tables ⊆ 账本表白名单、endpoints ⊆ 服务端路由） */
export const VIEWS_CONTRACT = {
  id: 'audit-chain', host: 'timeline', title: '审计链',
  endpoints: ['/api/logs'],
  tables: ['gate_log', 'quota_log', 'distill_log', 'review_log'],
} as const

const TABLE_NAME: Record<string, string> = {
  gate: '门①账 gate_log', quota: '门②账 quota_log',
  distill: '门③账 distill_log', review: '门④账 review_log',
}

const DAY_MS = 86400000
const GAP_WARN_DAYS = 30

export default function AuditChain({ rows, counts, earliest, win, dbUp, readErr, vanished }: {
  rows?: LogRow[]; counts?: Record<string, number>
  earliest?: Record<string, string>; win?: { limit: number; total: number }
  dbUp?: boolean; readErr?: string; vanished?: string[]
}) {
  if (!rows) return null // 宿主账本未到：不占位
  const cnt = counts ?? {}
  const chain = rows.filter(r => (TABLE_NAME[r.table] ?? '') !== '')

  // 红通道装配：broken 每项 = 一条独立报因（顺序即 ①→⑦，告警条按序拼）。
  // dbUp/readErr 缺席（旧端点 undefined）时跳过，不误红。
  const broken: string[] = []
  if (dbUp === false) broken.push('eco.db 打不开（不存在/被锁/损坏）——审计链读不到账本本体')
  if (readErr) broken.push(`eco.db 读失败：${readErr}（被锁超时/损坏？先核对是否有人绕过核心直改）`)
  if (chain.some(r => !r.ts)) broken.push('存在无时间戳的链环（append-only 被破坏）')
  if (chain.some(r => !r.action)) broken.push('存在无动作的链环')
  for (const [t, c] of Object.entries(cnt)) {
    // counts 的键是全表名（gate_log），链环行的 table 字段是短名（gate）
    const short = t.replace('_log', '')
    const shown = chain.filter(r => r.table === short).length
    if (shown > c) broken.push(`${t} 展示 ${shown} 行 > 账面 ${c} 行——对账不平`)
    // 对账锚（⑤ 的截尾免疫版）：锚字段缺席（旧端点）或窗口截尾时跳过，不误红
    const earliestTs = earliest?.[t] ?? ''
    if (!earliestTs || !win || win.total > win.limit) continue
    const shownMin = chain.filter(r => r.table === short && r.ts).map(r => r.ts).sort()[0]
    if (shownMin !== earliestTs) {
      broken.push(`${t} 对账锚不平：展示窗最早 ts ${shownMin || '∅'} ≠ SQL min(ts) ${earliestTs}——下发链路丢行`)
    }
  }
  for (const t of vanished ?? []) {
    broken.push(`${t} 账面行数归零（会话内曾有账）——整表被删/被清？`)
  }

  // 断档：相邻链环时间差（rows 倒序下发，转正序后量缝）；只 warn 不进红通道
  let maxGapDays = 0
  const asc = chain.filter(r => r.ts).map(r => r.ts).sort()
  for (let i = 1; i < asc.length; i++) {
    const gap = (Date.parse(asc[i]) - Date.parse(asc[i - 1])) / DAY_MS
    if (Number.isFinite(gap) && gap > maxGapDays) maxGapDays = gap
  }
  const readFail = dbUp === false || !!readErr
  const violated = broken.length > 0

  return (
    <section className="panel" data-panel="audit-chain" data-violated={violated ? '1' : '0'}>
      <div className="vh" style={{ fontSize: 13 }}>
        <Ico name="ledger" size={14} /> 审计链
        <small>账本既有四表 · 追加链完整性（时间戳/动作/对账）· GUI 只读</small>
      </div>
      {violated ? (
        <div className="eco-alarm">
          <b>{readFail ? '审计链读不到' : '审计链断'}</b> —— {broken.join('；')}。
          {readFail ? '读失败不是空账：先恢复 db（被锁/损坏核对是否有人绕过核心直改 eco.db）。'
                    : 'append-only 账面出现链环缺失，先核对是否有人绕过核心直改 eco.db。'}
        </div>
      ) : null}
      <div className="eco-stats">
        <div className="eco-stat">
          <b className={'num ' + (violated ? 'bad' : 'ok')}>{violated ? '链断' : '连续'}</b>
          <small>链完整性</small>
          <div className="faint" style={{ fontSize: 11, marginTop: 4 }}>
            {broken.length ? broken.join('；') : '时间戳/动作/行数对账三项全过'}
          </div>
        </div>
        <div className="eco-stat">
          <b className={'num ' + (maxGapDays > GAP_WARN_DAYS ? 'bad' : '')}>
            {chain.length ? maxGapDays.toFixed(1) + ' 天' : '—'}
          </b>
          <small>最大断档</small>
          <div className="faint" style={{ fontSize: 11, marginTop: 4 }}>
            相邻链环时间差 &gt; {GAP_WARN_DAYS} 天值得追问，但长静默不等于改账
          </div>
        </div>
        <div className="eco-stat">
          <b className="num">{Object.entries(cnt).map(([t, c]) => `${TABLE_NAME[t.replace('_log', '')] ?? t} ${c}`).join(' · ') || '—'}</b>
          <small>四账行数（全量，非本次展示行数）</small>
        </div>
      </div>
      {chain.length ? (
        <div className="table">
          <div className="tr head"><span>#</span><span>时间</span><span>账</span><span>动作</span><span>目标 / 缘由</span></div>
          {chain.slice(0, 12).map((r, i) => (
            <div key={i} className="tr">
              <span className="faint mono">{chain.length - i}</span>
              <span className="faint mono">{(r.ts || '∅').replace('T', ' ')}</span>
              <span>{TABLE_NAME[r.table] ?? r.table}</span>
              <span><b>{r.action || '∅'}</b></span>
              <span className="faint ellipsis">{r.target ?? ''}{r.note ? ` · ${r.note}` : ''}</span>
            </div>
          ))}
        </div>
      ) : (
        // 空态三分互斥：读失败 / 整表归零 / 还没建账——读失败与归零绝不渲染
        // 「还没有账本行」干净空态（e2e D5/D6/D7 钉死）
        <div className="empty">{readFail
          ? '读失败——账面状态不可知，见上方红条（不是空账）。'
          : (vanished?.length ? '账面已空——但会话内曾有账行（见上方红条）：整表被删/被清即此形态。' : '还没有账本行——跑一次四门就会建账。')}</div>
      )}
    </section>
  )
}
