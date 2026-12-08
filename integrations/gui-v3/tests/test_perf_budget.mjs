/**
 * M8-G3-2 · GUI 打磨验收（质量五条「GUI 精益求精」的可验化身）。
 *
 * 四节，全部只依赖 Node 标准库 + gui-v3 自带的 vite + 本机已有的 Edge/Chrome（零新依赖）：
 *   A. chunk 性能预算：现构建一次（临时 outDir，不碰 dist/），钉死 R8 拆包口径——
 *      首屏业务 chunk（index-*.js）≤ 100KB；22 个懒加载视图各自成块（v3.5.0 起
 *      = 17 + 4 个升格账面应用 + 1 个引擎观测面）；Dashboard
 *      是唯一静态视图（AppWindow.tsx:9-12 的约定）；three 不许回流首屏
 *      （vite.config.ts 头注的教训：动态 import 时 rolldown 仍可能把 three 塞进
 *      首个使用者的 chunk，实测首屏 1009KB）。
 *   B. 暗亮双主题快照：index.css 的 :root（深色默认）与 html[data-appearance='light']
 *      两个 token 块做名字集快照（浅色必须覆盖深色的每一个颜色 token），外加
 *      抽样值快照钉死两套主题真实可分；theme-polish.css 必须存在且被 index.html
 *      引入（浅色修正层的落地证据）。
 *   C. 写动作确认闸门（静态底线）：以 integrations/gui/eco_gui.py 的 ACTIONS risk 表
 *      为真源，gui-v3 源码里凡是 risk=strong 动作的 stage='run' 调用，其所在文件必须
 *      有一只 ui.openDrawer 确认抽屉（「确认」按钮）——circle_write / pack_disable
 *      的既有口径；risk=light 允许直跑（D6 纪律）。这是静态契约回归，文件级粒度
 *      不追变量数据流；交互行为的 e2e 在 D 节补齐。
 *   D. 写动作确认 e2e：headless Edge/Chrome + CDP（Node 自带 WebSocket，零依赖）
 *      驱动 A0 构建产物里的**真前端**。后端用 fetch 桩冒充——桩只注入临时构建的
 *      index.html，源码零改动零残留。走查五件事：GUI 实际能 run 的两个 strong 写
 *      动作各自过闸（记忆包「停用」与圈管理「写入圈配置」——ACTIONS strong 全集里
 *      仅这两个在 gui-v3 有 run 调用，quota_extrude/gate_integrate 等在 Dashboard
 *      只是门位展示名，v2.1 写操作代理去 v0.3）——先弹确认抽屉且 run 为零（闸门
 *      先行）→「确认」后 run 恰一次、toast 报成、抽屉收起；light「启用」不弹抽屉
 *      直达 run（D6）；顺带在真浏览器里抽查双主题 token 计算值（data-appearance
 *      切换 --label 明暗互异）。
 *      浏览器定位：GUI_E2E_BROWSER 环境变量 > 本机 Edge > Chrome；都找不到时
 *      D 节红（A/B/C 静态节不受影响）。
 *
 * 用法: node tests/test_perf_budget.mjs（cwd 不限；路径相对本文件解析）
 */
