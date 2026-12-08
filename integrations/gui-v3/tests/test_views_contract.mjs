/**
 * M8-G3-1 · 新视图接账验收（上限表㉖「18 视图 + SLO 面板 + 三层下钻」判据的可验化身）。
 *
 * 四节，全部只依赖 Node 标准库（SSR 渲染借用 gui-v3 自带的 vite + react-dom）：
 *   A. 视图注册契约（23 = 18 基础 + 4 升格账面 + 1 引擎观测面）：ui.tsx 的 ViewId/VIEW_TITLE/
 *      AppWindow 路由三处一致，Dashboard 唯一静态、其余懒加载（与 perf A2 互钉）。
 *      2026-12-07 owner 策展令：4 视图降出主屏、父应用入口承接——bubbles/manage/cost/actions
 *      打 home:false 降出主屏网格（主屏 23 图标收成 19 + 经典版），但注册表/路由/懒加载/
 *      预热/Spotlight 一概不动，各自父视图（圈的视角×2 / Token 三层 / 时间线）里必须有
 *      显式入口承接（无死入口=铁律），A5 钉死。
 *   B. 新视图接账 + 升格对号：四个账面（SLO 面板/审计链/token 三层下钻/activation）
 *      各有 VIEWS_CONTRACT 指标源声明，且被声明的宿主视图真实引入并渲染（接账=看得见）；
 *      v3.5.0 起四账面升格一级应用——契约 id ↔ 宿主 data-panel 锚点 ↔ APP_PANELS.app
 *      ↔ 主屏 APPS 图标四者对得上号（2026-12-04 用户裁决「新增能力必须显影」）。
 *   C. 指标源=账本表白名单（C2）：新账面声明的 tables 必须是核心 ledger.py 里的
 *      既有表；endpoints 必须是 eco_gui.py 真实下发的只读路由；全前端引用的
 *      /api/* 字面量也不许出现服务端不存在的端点。
 *   D. 故障注入看板必红 e2e：临时 SSR 入口把故障账本 fixture 灌进四个新账面
 *      （SLO 违反/链断/常驻超 KPI/激活沉没），renderToString 后断言必红；
 *      健康账本不许假红（告警常响=没有告警）。
 *
 * 用法: node tests/test_views_contract.mjs（cwd 不限；路径相对本文件解析）
 */
import assert from 'node:assert'
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..') // gui-v3/
const REPO = path.resolve(ROOT, '..', '..') // 仓根（发布树=引擎仓根；companion=部署仓根）
const GUI = path.resolve(ROOT, '..', 'gui') // 服务端（eco_gui.py 路由真源）
// 核心锚双候选（同 integrations/gui/collector_v3_2_0.find_eco_core 探测序）：
// 发布树 = 仓根 src/ 在前；companion 布局（v3.2.1 起核心并入 core/ 子目录）
// 随后——GUI 实际探测到的就是这份核心。
const CORE = [path.join(REPO, 'src', 'memory_ecology'),
              path.join(REPO, 'core', 'src', 'memory_ecology')]
  .find(p => existsSync(path.join(p, 'ledger.py')))

let failed = 0
let total = 0
const check = (label, fn) => {
  total += 1
  try {
    fn()
    console.log(`✅ ${label}`)
  } catch (e) {
    failed += 1
    console.log(`❌ ${label} — ${e && e.message}`)
  }
}
const checkA = async (label, fn) => {
  total += 1
  try {
    await fn()
    console.log(`✅ ${label}`)
  } catch (e) {
    failed += 1
    console.log(`❌ ${label} — ${e && e.message}`)
  }
}

const read = (p) => readFileSync(p, 'utf8')
const SRC = path.join(ROOT, 'src')

/* ══ A. 视图注册契约（23 个注册视图 = 18 基础 + 4 升格账面 + 1 引擎观测面，三处一致） ══ */

