import { lazy, Suspense, useEffect, useState } from 'react'

/** 技能星图：壳先出（深色画布 + 提示），3D 场景延迟 3000ms 再加载 three 包并建几何。
 * 评审 C 实测：390×844 时间线/星图开窗时 WebGL 初始化是 880ms 长任务、单帧 876ms；
 * 把 3D 放到开窗过渡结束之后，开窗本身只做 DOM/合成层。
 * 第 3 轮：场景首帧渲染完成前保留预览卡（.scene-cover），避免画布已入 DOM、
 * 几何/着色器还在编译时的纯黑块。 */
const Scene = lazy(() => import('./NebulaScene'))

function Placeholder() {
  return (
    <div className="particles view-enter starmap-preview">
      <div className="particle-host" />
      <div className="starmap-preview-card"><b>技能星图</b><span>球状星系团 · 正在准备 3D 场景</span></div>
      <div className="particle-hint">球状星系团 · 一个技能一个星系 · 暖色占位星留给未来技能 · 正在准备 3D 场景（拖拽旋转 · 滚轮缩放 · 悬停看名 · 点选看血缘）</div>
    </div>
  )
}

export default function Nebula() {
  const [show, setShow] = useState(false)
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let alive = true
    let t = 0
    const tryShow = () => {
      if (!alive) return
      if (document.querySelector('.center-mask, .sheet[role="dialog"], .lock')) { t = window.setTimeout(tryShow, 300); return }
      setShow(true)
    }
    t = window.setTimeout(tryShow, 3000)
    return () => { alive = false; window.clearTimeout(t) }
  }, [])
  // 兜底：WebGL 不可用/场景报错时不能永远停在预览层（错误信息在场景里）
  useEffect(() => {
    if (!show) return
    const t = window.setTimeout(() => setReady(true), 8000)
    return () => window.clearTimeout(t)
  }, [show])
  return (
    <div className="scene-wrap">
      {show && (
        <Suspense fallback={null}>
          <Scene onReady={() => setReady(true)} />
        </Suspense>
      )}
      {!ready && <div className="scene-cover"><Placeholder /></div>}
    </div>
  )
}
