import { useEffect } from 'react'
import { fetchGates, type GatesData } from '../lib/api_v3_2_0'
import { ui, useUi, type ExportRow } from '../lib/ui'
import { useAsync } from '../hooks/useAsync'
import SloPanel from './SloPanel'

/** v3.5.0 升格：SLO 面板的一级视图壳。四门实况内的内嵌账面与 ⋯菜单「本页分区」
 * 入口保留——两处共用同一账面组件与同一取数通道（fetchGates），口径不分支。 */
export default function SloView() {
  const s = useUi()
  const { data, err } = useAsync<GatesData>(() => fetchGates(), [s.refreshTick])

  useEffect(() => {
    const rows: ExportRow[] = (data?.gates ?? []).map(g => ({
      k: g.gate,
      v: `${g.name} · ${g.kind} · 有效 ${g.effective}/${g.total} · 期望 ${g.expected_count} · 最后 ${g.last_action || '—'} ${g.last_ts || ''}`,
    }))
    ui.setExportRows(rows)
  }, [data])
  useEffect(() => () => ui.setExportRows([]), [])

  return (
    <div className="dash view-enter ledger-app">
      <div className="vh">SLO 面板 <small>四门活性 目标/实测/判定 对表 · v3.5.0 升格一级应用</small></div>
      {err
        ? <div className="eco-alarm"><b>四门账本读取失败</b> —— {err}。账面未渲染，绝不当空账处理。</div>
        : <SloPanel data={data} />}
      <section className="panel eco-note"><b>怎么读</b><div className="faint">每行一道门。SLO 目标 = 最后有效动作距今在期限内 ∧ 期望动作发生过（每门一种：ADD / promote / demote）；实测 = 账本里最后有效动作距今多久；判定逐门照抄核心 gate_status——达标，或 从未运行 / 空转 / 只出不进 / 停摆 四档病因，非 ok 即红。这里只读账、只画红，不自判。</div></section>
    </div>
  )
}
