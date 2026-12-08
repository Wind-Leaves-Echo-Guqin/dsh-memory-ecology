# 视觉走查清单 · 暗亮双主题 / 动效 / 设计系统（2026-12-05 精磨第 1 轮）

> 本文件记录**当前口径**；2026-11-26 的补丁式双主题修复已被 2026-12-05 的
> 语义 token 单源重建吸收，旧记录不再作为实现依据。
>
> 可跑化身：`tests/test_design_system.mjs`（静态 token/对比度/写死色 + 真浏览器
> 五条主流程 × 三档 × 深浅两色计时）；`tests/test_perf_budget.mjs` 的 B 节仍钉
> 双主题快照。判定口径的精确值由设计总监实测把关，测试阈值取 2× 防机器抖动。

## 当前设计系统

| 层 | 位置 | 说明 |
|---|---|---|
| 原始值 | `index.css` `:root` / `html[data-appearance='light']` | iOS 系统色 + 玻璃材质；深浅同名同构 |
| 语义 | 同上（`--surface-* / --text-* / --border-* / --accent-* / --success… / --chart-*`） | 组件只消费这一层或原始 token |
| 材质 | `index.css` 共享 `html { --mat-w-* / --mat-b-* }` | 主题无关的白色/黑色透明度阶梯 |
| 动效 | `index.css` 共享 `html { --dur-* / --ease-* / --delay-step }` | 时长/缓动/错峰单源；三档只改是否播放环境动效 |
| 墙纸 | `html[data-wallpaper='id']` + `html[data-appearance='light'][data-wallpaper='id']` | 每张壁纸深浅两版，同一色相族；缩略图走 `--wp-thumb-<id>` |
| 写死色豁免 | `src/styles/color-registry.ts` | 仅应用图标品牌渐变 + 3D canvas 辉光；每条写理由 |

## 表面 × 主题矩阵

| 表面 | 主题跟随 | 判定 |
|---|---|---|
| 主屏 / 锁屏 / 控制中心 / 通知中心 / Spotlight / 多任务 / 巡航控制 | 跟随主题：深色壁纸配白字玻璃，浅色壁纸配深字玻璃 | token 化 ✓（`html[data-appearance] .home/.lock/.center-mask/.cruise-ctl` 作用域） |
| 应用窗口（23 个懒加载视图 + 驾驶舱首屏） | 跟随 `data-appearance` | token 化 ✓；玻璃上的文字按最差壁纸复合后 ≥4.5/3.0 |
| 3D 画布（技能星图 / 血缘 / 时间线星系） | 恒深色 | 设计如此：画布/辉光颜色在 `color-registry.ts` 登记 |
| 待机（StandBy） | 恒深色 | 设计如此：黑底白字大屏 |
| 应用图标 | 固定品牌渐变 | 设计如此：图标身份不随主题变（`color-registry.ts`） |

## 判定线（`tests/test_design_system.mjs` 自动执行）

- 正文 / 次级文字 ≥ 4.5:1；三级文字、图标、控件边界 ≥ 3:1；墙纸之上按每张壁纸最差色 + scrim 复合计算。
- 所有 transition ≤ 300ms；进场动画 ≤ 250ms；`--dur-instant ≤100 / --dur-state ≤150 / --dur-base ≤250 / --dur-slow ≤300`。
- 禁止 `animation-fill-mode: both` + 正延迟的隐藏式错峰；入场关键帧不得从 `opacity:0` 起。
- 所有写死颜色必须在 token 定义区或 `color-registry.ts` 登记。
- 三档：轻度 = 时长/延迟全 0；中度 = 有时长、关环境动效；满载 = 全量、时长不变。
- reduced-motion：位移/缩放/视差归零，保留 `--dur-color` 颜色交叉淡化。

## 发布前手测清单（每轮发版过一遍，dev=5178）

- [ ] 浅色 + 晨曦墙纸：主屏、四门实况、急救箱、记忆包、圈管理逐屏过，深字落浅壁纸可读
- [ ] 暗色 + 深海墙纸：同上；玻璃上的三级文字与控件边界仍可辨
- [ ] 外观「自动」跟随系统来回拨：≤250ms 颜色交叉，无白闪/黑闪/瞬跳
- [ ] 五张墙纸逐张切换：旧壁纸层淡出、无中段干等
- [ ] 轻度/中度/满载三档各点一遍：升档不增加内容可见等待；轻度无动画
- [ ] 写动作确认 e2e 过关：`node tests/test_perf_budget.mjs` D 节全绿
- [ ] 设计系统：`node tests/test_design_system.mjs` 全绿（11 项）
