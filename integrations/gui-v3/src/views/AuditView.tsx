import { useEffect } from 'react'
import { fetchLogs } from '../lib/api'
import { ui, useUi, type ExportRow } from '../lib/ui'
import { useAsync } from '../hooks/useAsync'
import AuditChain from './AuditChain'

/** v3.5.0 升格：审计链的一级视图壳。时间线内的内嵌账面与 ⋯菜单「本页分区」入口
 * 保留——两处共用同一账面组件与同一取数通道（fetchLogs），对账锚/必红通道原样。 */
export default function AuditView() {
  const s = useUi()
  const { data, err } = useAsync(() => fetchLogs(300), [s.refreshTick])

  useEffect(() => {
    const rows: ExportRow[] = (data?.rows ?? []).slice(0, 40).map(r => ({
      k: `${r.table} ${(r.ts || '').replace('T', ' ')}`,
      v: `${r.action} ${r.target}${r.note ? ' · ' + r.note : ''}`,
    }))
    ui.setExportRows(rows)
  }, [data])
  useEffect(() => () => ui.setExportRows([]), [])

  return (
    <div className="dash view-enter ledger-app">
      <div className="vh">审计链 <small>账本动作流水 · 对账锚完整性 · v3.5.0 升格一级应用</small></div>
      {err
        ? <div className="eco-alarm"><b>账本读取失败</b> —— {err}。账面未渲染，绝不当空账处理。</div>
        : <AuditChain rows={data?.rows} counts={data?.counts ?? {}} earliest={data?.earliest} win={data?.window}
          dbUp={data?.dbUp} readErr={data?.readErr} vanished={data?.vanished} />}
      <section className="panel eco-note"><b>怎么读</b><div className="faint">看的是账本四表的追加链是否完整：时间戳、动作、行数对账三项全过才算「连续」。读失败与整表归零也会变红——它们和「还没建账」长得像，但不能当空账看。最大断档只是提醒：长时间没动作不等于有人改账。</div></section>
    </div>
  )
}
