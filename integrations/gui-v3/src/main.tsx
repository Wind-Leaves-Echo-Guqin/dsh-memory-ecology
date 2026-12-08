import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { initTheme } from './lib/palette'
import { ui } from './lib/ui'

initTheme()
ui.applyFont()
// 开机只应用当前档（含默认轻度），不写回存储——「没选过」保持没选过。
ui.setAnimLevel(ui.get().animLevel, { persist: false })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

// 首屏数据直接落位（环/条/水位不从 0 动画），3s 后开启数据过渡——评审 B：
// 首开「过渡总时长」不再叠加数据图形的 240ms 起始动画。
window.setTimeout(() => document.documentElement.classList.add('data-transitions'), 3000)