const uiSrc = read(path.join(SRC, 'lib', 'ui.tsx'))
const viewIdBlock = uiSrc.slice(uiSrc.indexOf('export type ViewId'), uiSrc.indexOf('export const VIEW_TITLE'))
const viewIds = [...viewIdBlock.matchAll(/'([a-z]+)/g)].map(m => m[1])
const titleBlock = uiSrc.slice(uiSrc.indexOf('export const VIEW_TITLE'), uiSrc.indexOf('export type Focus'))
const titles = new Map([...titleBlock.matchAll(/([a-z]+):\s*'([^']*)'/g)].map(m => [m[1], m[2]]))
const appWin = read(path.join(SRC, 'components', 'AppWindow.tsx'))
// 懒加载名单 = AppWindow 的 LOAD 表（每视图一个动态 import）。2026-12-03 实测：
// React.lazy+Suspense 首轮「挂起→重试」双提交背着玻璃壳的布局/光栅要 300-400ms，
// 已改 effect+setState 单提交装载（LazyView）；**chunk 拆分口径不变**——仍是一视图
// 一动态 import，本测与 test_perf_budget A2 继续互钉。
const lazyViews = [...appWin.matchAll(/[a-z]+: \(\) => import\('\.\.\/views\/(\w+)'\)/g)].map(m => m[1])
const routedViews = [...appWin.matchAll(/case '(\w+)': return </g)].map(m => m[1])

check('A1 · 注册视图恰 23 个 = 18 基础 + 4 升格账面 + 1 引擎观测面（ViewId ↔ VIEW_TITLE 一一对应）', () => {
  assert.strictEqual(viewIds.length, 23, `ViewId 应为 23 个，实为 ${viewIds.length}：${viewIds.join(', ')}`)
  assert.deepStrictEqual([...titles.keys()].sort(), [...viewIds].sort(), 'VIEW_TITLE 键与 ViewId 不一致')
  for (const v of ['slo', 'activation', 'audit', 'tiers']) {
    assert.ok(viewIds.includes(v), `升格账面 ${v} 未注册为 ViewId（2026-12-04 用户裁决：新增能力必须显影）`)
  }
  for (const v of ['attachments']) {
    assert.ok(viewIds.includes(v), `引擎观测面 ${v} 未注册为 ViewId（2026-12-04 裁决：允许进阉割版）`)
  }
})

check('A2 · 路由契约：22 个懒加载 + Dashboard 唯一静态（与 test_perf_budget A2 互钉）', () => {
  assert.strictEqual(lazyViews.length, 22, `懒加载视图应为 22 个，实为 ${lazyViews.length}`)
  assert.ok(!lazyViews.includes('Dashboard'), 'Dashboard 不许进 lazy 名单（首屏视图）')
  const expectRouted = viewIds.filter(v => v !== 'dashboard') // dashboard 走 default 分支
  assert.deepStrictEqual(routedViews.sort(), [...expectRouted].sort(), 'AppWindow 路由 case 与 ViewId 不一致')
})

check('A3 · 每个懒加载视图文件真实存在（拼错文件名/删视图直接红）', () => {
  for (const v of lazyViews) {
    assert.ok(existsSync(path.join(SRC, 'views', `${v}.tsx`)), `缺视图文件 src/views/${v}.tsx`)
  }
})

/* 2026-12-07 owner 策展令：4 视图降出主屏、父应用入口承接（主屏 23 图标收成 19 + 经典版）。
 * 降出 ≠ 杀死：ViewId/路由 case/懒加载注册/预热/Spotlight 全保留——只打 home:false
 * 降出标记；父应用里必须有显式入口（无死入口=铁律，孤儿=未交付）。 */
const CURATED_OUT = ['bubbles', 'manage', 'cost', 'actions']
const PARENT_ENTRY = { Circles: ['bubbles', 'manage'], TiersView: ['cost'], Timeline: ['actions'] }

check('A5 · 主屏收敛（2026-12-07 owner 策展令：4 视图降出主屏、父应用入口承接，无死入口）', () => {
  const kitSrc = read(path.join(SRC, 'components', 'kit.tsx'))
  // ① 降出标记：四个视图各自打 home:false（主屏网格来源不再含它们）
  for (const id of CURATED_OUT) {
    assert.ok(new RegExp(`\\{ id: '${id}',[^\\n]*home: false`).test(kitSrc), `${id} 未打 home: false 降出标记`)
  }
  // ② 注册表不删：四视图仍是 APPS 一员（Spotlight 搜索面 / Spotlight 建议 / APP 映射不缩水）
  for (const id of CURATED_OUT) {
    assert.ok(new RegExp(`\\{ id: '${id}',`).test(kitSrc), `${id} 被从注册表 APPS 删除（不许杀视图）`)
    assert.ok(titles.has(id), `${id} 不在 VIEW_TITLE（不许杀视图）`)
  }
  // ③ 主屏两段派生都滤掉 home:false
  assert.ok(/APPS_BASE: AppDef\[\] = APPS\.filter\(a => !a\.isNew && a\.home !== false\)/.test(kitSrc),
    'APPS_BASE 派生没有滤掉 home:false——降出视图还在主屏网格上')
  assert.ok(/APPS_NEW: AppDef\[\] = APPS\.filter\(a => a\.isNew && a\.home !== false\)/.test(kitSrc),
    'APPS_NEW 派生没有滤掉 home:false')
  // ④ 无死入口：每个降出视图的父应用里有显式入口（data-app-jump 锚 + ui.navigate 调用）
  for (const [parent, ids] of Object.entries(PARENT_ENTRY)) {
    const src = read(path.join(SRC, 'views', `${parent}.tsx`))
    for (const id of ids) {
      assert.ok(src.includes(`data-app-jump="${id}"`), `父应用 ${parent}.tsx 缺 ${id} 的显式入口（data-app-jump 锚）`)
      assert.ok(new RegExp(`ui\\.navigate\\('${id}'\\)`).test(src), `父应用 ${parent}.tsx 缺 ui.navigate('${id}')——入口是死的`)
    }
  }
  // ⑤ Spotlight 仍可达：应用搜索面遍历全量 APPS（不筛 home 标记）
  const spotSrc = read(path.join(SRC, 'components', 'Spotlight.tsx'))
  assert.ok(spotSrc.includes('APPS.filter'), 'Spotlight 应用搜索面不再遍历全量 APPS（降出视图在搜索里不可达？）')
})

/* ══ B. 新视图接账 + 升格对号（23 注册视图 = 18 基础 + 4 升格 + 1 引擎面；4 宿主内嵌账面保留） ══ */

// anchor = 账面组件根节点的 data-panel 值（滚动锚点 / 样式列模板 / APP_PANELS 登记键）；
// 与 VIEWS_CONTRACT.id 不是同一命名空间（如 SLO：契约 id=slo-panel，锚点=slo）。
const PANELS = [
  { file: 'SloPanel.tsx', host: 'Gates.tsx', app: 'slo', anchor: 'slo', viewFile: 'SloView.tsx' },
  { file: 'AuditChain.tsx', host: 'Timeline.tsx', app: 'audit', anchor: 'audit-chain', viewFile: 'AuditView.tsx' },
  { file: 'TokenTiers.tsx', host: 'Cost.tsx', app: 'tiers', anchor: 'token-tiers', viewFile: 'TiersView.tsx' },
  { file: 'Activation.tsx', host: 'Inject.tsx', app: 'activation', anchor: 'activation', viewFile: 'ActivationView.tsx' },
]

const contractOf = (file) => {
  const src = read(path.join(SRC, 'views', file))
  const m = src.match(/export const VIEWS_CONTRACT = \{([\s\S]*?)\} as const/)
  assert.ok(m, `${file} 缺 VIEWS_CONTRACT 指标源声明`)
  const pick = (key) => {
    const km = m[1].match(new RegExp(`${key}:\\s*\\[([^\\]]*)\\]`))
    assert.ok(km, `${file} 的 VIEWS_CONTRACT.${key} 解析失败`)
    return [...km[1].matchAll(/'([^']+)'/g)].map(x => x[1])
  }
  const id = m[1].match(/id:\s*'([^']+)'/)
  const host = m[1].match(/host:\s*'([^']+)'/)
  assert.ok(id && host, `${file} 的 VIEWS_CONTRACT.id/host 解析失败`)
  return { id: id[1], host: host[1], endpoints: pick('endpoints'), tables: pick('tables') }
}

const contracts = PANELS.map(p => ({ ...p, c: contractOf(p.file) }))

check('B1 · 四个新账面各有 VIEWS_CONTRACT（id 唯一、声明宿主与指标源）', () => {
  const ids = contracts.map(x => x.c.id)
  assert.strictEqual(new Set(ids).size, 4, `新账面 id 应互异：${ids.join(', ')}`)
  for (const p of contracts) {
    assert.ok(p.c.endpoints.length > 0, `${p.c.id} 没有声明任何指标源端点`)
    assert.ok(p.c.tables.length > 0, `${p.c.id} 没有声明任何指标源表`)
  }
})

check('B2 · 接账=看得见：每个新账面被声明的宿主视图真实引入并渲染', () => {
  for (const p of contracts) {
    const name = p.file.replace('.tsx', '')
    const hostSrc = read(path.join(SRC, 'views', p.host))
    assert.ok(hostSrc.includes(`from './${name}'`), `${p.host} 没有引入 ${p.file}——新账面没有接进观测舱`)
    assert.ok(hostSrc.includes(`<${name}`), `${p.host} 引入了 ${p.file} 但没有渲染它`)
    assert.ok(viewIds.includes(p.c.host), `${p.c.id} 声明的宿主 ${p.c.host} 不是注册视图`)
  }
})

check('B3 · 升格对号：契约 id ↔ 宿主锚点 ↔ 升格应用 ↔ 独立视图壳，单源对得上号', () => {
  // APP_PANELS（ui.tsx）= 宿主 → 分区 → 升格应用 的唯一登记处：⋯菜单双入口与
  // Spotlight 命令都从它取；这里拿它对 VIEWS_CONTRACT（账面组件自己声明的 id/宿主）。
  const panelBlock = uiSrc.slice(uiSrc.indexOf('export const APP_PANELS'))
  const reg = [...panelBlock.matchAll(/(\w+): \[\{ anchor: '([^']+)', name: '([^']+)', ico: '([^']+)', app: '([^']+)' \}\]/g)]
    .map(m => ({ host: m[1], anchor: m[2], name: m[3], ico: m[4], app: m[5] }))
  assert.strictEqual(reg.length, 4, `APP_PANELS 应登记 4 条宿主→分区→升格应用，实为 ${reg.length}`)
  for (const p of contracts) {
    const name = p.file.replace('.tsx', '')
    const panelSrc = read(path.join(SRC, 'views', p.file))
    assert.ok(panelSrc.includes(`data-panel="${p.anchor}"`), `${p.file} 的锚点不是 data-panel="${p.anchor}"（滚动锚点/样式列模板都靠它）`)
    const r = reg.find(x => x.anchor === p.anchor)
    assert.ok(r, `${p.anchor} 没有登记进 APP_PANELS（宿主分区 ↔ 升格应用断链）`)
    assert.strictEqual(r.host, p.c.host, `${p.anchor}：APP_PANELS 宿主 ${r.host} ≠ VIEWS_CONTRACT.host ${p.c.host}`)
    assert.strictEqual(r.app, p.app, `${p.anchor}：APP_PANELS.app 应为 ${p.app}，实为 ${r.app}`)
    assert.strictEqual(r.name, titles.get(r.app), `${r.app}：APP_PANELS 名「${r.name}」≠ VIEW_TITLE「${titles.get(r.app)}」`)
    assert.ok(viewIds.includes(r.app), `升格应用 ${r.app} 不是注册视图`)
    // 独立视图壳渲染的是**同一个**账面组件（口径单源：两处不许各画一套账）
    const viewSrc = read(path.join(SRC, 'views', p.viewFile))
    assert.ok(viewSrc.includes(`from './${name}'`), `${p.viewFile} 没有引入账面组件 ${p.file}`)
    assert.ok(viewSrc.includes(`<${name}`), `${p.viewFile} 引入了 ${p.file} 但没有渲染它`)
    assert.ok(lazyViews.includes(p.viewFile.replace('.tsx', '')), `升格视图 ${p.viewFile} 不在 AppWindow 懒加载名单`)
  }
})

check('B4 · 显影=有图标+有标签：升格账面 + 引擎观测面都在 kit 的 isNew 分组里，字形真实存在，主屏分组渲染', () => {
  const kitSrc = read(path.join(SRC, 'components', 'kit.tsx'))
  const iconsSrc = read(path.join(SRC, 'lib', 'icons.tsx'))
  const appsNew = [...kitSrc.matchAll(/\{ id: '(\w+)', name: '([^']+)', ico: '(\w+)'[^\n]*isNew: true/g)]
    .map(m => ({ id: m[1], name: m[2], ico: m[3] }))
  // 「v3.5.0 新增」组 = 四个升格账面 + 获准的引擎观测面附件管线（2026-12-04 裁决；
  // M9 引擎面已于 2026-12-07 整面摘除，从本名单同步移除）
  const expectNew = [...contracts.map(p => p.app), 'attachments']
  assert.deepStrictEqual(appsNew.map(a => a.id).sort(), expectNew.sort(),
    `kit.tsx isNew 名单应恰为 ${expectNew.join(', ')}，实为：${appsNew.map(a => a.id).join(', ')}`)
  for (const a of appsNew) {
    assert.strictEqual(a.name, titles.get(a.id), `${a.id}：主屏标签「${a.name}」≠ VIEW_TITLE「${titles.get(a.id)}」`)
    assert.ok(new RegExp(`^\\s*${a.ico}: '<`, 'm').test(iconsSrc), `图标字形 ${a.ico} 不存在于 icons.tsx（主屏会画成空图标）`)
  }
  // 主屏：基础应用与新增应用分两段渲染，新增段带「vX.Y.Z 新增」组名（版本号取 version.ts）
  const homeSrc = read(path.join(SRC, 'components', 'HomeScreen.tsx'))
  assert.ok(homeSrc.includes('APPS_BASE.map(') && homeSrc.includes('APPS_NEW.map('), 'HomeScreen 没有按 APPS_BASE / APPS_NEW 分两段渲染应用网格')
  assert.ok(/aria-label=\{`\$\{OBSERVATORY_VERSION_TAG\} 新增`\}/.test(homeSrc), '新增分组的组名不是取自 OBSERVATORY_VERSION_TAG（版本号双写）')
})

check('B5 · 底牌面零显影（2026-12-04 裁决：两个未获允许的引擎面，解禁时随裁决同步改本测）：无视图 / 无图标 / 无页面文案', () => {
  // 2026-12-04 用户裁决：附件管线已允许进阉割版（从禁词表移除、由 B4 正向钉住）；
  // M9 引擎面（原与附件管线同批放行）已于 2026-12-07 整面摘除（登记见 gui-v3/README.md）——
  // 本条只剩**未获允许**的引擎面（禁词表即裁决落地处，生产源码全净）。
  const bannedIds = ['models', 'modelmanager', 'evolve']
  const bannedCopy = ['模型管理', '模型档案', '自进化', '五步账']
  const leakedIds = viewIds.filter(v => bannedIds.includes(v))
  assert.deepStrictEqual(leakedIds, [], `禁建面被注册成了视图：${leakedIds.join(', ')}`)
  const kitSrc = read(path.join(SRC, 'components', 'kit.tsx'))
  const leakedApps = bannedIds.filter(id => new RegExp(`id: '${id}'`).test(kitSrc))
  assert.deepStrictEqual(leakedApps, [], `禁建面被登记成了主屏应用：${leakedApps.join(', ')}`)
  const files = readdirSync(SRC, { recursive: true }).filter(f => /\.(tsx|ts)$/.test(String(f)))
  const leaked = []
  for (const f of files) {
    const text = readFileSync(path.join(SRC, f), 'utf8')
    for (const w of bannedCopy) if (text.includes(w)) leaked.push(`${w} @ ${f}`)
  }
  assert.deepStrictEqual(leaked, [], `禁建面写进了页面源码（文案/入口）：${leaked.join('；')}`)
})

/* ══ C. 指标源=账本表白名单（C2：指标全部出自账本既有表） ══ */

// 表白名单真源 = 核心账本模块自建的表（GUI 探测到的就是这份 ledger.py）；
// R4 五账一形起 gate_log 等五账 = ledger_events 上的兼容视图（_LEGACY_VIEWS
// 动态建，无静态 CREATE TABLE）——白名单 = 实体表 ∪ 兼容视图名两源并读。
const LEDGER_TABLES = new Set([
  ...[...read(path.join(CORE, 'ledger.py')).matchAll(/CREATE TABLE IF NOT EXISTS (\w+)/g)].map(m => m[1]),
  ...[...read(path.join(CORE, 'ledger.py')).matchAll(/^    "(\w+)": \(/gm)].map(m => m[1]),
])
assert.ok(['gate_log', 'inject_event', 'cost', 'hit', 'hit_agg'].every(t => LEDGER_TABLES.has(t)),
  '账本表白名单解析失败（gate_log/inject_event/cost/hit/hit_agg 应在内）——core ledger.py 结构变了先修本测')

// 服务端只读路由真源 = eco_gui.py 的 GET 分发（等值路由 + v3.2.0 子路由）
const guiPy = read(path.join(GUI, 'eco_gui.py'))
const SERVED = new Set()
for (const m of guiPy.matchAll(/if api == "([^"]+)"/g)) SERVED.add('/api/' + m[1])
for (const m of guiPy.matchAll(/"([a-z/.]+)":\s*lambda/g)) SERVED.add('/api/v3.2.0/' + m[1])
for (const m of guiPy.matchAll(/sub == "([^"]+)"/g)) SERVED.add('/api/v3.2.0/' + m[1])

check('C1 · 新账面 tables ⊆ 账本既有表（自造表/引用未来表直接红）', () => {
  const bad = contracts.flatMap(p => p.c.tables.filter(t => !LEDGER_TABLES.has(t)))
    .map(t => `${t}（不在核心 ledger.py）`)
  assert.deepStrictEqual(bad, [], `新账面引用了账本里不存在的表：${bad.join(', ')}`)
})

check('C2 · 新账面 endpoints ⊆ 服务端真实下发的只读路由', () => {
  const bad = contracts.flatMap(p => p.c.endpoints.filter(e => !SERVED.has(e)))
  assert.deepStrictEqual(bad, [], `新账面引用了服务端不存在的端点：${bad.join(', ')}`)
})

check('C3 · 全前端 /api/* 字面量 ⊆ 服务端路由（22 面共用的取数通道不许有幻端点）', () => {
  const files = readdirSync(SRC, { recursive: true }).filter(f => /\.(tsx|ts)$/.test(String(f)))
  const unknown = []
  for (const f of files) {
    const text = readFileSync(path.join(SRC, f), 'utf8')
    for (const m of text.matchAll(/['"`](\/api\/[^'"`]+)['"`]/g)) {
      const base = m[1].split('?')[0]
      if (base.includes('*')) continue // 头注/注释里的通配写法（/api/*）不是真调用
      if (!SERVED.has(base) && !base.startsWith('/api/action/')) unknown.push(`${base} @ ${f}`)
    }
  }
  assert.deepStrictEqual(unknown, [], `前端引用了服务端不存在的端点：${unknown.join(', ')}`)
})

/* ══ D. 故障注入看板必红 e2e（SSR 渲染：故障账本 → 必红；健康账本 → 不许假红） ══ */

let e2e = null
let e2eTrunc = null

await checkA('D0 · 临时 SSR 入口可构建（vite --ssr，产物与入口都落临时处，源码零残留）', async () => {
  // 账本 fixture：healthy / faulted 各一套——故障注入 = 灌入坏账，看板必须变红
  const gateOk = {
    gate: 'gate1', name: '门① 写入整合', total: 246, effective: 52, expected_count: 12,
    last_action: 'ADD', last_ts: '2026-11-25T10:00:00', age_days: 0.5, dead: false,
    kind: 'ok', reason: '', expect: 'ADD',
  }
  const gateBad = {
    ...gateOk, effective: 3, last_ts: '2026-11-16T10:00:00', age_days: 9.5,
    dead: true, kind: 'stale', reason: '最后有效动作距今 9.5 天（阈值 3）',
  }
  const logsOk = {
    rows: [
      { table: 'gate', ts: '2026-11-25T10:00:00', action: 'ADD', target: 'demo', note: '' },
      { table: 'quota', ts: '2026-11-24T10:00:00', action: 'promote', target: 'demo', note: '' },
      { table: 'gate', ts: '2026-11-23T10:00:00', action: 'EXTRUDE', target: 'old', note: '' },
    ],
    counts: { gate_log: 10, quota_log: 5 },
  }
  const logsBad = {
    rows: [
      { table: 'gate', ts: '', action: '', target: 'demo', note: '' }, // 链环被抹
      { table: 'quota', ts: '2026-11-24T10:00:00', action: 'promote', target: 'demo', note: '' },
      { table: 'gate', ts: '2026-11-23T10:00:00', action: 'EXTRUDE', target: 'old', note: '' },
    ],
    counts: { gate_log: 0 }, // 对账不平：展示 2 行 > 账面 0 行
  }
  // 对账锚 fixture（collector.eco_logs earliest/window 字段的视图侧契约，
  // M8-G3 组修必改 2026-11-26——锚红/锚平此前零 e2e 覆盖，红逻辑被删均静默）：
  // 展示窗装得下全量（win.total 3 ≤ win.limit 300）时，窗口内最早链环 ts 必须
  // 等于 SQL min(ts)（earliest），不等 = 下发链路丢行 → 必红。
  const anchorOk = { gate_log: '2026-11-23T10:00:00', quota_log: '2026-11-24T10:00:00' }
  const anchorBad = { gate_log: '2026-11-22T10:00:00', quota_log: '2026-11-24T10:00:00' }
  const winFull = { limit: 300, total: 3 }
  const cost = (over) => ({
    rows: [], has_split: true, catalog_chars: 100, tools_schema: 50, system_prompt: 80,
    worst_messages: over ? 5 : 1, worst_chars: over ? 2000 : 300,
    total_messages: 1, total_chars: 300,
    kpi: { max_messages: 3, max_chars: 1200, applies_to: '本插件注入源（eco-*）' },
    over_kpi: over, kpi_known: true,
  })
  const inj = (dead) => ({
    sources: [
      { source: 'eco-catalog', events: 10, chars: 3000, items: 30, tokens: 1500, avg_chars: 300 },
      { source: 'eco-load', events: 4, chars: 800, items: 4, tokens: 400, avg_chars: 200 },
    ],
    total_events: 14, dead_rate: dead ? 0.75 : 0.2, reload_rate: dead ? 0.1 : 0.6,
    recent: [], kpi: { max_messages: 3, max_chars: 1200 },
  })

  const entry = path.join(ROOT, '__views_e2e.entry.tsx')
  const outDir = path.join(ROOT, '.vite-cache', 'views-e2e')
  writeFileSync(entry, `\
import { renderToString } from 'react-dom/server'
import SloPanel from './src/views/SloPanel'
import AuditChain from './src/views/AuditChain'
import TokenTiers from './src/views/TokenTiers'
import Activation from './src/views/Activation'

const GATES_OK = ${JSON.stringify({ gates: [gateOk], dead_count: 0, stale_days: 3, status: 'ok', notes: [], materialized: true, detail: 5 })}
const GATES_BAD = ${JSON.stringify({ gates: [gateBad], dead_count: 1, stale_days: 3, status: 'degraded', notes: [], materialized: true, detail: 5 })}
const LOGS_OK = ${JSON.stringify(logsOk)}
const LOGS_BAD = ${JSON.stringify(logsBad)}
const ANCHOR_OK = ${JSON.stringify(anchorOk)}
const ANCHOR_BAD = ${JSON.stringify(anchorBad)}
const WIN_FULL = ${JSON.stringify(winFull)}
const COST_OK = ${JSON.stringify(cost(false))}
const COST_BAD = ${JSON.stringify(cost(true))}
const INJ_OK = ${JSON.stringify(inj(false))}
const INJ_BAD = ${JSON.stringify(inj(true))}

export function renderAll() {
  return [
    { id: 'slo', ok: renderToString(<SloPanel data={GATES_OK} />), bad: renderToString(<SloPanel data={GATES_BAD} />) },
    { id: 'audit-chain', ok: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} />), bad: renderToString(<AuditChain rows={LOGS_BAD.rows} counts={LOGS_BAD.counts} />) },
    { id: 'audit-anchor', ok: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} earliest={ANCHOR_OK} win={WIN_FULL} />), bad: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} earliest={ANCHOR_BAD} win={WIN_FULL} />) },
    // db-down 必红（M8-G3 组修必改 2026-11-26）：eco.db 打不开/被锁/损坏
    // （db_up=false）的读失败不得长得像「还没有账本行」的干净空态——bad
    // fixture 正是「读失败 + 空行表」的 collector 原始下发形状。
    { id: 'audit-dbdown', ok: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} dbUp />), bad: renderToString(<AuditChain rows={[]} counts={{}} dbUp={false} />) },
    // readErr 消费分支（M8-G3 第3轮评审必改 2026-12-02）：db_up=true +
    // read_err 非空（建连后读失败：被锁超时/损坏）——D5 只钉了 db_up=false
    // 半边，这条红逻辑被删时仅 collector 层单测能拦，视图侧必须有自己的 e2e。
    { id: 'audit-readerr', ok: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} dbUp />), bad: renderToString(<AuditChain rows={[]} counts={{}} dbUp readErr="database is locked" />) },
    // 删整表通道（M8-G3 第3轮评审必改 2026-12-02）：vanished=会话内曾
    // count>0 而今归零——DROP 整表与「还没建账」单次响应同形（counts 0/
    // earliest 空/read_err 空），两枚对账锚只拦改/丢部分行；collector 高水位
    // 对比补发，视图必红且不得渲染干净空账。
    { id: 'audit-vanished', ok: renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts} dbUp />), bad: renderToString(<AuditChain rows={[]} counts={{ gate_log: 0, quota_log: 0, distill_log: 0, review_log: 0 }} dbUp vanished={['gate_log']} />) },
    { id: 'token-tiers', ok: renderToString(<TokenTiers cost={COST_OK} inj={INJ_OK} />), bad: renderToString(<TokenTiers cost={COST_BAD} inj={INJ_OK} />) },
    { id: 'activation', ok: renderToString(<Activation inj={INJ_OK} />), bad: renderToString(<Activation inj={INJ_BAD} />) },
  ]
}

