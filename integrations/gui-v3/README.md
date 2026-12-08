# 记忆生态 · 观测舱 v5 · v3.5.0（integrations/gui-v3）

**液态玻璃（Liquid Glass）版 · 当前发布版**——把观测舱做成一台「iOS / iPadOS」：
锁屏 → 主屏 → 应用，每个观测视图各自是一个 App，外壳尽可能复刻 iOS 的交互与视觉语言。

**版本号与核心对齐 3.5.0**（目录 `gui-v3`，路由 `/v3/`——`/v3/` 是应用代号不动，`/` 也指到这里；交付代号「观测舱 v5」）。
GUI 组件版本自 v3.4.0 起并入产品版本线，由 `python -m memory_ecology version`
与 `package.json` / `index.html` 标题一起校验。

## 视图

共 **23 个视图**（2026-12-07 owner 策展令：副圈详情 / 圈管理 / 成本面板 / 动作日志 **4 视图降出主屏网格**——
主屏 23 图标收成 19 + 经典版，注册表 / Spotlight / 路由 / 懒加载 / 预热一概不动，各自父应用里有显式入口承接，无死入口：
副圈详情、圈管理 →「圈的视角」工具行；成本面板 →「Token 三层」；动作日志 →「时间线」filters 行）：

- **原有九视图**：驾驶舱 / 记忆库 / 经验笔记 / 技能星图 / 血缘谱系 / 候选孵化 / 时间线 / 体检 / 动作日志
- **v3.2.0 新增七视图**：四门实况 / 圈的视角 / 注入观测 / 记忆包 / 圈管理 / 成本面板 / 急救箱
- **多生态圈**：副圈详情（`bubbles`）
- **v3.5.0 升格四视图**（2026-12-04 用户裁决「新增能力必须显影」）：SLO 面板 / Activation 账面 /
  审计链 / Token 三层——原先是四个宿主应用里的内嵌账面（二级页），现升格为一级应用图标，
  主屏单独成组「v3.5.0 新增」；宿主内的内嵌分区与 ⋯菜单「本页分区」入口**原样保留**，
  两处共用同一个账面组件与同一条取数通道，口径不分支。
- **v3.5.0 引擎观测面**（2026-12-04 底牌边界裁决）：附件管线——
  只读观测视图，进主屏「v3.5.0 新增」组、Spotlight 与标签栏；账本面未接线时如实标注
  「端点已接 · 采集未接线」，不假造数据。~~技能健康~~ **已摘除（skill_health 转核心侧，v3.5.1 回归）**
  （2026-12-07 owner 终裁：观测面板整面下架，视图/端点/入口/图标/文案/测试同步摘净）。
  未获允许的其余引擎面登记 v3.5.1 满血版，
  本版全站零入口 / 零图标 / 零文案（契约测试 B5 钉死）。

新七视图走 `/api/v3.2.0/*`（读 dsh 根），旧九视图继续走 `/api/*`（读 Hermes 根）。
**两边口径不混算**，每个视图角标都写明来源。

> 注：`/api/v3.2.0/*` 是**接口前缀**（历史命名），不是 GUI 版本号——GUI 现在是 3.5.0，
> 前缀保持不动以免破坏既有端点契约。

- `src/lib/api.ts`：旧根数据层（九个旧视图）
- `src/lib/api_v3_2_0.ts`：新根数据层（七个新视图）
- `src/lib/version.ts`：**观测舱版本文案的单源常量**（Settings / Sheets 都引用它，
  避免每次发版手改多处还漏）
- localStorage 键 `eco_v23_*`（沿用，避免用户设置丢失），与其他四套前端隔离。

## 历史版本

`gui-v2` / `gui-v2.1` / `gui-v2.2` / `gui-v2.3` 全部保留（路由 `/v2/`、`/v2.1/`、`/v2.2/`、`/v2.3/` 仍可用），
但**只有 `gui-v3` 是发布入口**。桌面快捷方式指向 `启动生态观测舱v3.2.0.pyw`
（**文件名保留**：它被发布链白名单与历史文档引用，改名会牵动发布物清单；
用户可见文案已是 v3.5.0（观测舱 v5））。

## 访问

```sh
# 观测舱服务（8788）在跑即可：
http://127.0.0.1:8788/v3/          # 当前发布版
http://127.0.0.1:8788/             # 同上（默认入口 = 最新版）

npm run dev     # http://localhost:5178/v3/（/api 代理到 8788）
npm run build   # tsc -b && vite build → dist/（dist 不入库）
```

