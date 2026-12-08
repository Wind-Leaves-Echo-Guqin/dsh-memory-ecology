import { useEffect } from 'react'
import { fetchAttachments, type AttachmentInfo } from '../lib/api'
import { ui, useUi, type ExportRow } from '../lib/ui'
import { useAsync } from '../hooks/useAsync'

/** 跨模态附件管线（M7-G3 · 2026-12-04 用户裁决：本面**允许**进阉割版）——只读观测。
 *
 * 两个面如实对表：
 *   存储面 = <数据根>/attachments/ 的实文件（名/字节/mtime/按扩展名归模态）；
 *   账本面 = eco.db 的 attachment 专表（DDL 单源在核心 attachment.py，首次 attach 即建；
 *            行永留：sha256/模态/字节/时间 + tombstone）。
 * 生产采集未接线时表缺席或空——端点如实报 table_present / wired=false，本视图照实
 * 标注「账本待接线」，绝不假造账行；真取不到的字段（检索命中观测等）挂说明，不填数。
 * 未获允许的两个引擎面不在此出现——全站同令（禁词表见 B5 契约测试）。
 * 动效/配色全走全局令牌（view-enter 走动画档位；无内联时长与颜色）。 */

const n = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('zh-CN'))
const bytes = (v: number | null | undefined) => {
  if (v == null) return '—'
  if (v < 1024) return v + ' B'
  if (v < 1024 * 1024) return (v / 1024).toFixed(1) + ' KB'
  return (v / 1024 / 1024).toFixed(1) + ' MB'
}
const ts = (s: string | null | undefined) => (s ? s.replace('T', ' ') : '—')

export default function Attachments() {
  const s = useUi()
  const { data, err } = useAsync<AttachmentInfo>(() => fetchAttachments(), [s.refreshTick])

  useEffect(() => {
    const rows: ExportRow[] = (data?.store?.files ?? []).map(f => ({
      k: f.name, v: `${f.modality} · ${bytes(f.bytes)} · ${ts(f.mtime)}`,
    }))
    ui.setExportRows(rows)
  }, [data])
  useEffect(() => () => ui.setExportRows([]), [])

  const store = data?.store
  const stats = data?.stats
  const wired = !!data?.wired

  return (
    <div className="dash view-enter">
      <div className="vh">附件管线 <small>跨模态附件 · 存储实文件 × attachment 专表 · 只读观测</small></div>
      {err ? (
        <div className="eco-alarm"><b>附件观测读取失败</b> —— {err}。两面均未渲染，绝不当空账处理。</div>
      ) : (
        <>
          <div className="eco-stats">
            <div className="eco-stat"><b className="num">{n(stats?.total)}</b><small>账本行（attachment 专表）</small></div>
            <div className="eco-stat"><b className="num">{n(store?.count)}</b><small>存储实文件（attachments/）</small></div>
            <div className="eco-stat"><b className="num">{bytes(store?.bytes)}</b><small>存储字节（实文件合计）</small></div>
            <div className="eco-stat">
              <b className={'num ' + (wired ? 'ok' : 'warn')}>{wired ? '已接线' : '待接线'}</b>
              <small>账本面状态</small>
            </div>
          </div>

          {!wired && (
            <section className="panel eco-note">
              <b>账本待接线 <span className="tag warn">端点已接 · 采集未接线</span></b>
              <div className="faint">
                attachment 专表{data?.table_present ? '已建但暂无行' : '未建（首次 attach 即建）'}——
                机制已落（核心 attachment.py：摄入 / 校验 / 保留期 / stats），生产采集接线后此处出账。
                当前照实列 attachments/ 存储实文件，不假造账行；检索命中观测属账本面字段，未接线时暂不可见。
              </div>
            </section>
          )}

          {data?.recent?.length ? (
            <section className="panel">
              <div className="vh" style={{ fontSize: 13 }}>账本流水（最近 {data.recent.length} 行）</div>
              <div className="table att-ledger-table">
                <div className="tr head"><span>模态</span><span>名</span><span>字节</span><span>创建</span><span>状态</span></div>
                {data.recent.map(r => (
                  <div key={r.sha256} className="tr">
                    <span>{r.modality}</span>
                    <span className="ellipsis">{r.name || '—'}</span>
                    <span className="num">{bytes(r.bytes)}</span>
                    <span className="faint">{ts(r.created)}</span>
                    <span>{r.tombstone ? <span className="tag bad">tombstone</span>
                      : r.failed ? <span className="tag bad">失败</span>
                      : <span className="tag ok">在账</span>}</span>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          <section className="panel">
            <div className="vh" style={{ fontSize: 13 }}>存储实文件 · attachments/</div>
            {store?.files?.length ? (
              <div className="table att-store-table">
                <div className="tr head"><span>文件</span><span>模态</span><span>字节</span><span>mtime</span></div>
                {store.files.map(f => (
                  <div key={f.name} className="tr">
                    <span className="ellipsis">{f.name}</span>
                    <span>{f.modality}</span>
                    <span className="num">{bytes(f.bytes)}</span>
                    <span className="faint">{ts(f.mtime)}</span>
                  </div>
                ))}
              </div>
            ) : <div className="empty">attachments/ 为空或不存在——附件经摄入通道进来后在这里出现。</div>}
          </section>

          <section className="panel eco-note">
            <b>怎么读</b>
            <div className="faint">
              存储面 = 数据根 attachments/ 下的实文件（字节为真实大小，模态按扩展名归类）；
              账本面 = eco.db 的 attachment 专表（只读直查）。两面对表：账本有行而存储缺文件 =
              二进制被保留期清走（tombstone 可查）；存储有文件而账本无行 = 采集尚未接线。
            </div>
          </section>
        </>
      )}
    </div>
  )
}
