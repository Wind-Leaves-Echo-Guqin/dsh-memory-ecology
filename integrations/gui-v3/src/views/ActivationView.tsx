import { useEffect } from 'react'
import { fetchInject, type InjectData } from '../lib/api_v3_2_0'
import { ui, useUi, type ExportRow } from '../lib/ui'
import { useAsync } from '../hooks/useAsync'
import Activation from './Activation'

/** v3.5.0 升格：Activation 账面的一级视图壳。注入观测内的内嵌账面与 ⋯菜单
 * 「本页分区」入口保留——两处共用同一账面组件与同一取数通道（fetchInject），
 * 口径不分支。 */
export default function ActivationView() {
  const s = useUi()
  const { data, err } = useAsync<InjectData>(() => fetchInject(), [s.refreshTick])

  useEffect(() => {
    const rows: ExportRow[] = (data?.sources ?? []).map(x => ({
      k: x.source,
      v: `${x.events} 次 · ${x.items} 条 · ${x.chars} 字符（均 ${x.avg_chars}）`,
    }))
    ui.setExportRows(rows)
  }, [data])
  useEffect(() => () => ui.setExportRows([]), [])

  return (
    <div className="dash view-enter ledger-app">
      <div className="vh">Activation 账面 <small>注入的写入→使用→复用→沉没 · v3.5.0 升格一级应用</small></div>
      {err
        ? <div className="eco-alarm"><b>注入账读取失败</b> —— {err}。账面未渲染，绝不当空账处理。</div>
        : <Activation inj={data} />}
      <section className="panel eco-note"><b>怎么读</b><div className="faint">写入 = 进上下文的激活次数；复用 = 之后又被检索拉回的比例；沉没 = 之后再没被任何检索命中的比例，过半即红。两个率都由核心从事件流算出，样本不足显示「不可算」，绝不填 0。</div></section>
    </div>
  )
}