> **改 `base` 的坑**：`vite.config.ts` 里的 `base` 必须与目录/路由一致。
> 从 gui-v2.3 复制时忘了改这一行，产出的 index.html 仍引用 `/v2.3/assets/*.js`，
> 于是 `/v3/` 白屏（资源 404），但构建成功、服务返回 200，很难一眼看出。

## iOS 元素 → 观测舱功能 对照

| iOS 元素 | 实现 | 映射到观测舱 |
|---|---|---|
| 锁定屏幕 | `components/Centers.tsx` LockScreen | 大字时钟 + 体检/水位仪表 + 最近通知；单击 / 上滑 / 任意键解锁（设置里可关） |
| 状态栏 | `components/StatusBar.tsx` | Wi-Fi = 8788 连通；信号格 = cron 近 7 天失败数；电池 = 体检评分；左侧时间开通知中心，右侧开控制中心 |
| 灵动岛 | 同上 Island | toast 在岛上展开；有告警时显示铃铛+数量；点击展开生态摘要（评分环/水位/快照/fps） |
| 主屏小组件 + 图标 + Dock | `components/HomeScreen.tsx` | 体检评分 / 记忆水位 / 告警 / 生态计数四个小组件；图标角标 = 各应用告警数；Dock 末尾显示最近使用 |
| 应用启动/返回动画 | `components/AppWindow.tsx` | 从图标位置 clip-path 放大启动，返回时缩回图标 |
| 大标题 + 悬浮玻璃导航 | 同上 | 返回按钮 / 刷新 / 导出（分享菜单）/ 更多（多任务、巡航、诊断、快捷键…） |
| iOS 26 悬浮标签栏 | 同上 TabBar | Dock 应用常驻 + 当前应用；下滑收缩为单胶囊；右侧独立搜索按钮 |
| Home 条 | 同上 HomeIndicator | 单击/上滑回主屏，双击多任务 |
| 底部卡片（Sheet） | `components/Sheets.tsx` | 替代 v2.2 侧抽屉：L2/经验/候选详情；背后应用缩小退后；拖把手下滑关闭 |
| 控制中心 | `components/Centers.tsx` | 连接模块（服务/写入方/检索 CLI/巡检）、生态卡、深浅色、锁定、字号/动效竖滑块、墙纸、多任务、待机、急救箱、导出 |
| 通知中心 | 同上 | 五源告警聚合（cron 失败/记忆越线/候选/报告 P0/悬空引用），可拷贝/去处理/本次会话忽略 |
| Spotlight | `components/Spotlight.tsx` | v2.2 顶栏三模式检索 + Ctrl+K 命令面板合一：搜应用、搜操作、回车走只读 CLI 检索 |
| 多任务 | `components/Switcher.tsx` | 最近使用的应用卡片横排；点开、上划关闭 |
| StandBy 待机 / 巡航 | 同上 | v2.2 「固定大屏」→ StandBy；「轮播九视图」保留 |
| 设置 App | `views/Settings.tsx` | iPad 双栏：墙纸 / 显示与亮度 / 动效 / 通知 / 锁定屏幕 / 关于本机 / 帮助 / 其他版本 |
| 新功能介绍 | `components/Sheets.tsx` WhatsNew | 替代 v2.2 五步引导；首次解锁后弹出，按版本判定（localStorage 标记存版本号，升版重弹一次）；v3.5.0 起内容 = 本版新增清单（四升格应用 / 四门 SLO / 版本身份） |

## 液态玻璃实现要点

- `components/kit.tsx` 的 `<Glass>`：四层结构 = 折射层（`backdrop-filter` + SVG `feDisplacementMap` 位移滤镜 `#lg-refract`）
  + 着色层 + 高光边（内阴影模拟镜面边缘，指针位置驱动高光 `--gx/--gy`）+ 内容层。
- 墙纸 = 纯 CSS 多层模糊光斑缓慢漂移（5 套：极光/晨曦/深海/暮光/石墨），离线可用。
- 配色 = iOS 系统色两套（`html[data-appearance=light|dark]`，支持跟随系统）；v1/v2 语义 token（`--panel/--text/--accent`…）
  在 `index.css` §1 统一映射到 iOS token，所以九视图类名不改就换上 iOS 组件语言（分段控件、圆角卡片、胶囊标签、iOS 列表）。
- 动效强度三档（同一套时长 token，升档只加质感不加等待）：「轻」= 即时（时长/延迟归零）；
  「中」= 有过渡、无环境动效（关墙纸漂移/水流动效/微光）；「满」= 全量。
  时长/缓动/错峰在 `index.css` 的 `--dur-* / --ease-* / --delay-step`，组件与 JS 只读 token。
