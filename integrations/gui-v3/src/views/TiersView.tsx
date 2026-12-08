import { useEffect } from 'react'
import { fetchCost, type CostData } from '../lib/api_v3_2_0'
import { ui, useUi, type ExportRow } from '../lib/ui'
import { useAsync } from '../hooks/useAsync'
import TokenTiers from './TokenTiers'

/** v3.5.0 升格：Token 三层的一级视图壳。成本面板内的内嵌账面与 ⋯菜单「本页分区」
 * 入口保留——两处共用同一账面组件与同一取数姿势（宿主只传 cost 账 + tick，
 * inject 账由面板自取；VIEWS_CONTRACT 声明的两条端点不分支）。 */
export default function TiersView() {
  const s = useUi()
  const { data, err } = useAsync<CostData>(() => fetchCost(), [s.refreshTick])

  useEffect(() => {
    const rows: ExportRow[] = (data?.rows ?? []).slice(0, 40).map(r => ({
      k: (r.ts || '').replace('T', ' '),
      v: `工具 ${r.tools_schema ?? '—'} · 系统提示词 ${r.system_prompt ?? '—'} · 目录 ${r.catalog ?? '—'}`,
    }))
    ui.setExportRows(rows)
  }, [data])
  useEffect(() => () => ui.setExportRows([]), [])

  return (
    <div className="dash view-enter ledger-app">
      <div className="vh">Token 三层 <small>总账 = 常驻 + 按需 · 分层下钻 · v3.5.0 升格一级应用</small></div>
      {/* 2026-12-07 owner 策展令：成本面板（cost，旧版成本面·逐请求全量口径）降出主屏
          网格，由升格后的「Token 三层」显式入口承接（无死入口=铁律）——用本仓既有
          chip click 语汇（同 Dashboard 的跳转 chip），data-app-jump 供契约/延迟测试点住 */}
      <div className="row" style={{ marginBottom: 10 }}>
        <span className="chip click" data-app-jump="cost" title="成本面板 · 旧版成本面：逐请求字符账 + 注入 KPI"
          onClick={() => ui.navigate('cost')}>成本面板（旧版口径） →</span>
      </div>
      {err
        ? <div className="eco-alarm"><b>成本账读取失败</b> —— {err}。账面未渲染，绝不当空账处理。</div>
        : <TokenTiers cost={data} tick={s.refreshTick} />}
      <section className="panel eco-note"><b>怎么读</b><div className="faint">总账 = 常驻 + 按需。常驻是目录进系统提示词前缀、每个请求都要付的那部分，超 KPI 必红；按需是工具触发、用一次付一次。token 是核心按字符折算的记账估算，不是 tokenizer 实测。</div></section>
    </div>
  )
}
