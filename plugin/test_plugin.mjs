/**
 * eco-memory-dsh 断言集（v3.2.0 · C5：每条闭环一个可执行检查）。
 *
 * 不依赖模型会话：用 stub ctx 驱动 apply()，**真实调用 Python 核心**。
 *
 * 覆盖：
 *   T2   warm 目录文本在两次 assembly 之间**字节不变**（成本命门）
 *   T3   `agent/created` 触发整合，条目进入目录（**不是** agent/session-start——那个事件
 *        在 dsh 0.2.1-rc.x 上根本不存在，监听它是静默死代码）
 *   T3b  重复触发不产生重复条目
 *   T4   间隔门控生效（连续事件不重复记账）
 *   T5   memory_load / memory_search 返回可读结果
 *   T6   fail-open：解释器缺失 / 核心缺失 / 根只读，都不抛异常
 *   T7   注入写审计账本
 *   T8   多圈隔离（作用域遮蔽段）+ 无 cwd 降级
 *   T9   目录体积受字符预算硬约束
 *   T11  渲染口径与核心 `retrieve.render_catalog_text` **逐字节一致**（防双口径漂移）
 *   T12  section 注册带 `interpolate:false`（否则目录里的 {{...}} 会让装配抛错）
 *   T13  turn-stopping 维护：agent 忙（runMaintenance 抛错）时安全跳过
 *   T14  物化文件 schema 不符 → 不注入（宁可少注入，不可注入旧格式）
 *
 * 运行：node test_plugin.mjs
 */
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, existsSync, readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SRCPATH = path.join(HERE, '..', 'src');
const PY = process.env.ECO_PYTHON || 'python';

// ── stub ctx ────────────────────────────────────────────────────────────
function makeCtx() {
  const cap = { sections: {}, tools: {}, handlers: {}, logs: [] };
  const logger = {
    info: (m) => cap.logs.push(['info', m]),
    warn: (m) => cap.logs.push(['warn', m]),
    debug: (m) => cap.logs.push(['debug', m]),
  };
  const ctx = {
    logger,
    systemPrompt: {
      section: (reg) => { cap.sections[reg.name] = reg; return () => {}; },
    },
    tools: { register: (def) => { cap.tools[def.name] = def; return () => {}; } },
    on: (ev, fn) => { (cap.handlers[ev] ||= []).push(fn); return () => {}; },
  };
  return { ctx, cap };
}