- 设计系统验收：`node tests/test_design_system.mjs`——时长上限、深浅对比度、写死色登记表、
  五条主流程 × 三档 × 深浅两色的真浏览器计时（与 `npm test` 同文，run_tests.py 的 gui-design 组）。

## Known Gaps（明说没做的）

- **折射位移只在 Chromium 内核生效**（Edge/Chrome/Electron/Tauri-WebView2）；其余浏览器退化为磨砂模糊。
  3D 应用（技能星图 / 血缘 / 时间线）上的玻璃关掉了位移折射——画布每帧重绘，逐帧滤镜代价过高。
- **写通道仍未做**：同 v2.x，急救箱/重跑/挤出/采纳全部代理到 v0.3。
- **3D 特效未按 iOS 重着色**：Nebula/BlackHole/LineageView 原样承载（技能星图改为沉浸式全屏）。
- **主屏只有一页**，没有图标拖拽排序 / 文件夹 / 小组件编辑。
- **SF Pro 字体未内置**（版权），Windows 上回退 Segoe UI Variable / 微软雅黑。

## 已知边界（v3.5.0 收口 / v3.5.1 攻关债）

- **low（默认档）冷首开无新帧停顿**：`low/light 开窗#0` 实测 rAF maxGap **186.6ms**
  （headed 140/173ms 复现；无 >50ms 主线程长任务；内容可见 58–61ms、事件法结束
  244–247ms；第 2 次起 10–20ms）。归因=玻璃层/整窗冷栅格（本机 GPU 路径），
  非主线程任务。2026-12-06 用户裁决登记 **v3.5.1 攻关债**，本轮不动产品代码；
  攻关方向=玻璃层冷栅格（候选：受控预挂载/常驻预热层，均须产品评审）。
  已试非降档路径均负收益：lite overview（去 510KB `candidates.items`）173ms、
  `will-change:backdrop-filter`+`contain` 83–270ms、静态玻璃预热层 119–256ms；
  隐藏真实 AppWindow 预热可到 40–47ms，但属预挂载（本轮不做）。
- **medium/full 过渡打磨**：本机生产直测首开 maxGap 100–193ms、官方 C1 墙钟
  385–559ms（事件法 maxEndTime 200ms、墙钟超时=headless 节流/轮询），同登记
  v3.5.1 债；禁止以移除/简化模糊、降透明度、去掉图标放大来换时延（用户铁令）。
- **验收口径**：`tests/test_design_system.mjs` C1 双轨——low 严格
  首帧≤200/内容≤250/结束≤300；medium/full 墙钟 2×≤600 + 事件法 maxEndTime≤300；
  低档冷首开 gap 单列为**债务指标**，断言 ≤250ms 防恶化（理想 ≤50ms，不冒充达标），
  两个数字都打印。

## 构建体积（R8 拆包，2026-11-05）

历史上全部 18 视图静态 import，首屏吃下整个应用**单 chunk 1009 KB**（three.js 占 552 KB），
而 three 只被 3 个 3D 视图用、且 `Timeline` 默认形态（星系视界）静态引 `BlackHole`，
于是连"打开驾驶舱"都要先下载完 3D 引擎。

现在的口径（改之前先看，别改回去）：

- 视图一律 `React.lazy` + `<Suspense>`（`AppWindow.tsx`），只有 `Dashboard` 保持静态
  import——它是首屏默认视图，动态加载会多一跳白屏。
- `vite.config.ts` 的 `codeSplitting.groups` 显式分三块：`react`（React 运行时）、
  `three`（three.js + addons）、`charts`（自家 SVG 图表生成器）。
  **不要**改成"所有 node_modules 一个 vendor"——那只是换个名字继续首屏 700 KB。
- 实测：首屏入口 `index-*.js` 97 KB + `react-*.js` 219 KB（gzip 合计 ~101 KB），
  `three-*.js` 552 KB 只在进 3D 视图时拉。验收脚本：`D:\work\_eco_cdp_check.mjs`
  （CDP 逐视图验「chunk 到位 + 真的渲染出来」，18/18）。
- `chunkSizeWarningLimit: 800` 是给 three 单块用的；调小会一直红。

## 依赖安装

`node_modules` 必须在本目录**正常 `npm install`**（有 `package-lock.json` 锁版本）。
2026-10-30 曾用 Junction 指向 `D:\archive\...\gui-v2\node_modules` 临时救急，隐患是：
归档目录是"只进不出"的冷备，`npm install` / 装包会**写穿联接改到归档里的另一个前端**；
且归档一旦移动，构建直接崩。2026-11-05 已改回正常安装（35 包，`npm install` 24s）。
