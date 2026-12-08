import { useEffect } from 'react'

/** 重初始化让位 hook：**至少 minDelayMs 之后**再 double-rAF 跑 init（three 渲染器/
 * 场景/着色器编译 = 100-1000ms 的 longtask），让壳与数据内容先出画——点击 → 内容
 * 可见不再被 3D 初始化阻塞，启动动画也不掉帧。
 *
 * 2026-12-05 评审口径复测教训：旧版 60ms 定时器让 init 抢在「数据内容首帧」之前跑，
 * 时间线实测 mark=100ms / 首帧=1161ms（WebGL 上下文 + 立方体 RT + 着色器编译整段
 * 吞掉了内容后的第一个 rAF）。现在 init 至少等 minDelayMs（默认 1200ms：评审 C 实测 180ms 时 3D 初始化长任务压在开窗动画里，单帧 876ms；把 3D 让到开窗结束后再建）
 * 之后），首帧先落地、3D 随后入场。
 * 兜底：rAF 在遮挡窗口/headless 里会饿停（帧不产就不回调），所以 double-rAF 之外
 * 再加一个 minDelayMs+120 的定时器，谁先到谁触发。
 *
 * init 可以是 async（返回 Promise<清理函数|void>）：画布先进 DOM 的视图可以自己
 * 在挂上画布后让一两帧再构建几何，标记帧就不会被几何构建的长任务吞掉。 */
export function useDeferredInit(
  init: () => void | (() => void) | Promise<void | (() => void)>,
  deps: unknown[],
  minDelayMs = 1200,
): void {
  useEffect(() => {
    let disposed = false
    let teardown: (() => void) | null = null
    let done = false
    let retry = 0
    const run = () => {
      if (done || disposed) return
      // 浮层（多任务/控制中心/Spotlight/抽屉/锁屏）在前台时不建 3D：
      // 评审 C 实测 WebGL 初始化 220-880ms 长任务会压住浮层打开。
      if (document.querySelector('.center-mask, .sheet[role="dialog"], .lock')) {
        retry = window.setTimeout(run, 300)
        return
      }
      done = true
      const ret = init()
      if (typeof ret === 'function') teardown = ret
      else if (ret && typeof (ret as Promise<void | (() => void)>).then === 'function') {
        ;(ret as Promise<void | (() => void)>).then(td => {
          if (disposed) { if (typeof td === 'function') td(); return }
          teardown = typeof td === 'function' ? td : null
        }).catch(() => { /* 初始化失败：视图留空，可重进重试 */ })
      }
    }
    const t = window.setTimeout(() => { requestAnimationFrame(() => requestAnimationFrame(run)) }, minDelayMs)
    const t2 = window.setTimeout(run, minDelayMs + 120)
    return () => {
      disposed = true
      window.clearTimeout(t)
      window.clearTimeout(t2)
      window.clearTimeout(retry)
      if (teardown) teardown()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
}