/** 直接调核心 CLI（与插件走同一个入口）。 */
function core(args, root, env) {
  const out = execFileSync(PY, ['-m', 'memory_ecology', '--root', root, ...args], {
    encoding: 'utf8',
    env: { ...process.env, PYTHONPATH: SRCPATH, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8', ...(env || {}) },
  });
  return JSON.parse(out.trim().split(/\r?\n/).pop());
}

const results = [];
async function test(name, fn) {
  try {
    await fn();
    results.push([name, 'ok', '']);
    console.log(`ok   ${name}`);
  } catch (e) {
    results.push([name, 'FAIL', e.message]);
    console.log(`FAIL ${name}\n     ${e.message}`);
  }
}
const settle = (ms = 1500) => new Promise((r) => setTimeout(r, ms));

/** 轮询等待条件成立。v3.4.2 满载复测的教训：核心调用都是子进程（apply 启动链
 *  /materialize/packs 快照），固定 sleep 在机器繁忙时必然超窗——T8「alpha 尾段
 *  缺自己的条目」与 T15「packs 段内容：''」都是这么假红的（同一棵树空载 30/30）。
 *  条件 = 被断言的数据本身已落盘/已就绪，而不是"睡了多久"。 */
async function waitFor(label, fn, timeoutMs = 60000, stepMs = 200) {
  const t0 = Date.now();
  for (;;) {
    let ok = false;
    try { ok = await fn(); } catch { ok = false; }
    if (ok) return;
    if (Date.now() - t0 > timeoutMs) {
      throw new Error(`等待超时（${Math.round(timeoutMs / 1000)}s）：${label}`);
    }
    await new Promise((r) => setTimeout(r, stepMs));
  }
}

/** 等物化产物落盘且含预期内容（boot 的 syncView 是带 20s 超时的子进程，
 *  写完 .eco/catalog/<scope>.json 才更新插件侧缓存——文件就绪即缓存就绪）。 */
const waitForCatalog = (scope, re) => waitFor(
  `catalog ${scope} 出现且匹配 ${re}`,
  () => existsSync(path.join(root, '.eco', 'catalog', scope + '.json'))
    && re.test(readFileSync(path.join(root, '.eco', 'catalog', scope + '.json'), 'utf8')));

// ── 主流程 ──────────────────────────────────────────────────────────────
const tmp = mkdtempSync(path.join(os.tmpdir(), 'eco-plugin-'));
const root = path.join(tmp, 'root');

process.env.ECO_HOME = root;
process.env.PYTHONPATH = SRCPATH;
process.env.ECO_PYTHON = PY;

const { apply, __test__ } = await import('./index.js');
const { ctx, cap } = makeCtx();
await apply(ctx, { reconcileIntervalMs: 0, maintenanceIntervalMs: 0, catalogLimit: 20 });

const GLOBAL_SECTION = () => cap.sections['eco:catalog'];

await test('T6 初始化后目录段被注册（name/order/interpolate）', () => {
  const s = GLOBAL_SECTION();
  assert.ok(s, 'section 未注册');
  assert.equal(s.name, 'eco:catalog');
  assert.ok(s.order >= 9000, 'order 应排在交付物引用之后');
  assert.equal(s.interpolate, false, 'interpolate 必须为 false（否则 {{...}} 会让装配抛错）');
  assert.equal(typeof s.text, 'function');
});

await test('空目录时 warm 段为空串（不注入噪音）', () => {
  assert.equal(GLOBAL_SECTION().text({}), '');
});

core(['deposit', '--session', 'test', '--text', '第一条可检索的经验', '--kind', 'lesson'], root);
core(['deposit', '--session', 'test', '--text', '第二条事实', '--kind', 'semantic'], root);

await test('T3 agent/created 触发整合，条目进入目录', async () => {
  const h = cap.handlers['agent/created']?.[0];
  assert.ok(h, '未订阅 agent/created');
  h({ agent: { session: { header: { cwd: '' } }, ctx: { systemPrompt: { section: () => {} } } }, source: 'startup' });
  await settle();
  const text = GLOBAL_SECTION().text({});
  assert.match(text, /记忆目录/, `目录未生成：${JSON.stringify(text)}`);
  assert.match(text, /第一条可检索的经验/);
});

await test('T3x 不再订阅不存在的事件 agent/session-start（死代码回归）', () => {
  assert.equal(cap.handlers['agent/session-start'], undefined,
    '又订阅了 agent/session-start —— 该事件在 dsh 0.2.1-rc.x 上不存在，是静默死代码');
  assert.ok(cap.handlers['agent/turn-stopping'], '未订阅 turn-stopping（唯一的维护时机）');
});

await test('T2 warm 目录文本在两次 assembly 之间字节不变', () => {
  const a = GLOBAL_SECTION().text({});
  const b = GLOBAL_SECTION().text({});
  assert.equal(a, b);
  assert.ok(a.length > 0);
});

await test('T9 目录体积受字符预算硬约束', () => {
  const text = GLOBAL_SECTION().text({});
  const lines = text.split('\n').filter(Boolean);
  assert.ok(lines.length <= 21, `行数 ${lines.length} 超限`);
  assert.ok(text.length <= 750, `字符数 ${text.length} 超过预算 600+头部`);
});

await test('T11 渲染口径与核心逐字节一致（防双口径漂移）', () => {
  // **必须带一条 ≥120 字符的长条目**：否则永远走不到截断分支，省略号口径就测不到
  // （变异实测：把 `…` 改成 `...`，夹具全短时 T11 仍然全绿）。
  core(['deposit', '--session', 't11', '--text',
    '长条目夹具：' + '这一段用于触发目录渲染的行截断与省略号口径。'.repeat(6),
    '--kind', 'semantic'], root);
  core(['gate', '1'], root);
  const payload = core(['catalog', '--limit', '20', '--max-chars', '0'], root);
  const longItem = (payload.items || []).find((it) => (it.chars || 0) >= 120);
  assert.ok(longItem, '夹具里没有 ≥120 字符的条目，测不到截断');
  assert.ok(String(longItem.line).endsWith('…'),
    `长条目没有用 U+2026 截断：${JSON.stringify(String(longItem.line).slice(-8))}`);
  assert.ok(!String(longItem.line).includes('...'), '用了 ASCII 三个点而不是省略号');

  const jsText = __test__.renderCatalog(payload, 20);
  const pyText = execFileSync(PY, ['-c',
    'import sys,json;sys.path.insert(0,sys.argv[1]);'
    + 'from memory_ecology import retrieve;'
    + 'p=json.loads(sys.stdin.read());'
    // 必须走 buffer：Windows 上 print() 会把 \n 翻成 \r\n，那会让"逐字节一致"变成
    // "跨平台不一致"，掩盖真正要防的格式漂移
    + 'sys.stdout.buffer.write(retrieve.render_catalog_text(p).encode("utf-8"))',
    SRCPATH], { encoding: 'utf8', input: JSON.stringify(payload) });
  assert.equal(jsText, pyText, 'JS 与 Python 的目录渲染不一致');
  assert.ok(jsText.includes('…'), 'JS 侧渲染丢了省略号');
});

let firstId = '';
await test('T5 memory_load 返回正文', async () => {
  const m = GLOBAL_SECTION().text({}).match(/mem-\d{8}-[0-9a-f]{8}/);
  assert.ok(m, '目录里没有可用的 id');
  firstId = m[0];
  const out = await cap.tools.memory_load.execute({ id: firstId });
  assert.match(out.result, /第一条可检索的经验|第二条事实/);
});

await test('T5b memory_load 未命中给出可读提示', async () => {
  const out = await cap.tools.memory_load.execute({ id: 'mem-nope' });
  assert.match(out.result, /没有这条记忆|读取失败|只读降级/);
});

await test('T10 memory_search 能找回目录里没有的条目', async () => {
  core(['deposit', '--session', 't', '--text', '冷门条目：量子色动力学与胶子禁闭', '--kind', 'semantic'], root);
  core(['gate', '1'], root);
  const out = await cap.tools.memory_search.execute({ query: '胶子禁闭', limit: 3 });
  assert.match(out.result, /命中 \d+ 条/);
  assert.match(out.result, /量子色动力学/);
});

await test('T10b memory_search 有命中就返回可 load 的 id', async () => {
  const out = await cap.tools.memory_search.execute({ query: '可检索', limit: 3 });
  const m = out.result.match(/mem-\d{8}-[0-9a-f]{8}/);
  assert.ok(m, `检索结果里没有 id：${out.result}`);
  const loaded = await cap.tools.memory_load.execute({ id: m[0] });
  assert.match(loaded.result, /可检索/);
});

await test('T3b 重复触发不产生重复条目', async () => {
  const before = core(['catalog', '--limit', '50'], root).total;
  const h = cap.handlers['agent/created'][0];
  h({ agent: { session: { header: { cwd: '' } }, ctx: { systemPrompt: { section: () => {} } } }, source: 'resume' });
  await settle();
  const after = core(['catalog', '--limit', '50'], root).total;
  assert.equal(after, before, `条目数变化：${before} -> ${after}`);
});

await test('T7 目录注入写入审计账本（source=eco-catalog）', async () => {
  const dbPath = path.join(root, 'eco.db');
  assert.ok(existsSync(dbPath), '账本不存在');
  const probe = execFileSync(PY, ['-c',
    'import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);'
    + 'print(c.execute("select count(*) from inject_event where source=\'eco-catalog\'").fetchone()[0]);c.close()',
    dbPath], { encoding: 'utf8' });
  assert.ok(Number(probe.trim()) >= 1, '目录注入没有写审计行');
});

await test('T14 物化文件 schema 不符时不注入（fail-open）', async () => {
  const p = path.join(root, '.eco', 'catalog', 'global.json');
  const saved = execFileSync(PY, ['-c', 'import sys;print(open(sys.argv[1],encoding="utf-8").read())', p],
    { encoding: 'utf8' });
  writeFileSync(p, JSON.stringify({ ok: true, schema: 999, items: [{ id: 'x', kind: 'a', line: 'b' }] }), 'utf8');
  try {
    // 触发一次物化读取（agent/created 会 readCatalogSync）
    const a = { session: { header: { cwd: '' } }, ctx: { systemPrompt: { section: () => {} } } };
    cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
    await settle(600);
    // 全局段仍是旧内容（未被 999 schema 污染）
    assert.doesNotMatch(GLOBAL_SECTION().text({}), /^- x │/m, '旧 schema 的物化文件被注入了');
  } finally {
    writeFileSync(p, saved, 'utf8');
  }
});

// **H1 回归**：旧实现把维护塞进 `agent.runMaintenance()`，而宿主在
// `agent/turn-stopping` 派发时 phase **必然**是 running → `runMaintenance`
// 必抛 → catch 只 debug → `gate all` 结构性从不执行（门②③④ 全哑）。
// 这条用例原来断言"抛错时安全跳过"，**等于把 bug 当成了规格**。
// 现在改为：即使宿主换了 API / 抛错，维护也必须真的排进串行链并跑完四门。
await test('T13 turn-stopping：不再依赖 runMaintenance，四门必须真的跑', async () => {
  const h = cap.handlers['agent/turn-stopping'][0];
  let called = 0;
  const busy = {
    runMaintenance: () => { called += 1; throw new Error('agent "x" already has active work'); },
  };
  await h({ agent: busy });   // 不应抛
  assert.equal(called, 0,
    '仍在调用 agent.runMaintenance —— turn-stopping 时它必抛，门②③④ 会继续全哑');

  // 四门的日志表必须真的出现行（这是"门在跑"的唯一硬证据）
  const probe = execFileSync(PY, ['-c',
    'import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);'
    + 'print(",".join("%s=%d" % (t, c.execute("select count(*) from "+t).fetchone()[0])'
    + ' for t in ("quota_log","distill_log","review_log")));c.close()',
    path.join(root, 'eco.db')], { encoding: 'utf8' }).trim();
  assert.doesNotMatch(probe, /(quota_log|distill_log|review_log)=0\b/,
    `turn-stopping 之后四门账本仍有空表：${probe}`);
});

// ── fail-open ───────────────────────────────────────────────────────────
await test('T6b 解释器不可用时不抛异常且不注入', async () => {
  const saved = process.env.ECO_PYTHON;
  process.env.ECO_PYTHON = path.join(tmp, 'no-such-python');
  const mod = await import(`./index.js?bust=${Date.now()}`);
  const { ctx: c2, cap: cap2 } = makeCtx();
  await mod.apply(c2, {});
  const s = cap2.sections['eco:catalog'];
  assert.ok(!s || s.text({}) === '', '解释器不可用时仍注入了内容');
  assert.ok(cap2.logs.some(([lvl]) => lvl === 'warn'), '降级没有留下告警日志');
  process.env.ECO_PYTHON = saved;
});

await test('T6c 显式 core 路径坏掉时回退到包内 src（不静默失效）', async () => {
  const saved = process.env.ECO_CORE;
  process.env.ECO_CORE = path.join(tmp, 'nope.py');
  const mod = await import(`./index.js?bust=${Date.now() + 1}`);
  const { ctx: c3, cap: cap3 } = makeCtx();
  await mod.apply(c3, { corePath: path.join(tmp, 'nope.py') });
  const s = cap3.sections['eco:catalog'];
  assert.ok(s, '仍应注册段（fail-open）');
  assert.match(s.text({}), /记忆目录/,
    '显式 core 路径坏掉后没有回退到包内 src —— 会变成"装了但永远不工作"');
  process.env.ECO_CORE = saved;
});

// ── T8 多圈（注入拓扑 v2：副圈走 pre-step 尾段，per-agent 挂载桶）────────
function fakeAgent(cwd, id = '') {
  return {
    id,
    session: { header: { cwd } },
    ctx: { systemPrompt: { section: () => {} } },
  };
}

/** 驱动 pre-step：返回插件追加的 eco:circle 尾段消息数组（无追加 → []）。 */
async function circleTailOf(agent) {
  const h = cap.handlers['agent/pre-step'][0];
  const out = await h({ agent, signal: undefined }, async () => ({ kind: 'enter', messages: [] }));
  if (!out || out.kind !== 'enter') return [];
  return (out.messages || []).filter((m) => m?.source?.sections?.[0]?.name === 'eco:circle');
}

await test('T8 不同项目圈看到各自的尾段目录，且都包含全局条目', async () => {
  core(['deposit', '--session', 't', '--text', '全局约定：提交前必须跑全套测试', '--kind', 'lesson'], root);
  core(['deposit', '--session', 't', '--text', '项目甲：部署用 blue-green', '--kind', 'procedural', '--scope', 'proj-alpha'], root);
  core(['deposit', '--session', 't', '--text', '项目乙：数据库固定用 sqlite', '--kind', 'semantic', '--scope', 'proj-beta'], root);
  // **圈路由必须由核心声明**（不是插件按目录名猜）。
  // 这是安全修复：按 basename 判圈会让 `D:/work/alpha` 看到 `alpha` 圈的机密。
  const cfg = {
    global_budget_chars: 600,
    circles: [
      { id: 'proj-alpha', match: { cwd_prefix: ['D:/proj-alpha'] }, budget_chars: 600 },
      { id: 'proj-beta', match: { cwd_prefix: ['D:/proj-beta'] }, budget_chars: 600 },
    ],
  };
  const cw = core(['circles-write', '--json', JSON.stringify(cfg)], root);
  assert.ok(cw.ok, JSON.stringify(cw));
  core(['gate', '1'], root);

  // 真实顺序：数据先存在 → 会话边界物化 + 刷新路由表 → agent 创建时同步读文件
  cap.handlers['agent/created'][0]({
    agent: { id: 'boot', session: { header: { cwd: '' } }, ctx: { systemPrompt: { section: () => {} } } },
    source: 'resume',
  });
  // boot 的 syncView 是子进程：等 alpha/beta 的目录文件真的写好（含各自条目）
  // 再建 a/b——文件未就绪时 agent/created 的同步兜底读（index.js readCatalogSync）
  // 拿到 null，尾段只剩全局段，假红「缺自己的条目」。
  await waitForCatalog('proj-alpha', /blue-green/);
  await waitForCatalog('proj-beta', /sqlite/);
  await settle(2500);

  const a = fakeAgent('D:/proj-alpha', 'agent-a');
  const b = fakeAgent('D:/proj-beta', 'agent-b');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  cap.handlers['agent/created'][0]({ agent: b, source: 'startup' });
  await settle(1200);

  const ta = (await circleTailOf(a)).map((m) => m.content[0].text).join('\n');
  const tb = (await circleTailOf(b)).map((m) => m.content[0].text).join('\n');

  assert.match(ta, /blue-green/, `alpha 尾段缺自己的条目：${ta}`);
  assert.match(ta, /全局约定/, 'alpha 尾段缺全局条目');
  assert.doesNotMatch(ta, /sqlite/, `alpha 看到了 beta 的记忆：${ta}`);

  assert.match(tb, /sqlite/, `beta 尾段缺自己的条目：${tb}`);
  assert.match(tb, /全局约定/, 'beta 尾段缺全局条目');
  assert.doesNotMatch(tb, /blue-green/, `beta 看到了 alpha 的记忆：${tb}`);
});

await test('T8x 未声明的目录**不会**按目录名猜出一个圈（安全回归）', async () => {
  // 这是审查抓到的跨圈泄漏：配置里只有 proj-alpha/proj-beta，
  // 若插件按 basename 判圈，`D:/work/alpha` 就会被判成圈 alpha 并注入其机密。
  const a = fakeAgent('D:/work/alpha', 'agent-x');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  await settle(400);
  const msgs = await circleTailOf(a);
  assert.equal(msgs.length, 0,
    '未声明的目录被按目录名判成了圈 —— 会泄漏别的圈的记忆');
});

await test('T8b 尾段快照消息契约 + 内容未变更时零注入', async () => {
  const a = fakeAgent('D:/proj-alpha', 'agent-a');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  const first = await circleTailOf(a);
  assert.ok(first.length === 1, `尾段应恰一条消息：${first.length}`);
  assert.equal(first[0].source.form, 'snapshot');
  assert.equal(first[0].source.sections[0].name, 'eco:circle');
  assert.equal(first[0].content[0].type, 'text');
  // 变更才注入：同 agent 内容没变 → 不再追加
  const again = await circleTailOf(a);
  assert.equal(again.length, 0, `内容未变更却重复注入了尾段：${again.length}`);
});

await test('T8c 无 cwd 的 agent 无尾段（降级为全局段）', async () => {
  const c = fakeAgent('', 'agent-c');
  cap.handlers['agent/created'][0]({ agent: c, source: 'startup' });
  const msgs = await circleTailOf(c);
  assert.equal(msgs.length, 0, '无圈 agent 不应有尾段');
});

await test('T8v attach/detach：显式挂载的圈进尾段，分离即停', async () => {
  const a = fakeAgent('', 'agent-attach');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  // 未声明的圈：核心 fail-closed 拒绝
  const bad = await cap.tools.memory_circle_attach.execute({ circle: 'ghost-circle' });
  assert.match(bad.result, /挂载被拒绝/, `未声明圈应被拒绝：${bad.result}`);
  // 挂载 proj-alpha（已声明）→ 下一次 pre-step 出现其条目
  const ok = await cap.tools.memory_circle_attach.execute({ circle: 'proj-alpha' });
  assert.match(ok.result, /已挂载/, `声明圈应挂载成功：${ok.result}`);
  const tail = (await circleTailOf(a)).map((m) => m.content[0].text).join('\n');
  assert.match(tail, /blue-green/, `挂载后尾段应包含该圈条目：${tail}`);
  // 分离 → 尾段停止（内容变化后不再含该圈）
  const off = await cap.tools.memory_circle_detach.execute({ circle: 'proj-alpha' });
  assert.match(off.result, /已分离/, `分离应成功：${off.result}`);
  const tail2 = (await circleTailOf(a)).map((m) => m.content[0].text).join('\n');
  assert.doesNotMatch(tail2, /blue-green/, `分离后尾段仍包含该圈：${tail2}`);
});

await test('T8w 跨圈命中落账：挂载圈的命中进 circle_hit 并被 circles-stats 聚合', async () => {
  const a = fakeAgent('D:/proj-beta', 'agent-hit');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  const ok = await cap.tools.memory_circle_attach.execute({ circle: 'proj-alpha' });
  assert.match(ok.result, /已挂载/, JSON.stringify(ok));
  // suggest 按 **distinct id** 计数（二轮安全测试：同一 id 反复检索能伪造
  // 建议挂载）——所以这里要命中 ≥3 条不同的 alpha 条目才到建议阈值
  core(['deposit', '--session', 't', '--text', '项目甲第二条：回滚用 canary-3355', '--kind', 'procedural', '--scope', 'proj-alpha'], root);
  core(['deposit', '--session', 't', '--text', '项目甲第三条：监控用 lighthouse-4466', '--kind', 'semantic', '--scope', 'proj-alpha'], root);
  core(['gate', '1'], root);
  const terms = ['blue-green', 'canary-3355', 'lighthouse-4466'];
  for (const q of terms) {
    const r = await cap.tools.memory_search.execute({ query: q, scope: 'proj-alpha', limit: 5 });
    assert.match(r.result, new RegExp(q), `挂载后应能检索挂载圈：${r.result}`);
  }
  await settle(600);
  const stats = core(['circles-stats'], root);
  const row = (stats.rows || []).find((x) => x.routed === 'proj-beta' && x.scope === 'proj-alpha');
  assert.ok(row && row.hits >= 3, `跨圈命中没有落账：${JSON.stringify(stats)}`);
  assert.ok(row.distinct >= 3, `distinct 计数不对：${JSON.stringify(row)}`);
  assert.equal(row.suggest, true, 'distinct 达到阈值应标记 suggest');
});

// ── T8u 无圈会话检索限界（质量门①安全测试探测 4 的修复钉）─────────────
await test('T8u 无圈会话检索显式限 global：看不到任何圈的条目', async () => {
  const a = fakeAgent('', 'agent-unrouted');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  // proj-alpha 的条目在 T8 已入库；无圈会话不带 scope 检索 → 只查 global
  const r = await cap.tools.memory_search.execute({ query: 'blue-green', limit: 10 });
  assert.match(r.result, /没有命中/,
    `无圈会话检索到了圈的条目（全库直通旁路）：${r.result}`);
  // 全局条目仍可达
  const g = await cap.tools.memory_search.execute({ query: '全局约定', limit: 10 });
  assert.match(g.result, /全局约定/, '无圈会话连全局都查不到 = 关过头了');
});

// ── T8s 子目录 cwd 路由（质量门①审查 P1：circleOf 逗号表达式 bug）──────
await test('T8s 声明前缀的子目录 cwd 能路由到圈（前缀最长匹配真实生效）', async () => {
  const a = fakeAgent('D:/proj-alpha/sub/deeper', 'agent-sub');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  // 观测点：路由成功 → 工具侧默认 scope=proj-alpha → 能查到 alpha 条目；
  // 路由失败（旧 bug）→ state.circle='' → --scope global → 查不到
  const r = await cap.tools.memory_search.execute({ query: 'blue-green', limit: 10 });
  assert.match(r.result, /blue-green/,
    `子目录 cwd 没路由到圈（circleOf 前缀匹配失效）：${r.result}`);
});

// ── T8l1 多 agent L1（质量门①审查 P1：L1 状态必须 per-agent）──────────
await test('T8l1 第二个 agent 也能收到 L1 常驻段首轮注入', async () => {
  const memDir = path.join(root, 'memories');
  writeFileSync(path.join(memDir, 'MEMORY.md'), '跨 agent 的常驻约定 Unicorn-9000\n', 'utf8');
  const drive = async (agent) => {
    const h = cap.handlers['agent/pre-step'][0];
    const out = await h({ agent, signal: undefined }, async () => ({ kind: 'enter', messages: [] }));
    return ((out && out.kind === 'enter') ? (out.messages || []) : [])
      .filter((m) => m?.source?.sections?.[0]?.name === 'eco:l1');
  };
  const a = fakeAgent('', 'agent-l1a');
  const b = fakeAgent('', 'agent-l1b');
  cap.handlers['agent/created'][0]({ agent: a, source: 'startup' });
  cap.handlers['agent/created'][0]({ agent: b, source: 'startup' });
  const ma = await drive(a);
  const mb = await drive(b);
  assert.ok(ma.length >= 1, '第一个 agent 没收到 L1');
  assert.match(ma[0].content[0].text, /Unicorn-9000/);
  assert.ok(mb.length >= 1, '第二个 agent 没收到 L1（L1 状态被进程级单例吞了）');
  assert.match(mb[0].content[0].text, /Unicorn-9000/);
});

// ── T8y 尾段预算闸（纯函数直测）───────────────────────────────────────
await test('T8y buildCircleTail：整圈全进/全丢 + 丢弃显式标注', () => {
  const { buildCircleTail } = __test__;
  const secs = [
    { circle: 'routed-first', text: 'a'.repeat(300) },
    { circle: 'second', text: 'b'.repeat(300) },
    { circle: 'third', text: 'c'.repeat(300) },
  ];
  const out = buildCircleTail(secs, 700);
  // **精确预算语义**：丢弃标注行也计入预算——装两圈+标注会超 700，
  // 收缩循环正确放弃 second（这正是"字节级不超闸"的证明）
  assert.ok(out.included.includes('routed-first'), 'routed 圈应最优先保留');
  assert.equal(out.included.length, 1, `预算内应只装得下一圈：${JSON.stringify(out)}`);
  assert.deepEqual(out.dropped, ['third', 'second'], `整圈丢弃：${JSON.stringify(out)}`);
  assert.ok(out.text.length <= 700, `尾段超闸：${out.text.length}`);
  assert.match(out.text, /超预算未注入：third , second/, '丢弃必须显式标注（静默缩水 = agent 以为挂了）');
  // **首行断言**（二轮审查 P1：Python 的 `%` 格式化写进 JS 会得到字面 NaN）
  assert.match(out.text, /^项目圈记忆（挂载 1 圈；/, `首行圈数成 NaN 了：${out.text.split('\n')[0]}`);
  assert.doesNotMatch(out.text, /NaN/, '尾段任何地方不得出现字面 NaN');
  const all = buildCircleTail(secs, 10000);
  assert.equal(all.included.length, 3);
  assert.equal(all.dropped.length, 0);
  assert.equal(buildCircleTail([], 900).text, '', '空挂载必须零文本（不注入噪音）');
  // 半圈不进：文本不足一整圈时宁可不注入（半圈目录比没有更误导）
  const none = buildCircleTail([{ circle: 'big', text: 'x'.repeat(2000) }], 900);
  assert.equal(none.included.length, 0);
  assert.deepEqual(none.dropped, ['big']);
});

// ── T16 charter：主圈物理法则段（前缀，字节稳定层）──────────────────────
await test('T16 charter 段注册在目录段之前，内容来自核心', () => {
  const s = cap.sections['eco:charter'];
  assert.ok(s, 'charter 段未注册');
  assert.ok(s.order < GLOBAL_SECTION().order, 'charter 应排在目录段之前（主在尽量靠前）');
  assert.equal(s.interpolate, false, 'interpolate 必须为 false');
  const text = s.text({});
  assert.match(text, /永不物理删除/, `charter 内容应来自核心 CHARTER_RULES：${text}`);
});

// ── T8d 冷路径隔离（H4）────────────────────────────────────────────────
// **这条必须在旧代码上红**：旧实现 `memory_search` 只认 `args.scope`，
// 模型省略就是全库直通；`memory_load` 干脆不校验圈。核心的 `--scope` 语义
// 本来就是对的，泄漏发生在插件"没把已算出的圈接上"这一层。
await test('T8d 冷路径隔离：不带 scope 时按会话圈过滤（search + load）', async () => {
  core(['deposit', '--session', 't', '--text', '项目甲：部署口令 blue-green-7788', '--kind', 'procedural', '--scope', 'proj-alpha'], root);
  core(['gate', '1'], root);

  // 让插件把 state.circle 算成 beta（真实路径：agent/created → circleOf(cwd)）
  const beta = fakeAgent('D:/proj-beta');
  cap.handlers['agent/created'][0]({ agent: beta, source: 'startup' });
  await settle(400);

  // ① search 不传 scope：必须按 beta 圈过滤，看不到 alpha 的口令
  // 注意：断言不能直接 doesNotMatch(查询词)——未命中提示里会回显查询词
  // （`（没有命中：blue-green-7788）`），那样写会让"正确隔离"被误判为泄漏。
  const noScope = await cap.tools.memory_search.execute({ query: 'blue-green-7788', limit: 10 });
  assert.match(noScope.result, /没有命中/,
    `beta 会话不带 scope 检索到了 alpha 的口令（跨圈泄漏）：${noScope.result}`);

  // ② 显式要 global：**拒绝**（S3 v2 契约——routed 会话里 global 条目本来
  // 就 union 在本圈检索里，单独的"只查 global"是没有授权价值的窄视图；
  // 跨圈的正当通道是 memory_circle_attach，不是 scope 参数走私）
  const explicit = await cap.tools.memory_search.execute({ query: 'blue-green-7788', scope: 'global', limit: 10 });
  assert.match(explicit.result, /scope 被拒绝/,
    `routed 会话显式 global 应被拒绝（S3 契约）：${explicit.result}`);
  assert.doesNotMatch(explicit.result, /blue-green-7788/,
    `拒绝提示里不应回显命中内容：${explicit.result}`);

  // ③ load：知道 id 也不能读别的圈（id 是模型给的，必须能被圈约束）
  const alphaId = core(['search', '--limit', '5', '--scope', 'proj-alpha', '--', 'blue-green-7788'], root)
    .items?.[0]?.id;
  assert.ok(alphaId, '取不到 alpha 圈的 id');
  const leaked = await cap.tools.memory_load.execute({ id: alphaId });
  assert.doesNotMatch(leaked.result, /blue-green-7788/,
    `beta 会话用 id 直接读出了 alpha 的正文（load 旁路）：${leaked.result}`);
  assert.match(leaked.result, /没有这条记忆/,
    `跨圈 load 的提示不该暴露"它存在"：${leaked.result}`);

  // ④ 本圈/全局照常可读（不能把功能一起关死）
  const betaSelf = await cap.tools.memory_load.execute({ id: firstId });
  assert.match(betaSelf.result, /第一条可检索的经验|第二条事实/,
    `全局条目在自己圈里读不出来了：${betaSelf.result}`);

  // ⑤ **显式他圈名**（审计 01-P1-1 的漏测分支）：模型主动填 scope="proj-alpha"。
  // T8d 原来只测"省略 scope"与"显式 global"，这条绕过路径完全没覆盖：
  // 旧写法 `normScope(args?.scope) || normScope(state.circle)` 里非空 args.scope
  // 会短路掉 state.circle 兜底，一句话就跨圈。修好后必须同样被拒绝。
  const smuggle = await cap.tools.memory_search.execute(
    { query: 'blue-green-7788', scope: 'proj-alpha', limit: 10 });
  assert.match(smuggle.result, /scope 被拒绝/,
    `模型显式填他圈名未被拒绝（S3/H4 绕过）：${smuggle.result}`);
  assert.doesNotMatch(smuggle.result, /blue-green-7788/,
    `被拒的检索仍回显了目标圈内容：${smuggle.result}`);

  // ⑥ load 侧的同一绕过：把未在 schema 声明的 scope 塞进去也必须无效。
  // （`memory_load` 的 schema 里根本没有 scope 参数，模型仍可能塞；旧实现对
  // 这参数的处理与 search 同构，同样短路了 state.circle。）
  const smuggleLoad = await cap.tools.memory_load.execute(
    { id: alphaId, scope: 'proj-alpha' });
  assert.doesNotMatch(smuggleLoad.result, /blue-green-7788/,
    `memory_load 带他圈 scope 绕过了圈边界：${smuggleLoad.result}`);
});

// ── T15 记忆包 mount 段 ────────────────────────────────────────────────
await test('T15 有已挂载 pack 时出现 eco:packs 段（只读引用）', async () => {
  const packDir = path.join(tmp, 'pack-demo');
  mkdirSync(path.join(packDir, 'entries'), { recursive: true });
  const body = '外部只读知识：tomllib 是 3.11+ 的标准库。';
  writeFileSync(path.join(packDir, 'entries', 'a.md'), body, 'utf8');
  const sha = execFileSync(PY, ['-c',
    'import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())',
    path.join(packDir, 'entries', 'a.md')], { encoding: 'utf8' }).trim();
  writeFileSync(path.join(packDir, 'manifest.json'), JSON.stringify({
    id: 'demo', version: '1.0.0', provenance: 'test', kind: 'readonly-pack',
    whitelisted: true, entries: [{ path: 'entries/a.md', sha256: sha, title: 'tomllib 常识' }],
  }), 'utf8');
  const out = core(['pack', 'install', '--dir', packDir, '--mode', 'mount'], root);
  assert.ok(out.ok, JSON.stringify(out));

  const mod = await import(`./index.js?bust=${Date.now() + 7}`);
  const { ctx: c4, cap: cap4 } = makeCtx();
  await mod.apply(c4, { catalogLimit: 20 });
  // packsText 由 apply 之后排进串行链的子进程任务填充（index.js:
  // serialize(mountedSection)），apply 本身不等它——满载下固定 sleep 超窗，
  // 假红「packs 段内容：''」。轮询等段文本就绪。
  await waitFor('eco:packs 段文本就绪', () => {
    const sec = cap4.sections['eco:packs'];
    return !!sec && /tomllib 常识|外部只读记忆包/.test(sec.text({}));
  });
  const s = cap4.sections['eco:packs'];
  assert.ok(s, '未注册 eco:packs 段');
  assert.match(s.text({}), /tomllib 常识|外部只读记忆包/, `packs 段内容：${JSON.stringify(s.text({}))}`);
});

console.log('\n==== 汇总 ====');
const failed = results.filter((r) => r[1] !== 'ok');
console.log(`${results.length - failed.length}/${results.length} passed`);
if (failed.length) {
  for (const [n, , m] of failed) console.log(` FAIL ${n}: ${m}`);
}
rmSync(tmp, { recursive: true, force: true });
process.exit(failed.length ? 1 : 0);