import assert from 'node:assert'
import { execFileSync, spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..') // gui-v3/
const GUI = path.resolve(ROOT, '..', 'gui') // 服务端（eco_gui.py 与 ACTIONS 真源）

let failed = 0
let total = 0
const check = (label, fn) => {
  total += 1
  try {
    const r = fn()
    if (r instanceof Promise) throw new Error('check() 不收 async——用 await checkA()')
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

/* ══ A. chunk 性能预算（先构建：预算必须量「现在的源码」，不是陈年 dist） ══ */

const BUDGET_BYTES = 100 * 1000 // 十进制 KB（与 vite 报表 kB 同口径）；现值以 A1 实跑行为准（2026-12-07：94,962 B，余 5.0KB）

let entryName = ''
let assets = []
let builtHtml = ''

await checkA('A0 · vite build 可复现（临时 outDir，dist/ 不入库不受扰）', async () => {
  const out = mkdtempSync(path.join(tmpdir(), 'gui-v3-perf-'))
  process.env.GUI_PERF_OUTDIR_KEEP = out // 后续节复用，末尾统一清
  execFileSync(process.execPath,
    [path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js'), 'build', '--outDir', out, '--emptyOutDir'],
    { cwd: ROOT, stdio: ['ignore', 'pipe', 'inherit'] })
  const dir = path.join(out, 'assets')
  assert.ok(existsSync(dir), `构建产物缺 assets/：${dir}`)
  assets = readdirSync(dir)
  builtHtml = readFileSync(path.join(out, 'index.html'), 'utf8')
  const m = builtHtml.match(/src="\/v3\/assets\/(index-[^"]+\.js)"/)
  assert.ok(m, '构建后 index.html 应引用一个 /v3/assets/index-*.js 入口')
  entryName = m[1]
})

check('A1 · 首屏业务 chunk ≤ 100KB（React.lazy 既有口径：vendor/视图按 R8 分组拆走）', () => {
  const bytes = readFileSync(path.join(process.env.GUI_PERF_OUTDIR_KEEP, 'assets', entryName)).length
  console.log(`   首屏业务 chunk ${entryName} = ${bytes} B（预算 ${BUDGET_BYTES} B）`)
  assert.ok(bytes <= BUDGET_BYTES, `首屏业务 chunk 回潮：${bytes} B > ${BUDGET_BYTES} B`)
})

check('A2 · 22 个懒加载视图各自成块（AppWindow 的 LOAD 表 ↔ 产物 chunk 一一对上）', () => {
  // 2026-12-03 起装载改为 LOAD 表 + effect/setState（无 Suspense 双提交）；一视图一动态
  // import 的拆包口径不变，本测继续钉「没有视图被合并回大块」
  // （2026-12-04 用户裁决后 17→21：四个账面升格一级应用，各占一个懒加载视图壳；
  // 2026-12-07 M9 引擎面整面摘除 → 22）
  const lazyNames = [...readFileSync(path.join(ROOT, 'src', 'components', 'AppWindow.tsx'), 'utf8')
    .matchAll(/[a-z]+: \(\) => import\('\.\.\/views\/(\w+)'\)/g)].map(m => m[1])
  assert.strictEqual(lazyNames.length, 22, `lazy 视图应为 22 个，实为 ${lazyNames.length}`)
  for (const name of lazyNames) {
    assert.ok(assets.some(a => a.startsWith(`${name}-`) && a.endsWith('.js')),
      `视图 ${name} 没有自己的 chunk（被静态 import 合并回大块了？）`)
  }
})

check('A3 · Dashboard 是唯一静态视图：不单独成块，且外壳没有第二处静态 import 视图', () => {
  assert.ok(!assets.some(a => a.startsWith('Dashboard-')), 'Dashboard 不该有自己的 chunk（它属于首屏 entry）')
  const offenders = readdirSync(path.join(ROOT, 'src'), { recursive: true })
    .filter(f => String(f).endsWith('.tsx') && !String(f).includes('AppWindow'))
    .filter(f => /from\s+'\.\.\/views\//.test(readFileSync(path.join(ROOT, 'src', f), 'utf8')))
  assert.deepStrictEqual(offenders, [], `AppWindow.tsx:12 约定被破坏，以下文件静态 import 了视图：${offenders}`)
})

check('A4 · three 不回流首屏：entry 无 three 特征串，index.html 不预载 three/three 使用者', () => {
  const entry = readFileSync(path.join(process.env.GUI_PERF_OUTDIR_KEEP, 'assets', entryName), 'utf8')
  assert.ok(!entry.includes('PerspectiveCamera'), 'entry chunk 里出现了 three.js 代码（R8 教训回潮）')
  const preloads = [...builtHtml.matchAll(/<link rel="modulepreload"[^>]*href="\/v3\/assets\/([^"]+)"/g)].map(m => m[1])
  // 预载白名单 = react 运行时 + 外壳共享小块（api/ui 数据层与状态库：被 entry 与懒加载
  // 视图 chunk 共享，rolldown 拆出独立 chunk 并 modulepreload——都在首屏关键路径上，
  // 10KB 级，并行拉取只赚不亏）。多任务/巡航懒加载（2026-12-03）后共享出块的既成事实；
  // 2026-12-06 数据预热（多处动态 import 同一数据层）使 rolldown 的运行时胶水块（~237B）
  // 被剥离并预载——它不是 three/使用者，补进白名单（字节兜底仍拦大块）。
  const bad = preloads.filter(p => !/^(react|api|ui|rolldown-runtime)-/.test(p))
  assert.deepStrictEqual(bad, [], `index.html 预载了非外壳 chunk（three 或其使用者？）：${bad.join(', ')}`)
  // 字节兜底：预载 js 总量 > 350KB = three 级大块混进预载（552KB 必红），白名单改了也拦得住
  let preloadBytes = 0
  for (const p of preloads) preloadBytes += readFileSync(path.join(process.env.GUI_PERF_OUTDIR_KEEP, 'assets', p)).length
  assert.ok(preloadBytes <= 350 * 1000, `modulepreload 总量 ${preloadBytes} B > 350KB——大块混入预载`)
})

/* ══ B. 暗亮双主题快照 ══ */

const cssBlock = (css, selector) => {
  const m = css.match(new RegExp(`${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*\\{([^}]*)\\}`))
  return m ? m[1] : ''
}
const tokensOf = (block) => new Map([...block.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map(m => [m[1], m[2].trim()]))
const indexCss = readFileSync(path.join(ROOT, 'src', 'index.css'), 'utf8')
const dark = tokensOf(cssBlock(indexCss, ':root'))
const light = tokensOf(cssBlock(indexCss, "html[data-appearance='light']"))

check('B1 · 双主题 token 快照：浅色覆盖深色的每一个颜色 token（共享 token 白名单除外）', () => {
  // 字体/动效/模糊半径与明暗无关，只在 :root 定义一次（index.css:13-16、40）
  const SHARED = new Set(['--font', '--font-round', '--mono', '--spring', '--ease', '--glass-blur'])
  const missing = [...dark.keys()].filter(k => !SHARED.has(k) && !light.has(k))
  assert.deepStrictEqual(missing, [], `浅色主题缺 token：${missing.join(', ')}`)
  const extra = [...light.keys()].filter(k => !dark.has(k))
  assert.deepStrictEqual(extra, [], `浅色主题多出深色没有的 token（对称性破坏）：${extra.join(', ')}`)
})

check('B2 · 快照抽样值：两套主题真实可分（明暗各钉三色，值漂移即红）', () => {
  const SNAP = [
    ['--label', '#ffffff', '#000000'],
    ['--tint', '#0a84ff', '#007aff'],
    ['--card-solid', '#1c1c1e', '#ffffff'],
  ]
  for (const [k, d, l] of SNAP) {
    assert.strictEqual(dark.get(k), d, `深色 ${k} 漂移（快照 ${d}）`)
    assert.strictEqual(light.get(k), l, `浅色 ${k} 漂移（快照 ${l}）`)
  }
})

check('B3 · 双主题都有专属微调钩子（dark 墙纸压暗 / light 通知面板在 index.css 各有其位）', () => {
  assert.ok(/html\[data-appearance='dark'\]/.test(indexCss), 'index.css 缺深色专属规则')
  assert.ok(/html\[data-appearance='light'\] \.notif/.test(indexCss), 'index.css 缺浅色 .notif 规则')
})

check('B4 · 浅色修正层在线：theme-polish.css 存在、被 index.html 引入、且真含浅色覆写', () => {
  const p = path.join(ROOT, 'src', 'styles', 'theme-polish.css')
  assert.ok(existsSync(p), '缺 src/styles/theme-polish.css')
  const src = readFileSync(p, 'utf8')
  assert.ok(src.includes("html[data-appearance='light']"), 'theme-polish.css 没有任何浅色专属覆写')
  const html = readFileSync(path.join(ROOT, 'index.html'), 'utf8')
  assert.ok(html.includes('src/styles/theme-polish.css'), 'index.html 没有引入 theme-polish.css')
})

/* ══ C. 写动作确认闸门（静态底线：risk 表真源 = 服务端 ACTIONS；前端契约 = strong 必过确认抽屉） ══ */

const pySrc = readFileSync(path.join(GUI, 'eco_gui.py'), 'utf8')
const riskOf = new Map([...pySrc.matchAll(/"([a-z_0-9]+)":\s*\{[^{}]*?"risk":\s*"(strong|light)"/g)]
  .map(m => [m[1], m[2]]))
assert.ok(riskOf.get('circle_write') === 'strong' && riskOf.get('pack_disable') === 'strong',
  'ACTIONS 真源解析失败（circle_write/pack_disable 应为 strong）——eco_gui.py 结构变了，先修本测的正则')

const SRC = path.join(ROOT, 'src')
const srcFiles = readdirSync(SRC, { recursive: true }).filter(f => /\.(tsx|ts)$/.test(String(f)))

/* 每文件静态画像：能跑哪些动作（文件里出现过的动作名字面量——runAction 的首参
 * 常是三元变量，如 Packs.tsx 的 `p.enabled ? 'pack_disable' : 'pack_enable'`，
 * 字面量全集是保守超集）、是否有 run 阶段调用、是否有确认抽屉。
 * 粒度是**文件级**：不追变量数据流（标准库做不了），同文件「一只抽屉遮多个
 * 动作」或「display 引用名字面量」都会被保守放行/误报——交互行为的逐击打验证
 * 由 D 节真浏览器 e2e 补齐，两节互为表里。 */
const profiles = srcFiles.map(f => {
  const text = readFileSync(path.join(SRC, f), 'utf8')
  return {
    file: String(f),
    text,
    names: [...riskOf.keys()].filter(n => text.includes(`'${n}'`)),
    runCall: /runAction\([^)]*'run'/.test(text),
    drawer: text.includes('ui.openDrawer(') && /确认/.test(text),
  }
})
const callSites = profiles.flatMap(p => [...p.text.matchAll(/runAction\(\s*'([a-z_0-9]+)'\s*,\s*'(dry|run)'/g)]
  .map(m => ({ action: m[1], stage: m[2], file: p.file })))

check('C1 · gui-v3 的每个动作调用都在服务端 ACTIONS 目录里（拼错动作名直接红）', () => {
  const unknown = callSites.filter(c => !riskOf.has(c.action))
  assert.deepStrictEqual(unknown, [], `未知动作调用：${unknown.map(c => `${c.action}@${c.file}`).join(', ')}`)
})

check('C2 · 闸门：凡有 run 调用且能跑 strong 动作的文件，必带确认抽屉（openDrawer + 「确认」）', () => {
  const breach = profiles.filter(p => p.runCall && p.names.some(a => riskOf.get(a) === 'strong') && !p.drawer)
  assert.deepStrictEqual(breach, [],
    `strong 动作绕过确认抽屉直跑：${breach.map(p => p.file).join(', ')}`)
})

check('C3 · 已知 strong 写动作逐个点名在场（circle_write / pack_disable 的确认口径不许消失）', () => {
  for (const a of ['circle_write', 'pack_disable']) {
    const p = profiles.find(p => p.names.includes(a))
    assert.ok(p, `strong 动作 ${a} 在 gui-v3 无任何引用（被删了？契约回退）`)
    assert.ok(p.runCall && p.drawer, `strong 动作 ${a} 所在文件 ${p.file} 缺 run 调用或确认抽屉`)
  }
})

check('C4 · light 动作允许直跑（D6：GUI 只留圈配置/记忆包/幂等重建三类，不写记忆内容）', () => {
  const lights = new Set(profiles.filter(p => p.runCall)
    .flatMap(p => p.names.filter(a => riskOf.get(a) === 'light')))
  assert.ok(['pack_enable', 'core_maintain', 'core_materialize'].every(a => lights.has(a)),
    `light 直跑名单不齐：${[...lights].join(', ')}`)
  console.log(`   light 直跑：${[...lights].sort().join(', ')}`)
})

/* ══ D. 写动作确认 e2e（真浏览器：headless Edge/Chrome + CDP 驱动 A0 的构建产物） ══ */

/** 桩后端：注入临时构建的 index.html（源码零改动），拦截 fetch——
 * /api/v3.2.0/packs 给两包 fixture（demo-strong 启用 → 停用走 strong 闸门；
 * demo-light 停用 → 启用走 light 直跑），/api/v3.2.0/circles/config 给圈配置
 * fixture（Manage 视图拉取后编辑器才有内容，D5 的 dry→确认写入走它），
 * /api/action/* 回 ok 并记账 window.__calls，
 * 其余 /api/* 给空 ok（外壳轮询 fail-open）。顺带种 localStorage 免掉锁屏与新功能引导。 */
/** 引导完成标记按版本判定（lib/ui.tsx guideDone：标记 === OBSERVATORY_VERSION）——桩必须种
 *  当前版本号，否则「新功能介绍」卡片挡在 e2e 前面。取 version.ts 单源，升版不用改本测。 */
const OBS_VERSION = readFileSync(path.join(ROOT, 'src', 'lib', 'version.ts'), 'utf8').match(/OBSERVATORY_VERSION = '([^']+)'/)[1]

const E2E_STUB = `<script>(() => {
  const calls = []
  window.__calls = calls
  const json = (d) => Promise.resolve(new Response(JSON.stringify(d), { headers: { 'Content-Type': 'application/json' } }))
  const packs = { ok: true, packs: [
    { id: 'demo-strong', version: '3.4.2', mode: 'mount', enabled: true, entries: 3, hash_ok: true, provenance: 'e2e', path: 'C:/e2e/demo-strong' },
    { id: 'demo-light', version: '3.4.2', mode: 'mount', enabled: false, entries: 2, hash_ok: true, provenance: 'e2e', path: 'C:/e2e/demo-light' },
  ] }
  const circles = { ok: true, path: 'C:/e2e/circles.json', exists: true, mtime: '2026-12-02T10:00:00', global_budget_chars: 600, circles: [] }
  window.fetch = (input, init) => {
    const url = String(typeof input === 'string' ? input : (input && input.url) || '')
    calls.push({ url, method: String((init && init.method) || 'GET').toUpperCase(), body: String((init && init.body) || '') })
    if (url.indexOf('/api/v3.2.0/packs') >= 0) return json(packs)
    if (url.indexOf('/api/v3.2.0/circles/config') >= 0) return json(circles)
    if (url.indexOf('/api/action/') === 0) {
      let b = {}
      try { b = JSON.parse((init && init.body) || '{}') } catch { /* 桩不挑参数 */ }
      return json({ ok: true, action: url.slice('/api/action/'.length), stage: b.stage || 'run', params: b.params || {} })
    }
    if (url.indexOf('/api/') === 0) return json({ ok: true })
    return Promise.reject(new TypeError('e2e 桩外资源：' + url))
  }
  try {
    localStorage.setItem('eco_v23_lock_boot', '0')
    localStorage.setItem('eco_v23_guide_done', '${OBS_VERSION}')
  } catch { /* 隐私模式：锁屏会挡 e2e，见 D0 红话术 */ }
})()</script>`

/** 本机浏览器定位（GUI_E2E_BROWSER 优先，之后 Edge → Chrome 常见安装位）。 */
const findBrowser = () => {
  const pf = process.env['ProgramFiles(x86)'] ?? 'C:\\Program Files (x86)'
  const pf64 = process.env['ProgramFiles'] ?? 'C:\\Program Files'
  const cand = [
    process.env.GUI_E2E_BROWSER,
    path.join(pf, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    path.join(pf64, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    path.join(pf64, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(pf, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env.LOCALAPPDATA ?? '', 'Google', 'Chrome', 'Application', 'chrome.exe'),
  ].filter(Boolean)
  return cand.find(c => existsSync(c)) ?? null
}

/** 极简 CDP over WebSocket（Node 自带全局 WebSocket）：send = 命令 promise，
 * on = 事件订阅；只够本测导航/取值/点击用。 */
const cdpConnect = (wsUrl) => new Promise((resolve, reject) => {
  let mid = 0
  const pending = new Map()
  const handlers = new Map()
  const ws = new WebSocket(wsUrl)
  ws.onopen = () => resolve({
    send: (method, params = {}) => new Promise((res, rej) => {
      const id = ++mid
      pending.set(id, { res, rej })
      ws.send(JSON.stringify({ id, method, params }))
    }),
    close: () => { try { ws.close() } catch { /* 已断就断 */ } },
  })
  ws.onerror = () => reject(new Error(`CDP WebSocket 连不上：${wsUrl}`))
  ws.onmessage = (ev) => {
    const m = JSON.parse(String(ev.data))
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id)
      pending.delete(m.id)
      m.error ? rej(new Error(`${m.error.message}`)) : res(m.result)
    } else if (m.method && handlers.has(m.method)) for (const fn of handlers.get(m.method)) fn(m.params)
  }
})

const sleep = (ms) => new Promise(r => setTimeout(r, ms))

/** 页面内求值（returnByValue：拿得回普通值；页面抛错要当红处理，不许静默成 undefined）。 */
const evalJs = async (cdp, expr) => {
  const r = await cdp.send('Runtime.evaluate', { expression: expr.replace(/\n\s*/g, ' '), returnByValue: true })
  if (r.exceptionDetails) {
    throw new Error(`页面内求值失败：${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}`)
  }
  return r.result.value
}

/** 轮询等待页面内某条件成立（懒加载 chunk / 异步动作完成都靠它，超时即红）。 */
const waitFor = async (cdp, expr, what, timeoutMs = 20000) => {
  const t0 = Date.now()
  for (;;) {
    if (await evalJs(cdp, expr)) return
    if (Date.now() - t0 > timeoutMs) throw new Error(`等不到 ${what}（超时 ${timeoutMs}ms）`)
    await sleep(150)
  }
}

let cdp = null
let e2eServer = null
let e2eProfile = ''

try {
  await checkA('D0 · 真浏览器启动（headless Edge/Chrome + CDP）：桩后端服构建产物，#/packs 真渲染出记忆包表格', async () => {
    const out = process.env.GUI_PERF_OUTDIR_KEEP
    assert.ok(out && entryName, '依赖 A0 的构建产物（A0 未跑或失败）')

    // ── 静态服：/v3/* → 临时 outDir；index.html 注入 E2E_STUB（真实 UI 代码原样） ──
    const MIME = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml', '.map': 'application/json' }
    e2eServer = http.createServer((req, res) => {
      const rel = new URL(req.url, 'http://127.0.0.1').pathname.replace(/^\/v3\//, '') || 'index.html'
      const abs = path.join(out, rel)
      if (!abs.startsWith(out) || !existsSync(abs) || !statSync(abs).isFile()) { res.writeHead(404).end('not found'); return }
      const body = rel === 'index.html'
        ? Buffer.from(readFileSync(abs, 'utf8').replace('</head>', E2E_STUB + '</head>'))
        : readFileSync(abs)
      res.writeHead(200, { 'Content-Type': MIME[path.extname(abs)] ?? 'application/octet-stream' })
      res.end(body)
    })
    const httpPort = await new Promise((res) => e2eServer.listen(0, '127.0.0.1', () => res(e2eServer.address().port)))

    // ── 起 headless 浏览器：随机空闲端口挂 CDP，/json/list 拿页面级 ws 端点 ──
    const browser = findBrowser()
    assert.ok(browser, '找不到 Edge/Chrome（可用 GUI_E2E_BROWSER 指路）——D 节 e2e 没它跑不了')
    const dbgPort = await new Promise((res) => {
      const s = http.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)) })
    })
    e2eProfile = mkdtempSync(path.join(tmpdir(), 'gui-v3-e2e-'))
    const proc = spawn(browser, [
      '--headless=new', `--remote-debugging-port=${dbgPort}`, '--no-first-run', '--no-default-browser-check',
      '--disable-gpu', '--disable-extensions', `--user-data-dir=${e2eProfile}`, 'about:blank',
    ], { stdio: ['ignore', 'ignore', 'ignore'] })
    e2eServer._e2eProc = proc // teardown 用

    let targets = null
    for (let i = 0; i < 150 && !targets; i++) {
      await sleep(100)
      try {
        const list = await (await fetch(`http://127.0.0.1:${dbgPort}/json/list`)).json()
        const page = list.find(t => t.type === 'page' && t.webSocketDebuggerUrl)
        if (page) targets = page
      } catch { /* 起来之前一直 404/ECONNREFUSED */ }
    }
    assert.ok(targets, `headless 浏览器 15s 内没挂出 CDP（${browser}）`)
    cdp = await cdpConnect(targets.webSocketDebuggerUrl)
    await cdp.send('Page.enable')
    await cdp.send('Page.navigate', { url: `http://127.0.0.1:${httpPort}/v3/#/packs` })

    // 前端真跑起来：懒加载 packs chunk → 表格 = 表头 + 两条 fixture（20s 盖过冷启动）
    await waitFor(cdp, `document.querySelectorAll('.eco-pack-table .tr').length >= 3`, '记忆包表格行')
  })

  await checkA('D1 · 闸门先行：点 strong「停用」只弹确认抽屉，此刻动作调用为零', async () => {
    await evalJs(cdp, `[...document.querySelectorAll('.eco-pack-table .tr')]
      .filter(r => r.textContent.includes('demo-strong')).at(-1)
      .querySelector('button').click()`)
    await waitFor(cdp, `!!document.querySelector('.sheet[role="dialog"]')`, '确认抽屉')
    const title = await evalJs(cdp, `(document.querySelector('.sheet .sheet-title b')||{textContent:''}).textContent`)
    assert.ok(title.includes('停用记忆包'), `抽屉标题不对：${title}`)
    const hasConfirm = await evalJs(cdp,
      `[...document.querySelectorAll('.sheet button')].some(b => b.textContent.includes('确认停用'))`)
    assert.ok(hasConfirm, '抽屉里没有「确认停用」按钮（确认闸门名存实亡）')
    const nActions = await evalJs(cdp, `window.__calls.filter(c => c.url.indexOf('/api/action/') === 0).length`)
    assert.strictEqual(nActions, 0, `抽屉还没确认就有 ${nActions} 次动作调用——闸门被绕过`)
  })

  await checkA('D2 · 确认后放行：「确认停用」→ run 恰一次（stage/params 对）+ toast 报成 + 抽屉收起', async () => {
    await evalJs(cdp, `[...document.querySelectorAll('.sheet button')]
      .find(b => b.textContent.includes('确认停用')).click()`)
    await waitFor(cdp, `(document.querySelector('.isl-toast')||{textContent:''}).textContent.includes('已停用')`, '「已停用」toast')
    const runs = await evalJs(cdp, `JSON.stringify(window.__calls.filter(c => c.url === '/api/action/pack_disable'))`)
    const parsed = JSON.parse(runs)
    assert.strictEqual(parsed.length, 1, `pack_disable run 应恰一次，实为 ${parsed.length}`)
    const body = JSON.parse(parsed[0].body)
    assert.strictEqual(body.stage, 'run', `阶段应是 run，实为 ${body.stage}`)
    assert.strictEqual(body.params.id, 'demo-strong', `参数包 id 应是 demo-strong，实为 ${body.params.id}`)
    assert.strictEqual(await evalJs(cdp, `!!document.querySelector('.sheet')`), false, '成功后抽屉没收起')
  })

  await checkA('D3 · light 动作直跑（D6）：点「启用」不弹抽屉直达 run', async () => {
    await evalJs(cdp, `[...document.querySelectorAll('.eco-pack-table .tr')]
      .filter(r => r.textContent.includes('demo-light')).at(-1)
      .querySelector('button').click()`)
    await waitFor(cdp, `window.__calls.some(c => c.url === '/api/action/pack_enable')`, 'pack_enable run 调用')
    await sleep(300) // 留给可能的抽屉渲染一帧——直跑口径下它不该出现
    assert.strictEqual(await evalJs(cdp, `!!document.querySelector('.sheet')`), false, 'light 动作不该弹确认抽屉')
    const call = JSON.parse(await evalJs(cdp,
      `JSON.stringify(window.__calls.find(c => c.url === '/api/action/pack_enable'))`))
    const body = JSON.parse(call.body)
    assert.strictEqual(body.stage, 'run', `阶段应是 run，实为 ${body.stage}`)
    assert.strictEqual(body.params.id, 'demo-light', `参数包 id 应是 demo-light，实为 ${body.params.id}`)
  })

  await checkA('D4 · 双主题真浏览器抽查：data-appearance 切换，--label 计算值明暗互异', async () => {
    // getComputedStyle 对注册过的 @property 颜色返回 rgb(...)（未注册时是 #fff）——比较前两侧同规
    const normHex = (v) => {
      const s = String(v).trim().toLowerCase()
      const m = s.match(/^rgba?\((\d+)[,\s]+(\d+)[,\s]+(\d+)/)
      if (m) {
        const h = '#' + [m[1], m[2], m[3]].map(x => Number(x).toString(16).padStart(2, '0')).join('')
        return h[1] === h[2] && h[3] === h[4] && h[5] === h[6] ? '#' + h[1] + h[3] + h[5] : h
      }
      return s.replace(/\s+/g, '').replace(/^#([0-9a-f])\1([0-9a-f])\2([0-9a-f])\3$/, '#$1$2$3')
    }
    const prev = await evalJs(cdp, `document.documentElement.dataset.appearance || ''`)
    try {
      await evalJs(cdp, `document.documentElement.dataset.appearance = 'dark'`)
      const darkVal = await evalJs(cdp, `getComputedStyle(document.documentElement).getPropertyValue('--label').trim()`)
      await evalJs(cdp, `document.documentElement.dataset.appearance = 'light'`)
      const lightVal = await evalJs(cdp, `getComputedStyle(document.documentElement).getPropertyValue('--label').trim()`)
      assert.strictEqual(normHex(darkVal), '#fff', `深色 --label 计算值 ${darkVal}（快照 #ffffff）`)
      assert.strictEqual(normHex(lightVal), '#000', `浅色 --label 计算值 ${lightVal}（快照 #000000）`)
      console.log(`   --label：dark ${darkVal} / light ${lightVal}（真浏览器计算值）`)
    } finally {
      await evalJs(cdp, prev ? `document.documentElement.dataset.appearance = ${JSON.stringify(prev)}`
        : `delete document.documentElement.dataset.appearance`)
    }
  })

  await checkA('D5 · 圈管理「写入圈配置」同一 strong 闸门：先弹抽屉且 run 为零（dry 预演放行）→「确认写入」后 run 恰一次', async () => {
    await evalJs(cdp, `location.hash = '#/manage'`) // SPA hashchange 同步（ui.tsx syncFromHash / App.tsx onHash）
    await waitFor(cdp, `(document.querySelector('.eco-json')||{value:''}).value.includes('global_budget_chars')`,
      '圈管理编辑器填入配置（懒加载 manage chunk + config 拉取）')
    await evalJs(cdp, `[...document.querySelectorAll('button')].find(b => b.textContent.includes('校验并写入')).click()`)
    await waitFor(cdp, `!!document.querySelector('.sheet[role="dialog"]')`, '写入圈配置确认抽屉')
    const title = await evalJs(cdp, `(document.querySelector('.sheet .sheet-title b')||{textContent:''}).textContent`)
    assert.ok(title.includes('写入圈配置'), `抽屉标题不对：${title}`)
    const hasConfirm = await evalJs(cdp,
      `[...document.querySelectorAll('.sheet button')].some(b => b.textContent.includes('确认写入'))`)
    assert.ok(hasConfirm, '抽屉里没有「确认写入」按钮（圈配置写闸门名存实亡）')
    // 闸门先行：此刻 run 必须为零；dry 预演（本地校验不写盘，Manage.tsx:103）必须先发生
    const stages = JSON.parse(await evalJs(cdp, `JSON.stringify(window.__calls
      .filter(c => c.url === '/api/action/circle_write')
      .map(c => { try { return JSON.parse(c.body).stage } catch { return '?' } }))`))
    assert.ok(!stages.includes('run'), `抽屉还没确认就有 run：${JSON.stringify(stages)}`)
    assert.ok(stages.includes('dry'), `确认抽屉之前没有 dry 预演（先 dry 后确认的口径被跳过）：${JSON.stringify(stages)}`)
    await evalJs(cdp, `[...document.querySelectorAll('.sheet button')]
      .find(b => b.textContent.includes('确认写入')).click()`)
    await waitFor(cdp, `(document.querySelector('.isl-toast')||{textContent:''}).textContent.includes('圈配置已应用')`,
      '「圈配置已应用」toast')
    const runs = JSON.parse(await evalJs(cdp, `JSON.stringify(window.__calls
      .filter(c => c.url === '/api/action/circle_write')
      .filter(c => { try { return JSON.parse(c.body).stage === 'run' } catch { return false } }))`))
    assert.strictEqual(runs.length, 1, `circle_write run 应恰一次，实为 ${runs.length}`)
    const body = JSON.parse(runs[0].body)
    assert.strictEqual(body.stage, 'run', `阶段应是 run，实为 ${body.stage}`)
    assert.ok(String(body.params.json || '').includes('global_budget_chars'), 'run 参数应携带待写的圈配置 json')
    assert.strictEqual(await evalJs(cdp, `!!document.querySelector('.sheet')`), false, '成功后抽屉没收起')
  })
} finally {
  // ── teardown：杀浏览器树（win 用 taskkill /T）、关静态服、清临时 profile ──
  try { if (cdp) cdp.close() } catch { /* 已断 */ }
  const proc = e2eServer && e2eServer._e2eProc
  if (proc) {
    try {
      process.platform === 'win32'
        ? execFileSync('taskkill', ['/pid', String(proc.pid), '/T', '/F'], { stdio: 'ignore' })
        : proc.kill()
    } catch { /* 进程已退出 */ }
  }
  try { if (e2eServer) e2eServer.close() } catch { /* 已关 */ }
  await sleep(600) // 等浏览器放手 profile 目录（Windows 文件锁）
  try { if (e2eProfile) rmSync(e2eProfile, { recursive: true, force: true }) } catch { /* 锁着就留给系统临时目录 */ }
}

/* ══ 收尾 ══ */

try { rmSync(process.env.GUI_PERF_OUTDIR_KEEP, { recursive: true, force: true }) } catch { /* temp 丢了就丢了 */ }
console.log(`\n${failed ? `❌ ${failed}/${total}` : `✅ ${total}/${total}`} 项通过`)
process.exit(failed ? 1 : 0)