// 对账锚的截尾跳过分支单独出口：total > limit（窗口装不下全量）时锚查必须
// 跳过——锚不平也跳过（截尾窗没有全量可比，这是设计边界不是漏报）。
export function anchorTrunc() {
  return renderToString(<AuditChain rows={LOGS_OK.rows} counts={LOGS_OK.counts}
    earliest={ANCHOR_BAD} win={{ limit: 2, total: 3 }} />)
}
`)
  try {
    execFileSync(process.execPath,
      [path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js'), 'build', '--ssr',
        path.basename(entry), '--outDir', path.relative(ROOT, outDir)],
      { cwd: ROOT, stdio: ['ignore', 'pipe', 'inherit'] })
    const outFile = path.join(outDir, '__views_e2e.entry.js')
    assert.ok(existsSync(outFile), 'SSR 产物缺失')
    const mod = await import(pathToFileURL(outFile).href)
    e2e = mod.renderAll()
    e2eTrunc = mod.anchorTrunc()
  } finally {
    rmSync(entry, { force: true })
    rmSync(outDir, { recursive: true, force: true })
  }
  assert.ok(Array.isArray(e2e) && e2e.length === 8, `SSR 应渲染 8 个用例，实为 ${e2e && e2e.length}`)
})

check('D1 · 故障注入看板必红：故障账本灌入各新账面后 data-violated=1 且有告警块', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const notRed = e2e.filter(x => !/data-violated="1"/.test(x.bad))
  assert.deepStrictEqual(notRed.map(x => x.id), [], `故障注入后没有变红：${notRed.map(x => x.id).join(', ')}`)
  for (const x of e2e) {
    assert.ok(x.bad.includes('eco-alarm'), `${x.id} 变红了但没有告警块（红得不可见？）`)
  }
})

check('D2 · 健康账本不许假红：健康账本灌入各新账面后 data-violated=0 无告警', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const falseAlarm = e2e.filter(x => /data-violated="1"/.test(x.ok))
  assert.deepStrictEqual(falseAlarm.map(x => x.id), [],
    `健康账本被画红（告警常响=没有告警）：${falseAlarm.map(x => x.id).join(', ')}`)
  for (const x of e2e) {
    assert.ok(!x.ok.includes('eco-alarm'), `${x.id} 健康态却渲染了告警块`)
  }
})

check('D3 · 对账锚必红走真路：earliest ≠ 展示窗最早 ts 时红且报「对账锚不平」', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const anchor = e2e.find(x => x.id === 'audit-anchor')
  assert.ok(anchor, 'audit-anchor 用例缺失')
  assert.ok(/data-violated="1"/.test(anchor.bad), '锚不平未变红（红逻辑被删/走错分支？）')
  assert.ok(anchor.bad.includes('对账锚不平'), '锚红没有报「对账锚不平」（报因失真）')
})

check('D4 · 对账锚截尾跳过：win.total > win.limit 时不误红（设计边界非漏报）', () => {
  assert.ok(typeof e2eTrunc === 'string' && e2eTrunc, 'D0 未产出 anchorTrunc 结果')
  assert.ok(!/data-violated="1"/.test(e2eTrunc) && !e2eTrunc.includes('对账锚不平'),
    '截尾窗锚不平被误红（跳过分支失效）')
})

check('D5 · 读失败必红：db_up=false 不得长得像空账（M8-G3 组修必改 2026-11-26）', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const dbdown = e2e.find(x => x.id === 'audit-dbdown')
  assert.ok(dbdown, 'audit-dbdown 用例缺失')
  assert.ok(/data-violated="1"/.test(dbdown.bad), 'db 打开失败未变红（必红通道被删/走错分支？）')
  assert.ok(dbdown.bad.includes('eco-alarm'), '读失败红了但没有告警块')
  assert.ok(dbdown.bad.includes('打不开'), '读失败红没有报「打不开」（报因失真）')
  assert.ok(!dbdown.bad.includes('还没有账本行'), '读失败仍渲染「还没有账本行」空态——对账视图把坏账当干净空账')
  // 健康库（dbUp=true）不得假红：必红通道只对 db_up=false / read_err 非空开火
  assert.ok(/data-violated="0"/.test(dbdown.ok), 'dbUp=true 的健康账本被画红')
})

check('D6 · readErr 必红走真路：db_up=true + read_err 非空不得长得像空账（M8-G3 组修必改 2026-12-02）', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const readerr = e2e.find(x => x.id === 'audit-readerr')
  assert.ok(readerr, 'audit-readerr 用例缺失')
  assert.ok(/data-violated="1"/.test(readerr.bad), 'read_err 非空未变红（红逻辑被删/走错分支？）')
  assert.ok(readerr.bad.includes('读失败'), 'readErr 红没有报「读失败」（报因失真）')
  assert.ok(!readerr.bad.includes('还没有账本行'), 'readErr 仍渲染「还没有账本行」空态——读失败被当成干净空账')
  assert.ok(/data-violated="0"/.test(readerr.ok), '健康账本（readErr 缺席）被画红')
})

check('D7 · 删整表必红：vanished 在场不得渲染干净空账（M8-G3 组修必改 2026-12-02）', () => {
  assert.ok(e2e, 'D0 未产出 SSR 结果')
  const vanished = e2e.find(x => x.id === 'audit-vanished')
  assert.ok(vanished, 'audit-vanished 用例缺失')
  assert.ok(/data-violated="1"/.test(vanished.bad), 'vanished 未变红（删整表通道被删/走错分支？）')
  assert.ok(vanished.bad.includes('归零'), 'vanished 红没有报「归零」（报因失真）')
  assert.ok(!vanished.bad.includes('还没有账本行'), 'vanished 仍渲染「还没有账本行」空态——删整表被当成还没建账')
  assert.ok(/data-violated="0"/.test(vanished.ok), '健康账本（vanished 缺席）被画红')
})

/* ══ 收尾 ══ */

console.log(`
视图契约覆盖：${viewIds.length} 注册视图（18 基础 + ${contracts.length} 升格账面 + 1 引擎观测面）；宿主内嵌分区 ${contracts.length} 处保留；
主屏 ${viewIds.length - CURATED_OUT.length} 图标 + 经典版（2026-12-07 owner 策展令：${CURATED_OUT.join('/')} 4 视图降出，父应用入口承接）`)
console.log(`${failed ? `❌ ${failed}/${total}` : `✅ ${total}/${total}`} 项通过`)
process.exit(failed ? 1 : 0)
