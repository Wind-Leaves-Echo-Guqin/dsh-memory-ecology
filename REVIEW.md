# 记忆生态 `dsh-memory-ecology` v3.2.2 — 代码审查报告

| 项目 | 内容 |
|---|---|
| 审查对象 | `D:\work\dsh-memory-ecology`（HEAD `c86bf54`，工作区仅 `CHANGELOG.md` 未提交） |
| 版本 | v3.2.2（`python -m memory_ecology version` → 四处一致） |
| 审查日期 | 2026-10-30（第一轮）/ 2026-10-30（第二轮接续） |
| 审查轮次 | **两轮**。第一轮 §一~§四（S1–S11）；第二轮 §五~§六（d2069a3 复核 + S12–S25） |
| 审查方法 | 不采信仓库内注释 / 文档 / 既有测试的任何结论，全部以本机实跑复现为准 |
| 复现脚本 | `D:\work\_tmp\audit\`（第一轮 19 个 + 第二轮 15 个，可逐条重跑，见附表） |
| 数据安全 | 真实数据根全程只读；所有实验用 `tempfile.mkdtemp()` 新建沙盒根 |

---

## 一、结论摘要

### 三轮合计：50 条编号缺陷 —— 9 条严重、16 条高、19 条中、6 条低

| 轮次 | 范围 | 编号缺陷 | 严重 / 高 |
|---|---|---|---|
| 第一轮 | 核心 `src/` + 插件圈治理 | S1–S11（11 条） | 3 / 2 |
| 第二轮 | d2069a3 复核 + GUI 服务端 + `tools/` + 测试基建 + 文档 | S12–S32（21 条） | 3 / 5 |
| 第三轮 | 测试全读 + GUI 前端 + companion 旧线 | S33–S41（9 条） | 2 / 5 |
| 第四轮 | 插件测试变异 / `measure` / `version` / `_migrate` / `cmd_*` 内部 | S42–S50（9 条） | 1 / 4 |

> 另有若干**未编号的次要项**，列在 §六「未编号的次要项」，未计入上表。

**六条严重缺陷，可以归成两类根因：**

**第一类：同一个概念在不同层被定义了两次，且两处定义不一致**（第一轮的三条）

| 概念 | 定义处 A | 定义处 B | 后果 |
|---|---|---|---|
| 「条目名是否合法」 | `store.load_detail`：不校验，文件名直接用 | `root.write_item`：只准 ASCII | 中文名条目读得出、写不回 → 四门崩溃 |
| 「当前属于哪个圈」 | `agent/created` 时算一次，存进程级单例 | 宿主每次调用都传 `exec.agent` | 多会话互相串圈 |
| 「圈边界由谁决定」 | 代码应有决定权 | 模型可写 `args.scope` 且优先级最高 | 模型自选圈即可跨圈读 |
| 前后端「同一个字段」 | `collector` 读 `type` 不校验 | 前端 `core.js:160` 也不转义 | 同一条数据「列表安全、点开 XSS」 |

**第二类：把「纪律」当成机制，但机制没有落地**（第二轮的三条）

| 声称的纪律 | 实际 | 后果 |
|---|---|---|
| 「只读降级：所有写命令都拦」 | `tools/measure.py` 自己开 `open_rw` | 往「已判只读」的根写库建表（S13） |
| 「圈隔离」（H4 声称已修） | 仍用进程级单例，`execute` 连 `exec` 参数都没接 | 跨圈泄漏可复现，两个方向都错（S12） |
| 「GUI 只绑回环所以安全」 | `?slug=` 零校验，GET 即可读任意 `.md` | 未鉴权任意文件读取，含根外（S14） |

**最需要记住的一条**：提交 `d2069a3` 声称修好五条治理缺陷，实测 **H1 真修好、H2 和 H3 各修一半、
H4 是假修**（§五）。这与项目自己在 CHANGELOG 里留过的「声称已修、实际没修」是同一类问题，
**而 `run_tests.py` 的四条假绿路径（S18）正是它没被发现的原因**。

**第三轮又找到一层**：不只 `run_tests.py` 会假绿，**`pytest tests/` 根本不收集 1267 行测试**
（S33），且测试里有 **12 条恒真断言**（S34）——其中一条实测「把备份功能整体改成失效，
脚本仍打印 ✓ 并退出 0」。**所以「167 passed / 变异 28/28 全抓」这个前提本身是虚的。**

**第四轮再往下挖一层**：连「只读保护」和「版本自检」这两道保险本身也是漏的 ——
`cmd_init` 在只读根上建表补列还返回 `ok=true`（S44）、`version.report()` 把 `3.2.20`
判成一致（S47）、`open_rw` 建索引早于迁移导致老库整个打不开（S42）。
**三道本该拦住的保险，三道都拦不住。**

**另**：GUI 的 Markdown 渲染器是安全的（`md()` 先转义），**但 `core.js:160` 一处绕过它**，
而这条路径「列表页安全、点开就炸」，最容易漏测。

**当前风险状态：未引爆。** 生产 profile（`desktop`）**没有挂载本插件**，唯一挂载点是隔离 profile `eco-proto`，生产数据根 `eco.db` 的 `gate_log` / `hit` / `candidate` 三张表都是 0 行。**但一旦按 README 的方式挂到真实 profile 并指向真实旧库，S1 与 S2 会立即触发。**

> **第二轮补充**：`desktop` profile 挂的是**另一个插件** `eco-note`（指向 `C:/Users/qy160/AppData/Local/hermes`），与本仓库不是同一套。本仓库仍无生产挂载点。
>
> **但 S13/S14/S23 与挂载无关**：它们是工具和 GUI 的缺陷，只要有人跑 `tools/measure.py`
> 或打开观测舱就会触发。**S14 尤其危险——它不需要挂载插件，也不需要写权限。**

### 既有测试为何没抓到

`python -m pytest -q` → **167 passed**。全绿是因为：

1. 所有安全用例都用 **ASCII 夹具名**，而真实旧库 **202/238 篇文件名含中文**；
2. 圈隔离用例（`test_plugin.mjs` T8d）只创建**一个** agent，恰好与进程级单例一致；
3. `test_config_keys_have_consumers` 是整文本子串匹配，**注释里的提及也算消费者**；
4. `config.py:5` 自述的 `tests/test_config_live.py`（AST 扫描）**该文件根本不存在**；
5. **那 167 条里不含 1267 行**（mutation/stability/concurrency 三个文件 pytest 不收集，S33）；
6. 这 167 条里还有 **12 条是恒真断言**（S34），其中 1 条实测「备份整体失效仍打 ✓」；
7. 插件那 23 条里有 **4 条同义反复**（S49），60+ 次变异实测确认。

---

## 二、风险清单

| # | 严重度 | 缺陷 | 定位 | 触发条件 |
|---|---|---|---|---|
| S1 | **严重** | 中文名条目使门④崩溃、门①可崩，且条目永久不可读 | `root.py:21,159` / `gates.py:98,879,904,912` | 存在非 ASCII 文件名条目 |
| S2 | **严重** | 跨会话记忆泄漏：后建会话覆盖所有会话的圈 | `plugin/index.js:491,542,584` | 同进程并存 2 个不同 cwd 的 agent |
| S3 | **严重** | 圈边界交给模型：显式写 `scope` 即放行 | `plugin/index.js:542-546,584-585` | 模型在参数里写目标圈名 |
| S4 | 高 | frontmatter 损坏被静默放宽成 `global` | `store.py:259,163-191` | `scope` 行无法被 `k:v` 解析 |
| S5 | 高 | 合法正文被误判为损坏，条目静默消失 | `store.py:185-190,194-200` | 正文含 `---` 且提到 `status:` 等字段 |
| S6 | 中 | `root.json` 损坏后永久只读，无修复通道 | `root.py:38-61` / `cli.py:39-58` | `.eco/root.json` 被写坏 |
| S7 | 中 | `hit` 统计读写键不一致 | `gates.py:356,442,853` / `retrieve.py:78,122` | 条目有 `id` 且 `id ≠ 文件名` |
| S8 | 中 | 挤出条目重复入库（去重分支是死代码） | `gates.py:191-197` vs `store.py:460` | 已消费候选被再次投递 |
| S9 | 中 | 只读连接 URI 未转义，连错库 | `paths.py:406` | 数据根路径含 `#` 或 `%` |
| S10 | 低 | `prune` 只归档 2 类备份，另 2 类无界增长 | `cli.py:427-428` | `circles.json` / `packs.json` 反复写 |
| S11 | 低 | 配置对核心生效、对插件不生效 | `config.py:56-57` / `plugin/index.js:46-47` | 用户改 `eco.toml` 的注入预算 |

### 第二轮新增（§五、§六 详述）

| # | 严重度 | 缺陷 | 定位 | 触发条件 |
|---|---|---|---|---|
| S12 | **严重** | 插件圈隔离用进程级单例，H4「已修复」实为假修：跨圈泄漏仍可复现，且方向反了 | `plugin/index.js:491,542,584` | 同进程并存 2 个不同 cwd 的 agent |
| S13 | **严重** | `tools/measure.py` 绕过 Root 只读自证，往「已判只读」的根写库建表 | `tools/measure.py:52-53` → `measure.py:186` | 根 schema 不匹配 / 未 init |
| S14 | **严重** | GUI `?slug=` 未校验，可读任意 `.md`（含根外、含绝对路径） | `collector.py:206-211` ← `eco_gui.py:365` | 浏览器访问 `/api/memories/detail?slug=../../x` |
| S15 | 高 | `gate all` 在宿主 `turn()` 里被同步 await，收尾阻塞随规模涨到 5–25 秒 | `plugin/index.js:647` | detail ≥ 500 条 |
| S16 | 高 | H2「损坏即隔离」判据与读取用两套解析器，14 种损坏形态仍泄漏 5 种 | `store.py:152-191` vs `:84`、`:249` | 首行缩进 / scope 键被删或拼错 |
| S17 | 高 | H3「防回退」仍是死代码（改名后才读原路径）；「hits=0 也进 L1」未修 | `gates.py:191-197`、`:90-102` | 已消费候选被再投 / 同句重复投递 |
| S18 | 高 | `run_tests.py` 有 4 条「假绿」路径，`全部通过 ✅` 不代表真跑过 | `run_tests.py:79-131` | 组名不匹配 / 文件缺失 / 无 node / 全 skip |
| S19 | 高 | OPS 回滚指令 `supersede` 子命令**不存在**；「改回 `status: active`」也**恢复不了** | `cli.py:511-529`、`retrieve.py:118` | 用户照 OPS §4.4 操作 |
| S20 | 中 | 提交 d2069a3 的三处「修复」宣称与实测不符（H2 部分 / H3 部分 / H4 **假修**）→ 详见 §五 | 见 §五 | — |
| S21 | 中 | 两进程并发 `gate 1` → 每个条目被记账两次（`gate_log` ADD 60 行 / 30 条目） | `gates.py:66-160` | 并发维护 |
| S22 | 中 | 全库无「单写入方」锁，README 的「唯一写者」纪律无机制保证 | `paths.py:255` 仅 append_line 有锁 | 两进程同时跑门 |
| S23 | 中 | `tools/show_catalog.py --scope` 路径穿越，读根外 JSON | `show_catalog.py:98` → `retrieve.py:218` | `--scope ../../../x` |
| S24 | 中 | `packs.json` 里的 `hash` / `version` 是安装时的快照，之后被篡改不会被发现 | `packs.py:209`、`:314-318` | pack 目录内容被替换后同步改 manifest |
| S25 | 中 | 文档与代码大面积漂移：`test_config_keys_have_consumers` 是子串匹配不是 AST；插件与核心用两个不同的环境变量定根；CLI 清单漏 2 条；`quarantine`/`blocked[]` 承诺与实现不符 | 见 §六 | 照文档运维 |
| S26 | 中 | `ledger.inject_summary(limit_days=...)` 的窗口参数**从未参与 SQL**，是死参数；`dead_rate` 无时间窗，历史 id 会稀释当下死重率 | `ledger.py:263,270-273` | 看 GUI「注入观测」的死重率 |
| S27 | 中 | `measure.read_session_lines` 一帧字节损坏 → **整个会话统计静默归 0**，无告警 | `measure.py:65-66` | 会话日志任一帧损坏/截断 |
| S28 | 高 | GUI `setup_ecology.py` 的「首跑自检」在服务已在跑时**问的是旧服务**，本次启动的子进程早已退出，仍报 ✅ | `setup_ecology.py:130-149` + `eco_gui.py:522-535` | 8788 端口上已有服务 |
| S29 | 中 | `install_desktop.py --remove` **无条件删除**桌面同名文件，不校验是不是自己生成的 | `install_desktop.py:59-66` | 桌面有同名用户脚本 |
| S30 | 低 | 托盘自启把解释器与仓库绝对路径烤进注册表，仓库搬家/换 venv 后开机静默失败 | `tray.py:47-52` | 移动仓库目录 |
| S31 | **严重** | **旧库不兼容**：新代码给旧库建空表后，`inject_events`（复数，3 行）与 `inject_event`（单数，新建空表）双表并存，注入统计**静默归 0**；门②③④ 在真实旧库上全部判红 | `ledger.py:38-70` + `:263` | 指向 hermes 旧库（251+323+124 行账本） |
| S32 | 中 | `_migrate` 只补 `cost`(2 列) 与 `inject_event`(1 列)；`hit` / `gate_log` 的缺列既不会被 `CREATE IF NOT EXISTS` 补也不会被迁移补，旧库永久缺列且写入直接报错 | `ledger.py:71-92` | 旧版 schema 的 eco.db |
| S33 | **严重** | **1267 行测试从未被 pytest 收集**：`test_mutation.py` / `test_stability.py` / `test_concurrency.py` 是脚本式（无 test 函数），`pytest tests/` 收集 0 条且 **exit 5 被当成通过** | 三个文件均为 `main()` + `sys.exit` | `pytest tests/` 或任何 CI |
| S34 | 高 | **12 条恒真/同义反复断言**，其中 3 条已变异实证（含"备份整体失效仍报 ✓"） | 见 §九 | 见 §九 |
| S35 | 高 | `test_compat.py` 守「只读」的断言**看不到 `eco.db-shm`**，而它每次都被测试改动 | `test_compat.py:228-237,299` | 跑 test_compat |
| S36 | 高 | 前端 `core.js:160` **DOM XSS**：`it.type` 未过 `esc()` 直接进 `innerHTML`，默认 `zh=true` 就敞开 | `core.js:160` ← `collector.py:306` | 打开经验条目抽屉 |
| S37 | 高 | 旧 Hermes 线 `crypto.py` **密钥文件权限从未收紧**（docstring 声称做了，函数体零 `chmod`），实测 `0o666` | `crypto.py:49-72` | 备份密钥首次创建 |
| S38 | **严重** | 旧 Hermes 线 **frontmatter 键注入**：LLM 可控的 `reason` 带换行即可篡改条目 `status`（实跑把受保护条目改成 `archived`，从检索消失） | `write_gate.py:492,557,595` + `memstore.py:24,35-43` | LLM 生成的 reason 含换行 |
| S39 | 中 | 旧 Hermes 线 `eco_quota` 每小时留永不清理的 L1 备份：生产实测 `memories/` 里 **35/41 是 .bak**；`forget()` 不碰 L1 备份 → 遗忘 PII 后 29 份副本仍在 | `eco_quota.py:317` | 每小时的 cron |
| S40 | 中 | 旧 Hermes 线 `pii.py` 正则漏检常见格式（`+86` 前缀、分隔符、全角），脱敏形同虚设 | `pii.py:32` | 含 PII 的记忆入库 |
| S41 | 中 | GUI 前端无任何 CSP / `X-Content-Type-Options`，S36 注入后**零第二道防线** | `index.html` / `eco_gui.py:229,271` | 同 S36 |
| S42 | **严重** | **老库缺 `ts` 列 → 整库打不开**：`open_rw` 顺序是建表→**建索引**→`_migrate`，索引语句无 try，`_migrate` 的保护被完全绕过 | `ledger.py:98-108` | 旧版 schema 的 eco.db |
| S43 | 高 | `measure.py` 只捕 `ValueError`，`data` 为 list/str/int → `AttributeError`，**一行坏数据让整个 `measure_root` 崩** | `measure.py:97,99,112,122` | 会话日志出现结构异常行 |
| S44 | 高 | `cmd_init` 在**只读根上**仍 `root.connect()` 建表补列、**且返回 `ok=true`**；插件 `ensureReady` 只看 `ok` → 把只读根当 ready | `cli.py:47` + `plugin/index.js:314-320` | schema 不匹配的根 |
| S45 | 高 | `cmd_circles_write` 部分更新**静默重置**其它字段：`readonly: true→false`、`display_name→id`、`catalog_limit 5→20`、`sources→[]`；随后在只读圈里成功写入 | `cli.py:349-395` | 只给 id+budget 的部分更新 |
| S46 | 高 | `plugin/index.js:198` 的 `maxChars` 缺 `\|\|` 兜底（`:197` 的 `limit` 有）：`catalogMaxChars:'abc'` → `NaN` → `materialize --max-chars NaN` 退出 2 → **目录段永久静默为空** | `plugin/index.js:197-198` | 配置笔误 |
| S47 | 中 | `version.report()` 用 `startswith` 判定：`3.2.2-other` / `3.2.2.9` / **`3.2.20`** / `3.2.2_x` / `3.2.2-rc.1` 全部判 `ok=True`；且自检**不含 `plugin/index.js`** | `version.py:74,78` | 版本号写错形态 |
| S48 | 中 | 只读 db 上 `load`/`search`/`catalog --log-chars`/`gate 1`：正文**已算出**，但遥测写入抛异常 → 整条命令 `internal` 退 4（用户看到「读取失败」而记忆完好） | `cli.py:141-188` 等 | 只读根 |
| S49 | 中 | 插件测试 4 条同义反复（T9/T14/T3/T11），60+ 次变异实证；T6c 在它要钉的回归发生时**根本不执行** | `plugin/test_plugin.mjs` | 见 §十 |
| S50 | 中 | per-root 配置不生效：`[ledger] hit_keep_days` / `[gate] gate_stale_days` 配了但 `prune`/`health` 仍用默认 | `cli.py:425` / `ledger.py:171` | 改 `eco.toml` |

---

## 三、严重缺陷详解

### S1 — 中文名条目使四道门抛异常

**根因：三个入口对「合法条目名」的定义不一致。**

```python
# root.py:21 —— 写入侧：只准 ASCII
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")

# root.py:159-160
if not _SAFE_ID.fullmatch(name):
    raise ValueError("不安全的条目名：%r" % name)

# store.py:247 —— 读取侧：文件名直接当 name，零校验
for f in sorted(d.glob("*.md")):
    ...
    items.append({"path": f, "name": f.stem, ...})
```

`gates` 拿读取侧的名字去调写入侧接口，必然抛：
`gates.py:98`（门① REFER）、`gates.py:879`（门④ 降级）、`gates.py:904`（门④ 归档）。
门②/门③ 不受影响——它们用 `_slug_of()` 生成的 `e-<hash>` 当名字。

绕开 CLI 直接调 API 可确认这不是包装层问题：

```
load_detail 能看到吗: ['中文字条目']        ← items() 读得出来
root.item('中文字条目') = None              ← item() 查不到
用该 name 回写: ValueError: 不安全的条目名   ← write_item() 拒写

gates.review()      RAISE ValueError
gates.quota()       OK
gates.distill()     OK
gates.integrate()   OK
gates.maintain()    RAISE              ← 门④ 抛 → 四门串跑整体失败
```

**在真实旧库副本上的实测**（238 篇 detail 复制到沙盒，原件未动）：

```
items loaded=238  unsafe-named=202
gate 4 (review) RAISED: ValueError: 不安全的条目名：'2026-09-30-0721-data-backup-plan-备份判据已定环-af0d01'
CLI `gate all`  exit=4  ok=False  error=invalid
```

**卡死机制（重要，与直觉相反）**：`load_detail` 用 `sorted(d.glob("*.md"))` 排序，而 CJK 码位高于全部 ASCII，**中文名条目必然排在最后**。因此每次运行都是"ASCII 名条目全部处理落盘 → 碰到第一条中文名 → 崩溃"：

```
处理顺序=['aa-safe','中文条目']                      → dormant:1 active:1
处理顺序=['aa-one','bb-two','zz-three','中文条目']    → dormant:3 active:1
```

连续跑 3 次，状态不再变化（ASCII 名条目首次降级时 `gates.py:909` 已把 `last_verified` 设为当天，此后不再超期）：

```
初始       {'aa-1':'active', 'bb-2':'active', '中文章目':'active'}
run0后     {'aa-1':'dormant','bb-2':'dormant','中文章目':'active'}
run1后     {'aa-1':'dormant','bb-2':'dormant','中文章目':'active'}
run2后     {'aa-1':'dormant','bb-2':'dormant','中文章目':'active'}
```

**后果**：那 202 条中文名条目**永久免疫于复核降级**，同时让每一次 `gate all` 都失败——插件每轮维护（`plugin/index.js:426`）都拿不到结果，门②③④ 的账本写不进去。这与项目自己在 CHANGELOG 里修复的 H1（"门②③④ 结构性从不运行"）是同一后果，只是触发条件不同。

**读取通道自相矛盾**（比崩溃更难发现）：

```
search 命中目标条目 = True，返回 id = '2026-09-30-0721-...-af0d01'
load  <文件名>              rc=4 error=not-found
load  <search 返回的 id>     rc=4 error=not-found
bring-back <文件名>          rc=4
catalog --scope global      rc=0 total=238（含目标）
health                      rc=0 damaged=0 status=warn
```

即：**目录里看得见、搜得到、就是读不出来，而系统报告一切正常**。旧库 238 篇**全部没有 `id` 字段**，所以 `root.item()` 的 id 回落分支（`root.py:151-153`）永远走不到，"换个 id 再读"这条退路不存在。

**⚠ 一条正面结论**：`_SAFE_ID` 的**路径穿越防护本身是有效的，修复时不应削弱**。实测 13 种穿越形态全部拒绝、根外零文件：

```
load  id='../PRIVATE' / '../../outside-secret' / '..\PRIVATE'
         / '....//PRIVATE' / '<根内绝对路径>' / 'sub/../../memories/PRIVATE'   → 全部 rc=4，无泄漏
write_item('../evil' / '../../evil2' / 'a/../../evil3' / 'C:/windows/evil')   → 全部 ValueError
```

缺陷性质是**"同一条正则既正确挡住越界、又错误挡住合法中文名"**——修复必须**分离这两个职责**，而不是放松正则。

**修复方向**：给条目一个稳定的 ASCII 主键（写入时生成，读取时优先用 frontmatter `id`）；或区分"来源文件名"与"新文件名"，改名迁移走显式子命令。

---

### S2 — 跨会话记忆泄漏

**根因：圈名存在进程级单例上。**

```js
// plugin/index.js:491 —— agent/created 时写一次，全插件共享
state.circle = circle;

// :584（search）与 :542（load）—— 都只读这个单例兜底
const scopeArg = normScope(args?.scope) || normScope(state.circle);
```

而宿主**每次调用都带调用者信息**（`app.asar` 内 `dsh-tools/lib/types/index.js:959`）：

```js
const returned = await tool.execute(exec.arguments, exec);   // exec.agent / exec.session 可用
```

插件把第二个参数整个丢弃了。

**真实宿主复现**（用 `~/.dsh/profiles/node_modules` 里真实的 `@deepseek-ai/dsh-tools` v0.1.2-alpha.1，工具经真实 `defineTool` 包装）：

```
已注册工具 = [ 'memory_load', 'memory_search' ]
工具经真实 defineTool 包装（有 output.schema） = true

[S2-1] 只有 A 时：A 查 BETASECRET -> 命中 0 行
[S2-2] B 创建后：A 查 BETASECRET -> 命中 1 行   泄漏=true
[S2-3] B 创建后：A 查自己 ALPHASECRET -> 命中 0 行   自己数据不可达=true
```

**B 一创建，A 的圈过滤就变成了 B 的圈**——A 能读 beta 的机密，同时读不到自己圈的数据。用 stub `ctx` 跑出的结论完全一致，说明不依赖 stub 形状。

触发条件在 dsh 里极常见：`subagent`、多窗口、`agent/created` 的 `resume`。

**修复方向**：从 `execute(args, exec)` 第二参取 `exec.agent.session.header.cwd` → `circleOf()`；`state.circle` 只能作为"无调用者信息"时的降级值。

---

### S3 — 圈边界交给模型

```js
// plugin/index.js:542-546
const want = normScope(args?.scope) || normScope(state.circle);
const got  = normScope(payload.scope || 'global');
if (want && want !== 'global' && got !== want && got !== 'global') { ...拒绝... }
```

`want` 来自**模型可写的 `args.scope`**。模型把 `scope` 填成目标圈名，`want === got` 成立，检查直接放行。

**真实宿主复现**：

```
[S3-1] B 读 alpha 条目（不带 scope） -> （没有这条记忆：mem-20261030-2e384b57）
[S3-2] B 带 scope="alpha"           -> mem-20261030-2e384b57 [semantic] ALPHASECRET alpha deploy key
[S3-3] B 用 memory_search scope="alpha" -> 命中 1 行   越权=true
```

`[S3-3]` 是最硬的证据：`memory_search` 的 `scope` 是**公开已声明参数**，不依赖任何校验细节。也就是说**不需要先拿到 id**，写个圈名就能跨圈检索。

**修复方向**：圈只能来自 `exec.agent`；`args.scope` 最多用于**收窄**（当前圈的子集），绝不能用于**放宽**。跨圈能力应做成独立管理工具并配审批。

---

## 四、高 / 中 / 低 缺陷详解

### S4（高）frontmatter 损坏被静默放宽成 `global`

CHANGELOG v3.2.2 声称 H2 已修复"损坏 → `scope` 回落 `global`"，实测**只堵住 2 种形态**。回落地：

```python
# store.py:259
"scope": norm_scope(fm.get("scope")) if fm.get("scope") else "global",
```

只要 `scope` 键没被解析出来，就取最宽的 `"global"`，而 `damage_reason()` 不认为这是损坏。9 种形态实测：

| # | 形态 | damage_reason | 有效 scope | 判定 |
|---|---|---|---|---|
| 1 | 未损坏（基线） | `''` | secret-circle | ok |
| 2 | 结束分隔符写坏 `--x` | 缺结束分隔符 | 已排除 | ok |
| 3 | **全角冒号 `scope：`** | `''` | **global** | **放宽** |
| 4 | 缩进错位 | `''` | secret-circle | ok |
| 5 | 值带尾随垃圾 | `''` | secret-circle-broken | ok |
| 6 | 首行 `---` 前有空行 | 缺结束分隔符 | 已排除 | ok |
| 7 | **frontmatter 全缺** | `''` | **global** | **放宽** |
| 8 | CRLF | `''` | secret-circle | ok |
| 9 | **键名拼错 `scpoe`** | `''` | **global** | **放宽** |

端到端（模拟中文输入法把 `:` 打成 `：`）：

```
after : scope：secret-circle
health damaged: []                              ← 健康检查认为没问题
catalog scope=other-project  total=1 leaked=True   ← 别的项目现在能看到
```

**修复方向**：判定口径从"文件像不像有 frontmatter"改成"**圈归属是否可信**"；`scope` 缺失时落到**最窄**取值而不是最宽。

### S5（高）合法正文被误判为损坏

```python
# store.py:185-190 —— 全文计数，未限定在 frontmatter 块内
for dup in ("scope", "status", "type", "id"):
    if sum(1 for ln in text.splitlines() if ln.split(":",1)[0].strip()==dup ...) > 1 \
            and _count_fm_blocks(text) > 1:
        return "存在多个 frontmatter 块（%s 出现多值）" % dup
```

`_count_fm_blocks()`（`store.py:194-200`）把**正文里任何独立成行的 `---`** 都算进块数。实测：

```
A 正文里讨论 frontmatter 字段（含 --- 分隔线）
   damage_reason = '存在多个 frontmatter 块（status 出现多值）'
   VISIBLE in catalog/search? False        ← 合法条目被隐藏
B 正文含两条 --- 分隔线与 status: 行
   VISIBLE in catalog/search? False        ← 合法条目被隐藏
```

条目既不在目录、不被检索、也不进四门（`store.py:252-254` 直接 `continue`）。**"写一条讲 frontmatter 格式的笔记"本身就是最常见的记忆内容**，所以这不是理论边角。与 PROJECT 承诺的"永不物理删除、绝不丢"直接冲突。

**修复方向**：只解析**第一个** frontmatter 块；损坏判定只看该块内部。

### S6（中）`root.json` 损坏后永久只读

```
init      rc=0 ok=True  readonly=True   ← init 说成功，但其实没修
deposit   rc=3 ok=False reason=root.json-corrupt
gate      rc=3 ok=False reason=root.json-corrupt
```

`cmd_init`（`cli.py:39-58`）见文件存在就走 `open(create=False)`，而 `_init_meta()` 只在 `not self.meta and create=True` 时才写。`_DISPATCH` 里没有任何 `repair` / `--force`。**`init` 返回 `ok:True` 最具误导性**。

### S7（中）`hit` 统计读写键不一致

写入用 `fm.id`（`cli.py:151-152`），门侧读取一律用**文件名** `it["name"]`（`gates.py:356,442,853,884`），`retrieve.py` 内部还两套键并用（`:78` 用文件名、`:122,133` 用 id）。实测（文件 `file-stem-name.md`，`fm.id = mem-FM-ID`，load 三次）：

```
hit rows keyed by: ['mem-FM-ID']
review demoted: [{"id":"file-stem-name","why":"超期 2494 天"}]
review kept_count: 0          ← 刚被 load 三次，仍被降级
search boost lookup (by name) -> 0 | catalog lookup (by id) -> 3
```

门④"使用驱动免降级"、门② B 判据、检索加权**三处同时失准**——这正是 v3.2.0 立项要修的核心病。被掩盖的原因：新条目 id 恰好等于文件名，旧库又无 `id` 字段。

### S8（中）挤出条目重复入库

`gates.py:191-197` 在文件**已被改名**（`store.py:460-464` → `.done.md`）之后才去 `root.pending / rel` 读它；`paths.read_text()` 对不存在文件返回 `""`（`paths.py:311-315` 吞 `OSError`），于是循环体静默执行零次：

```
integrate: {"new":1,"consumed_files":1}
all md names now: ['cand-20261030-s1.md.done.md']
-> root.pending / <consumed rel> exists? False
```

CHANGELOG 把这段（H3 防回退）列为已修复的证据，**实际从未生效**。灌水路径仍在：同一句话由 12 个会话投递 → `occurrences:12` / `session_count:12`，随后 `promote` 以 `A:occurrences, hits:0` 通过。

### S9（中）只读连接 URI 未转义

```python
# paths.py:406
return sqlite3.connect("file:%s?mode=ro" % p.as_posix(), uri=True, timeout=5)
```

```
'plain'      rows=1
'hash#tag'   rows='ERR:no such table: hit'   ← 连到别的库
'pct%41'     connect_ro=None                 ← 直接打不开
```

根含 `#`/`%` 时 `hit` 统计读空，**且无任何报错**（`retrieve.py:99-100` 吞 `sqlite3.Error`）。与 S7 叠加等于"使用证据"整条链路失效。默认根不含这些字符，属潜在缺陷。

### S10（低）`prune` 覆盖面不足

`cli.py:427-428` 只处理 `MEMORY.md` / `USER.md`；实际备份还来自 `circles.json`（`store.py:531`）与 `packs.json`（`packs.py:184`），后两者无界增长。

### S11（低）配置两套口径

`config.py:56-57` 声称 `INJECT_MAX_*` 供 `plugin` 使用，但 `plugin/index.js` **全文没有读取**，它用硬编码 `DEFAULT_CATALOG_LIMIT = 20`（`:46`）、`DEFAULT_CATALOG_MAX_CHARS = 600`（`:47`）。改 `eco.toml` 只影响 CLI 侧。

---

## 五、第二轮：提交 `d2069a3` 的「五条修复」复核

第一轮把「git 历史未逐提交 diff」列为未覆盖。第二轮补上了，重点核对 `d2069a3`
（"fix(v3.2.2): 五条治理缺陷修复——H1 四门恢复运行 / H2 损坏即隔离 / H3 幂等 / H4 冷路径隔离"）
的每条宣称是否真的兑现。

### 总判

| 项 | 宣称 | 实判 |
|---|---|---|
| H1 四门恢复运行 | 门②③④ 结构性是从不运行 | **真修好** |
| H2 损坏即隔离 | 损坏不再回落 `global` | **部分**：14 种形态仍泄漏 5 种 |
| H3 幂等 | 灌水路径已堵 | **部分**：一条修好，两条仍是死代码 |
| H4 冷路径隔离 | 跨圈泄漏已堵 | **假修**：泄漏仍可复现，且方向反了 |

**这与项目自己的历史一致**：CHANGELOG 里已经有过「声称修好、实际没修」的前科（H3 防回退）。

---

### H1 真修好（无缺陷编号）— 本轮唯一的完全成功项

`plugin/index.js:644-652` 不再调宿主的 `agent.runMaintenance()`，改为直接
`await enqueueMaintenance('turn-stopping')` 进插件自己的串行链。

```
初始账本： gate_log=12, quota_log=0, distill_log=0, review_log=0
turn-stopping 处理器跑完： gate_log=12, quota_log=1, distill_log=1, review_log=1
第 2 次调用耗时 = 0 ms（10 分钟门控生效）
```

根因我也回到宿主源码核实，说法属实：`dsh-agent-loop/lib/index.js:567` 在 `turn()` 内
`await dispatch.serial("agent/turn-stopping", …)`，而 `:415` 的 `runMaintenance` 在非 idle
时同步抛，`:482` 的 `kick().finally` 才切 idle。**这一条是真的修好了。**

### S16（H2）部分 — 判据与读取用了两个解析器

`damage_reason()`（`store.py:163-191`）走严格解析（`parse_frontmatter_strict`），
但 `load_detail`（`store.py:249`）和 `root.item`（`root.py:146`）走**宽松解析**
（`store.py:84`，`text.startswith("---")` 不 strip 首行）。两者不一致的地方就是漏网处。

14 种损坏形态实测，**5 种仍然放宽成 `global`**：

```
1 结束分隔符 --- → --x   | damage_reason='frontmatter 缺结束分隔符' | 已隔离
4 首行前多一个空格        | damage_reason='' | strict=11 loose=0 | 读取scope=global | ★泄漏
5 首行前多一个 Tab        | damage_reason='' | strict=11 loose=0 | 读取scope=global | ★泄漏
6 scope 行被删           | damage_reason='' | strict=10 loose=10| 读取scope=global | ★泄漏
7 scope 值为空           | damage_reason='' | strict=11 loose=11| 读取scope=global | ★泄漏
9 scope 键写成 Scope:     | damage_reason='' | strict=11 loose=11| 读取scope=global | ★泄漏
泄漏形态数 = 5 / 14
```

**门④ 回写「双 frontmatter 块」的残留也还在**：

```
--- ⑤ 首行多空格 + 超期 → 门④ 回写 ---
  root.item 可读 = True
  回写后独立 --- 行数 = 4  → frontmatter 块数 = 3（应为 1）
```

### S17（H3）部分 — 修一条、剩两条

**修好的**：`gates.py:126 known.add(fp)` 让「相似合并」也算消费。

```
round2 reconcile = new=0 dups=0 merged=1 consumed_files=1
pending 文件 = ['cand-…s1.md.done.md', 'cand-…s2.md.done.md']
```

**没修好的 ①「防回退」仍是死代码**（`gates.py:191-197`）——与前科完全一样：

```
H3 段里 candidate_lines 被调用：[('cand-…s1.md', 1, True), ('cand-…s1.md', 0, False)]
```
第一次调用是 `gates.py:182` 的 `unconsumed_in_file`；进入 `:191-197` 的循环时，
文件**已被 `mark_consumed` 改名成 `.done.md`**，`candidate_lines` 返回 `[]` → `known.discard` 零次。

**没修好的 ②「hits=0 也进 L1」仍可复现**：

```
初始: {'detail': 1, 'occ': '1', 'sess': '1'}
s2 重复投 3 次后: {'detail': 1, 'occ': '4', 'sess': '2'}
当前 hit 行数（检索/加载次数）= 0
门② promoted = [('mem-…f8d64457', 'A:occurrences', 0)]
>>> hits=0 的条目被提升进 L1 = True
```

根因：`gates.py:90-102` 的 dup 分支对**同一句话重复投递**无条件 `occurrences+1`
（`session_count` 做去重，`occurrences` 不做）。两个会话各投几次就满足判据 A。

### S12（H4）假修 — 泄漏仍可复现，且方向反了

`plugin/index.js:491` 仍在 `agent/created` 里写**插件级全局单例** `state.circle`，
而工具的 `execute: async (args)`（`:527`、`:573`）**根本没有第二个 `exec` 参数**——
宿主塞进 exec 的调用者信息被完全丢弃。

我是从**生产宿主** app.asar 里核的，不是从 EAC 树：`dsh-tools@0.2.1-rc.3`
`lib/index.js:3406`（与 `:959` 同一份实现）确实是
`const returned = await tool.execute(exec.arguments, exec);`。

**以 alpha 身份调用，而 `state.circle` 已被后创建的 beta 覆盖**：

```
[1] alpha 身份 memory_search(beta-secret) -> 命中 1 条 … BETA 口令 beta-secret-2
[3] alpha 身份 memory_load(alphaId)        -> （没有这条记忆）
>>> alpha 读到了 BETA 圈的机密 = true
>>> alpha 读不到自己圈的条目   = true
```

**更严重的第二形态：在没有任何圈会话创建之前，`memory_search` 仍是全库直通**
（`state.circle` 为空 → `normScope('')` 为空 → 不加 `--scope`）：

```
三圈各一条同关键词：
  基线：core search --scope projbeta marker777 -> 2 条
  基线：core search 全库 marker777 -> 3 条
  判别 1（首个会话是局外 cwd）：命中 3 条 alpha=true beta=true global=true → 全库直通
  判别 6（完全无 cwd 的会话）：命中 2 条 → 按 projbeta 过滤
```

即**原缺陷在「首个会话」场景下仍在**，之后则变成「继承别人的圈」。两个方向都错。

### S15 新引入 — `await` 把维护变成用户可见的收尾阻塞

修 H1 的方式是 `plugin/index.js:647` **同步 await** 维护。宿主 `:567` 的
`await dispatch.serial("agent/turn-stopping", …)` 期间 `turn()` 不返回、
`kick().finally` 不切 idle，所以这段耗时就是用户看到的收尾延迟，**且没有超时兜底**
（`runEco` 的 `timeout: 40000` 在 `:426`，超时后 payload 为 null → 静默 debug）。

```
detail=200   turn-stopping 内联耗时 =   261 ms
detail=500   turn-stopping 内联耗时 =  5202 ms
detail=500   turn-stopping 内联耗时 = 24907 ms
```

commit 只说「200 条 detail 上 0.27s，不阻塞下一条消息」——只测了最小规模。
真实旧库现为 238 条，而 `integrate` 是 O(候选×条目) 的扫描，会随积压线性放大。

### 同一提交引入的其它缺陷

| # | 定位 | 问题 |
|---|---|---|
| S15-a | `plugin/index.js:429` vs `:648` | commit 说「catch 改 `warn`」，但失败实际走 `:429` 的 `debug`；`:648` 的 warn 因 `serialize()` 已 `.catch()` 吞掉而**不可达**。实跑：`gate all` 必然失败时日志仍是 `debug`，无 warn |
| S15-b | `store.py:252`、`:276` | `damage_reason` 在热路径被重复全文件扫描：单次 `load_detail` 调 400 次；`health` 调 800 次；是 `parse_frontmatter` 的 3.7 倍 |

---

## 六、第二轮：GUI / 工具 / 测试基建

第一轮把 GUI、`tools/` 剩余脚本、`run_tests.py`、文档一致性全列为未覆盖。第二轮补齐，
**新发现 9 条**，其中 3 条安全相关。

### S14（严重）GUI `?slug=` 未校验 —— 任意文件读取（含根外）

`eco_gui.py:365` 把查询参数直接交给 `collector.detail_body()`，而后者
（`collector.py:206-211`）**只做 `is_file()` 判断，没有任何路径校验**：

```python
def detail_body(slug: str) -> dict | None:
    p = data_root() / "memories" / "detail" / f"{slug}.md"
    if not p.is_file():
        return None
```

对照：同一文件的 `skill_md`（`:531-534`）、`candidate_detail`（`:677`）、
`report_by_name`（`:597`）**都有**穿越防护 —— 唯独 `detail_body` 漏了。

**实跑**（真起 `ThreadingHTTPServer`，在隔离沙盒根 + 根外放置标记文件）：

```
基线 ok                                     rc=200
slug='../../ROOTSECRET'                     rc=200 LEAK=True  ← 根内越界（detail → root）
slug='../../../PARENTSECRET'                rc=200 LEAK=True  ← 根外
slug='..\..\ROOTSECRET'   （反斜杠）         rc=200 LEAK=True
slug='C:/Users/.../root/ROOTSECRET'（绝对） rc=200 LEAK=True
slug='..%2f..%2fROOTSECRET'（二次编码）      rc=200 LEAK=False ← 被 urlparse 解码后挡住
```

**同一份代码在三个树里都存在**（`D:\archive\memory-ecology-compat-20261029`、
`D:\work\_publish_test`、`D:\work\_tmp\pub_try`；`collector.py` 三者 SHA256 前缀一致
`B13408AE8A85`），所以不是某一棵树的问题。

**触发条件**：浏览器或本机任意进程访问 `127.0.0.1:<port>/api/memories/detail?slug=...`。
Host 校验只防 DNS rebinding，**不防本机请求** —— 而这条只需 GET，没有 Origin 校验。

### S13（严重）`tools/measure.py` 绕过 Root 只读自证写入

`tools/measure.py:52` 用 `Root(...).open(create=False)` 拿到 `readonly` 标记后，
`:53` 仍调 `measure.measure_root(record=True)` → `measure.py:186` 的
`root.connect()`（= `ledger.open_rw`，会建表 + 迁移 + 写 `cost`）。**`readonly` 标记不是闸门。**

```
造一个 schema_version=99 的根：
  写前 eco.db 存在 = False
  CLI  `gate 2`                      -> rc=3  readonly=True  reason=schema-mismatch:99   ✅ 有拦截
  tools/measure.py --root <同一根>   -> rc=0
  写后 eco.db 存在 = True  size = 69632   cost 表行数 = 5                                  ❌ 未拦截
```

`root.py:5-7` 自己写着「只读时所有写命令返回 `{ok:false, readonly:true, reason}`」——
**工具层不走这条契约**。根完全未 init 时同样会被建出 `eco.db`。

### S18（高）`run_tests.py` 有四条「假绿」路径

`run_tests.py` 的 `全部通过 ✅` 只在真的失败时才红，但有四种情况它**什么都没跑却报绿**：

| # | 定位 | 复现 | 结果 |
|---|---|---|---|
| a | `:79-81` + `:122-131` | `python run_tests.py -k gui`（**docstring:15 自己推荐的用法**） | `汇总: 0/0 通过，0 失败，0 跳过` / `全部通过 ✅` / **exit 0** |
| b | `:85-89` | 把 `tests/test_compat.py` 改名后 `run_tests.py -k compat` | `跳过（文件不存在）` / `全部通过 ✅` / exit 0 |
| c | `:90-96` | PATH 摘掉 node 后 `-k plugin` | `跳过（没有 node）` / `全部通过 ✅` / exit 0 |
| d | `:104` | 让整文件 `@unittest.skip` | `✅ compat` / exit 0（真实日志 `NO TESTS RAN`） |

**好的一面（确认无缺陷）**：注入必失败用例后确实会红（`❌ regress (exit=1)` + 打印
`FAIL:` 行 + EXIT=1）；0 用例文件返回 `exit=5` 也红；超时（`:117-119`）计入失败。

> ⚠️ 这与本项目自己的历史呼应：CHANGELOG 里「变异测试存活 = 0」是验收判据之一，
> 而 `tests/test_mutation.py:545-556` 的 `judge()` 把 pytest **任何非 0 退出码**都判成
> CAUGHT —— `--no-baseline` 下缺 pytest 会得到「11/11 全抓到 ✅」exit 0。默认带 baseline
> 时不至于撒谎，但 rc=3 的 INTERNALERROR 仍会被记作 CAUGHT。

### S19（高）OPS 的两条回滚指令是错的

`docs/OPS.md §4.4` 教用户这样回滚，**两条都不成立**：

**① `OPS.md:100` 让你跑 `python -m memory_ecology supersede`**

```
$ python -m memory_ecology supersede
eco: error: argument cmd: invalid choice: 'supersede'   rc=2
```
`cli.py:511-529` 的 `_DISPATCH` 里没有这个命令；`gates.supersede()`（`gates.py:210`）
全仓**零调用点**。

**② `OPS.md:101` 说「改回 `status: active` 即可」（文件一直还在）**

```
归档后 catalog 是否包含它          = False
只改 status=active 后 catalog 包含 = False   ← 文档说这样就恢复
只改 status=active 后 search 命中  = 1       ← 搜得到，但目录里永远没有
跑完门④ 后 status=active fate=archived       ← 且不会被重新降级（fate 卡住）
bring-back rc=0 ok=True
bring-back 后 catalog 包含它       = True    ← 只有这条路有效
```

原因：`retrieve.py:118` 除了 `status` 还过滤
`fate in ("superseded", "archived")`，而 OPS 只让你改 `status`。

### S21 / S22（中）并发：账本双计 + 全库无「单写入方」锁

**S21**：两进程同时 `gate 1` 跑同一批 30 条候选

```
p1 -> new=30 dups=0 consumed=1
p2 -> new=30 dups=0 consumed=0
detail 文件数     = 30     ← 文件层面是对的（write_atomic 同内容覆盖）
gate_log ADD 行数 = 60     ← 每个条目被记账两次
candidate 表行数  = 30     ← INSERT OR IGNORE 挡住了
```

不是数据损坏，但**账本被污染**：`action_counts()` / GUI「四门实况」/ 成本统计都会翻倍。

**S22**：README 与 `__init__.py:16` 都写「唯一写者：一个数据根只允许一个执行方跑门」。
全库搜 `msvcrt.locking` / `fcntl.flock` / `O_EXCL`，**只有 `paths.py:255` 的
`append_line` 追加锁**。门的 `write_item` 是「读—改—写」，没有锁：

```
直接 API 复现：两个读者都读到 occ=1，各自 +1 后写回
  两次并发读改写后 occurrences = 2（期望 3）
```

也就是说「唯一写者」是**纪律，不是机制**——README 把它列在「两条硬纪律（机制保证，不是约定）」里，
与事实不符。

### S23 / S24 / S25（中）工具与文档

| # | 定位 | 问题 |
|---|---|---|
| S23 | `show_catalog.py:98` → `retrieve.py:218` | `--scope ../../../OUTSIDE` 读出根外 JSON 并渲染。实跑：`── 物化视图 ../../../OUTSIDE.json ──` + `- leak-1 │ semantic │ ROOT-OUTSIDE-SECRET-LINE`，exit 0。只读泄漏，但输出会被人当「本根内容」看 |
| S24 | `packs.py:209`、`:314-318` | `packs.json` 的 `hash` / `version` 是**安装时的快照**。pack 目录内容被换掉后，registry 里的 hash 不会变，`list_packs()` 又只比 `res["ok"]`（不比对 registry hash）→ 实跑「篡改后 hash_ok=True、hash 不变、version 不变」，`mounted_entries` 直接返回被换掉的内容 |
| S25 | `config.py:5`、`OPS.md:147-161` | 见下 |

**S25 文档漂移（已逐条实跑核实）**：

- `config.py:5` 自述「`tests/test_config_live.py` 用 **AST 扫描**」。该文件不存在；
  `tests/test_core.py:1664-1683` 是 `re.findall` + 全文 `read_text()` **子串匹配**
  （实测该测试体内无 `import ast`）。复刻其口径：把键名只写在**注释**里 → `orphan=[]` 照样通过。
  **这正是它要防的「死配置」事故，防护是假绿。**
- `OPS.md:135` 说 `MEMORY_ECOLOGY_ROOT` 定根。实测**插件根本读不到它**：

  ```
  插件 resolveRoot({ MEMORY_ECOLOGY_ROOT:'D:/plugin-test-MER' })  -> C:\Users\qy160\AppData\Local\dsh\memory-eco
  插件 resolveRoot({ ECO_HOME:'D:/plugin-test-HOME' })            -> D:/plugin-test-HOME
  核心 paths.resolve_root()  只认 MEMORY_ECOLOGY_ROOT（ECO_HOME 无效）
  ```
  插件只读 `ECO_HOME`（`index.js:55`），核心只读 `MEMORY_ECOLOGY_ROOT`（`paths.py:31`）——
  **两个根解析，设错就跑出两个根**，表现为「装了但目录永远空」。
- `OPS.md:174` / `README.md:106` 让你跑 `python tests/test_gui.py`（"GUI 35 条"）——
  文件不存在。`README.md:50` 列的 `gui/` 目录同样不存在。
- `OPS.md:147-161` / `README.md:135-142` 的 CLI 清单漏了 `reconcile` 与 `bring-back`
  （实际 17 个子命令）。
- `README.md:105-110` 的测试条数：核心"86 条"（实际 def 108 个，因
  `test_observe_period_expiry_promotes` 重复定义只跑 107）、GUI"35 条"（文件不存在）、
  compat"22 条"（实际 24）、插件"21 条"（实际 23）。
- `ARCHITECTURE.md:107` 说「不提升时必须能回答为什么，返回 `blocked[]`」。实跑 40 条全满足判据
  → `promoted=8, blocked_count=0`；被 `PROMOTE_MAX_PER_RUN=8` 切掉的 32 条
  **既没提升也不在任何 `blocked[]` 里**（`gates.py:372` 的 `cands[:promo_max]` 截断不入账）。
  运维按 OPS §4.2 查 `blocked[]` 会误判「都不满足判据」。
- `ARCHITECTURE.md:42` 的 `quarantine/` 区：`quarantine_copy()`（`gates.py:290`）**零调用点**，
  门全跑一遍后 `quarantine` 仍是空 —— 目录会被 `ensure_dirs()` 建出来，但从不写入。

### 未编号的次要项（低 / 体验类，不计入上表）

| 定位 | 问题 |
|---|---|
| `tools/demo_four_gates.py:53-165` | 模块顶层 `try/finally + sys.exit`：**`import demo_four_gates` 就会跑完全流程并 `SystemExit`**（实测 import 期间退出、code=0）。任何 `-m` / 自动发现 / IDE 扫描都会误触发 |
| `tools/demo_four_gates.py:152` | 打印 `✓`/`✗` 且未 reconfigure stdout：PowerShell 管道下 `UnicodeEncodeError: 'gbk' codec can't encode '\u2713'` → **rc=1**，与"门死掉"同一个退出码。加 `PYTHONUTF8=1` 则 rc=0（两态均已实跑） |
| `tools/demo_four_gates.py:138-142` | 验收判据 `d > 0` 被门的 `idle` 心跳行骗过：空根上 `gate 2` 返回 `promoted: []`，但 `quota_log 0→1`（内容为 `'idle', 'heartbeat 零动作'`）→ demo 印「新增 +1」并算通过 |
| `tools/list_catalogs.py:46`、`tools/show_catalog.py:70` | `(ev.get("data") or {}).get("message")` 对 `data` 为数组的行 `AttributeError` 崩（rc=1）。扫描本机 60 个真实会话**零命中**该形状 → 防御缺失，非必现 |
| `tools/list_catalogs.py:32`、`:65` | 非法参数静默回落 6；zstd 缺失时全打 `<无目录>` 但 exit 0（排障脚本分不清"没数据"与"读不了"） |
| `tools/show_catalog.py:105-113` | 物化缺失仍 `return 0`（只有 `--materialized-only` 才 exit 1） |
| `tools/measure.py:45-50` | zstd 缺失时所有统计为 0，却仍打 `✅ 达标` exit 0（一份全 0 的绿色报表）；`:65` 预算硬编码 600 |
| `pyproject.toml` | 无 `[project.optional-dependencies]`：`zstandard` / `onnxruntime` 全惰性 → 换机器后 measure 静默降级。打包本身正常（实跑 `pip wheel` 出 `3.2.2` 的 whl，19 条目） |
| `version.py:22-31` | 安装布局下（无 pyproject）`eco version` 返回 `ok:false, missing:[三项]`、cli exit 4；测试只在仓库树里跑，安装后无人校验 |
| `run_tests.py:9-10` vs `:71-72` | docstring 承诺 `--no-mutation`，argparse 里没有（实跑 `unrecognized arguments` exit 2）；`:77` 标题硬编码 `v3.2.0`，而 pyproject 是 `3.2.2` |
| `tests/test_mutation.py:545-556` | `judge()` 把 pytest **任何非 0 退出码**都判成 CAUGHT：`--no-baseline` 下缺 pytest 会得到「11/11 全抓到 ✅」exit 0 |
| `tests/test_core.py:842` 与 `:912` | `test_observe_period_expiry_promotes` **重复定义两次**，后者覆盖前者 → 实际只跑 107 条（文档说 86 条） |
| `plugin/index.js:29` | 注释里的 `packs: { enabled, mountOnly }` —— `mountOnly` 全仓无读取点 |

### S26（中）`inject_summary` 的时间窗是死参数

`ledger.py:263` 收 `limit_days=14.0`，但 `:270-273` 的聚合 SQL **不带任何时间过滤**；
`limit_days` 只被原样回显到 `window_days` 字段。`dead_rate` / `reload_rate`
（`:289-291`）同样**没有时间窗**——它们对全表 `inject_event` 与全表 `hit` 求集合差。

```
同一个库（1 条 1 天前 + 1 条 400 天前）：
  limit_days=14.0   -> total_events=2  window_days=14.0
  limit_days=365.0  -> total_events=2  window_days=365.0
  >>> 数值完全相同 = 参数没参与 SQL
```

全仓唯一调用点是 `cli.py:288` 的 `inject_summary(conn)`，**不传参**，所以表面看不出问题；
但一旦有人按「14 天死重率」去读 GUI 的注入观测，拿到的其实是**全历史**死重率——
历史条目越多、被稀释得越厉害，KV 漂移就越看不出来。文档 `OPS.md` 的「注入观测」页
承诺的是窗口内指标。

### S27（低）`prune_hit` 的 180 天边界正确（**正面结论**）

顺带核了这条曾被列为"未验证"的边界，结果是对的：

```
写入 4 条：fresh(1天) / edge_in(179天) / edge_out(181天) / old(400天)
prune_hit(keep_days=180) 返回 2，剩余 = ['edge_in', 'fresh']
```

### 已核实的**正面**结论（第二轮补测）

避免误伤，这些是真做到了：

- `packs.py` 的路径穿越防护**有效**：10 种形态（`..\`、`../`、`a/../../`、`C:/`、`C:x`、
  UNC `\\server`、`~/`、绝对 `/`、零宽字符）全部拒绝。
- `packs.json` 损坏 → `load_registry` 返回 `packs: []`，`mounted_entries` 得 0 条
  （**安全方向**的 fail-open，一个都不加载）。
- `uninstall` 确实保留文件（`files_kept: True`，目录与 entries 都在）。
- `mount` 的只读承诺成立：`mounted_entries` 前后根内零新增、零改动。
- Host 头校验有效：`evil.com` / `localhost.evil.com` / `127.0.0.1.nip.io` / 空 Host 全 403。
- 静态资源穿越有效：`/static/../../eco_gui.py` 等 4 形态全 404。
- `eco.toml` 的 `[quota] promote_max_per_run = 3` 真的生效（实测 promoted=3，默认时 8）。
- `paths.write_atomic` 的 pid 临时名 + 重试有效：并发写同一 detail 文件内容不坏。

## 七、第三轮：把剩余范围审完（测试 / GUI 前端 / 旧 Hermes 线）

第二轮结尾我把「测试 4100 行、GUI 前端 300KB、companion 旧线 651KB」列为未审。
第三轮把这三块补完了，**新发现 9 条**，含 2 条严重。

### S33（严重）1267 行测试从未被 pytest 收集

`test_mutation.py`(765) / `test_stability.py`(305) / `test_concurrency.py`(195)
是**脚本式**的（`def main()` + `sys.exit(main())`，无 `unittest.TestCase`、无 `test_*` 函数）。
pytest 收集 0 条，**退出码 5**：

```
python -m pytest tests/test_concurrency.py -q   -> no tests ran in 0.01s   exit=5
python -m pytest tests/test_stability.py   -q   -> no tests ran in 0.03s   exit=5
python -m pytest tests/test_mutation.py    -q   -> no tests ran in 0.01s   exit=5
```

`python -m pytest -q` 报的「167 passed」全部来自另外 3 个文件
（`test_core` 107 / `test_regressions` 36 / `test_compat` 24）。也就是说：

- 任何 `pytest tests/` 的 CI，**这 1267 行等于不存在**；
- `run_tests.py` 是唯一能跑它们的入口，而它把这三组标成 `always=False`
  （`run_tests.py:57-59`），`--fast` 会静默丢掉 concurrency + mutation
  —— 而 `--fast` 正是 docstring 推荐的「改一行代码时的快反馈」。

另外 `test_concurrency.py` **手动单跑必崩**：`:84` 打印 `✓`/`✗` 但没像
`test_stability.py:267-271` 那样 reconfigure stdout，
默认 GBK 控制台下 `UnicodeEncodeError: 'gbk' codec can't encode '\u2713'`。
（走 `run_tests.py` 不崩，因为 `child_env()` 设了 `PYTHONUTF8=1`。）

### S34（高）12 条恒真 / 同义反复断言

按「把代码改坏它会不会红」逐条实测，**确认等于没测**的：

| # | 定位 | 形态 |
|---|---|---|
| 1 | `test_core.py:1450-1451` | 字面 `assertFalse(False)` —— 实参是 `... if False else False` |
| 2 | `test_core.py:1596` | `assertIsNone(X if hasattr(sim,"_onnx_embedding") else None)`；该属性**不存在**，退化成 `assertIsNone(None)` |
| 3 | `test_concurrency.py:162-167` | **变异实证**：把 `backup_before_write` 改成永远 `return None`（备份功能整体失效），脚本仍打印「✓ 6 次连续备份产生 **0 个**不同文件」并 exit 0 |
| 4 | `test_concurrency.py:173-178` | 循环里自己 `write_text("1")` 再断言 `p.exists()` —— 断言脚本刚写进去的值 |
| 5 | `test_stability.py:169-170` | `n_items >= 15 - 15` → `>= 0`，对任何非负值恒真 |
| 6 | `test_compat.py:243-244` | `assertIsInstance(fm, dict)` —— `parse_frontmatter` 恒返回 dict |
| 7 | `test_core.py:1227-1228` | `assertIn("部署", ts)` 连写两遍（复制粘贴残留），而 `"tag"` 从未被断言 |
| 8 | `test_stability.py:135` | `set(d1["scopes"]) >= {"global"}` —— 无圈配置时构造上必含 global |
| 9 | `test_stability.py:163` | 只验 `.write-probe*` 被清理（固定名实现同样通过） |
| 10 | `test_core.py:539-550` | `try: pass finally: conn.close()` 空块，注释承诺「塞一条指纹」但没塞 |
| 11 | `test_core.py:1606-1607` | `banned = ("detail").__class__; del banned` 死代码 |
| 12 | `test_core.py:1227` 起的重复行 | 见 #7 |

**另有 4 条「不是恒真但严重弱化」**（变异实测 ALIVE，应视为该行为无覆盖）：

| 定位 | 变异证据 |
|---|---|
| `test_core.py:1111` `test_catalog_ranks_hit_items_first` | 把排序键常量化、或把 `"hits"` 写死 `0`，**两种改法都仍绿**（seed 顺序让"固定内容 2"不靠 hits 也排第一） |
| `test_core.py:929` / `:941` 两条 LLM 用例 | 把 `_trait_of(..., llm)` 改成 `..., None)`（LLM 通道彻底失效），**两条都仍绿** |
| `test_core.py:1739` `test_measure_flags_kpi_breach` | 换成恒返回 `over_kpi=True` 的假实现**仍绿** —— 无法区分「真的测了」与「永远报警」 |
| `test_regressions.py:107-123` | B1（跨圈串号吞候选，**数据永久丢失级**）回归用例**根本没设 limit**，且末尾期望与用例名相反；把 B1 缺陷改回去，两条端到端用例 **ALIVE**，只剩一条内部单测得守 |

**并发丢写的硬证据其实来自别处**：把 `append_line` 的锁去掉后，
`test_concurrency.py` 连跑 3 次**全绿**（每进程只投 5 条 60 字节短行，撞不上丢行窗口）；
而 `test_core.py::test_append_line_concurrent_same_file_no_interleave`
（16 轮 × 8 进程 × 32KB）连跑 3 次**全红**。
**两条测试不在同一把伞下**：一个要被 pytest 跑，一个要被 run_tests 跑。

### S35（高）`test_compat.py` 的「只读」断言看不见 `eco.db-shm`

`test_compat.py` 声称「对生产根只读」。实测：

```
真实根存在（238 个 detail，0 条 skip）
memories/ 子树 1915 个文件指纹     -> 跑前跑后零差异   ✅
hermes/eco.db-shm 的 mtime        -> 每次跑完都变      ❌
```

做了对照排除后台干扰：

```
t0                                = 639289265495366997
t0+6s（无任何操作）                = 639289265495366997   ← 不漂
跑 test_readonly_scan_does_not_touch_files 后 = 639289265812490046  ← 变
```

**机理**：`paths.connect_ro()` 用 `sqlite3.connect("file:...?mode=ro", uri=True)`，
只读连接对 WAL 库仍要映射 `-shm` 共享内存索引并写锁字节。`eco.db` 与 `-wal` 的
size/mtime 均不变。

**为什么测试没发现**：`test_compat.py:228-237` 的 `_fingerprint()` 只 `rglob`
`self.prod / "memories"` —— 完全不含 `hermes/eco.db*`。而 `:299` 的断言文案是
「只读扫描改动了生产文件」，**这句话的字面承诺比实现覆盖面大**。

定性：不是数据损坏（`-shm` 可重建，不动已提交内容），属「只读操作的副作用 +
断言覆盖面缺口」。但「test_compat 对真实根零写入」这句话是**错的**。

### S36（高）前端 DOM XSS：`core.js:160` 的 `it.type` 未转义

**先说正面结论**：Markdown 渲染器 `md()` 是**安全**的。它先 `esc()` 再替换
（`core.js:67`），链接语法直接丢弃 `href`。我把 `esc`/`md` 原样抠出来在 node 里跑：

```
'<img src=x onerror=alert(1)>'     -> <p>&lt;img src=x onerror=alert(1)&gt;</p>   可执行=False
'<script>alert(1)</script>'        -> <p>&lt;script&gt;alert(1)&lt;/script&gt;</p> 可执行=False
'[点我](javascript:alert(1))'      -> <p>点我)</p>                                  可执行=False
'<iframe src=javascript:alert(1)>' -> <p>&lt;iframe ...&gt;</p>                     可执行=False
可执行数 = 0 / 6
```

也就是说**记忆正文 / SKILL.md 全文 / 体检报告 / 门日志 / 日报**这五类最脏的内容，
走 `md()` 的路径全部安全。

**但 `core.js:160` 绕过了 `md()`**：

```js
<span class="etyp" style="background:${tc[it.type] || 'var(--ink3)'}">${zh ? (T[it.type] || it.type) : it.type}</span>
```

`esc(it.title)` 转义了（`:158`），`it.type` 没有。而 `zh` 默认 `true`（`:155`），
此时 `T[it.type]` 未命中会回退到 **raw `it.type`**：

```
zh=True   type='<img src=x onerror=alert(1)>' -> <span ...><img src=x onerror=alert(1)></span>   可执行=TRUE
zh=True   type='error'                        -> <span ...>错误案例</span>                        可执行=False
```

数据流：`experiences/exp-*.md` 的 `type:` → `collector.parse_fm()`（`:93`，只 strip 引号
**不转义**）→ `scan_exp_fresh()`（`:306`）→ `GET /api/experiences/detail` → `core.js:160`
raw → `core.js:107` 的 `innerHTML`。

**讽刺点**：同一条数据在列表页 `experiences.js:36` 是 `esc(tName(x.type))` 安全的 ——
**列表安全，点开就炸**。

**未闭合的一环（我如实标注）**：官方写路径被 schema 白名单挡住
（`safeio.py:23` 的 `EXPERIENCE_TYPES` 枚举），但**读取侧零校验**（`collector.py:306`
直接 `fm.get("type")`）。任何绕过 safeio 落盘的 `exp-*.md`（手工编辑 / 语料迁移 /
未来新写入器）直接变可执行 HTML。我查了本仓库 `packs.py` 的 `_integrate_pack()`，
它只写 `root.pending/`，**不写 `experiences/`**，所以第三方 pack 走官方路径打不到这里。

### S37（高）旧 Hermes 线：密钥文件权限从未收紧

`crypto.py:49-72` 的 docstring 写「尽力收紧权限」，**函数体内零 `chmod`**。
实测 mode `0o666`；真实 `~/.memory-ecology-keys/backup.key` 用的是继承的默认 ACL。
这是全库备份的**唯一解密凭据**。

> **文档声称做了、代码没做**，比单纯漏做更危险 —— 它让人以为已经防护了。

### S38（严重）旧 Hermes 线：frontmatter 键注入

根因：`write_gate.py:492`(`type`)/`:557`(`disputed_reason`)/`:595`(`superseded_reason`)
的值可含 `\n`，而 `memstore.py:35-43` 的 `dump_frontmatter` **不做换行清洗**，
`:24` 遇第一个 `\n---` 就闭合。实跑：

```
_mark_disputed(reason="之前用X\nstatus: archived\n...")
  -> 受保护条目的 status 变 archived
  -> 该状态在 sqlindex.STATUS_EXCLUDED 里 -> 从检索中消失
  -> 而 archived 是合法枚举，schema 校验放行
```

`supersede_entry(reason="r\nstatus: active...")` 同理能把已 `superseded` 的矛盾记忆
**翻回 active**，并注入任意键。

> 该子代理如实记录了一个**不成立**的场景（`type` 注入 `status` 会被后续正规行覆盖），
> 没有把它写成缺陷凑数。

### S39 / S40（中）旧 Hermes 线的两个数据问题

**S39**：`eco_quota` 每小时（cron `25 * * * *`）留一份 L1 备份且**设计上永不清理**
（`eco_quota.py:317` + 第 41 行声明）。生产实测 `memories/` 里 41 个文件
**35 个是 `.bak`（85%）**，`MEMORY.md.bak-配额前` 有 29 份。
更麻烦的是 `memory_query.forget()` 只清 detail 目录的 `*.bak*`，**不碰 L1 的备份** ——
用户要求遗忘 PII 之后，29 份历史副本仍在。

**S40**：`pii.py:32` 的 `_MOBILE = r"(?<!\d)1[3-9]\d{9}(?!\d)"` 漏检
`138-1234-5678`、`138 1234 5678`、全角数字、**`+8613812345678`**（`(?<!\d)` 因前面是 `6`
而失败）、`admin(at)example.com`、无标签住址 —— 全部原文未动。
直接影响 FTS 索引副本 + LLM 注入面 + 日志。
（正面：标准身份证 / Luhn 银行卡 / 邮箱 / 带标签住址都正确。）

### S41（中）GUI 前端零 CSP

`index.html` 全文 125 行**无 CSP meta**；`eco_gui.py` 的 `_json`(`:229`) 与
`_serve_file`(`:271`) 只发 `Content-Type` / `Content-Length` / `Cache-Control`。
grep `Content-Security|X-Content-Type|X-Frame|Referrer-Policy` → **零命中**。
S36 注入后**没有第二道防线**。

> 修 CSP 时注意：代码里大量内联 `style="..."`，**别禁 `style-src 'unsafe-inline'`**
> 否则整站样式崩；但 `script-src 'self'` 可以直接上（`index.html` 全是外链 script）。

### 第三轮的正面结论（避免误伤）

- **Markdown 渲染器 `md()` 是安全的**：先 `esc()` 再替换，链接语法丢弃 `href`，
  6 个 payload 实跑 0 个可执行。记忆正文 / SKILL.md / 体检报告 / 门日志 / 日报五类
  最脏内容走该路径全部安全。
- **`eval` / `new Function` / `document.write` / `outerHTML` 全 0 命中**；
  `setTimeout(字符串)` 0/21（定时器首参全是函数）。
- **旧线 `crypto.py` 11 项实跑全过**：往返 ✓ / 单 bit 翻转被拒 ✓ / `compare_digest` 两处 ✓ /
  encrypt-then-MAC 且解密两遍式、MAC 失败零明文落盘（`leftover: []`）✓ /
  2000 nonce 全唯一 ✓ / HKDF 密钥分离 ✓ / `assert_key_outside_roots` 真会拦 ✓。
- **旧线无 `eval`/`exec`/`pickle`/`yaml.load`/`shell=True`**（117 文件扫描 0 命中）；
  SQL 全部参数绑定；`safe_entry_path` 13 个恶意输入全 BLOCKED；
  `fs.atomic_write` 三级退避做到「rename-to-bak 而非 unlink」，注释正确。
- **`test_mutation.py` 是这套测试里最值得信的**：28/28 + 2/2 全 CAUGHT，存活 0；
  它自己会做「原文出现且只出现一次」校验、语法自检、**每个变异体先跑基线**
  （基线红则判 INVALID 而非「抓到」）。

---

## 八、未能覆盖的范围（诚实标注）

### 第一轮 / 第二轮已补齐的

| 原未覆盖项 | 补齐状态 |
|---|---|
| #1 真实宿主版本错配 | ✅ **错配确实存在**。插件解析到 `Deepseek-Harness-EAC-v5\dsh-desktop` 的 `dsh-tools@0.1.2-alpha.1`，生产桌面版跑 app.asar 内的 `0.2.1-rc.3`。**但两版在 `execute(args, exec)` 上一致**（0.2.1-rc.3 `lib/index.js:959/3406` 同样是 `tool.execute(exec.arguments, exec)`），`session.header.cwd` 也在 `dsh-working-directory/lib/index.js` 得到印证 → **S2/S3 结论不受影响** |
| #2 GUI | ✅ 已审，新发现 S14（任意文件读取）；Host 校验 / 静态穿越 / mount 只读属正面结论 |
| #3 并发窗口 | ✅ 已补测，新发现 S21（账本双计）、S22（无单写入方锁） |
| #4 `tools/` 剩余脚本 | ✅ 已审，新发现 S13（measure 绕过只读）、S23（show_catalog 穿越） |
| #6 文档通读 | ✅ 已通读，新发现 S19、S25 |
| #7 git 逐提交 diff | ✅ 已做，见 §五 |
| 测试 4100 行 | ✅ 已全读（第三轮），新发现 S33/S34/S35、S49 |
| GUI 前端 300KB | ✅ 已审到 sink 层（第三轮），新发现 S36、S41 |
| companion 旧线 651KB | ✅ 已审主要文件（第三轮），新发现 S37–S40 |
| `measure` / `version` / `_migrate` / `cmd_*` | ✅ 已审（第四轮），新发现 S42–S48、S50 |

### 四轮下来仍未覆盖的

| 范围 | 规模 | 状态 |
|---|---|---|
| `gates.py` 四门本体 | 49KB / 942 行 | 第一轮已审；**第四轮的子代理未读，重申** |
| GUI `starmap.js` | 67KB / 1400 行 | 精读约一半（1-260 / 430-550 / 860-980 / 1180-1400）；中间 **550-860、980-1180 未逐行读** |
| GUI `gl3d.js` / `force.js` / `anim.js` / `particles.js` | 约 50KB | 只做 sink 模式搜索 + 局部精读 |
| GUI `style.css` | 56KB | **未审** |
| 旧线 `write_gate.py` | 984 行，读约 350 行 | **未通读**（S38 的完整攻击面在这里） |
| 旧线 `eco_health_check.py` | 1019 行，读约 120 行 | **未通读** |
| 旧线 `eco_review.py` / `similarity.py` / `eco_eval*.py` / `eco_note*.py`(7 个) | 约 150KB | **仅 grep** |
| 旧线 `experiments/` | 67KB | **未审** |
| 旧线 18 个 `test_*.py` | — | **未审** |
| **真实浏览器验证** | — | S36 的 XSS 是 node 复现 + 字符串分析，**未在真实浏览器 / pywebview 里点一次** |
| **真实桌面双会话端到端** | — | S12 的串圈是在 stub ctx 同进程内复现的，**未跑真 LLM 轮次** |
| **并发竞态压测** | — | 旧线 F-06（裸 `unlink` 锁）是读出来的，**没有构造双进程实测** |
| **symlink 穿越** | — | 未测（本机无开发者模式） |
| **逐用例变异** | 168 个用例 | 只对 9 条高价值可疑用例做了 13 次单点变异，其余靠静态阅读 + 28 个变异体结果外推 |
| **`test_compat.py` 全根指纹** | — | 只对 `memories/` 子树 + `eco.db{,-wal,-shm}` 做指纹，没对 `hermes/` 根下其它 100+ 文件做全量比对 |
| **S42「缺 ts 列的老库」是否是真实形态** | — | 未核实（按红线未对真实 eco.db 做破坏性验证）。现有两个库都有 `ts` 列 → **潜在缺陷**而非已爆故障 |
| **`_find_repo_root` 的 `parents[2]` IndexError** | — | 仅推演，未实测 |

**一句话总结覆盖度**：本仓库 `src/` 的核心四门与数据面**已审透**；`tests/` 4100 行**已全读**；
GUI 服务端**已审**、前端**已审到 sink 层**；companion 旧线**已审主要文件**。
没审的主要是：GUI 前端约 650 行窗口、旧线 3 个千行级文件、`experiments/`、旧线测试，
以及**所有需要真实浏览器 / 真实 LLM 会话才能落地的验证**。

---

## 九、修复优先级建议

| 优先级 | 动作 | 理由 |
|---|---|---|
| P0 | 圈改为从 `exec.agent` 取，废弃 `state.circle`（S2 + S3 + S12） | 唯一会造成**机密跨项目泄漏**的缺陷，且两次「修复」都没修掉 |
| P0 | GUI `detail_body` 加路径校验（S14） | 未鉴权任意文件读取，只需一个 GET |
| P0 | 统一「条目名合法性」的单一来源（S1） | 唯一会**崩门**的缺陷；真实旧库 85% 命中 |
| P0 | `tools/measure.py` + `cmd_init` 走 Root 只读契约（S13 + **S44**） | 会向「已判只读」的根写库建表，破坏自证机制的全部意义 |
| P0 | 旧线 `dump_frontmatter` 清洗换行 + 读取侧枚举校验（**S38**） | LLM 可控字段能篡改条目生死，实跑已把受保护条目改成 archived |
| P0 | `open_rw` 把建索引移到 `_migrate` 之后并加 try（**S42**） | 老库缺列即整库打不开，`load` 正文存在却读不到 |
| P0 | 三个脚本式测试文件加 `test_*` 包装或统一入口（**S33**） | 1267 行测试对 `pytest` 不存在，「167 passed」因此不可信 |
| P1 | `damage_reason` 只作用于首个 frontmatter 块，判据与读取共用同一解析器（S4+S5+S16） | 一宽一严两个方向都在破坏可见性 |
| P1 | `hit` 键统一为 `fm.id or name`（S7） | 直接决定「使用驱动治理」是否真的生效 |
| P1 | `gates.py:191-197` 改名**前**取指纹；dup 分支 `occurrences` 去重（S17） | 两条灌水路径 |
| P1 | 维护改成不阻塞 `turn()`（S15） | 500 条 detail 时收尾延迟 5–25 秒 |
| P1 | `run_tests.py` 把「跳过」与「通过」分开计（S18） | 假绿会让所有「全绿」结论不可信 |
| P1 | 旧库双表写迁移（**S31**）；`_migrate` 覆盖 `hit`/`gate_log` 缺列（**S32**） | 指向 hermes 旧库后统计归 0、门②③④ 全判红 |
| P1 | `core.js:160` 补 `esc()`；`collector.py:306` 对 type 套枚举（**S36**） | DOM XSS；列表页安全、点开就炸 |
| P1 | 旧线密钥 `chmod`（**S37**） | docstring 声称做了但没做 |
| P1 | `measure.py` 结构异常行要 `continue` 而非抛（**S43**） | 一行坏数据吞掉全部会话 |
| P1 | `cmd_circles_write` 部分更新保留其它字段（**S45**） | 改一次预算就把只读圈变可写 |
| P1 | `plugin/index.js:198` 补 `\|\|` 兜底（**S46**） | 配置笔误让目录永久静默为空 |
| P2 | 修 OPS 两条回滚指令或补 `supersede`/`restore`（S19）；`init --repair`（S6） | 照文档操作会把用户带沟里 |
| P2 | 加门级互斥锁（S22）、账本去重（S21）、pack hash 实时校验（S24）、`show_catalog --scope` 校验（S23） | 有明确修法，影响面小 |
| P2 | `version.report` 精确比对（**S47**）；只读库上读命令不要因遥测失败退 4（**S48**）；per-root 配置生效（**S50**） | 自检可信度 + 可用性 |
| P2 | `test_compat._fingerprint` 覆盖 `eco.db*`（**S35**）；GUI 加 CSP + `nosniff`（**S41**）；`inject_summary` 时间窗（**S26**）；`measure` 单帧损坏不归零（**S27**） | 承诺与实测对齐 |
| P2 | 清 12 条恒真断言（**S34**）+ 插件 4 条同义反复（**S49**）；旧线 L1 备份上限（**S39**）、`pii` 正则（**S40**） | 测试可信度 + 隐私 |
| P3 | `prune` 覆盖面（S10）、插件读配置（S11）、文档漂移（S25）、`setup_ecology` 自检假绿（**S28**）、`install_desktop --remove` 误删（**S29**）、托盘自启路径（**S30**） | 体验/一致性，无数据风险 |

---

## 十、第四轮：插件测试变异 + measure / version / migrate / cmd_* 内部

前三轮把 `plugin/test_plugin.mjs`、`measure.py`、`version.py`、`ledger._migrate`、
`cli.py::cmd_*` 都列为「未审 / 部分」。这一轮补齐，做了 **60+ 次变异实测**，新发现 9 条。

### S42（严重）老库缺 `ts` 列 → 整个库打不开

`open_rw` 的顺序是 **建表 → 建索引 → `_migrate`**，而 `_INDEXES`
（`ledger.py:98-108`）里的 `CREATE INDEX … ON hit(ts)` / `event(ts)` / `inject_event(ts)`
**没有 try**。`_migrate` 自己每个 `ALTER` 都 `pass` 兜住了，却排在建索引之后 ——
**它的保护被索引语句完全绕过**。

```
老库 hit 列 = ['id']（无 ts）
open_rw 抛 OperationalError: no such column: ts

CLI 层面：
  init      rc=4  {"ok":false,"error":"internal","detail":"OperationalError: no such column: ts"}
  load old  rc=4  {"ok":false,"error":"not-found", ...}   ← 正文存在却读不到
  gate 1    rc=3  {"ok":false,"readonly":true,"reason":"root-not-initialized"}
```

而 `_migrate` 的 docstring 写着「**向前兼容**：老库不能因为加了一列就打不开」——
与实际行为相反。

> 补充一条子代理的诚实标注：**这个「缺 ts 列的老库」是不是真实生产形态，未核实**
> （按红线没有打开真实 eco.db 去做破坏性验证）。真实 `hermes/eco.db` 与
> `dsh/memory-eco/eco.db` 的现有表都有 `ts` 列，所以这是**潜在缺陷**而非已在爆的故障。

### S43（高）`measure.py`：一行坏数据让整个度量崩

`:97/99/112/122` 只防 `ValueError`，但 `obj.get("data")` 在 `data` 不是 dict 时抛
`AttributeError`；整行是数组时 `obj.get` 也直接炸：

```
整行是数组    -> AttributeError: 'list' object has no attribute 'get'
data 为 list  -> AttributeError
data 为 str   -> AttributeError
data 为 int   -> AttributeError
正常          -> OK

混在一个目录里：
  只有 good        -> sessions=1  worst_eco_chars=22
  加回 bad（一行）  -> 抛 AttributeError
  >>> good 会话的数据也一起拿不到
```

对比同文件 `:93-96` 对 JSON 解析失败是 `continue`（容忍），结构异常却没容忍 ——
**一行坏数据吞掉全部会话**。

### S44（高）`cmd_init` 在只读根上建表补列，还返回 `ok=true`

`cli.py:47` 无条件 `root.connect()`（= `open_rw`），不看 `root.readonly`。
在 `schema_version=99` 的根上：建了 8 张表、补了 2 列，**且 `ok=true`**。
而插件 `ensureReady()`（`plugin/index.js:314-320`）只看 `payload.ok` 就认定 ready →
**把只读根当可用根**，后续所有写入都会在只读根上发生。

这与 `root.py:5-7` 的承诺（「只读时所有写命令返回 `{ok:false, readonly:true, reason}`」）
直接矛盾。

### S45（高）`cmd_circles_write` 部分更新会静默重置其它字段

只给 `{id, budget, match}` 做部分更新，其它字段被重置：

```
readonly:     True  -> False      ← 只读开关被静默解除
display_name: 原值  -> id         ← 显示名丢失
catalog_limit:  5   -> 20         ← 预算被放大
sources:      [...] -> []         ← 圈级 pack 白名单清空
```

随后 `deposit --scope secret` **退 0 且写入成功** —— 即「改一次预算」就能
把只读圈变成可写圈。另外 `--json '{}'` 会直接清空全部圈配置，
而 docstring 声称不接受空对象。

### S46（高）配置笔误让记忆目录永久静默为空

```js
// plugin/index.js:197-198 —— 注意 197 有 || 兜底，198 没有
const limit    = Number(config?.catalogLimit ?? DEFAULT_CATALOG_LIMIT) || DEFAULT_CATALOG_LIMIT;
const maxChars = Number(config?.catalogMaxChars ?? DEFAULT_CATALOG_MAX_CHARS);
```

`catalogMaxChars: 'abc'` → `Number('abc')` = `NaN`（`??` 只挡 null/undefined）→
`materialize --max-chars NaN` → argparse 退出码 2 → 物化全失败 → **目录段恒为空**，
而失败日志只有 `logger.debug`（呼应 S15-a 的「失败被藏起来」）。

### S47（中）`version.report()` 的 `startswith` 判定放过错版本

`version.py:74` 是 `not str(v).startswith(want)`（`:78` 对 VERSION.md 同）：

```
pyproject 写    report.ok  mismatched
3.2.2           True       []
3.2.2-other     True       []      <-- 应红却绿
3.2.2.9         True       []      <-- 应红却绿
3.2.20          True       []      <-- 应红却绿（版本号差了一个数量级！）
3.2.2_x         True       []      <-- 应红却绿
3.2.2-rc.1      True       []      <-- 应红却绿
9.9.9           False      ['pyproject.toml']   ← 只有主次版本不同才红
```

另外自检**不覆盖 `plugin/index.js` 的文档头版本**（那里写着 `v3.2.0`，实际 3.2.2，
`report` 仍报 ok）。

### S49（中）插件测试的 4 条同义反复

做了 60+ 次变异实测，`23/23 passed` 里有 4 条抓不住它们声称要钉的东西：

| 用例 | 变异 | 结果 |
|---|---|---|
| T9「预算硬约束」 | 把 render limit 忽略(9999) + 核心预算闸门 `if False` + 行截断全废 | **仍绿**（夹具只有 3 行/123 字符，阈值 21 行/750 字符，灌到 60 条也只 11 行/643 字符） |
| T14「schema 不符不注入」 | 删掉守卫整行 + 哨兵 | **仍绿**（`created` 会先 `syncView()` 把坏的 999 文件覆写回 2，守卫一次都没命中） |
| T3「created 触发整合」 | 删掉 `:481 enqueueReconcile` 三次复跑 | **仍绿**（绿来自 `apply()` 在 `:448` 排的 startup reconcile 与夹具竞速） |
| T11「注入文本不含漂移」 | `text: () => state.catalogText + '\n尾巴漂移'` | **仍绿**（它比对的是 `__test__.renderCatalog`，不是真正注入的 `state.catalogText`） |

**钉得住的**：T3x / T8x / T8b / T8c / T8d / T13（证明查三门）/ T11 对渲染函数本身。

**另一条值得记的**：直接 `node test_plugin.mjs` 未设 `PYTHONUTF8` 时 T11 **必红**
（裸 `execFileSync` 不传 env → surrogates not allowed），靠 `run_tests.py:46-48`
注入 `PYTHONUTF8=1` 掩盖 —— 与 S33 是同一族「测试只能经特定入口跑」。



### 第二轮已补齐的（第一轮列为未覆盖）

| 第一轮未覆盖项 | 第二轮状态 |
|---|---|
| #1 真实宿主版本错配 | ✅ **已核实，错配确实存在**。插件解析到的是 `Deepseek-Harness-EAC-v5\dsh-desktop` 的 `dsh-tools@0.1.2-alpha.1`，生产桌面版跑的是 app.asar 内的 `dsh-tools@0.2.1-rc.3`。**但两版在 `execute(args, exec)` 这一点上一致**（0.2.1-rc.3 `lib/index.js:959/3406` 同样是 `tool.execute(exec.arguments, exec)`），`session.header.cwd` 也在 `dsh-working-directory/lib/index.js` 得到印证 → **S2/S3 的结论成立，不因版本错配而失效** |
| #2 GUI | ✅ **已审**，新发现 S14（任意文件读取）；Host 校验 / 静态穿越 / mount 只读属正面结论 |
| #3 并发窗口 | ✅ **已补测**，新发现 S21（账本双计）、S22（无单写入方锁） |
| #4 `tools/` 剩余脚本 | ✅ **已审**，新发现 S13（measure 绕过只读）、S23（show_catalog 穿越） |
| #6 文档通读 | ✅ **已通读**，新发现 S19、S25 |
| #7 git 逐提交 diff | ✅ **已做**，见 §五 |

### 仍然未覆盖的（按实际清点，**这部分就是"没做的审查"**）

下表按**文件**清点，不是笼统表述。`已审` = 逐行读过且有实跑验证；`部分` = 只读了与
其它结论相关的片段；`未审` = 一行没读。

#### 本仓库 `D:\work\dsh-memory-ecology`

| 文件 | 规模 | 状态 | 说明 |
|---|---|---|---|
| `src/…/gates.py` | 942 行 | **已审** | 四门主逻辑，两轮重点 |
| `src/…/store.py` | 628 行 | **已审** | frontmatter / 候选 / 圈配置 |
| `src/…/root.py` | 186 行 | **已审** | 全文件读过 |
| `src/…/paths.py` | 434 行 | **部分** | 原子写 / 追加锁 / 备份读过；`resolve_root` 全链只测了主路径 |
| `src/…/cli.py` | 566 行 | **部分** | 命令分发与退出码读过；各 `cmd_*` 内部未逐个审 |
| `src/…/retrieve.py` | 254 行 | **部分** | `catalog_payload` / `read_materialized` 读过；`search` 打分只看了 `hit_stats` 键 |
| `src/…/packs.py` | 363 行 | **已审** | 全文件读过 + 10 形态穿越实测 |
| `src/…/config.py` | 156 行 | **已审** | 全文件 + 逐常量消费者核对 |
| `src/…/ledger.py` | 358 行 | **部分** | `gate_status` / `inject_summary` / `prune_hit` / `cost_summary` 实跑；`_migrate` 的迁移链**未审** |
| `src/…/similarity.py` | 178 行 | **部分** | 极端输入/对称性/embedding 回落实跑；`paraphrase_ratio` 与 `canon_tokens` 内部**未逐行审** |
| `src/…/measure.py` | 200 行 | **未审**（只读了 `:186` 一处） | zstd 多帧 / v4 会话格式解析**完全未验证** |
| `src/…/version.py` | 89 行 | **未审**（只跑了 `collect()`） | 安装布局下的回落逻辑未测 |
| `plugin/index.js` | 661 行 | **部分** | 圈治理 / 维护 / 目录渲染读过；`runEco` 子进程封装、`parseJsonLine`、packs 段**未逐行审** |
| `plugin/test_plugin.mjs` | 431 行 | **未审** | 只看过 T8d 一个用例；其余 22 条的断言质量未评 |
| `tests/test_core.py` | 1768 行 / 108 用例 | **部分** | 只审了 `test_config_keys_have_consumers`、`test_no_unlink_of_memories_anywhere` 两个；**其余 106 个用例未逐个评估是否"同义反复"** |
| `tests/test_mutation.py` | 765 行 | **部分** | 只发现 `judge()` 的退出码判定问题；变异算子设计未评 |
| `tests/test_regressions.py` | 665 行 | **未审** | |
| `tests/test_compat.py` | 406 行 | **未审** | 子代理报告它可能对真实生产根有写入路径，**未核实** |
| `tests/test_concurrency.py` | 195 行 | **未审** | |
| `tests/test_stability.py` | 305 行 | **未审** | |
| `run_tests.py` / `pyproject.toml` | 135 / 35 行 | **已审** | |
| `tools/*.py`（4 个） | 443 行 | **已审** | |
| `docs/*.md` | 28KB | **部分** | 全部通读，但只核实了「可机械验证」的断言；设计取舍类未评 |

#### 不在本仓库、本轮仍未审

| 范围 | 规模 | 状态 |
|---|---|---|
| GUI 前端 `static/js/` | **24 文件 / 300KB** | **未审**。是否存在 DOM XSS（记忆正文直接 `innerHTML`）**未验证** |
| GUI 服务端 `tray.py` / `setup_ecology.py` / `install_desktop.py` | 220 + 185 + 87 行 | **未审**。`install_desktop.py` 会写桌面入口、`setup_ecology.py` 会探测端口起服务，都有副作用 |
| companion 仓库 `src/` | **68 文件 / 651KB** | **未审**。那是旧 Hermes 线的主体，本报告只审了 dsh 线 |
| companion `tests/test_gui_v32.py` | 24 条 | **未跑未审**。S14 在 GUI 侧**零测试覆盖** |

#### 方法论层面的缺口

1. **未在真实 dsh 会话里跑真 LLM 轮次**。S15 的「`turn()` 期间阻塞」是从宿主源码
   （`dsh-agent-loop/lib/index.js:567`）+ stub ctx 实测推出来的，没有端到端计时。
2. **判据合理性未挑战**。门② 的 14 天/2 次命中、门④ 的 90/30 天、`MERGE_THRESHOLD=0.86`
   是否合适属设计取舍，两轮均未下结论。附实测供参考：`ratio("rsync","rsyn")=0.866`、
   `ratio("sqlite","sqlite3")=0.913`，**都 ≥ 0.86**，短文本轻微差异会被判同源合并。
3. **GUI 有多个并存版本，未确认哪个是生产实例**。`collector.py` 三处哈希一致
   （`B13408AE8A85`），但 `eco_gui.py` 有两版（`BF51BC69AE3B` / `0BF8925708C6`）。
   `README.md:84` 与 `OPS.md:15` 让你用 `--eco-root`，而该参数只在较新那版存在——
   **按 OPS 在旧树上跑会 `error: unrecognized arguments`（rc=2），已实跑确认**。
4. **子代理产出的独立性（重要区分）**：第二、三轮共派出 7 个子代理并行审。**风险最高的
   9 条我已亲自复跑确认**——S12 假修、S13 绕过只读、S14 slug 穿越、S19 回滚指令、
   S25 子串匹配、S33 pytest 不收集、S36 XSS、S27 静默归零、S31 旧库不兼容；
   其余条目为子代理实跑结论，我未逐条复跑，阅读时请保留这一区分。

**一句话总结覆盖度（第三轮之后）**：本仓库 `src/` 的核心四门与数据面**已审透**；
`tests/` 4100 行**已全读**（发现 12 条恒真断言 + 3 个文件不被收集）；
GUI 服务端**已审**（含 3 个副作用文件）；GUI 前端 300KB **已审到 sink 层**
（`starmap.js` 67KB 只精读约一半）；companion 旧 Hermes 线 651KB **已审主要文件**
（`write_gate.py` 350/984 行、`eco_health_check.py` 120/1019 行未通读）。

**仍然没有覆盖的**见下节。

---

### 第三轮仍未覆盖的

| 范围 | 规模 | 状态 |
|---|---|---|
| GUI `starmap.js` | 67KB / 1400 行，精读了约一半（1-260 / 430-550 / 860-980 / 1180-1400） | 中间 550-860、980-1180 **未逐行读**，不排除仍有未转义点 |
| GUI `gl3d.js` / `force.js` / `anim.js` / `particles.js` | 约 50KB | 只做 sink 模式搜索 + 局部精读 |
| GUI `style.css` | 56KB | **未审**（CSS 注入在现代内核已失效，但内联 style 值的 CSS 逃逸未逐行查） |
| 旧线 `write_gate.py` | 984 行，读约 350 行 | **未通读** |
| 旧线 `eco_health_check.py` | 1019 行，读约 120 行 | **未通读** |
| 旧线 `eco_review.py` / `similarity.py`(含 ONNX) / `eco_eval*.py` / `eco_note*.py`(7 个) | 约 150KB | **仅 grep，未通读** |
| 旧线 `experiments/` | 67KB | **未审** |
| 旧线 18 个 `test_*.py` | — | **未审** |
| **真实浏览器验证** | — | S36 的 XSS 是 node 复现 + 字符串分析，**未在真实浏览器 / pywebview 里点一次**。要 100% 落地，建议手工放一个 `type: <img src=x onerror=alert(1)>` 的 `exp-*.md` 点开条目看 |
| **并发竞态压测** | — | 旧线 F-06（裸 `unlink` 锁）是读出来的，**没有构造双进程实测** |
| **symlink 穿越** | — | 未测（本机无开发者模式） |
| **逐用例变异** | 168 个用例 | 只对 9 条高价值可疑用例做了 13 次单点变异实测，**其余靠静态阅读 + 28 个变异体结果外推**，「健康」不等于「每条都证过」 |
| **`test_compat.py` 全根指纹** | — | 只对 `memories/` 子树 + `eco.db{,-wal,-shm}` 做指纹，没对 `hermes/` 根下其它 100+ 文件（`state.db` 333MB、`sessions/` 等）做全量前后比对 |



| 优先级 | 动作 | 理由 |
|---|---|---|
| P0 | 圈改为从 `exec.agent` 取，废弃 `state.circle`（S2 + S3 + **S12**） | 唯一会造成**机密跨项目泄漏**的缺陷，且两次「修复」都没修掉 |
| P0 | GUI `detail_body` 加路径校验（**S14**） | 未鉴权任意文件读取，只需一个 GET |
| P0 | 统一「条目名合法性」的单一来源（S1） | 唯一会**崩门**的缺陷；真实旧库 85% 命中 |
| P0 | `tools/measure.py` 改走 Root 只读契约（**S13**） | 会向「已判只读」的根写库，破坏自证机制的全部意义 |
| P1 | `damage_reason` 只作用于首个 frontmatter 块，且判据与读取共用同一解析器（S4 + S5 + **S16**） | 一宽一严两个方向都在破坏数据可见性；两套解析器是 H2 半修好的根因 |
| P1 | `hit` 键统一为 `fm.id or name`（S7） | 直接决定「使用驱动治理」是否真的生效 |
| P1 | `gates.py:191-197` 在改名**前**取指纹；dup 分支的 `occurrences` 去重（**S17**） | 「防回退」与「hits=0 进 L1」两条灌水路径 |
| P1 | 维护改成不阻塞 `turn()`（**S15**） | 500 条 detail 时收尾延迟 5–25 秒 |
| P1 | `run_tests.py` 把「跳过」与「通过」分开计，0 组匹配要红（**S18**） | 假绿会让所有「全绿」结论不可信 |
| P2 | 修 OPS 的两条回滚指令，或补 `supersede` / `restore` 子命令（**S19**）；`init --repair`（S6） | 照文档操作会把用户带沟里 |
| P2 | 加门级互斥锁（**S22**）、账本去重（**S21**）、pack hash 实时校验（**S24**）、`show_catalog --scope` 校验（**S23**） | 有明确修法，影响面小 |
| P3 | `prune` 覆盖面（S10）、插件读配置（S11）、文档漂移批量修正（**S25**） | 体验/一致性，无数据风险 |

---

## 附 A：可直接重跑的复现脚本

| 脚本 | 验证 |
|---|---|
| `probe5.py` | S1 在真实旧库副本上触发（原件未动） |
| `probe_r1branches.py` | S1 门① REFER 分支也抛（旧库无 `fp` 字段） |
| `probe_order.py` / `probe_persist.py` / `probe_rerun.py` | S1 卡死机制与"不反复降级"验证 |
| `probe_recovery.py` | S1 读取通道自相矛盾 |
| `probe_api_layer.py` | S1 根因在 API 层（绕开 CLI 亦复现） |
| `probe_traversal.py` | **正面结论**：路径穿越防护有效（13 形态全拒） |
| `sub_host/realhost.mjs` | S2 + S3 在**真实宿主 dsh-tools** 下复现 |
| `bleed_final.mjs` / `load_leak.mjs` | S2 / S3 的 stub ctx 版（结论一致） |
| `probe_widen.py` / `e2e_widen.py` | S4 九种形态 + 端到端泄漏 |
| `probe_damage.py` | S5 合法正文被误判 |
| `probe_core.py` R3 | S6 永久只读 |
| `probe4.py` C1/C3/C4 | S9 / S7 / S8 |
| `probe_config2.py` | S11 逐常量列出真实消费者 |

### 第二轮新增脚本
| 脚本 | 验证 |
|---|---|
| `host_ident.py` / `asar_tools2.py` / `session_shape.py` / `host_events.py` | 生产宿主 app.asar 内 `dsh-tools@0.2.1-rc.3` 的 `execute(args, exec)` 与 `session.header.cwd`（S2/S3 在生产版本上仍成立） |
| `probe_gui.py` / `probe_gui_slug2.py` / `probe_gui_slug3.py` | **S14**：GUI `slug` 穿越（起真服务 + 根外标记文件）；Host 校验 / 静态穿越正面对照 |
| `probe_concurrency2.py` / `probe_concurrency3.py` | **S21** 账本双计、**S22** 无单写锁、`write_item` 读改写丢更新 |
| `probe_packs.py` | S24 pack hash 快照；**正面结论**：10 种穿越形态全拒、`packs.json` 损坏 fail-open 到安全方向、mount 零写入、uninstall 保留文件 |
| `probe_config_consumers.py` | **S25**：`test_config_keys_have_consumers` 是子串匹配非 AST |
| `probe_cfg_quota.py` | 正面结论：`[quota] promote_max_per_run` 配置真生效 |
| `verify_three.py` | 父代理亲自复核 S19（回滚指令）、S13（绕过只读）、S25（子串匹配） |
| `verify_two.py` | 父代理亲自复核 S23（show_catalog 穿越）、demo 的 GBK 自崩 |
| `verify_root_env.py` | **S25**：插件只认 `ECO_HOME`、核心只认 `MEMORY_ECOLOGY_ROOT` |
| `h_review/`（子代理产出） | `h2_matrix.py`（14 形态矩阵）、`h3_probe2.py`（防回退死代码）、`h1_probe.mjs`（H1 真修好）、`h1_probe2.mjs`（warn 不可达）、`h1_scale.mjs`（阻塞计时）、`h4_final.mjs` / `h4_discriminate.mjs`（S12 假修） |

> 全部位于 `D:\work\_tmp\audit\`。真实数据根（`%LOCALAPPDATA%\hermes`、`%LOCALAPPDATA%\dsh\memory-eco`）仅做只读复制/只读打开，**未写入一个字节**。

## 附 B：审查期间的工作区变动（影响复核口径，必须声明）

审查进行中，仓库被**其它 agent 并发修改**（用户已确认属正常）。因此本报告的行号以
**本报告落盘时的文件状态**为准，并据此校正过一轮：

| 文件 | 变动 | 影响 |
|---|---|---|
| `README.md` | 审查期间**被外部改动**：HEAD 的 `v3.2.0` 标题改成 `v3.2.2`，并新增 4 行版本轴说明 | 报告里所有 `README.md:NN` 已按**新行号**校正（原 `:102`→`:106`、`:46`→`:50`、`:131-139`→`:135-142`） |
| `CHANGELOG.md` | 会话开始前即为 `M`（未提交） | 与本次审查无关 |
| **第二棵同名树** `C:\Users\qy160\dsh-memory-ecology\core\` | 存在，且 `gates.py` 等文件**哈希与本树不同** | 已逐文件核对：`gates.py`/`root.py`/`store.py`/`paths.py`/`cli.py`/`retrieve.py`/`config.py` **内容完全相同**，差异仅为**行尾（CRLF vs LF）**。故本报告对 `src/` 的全部结论对两棵树同时成立 |

**这对复核的影响**：如果你在本报告落盘后再改这些文件，行号可能再次偏移。
**复核时请以「符号名 + 代码内容」为准，不要只信行号**——本报告的每条结论都附了可搜索的
标识符（函数名、变量名、错误文本），它们比行号稳定。

**我没有修改任何被审代码**：`git diff HEAD -- src plugin tests tools run_tests.py pyproject.toml docs` 输出为空。我只写了 `REVIEW.md`。

## 附 C：自我更正记录

整理本报告时修正的结论（早期版本可能已流出）：

| 原说法 | 修正为 | 依据 |
|---|---|---|
| S1「每跑一次向前挪一格」 | 先处理完所有 ASCII 名条目、再在第一条 CJK 上**永久卡死** | `probe_order.py` 三组实测 |
| S1「ASCII 名条目会被**反复降级**」 | **不会**——首次降级即把 `last_verified` 设为当天（`gates.py:909`），此后不再超期 | `probe_rerun.py` 连跑 3 次状态不变 |
| S3「多余键必被宿主放行」 | 越权**确认**，但"多余键必放行"的**机制未确证**；改以 `memory_search` 的公开 `scope` 参数为主要依据 | 真实 `validateArgs` 链路未跑通到可下结论 |
| S2/S3 仅 stub 复现 | 已在真实 `dsh-tools` 下复现，**确认为缺陷** | `sub_host/realhost.mjs` |
| 早期探针曾报"泄漏"又报"无泄漏" | 我自己的两个探针有 bug（漏传 `root`；用回显查询词的"没有命中"做正则判断） | 修正后重跑 |

### 第二轮修正（接续审查时发现第一轮的结论需要调整）

| 原说法 | 修正为 | 依据 |
|---|---|---|
| 第一轮「`tools/measure.py` 是薄壳，无风险」 | **不成立**。它绕过 Root 只读自证写入（S13），是 P0 级缺陷 | `verify_three.py` B 组实跑 |
| 第一轮「14 天/2 次命中判据是否合适未下结论」 | 保持未下结论，但补一条**确证**：该判据的**输入**（`hit` 计数）因 S7 键不一致而结构性失准 | `probe4.py` C3 |
| 第一轮「GUI 未审」 | 已审，S14 为严重级；但**前端 JS 仍未审** | `probe_gui_slug2.py` |
| 第一轮「子代理复核未完成，结论全部由我本人实跑」 | 第二轮 3 个子代理均正常产出；其中 5 条最硬结论仍由我亲自复跑确认 | §七 #8 |
| 第一轮把「探针层级」当作已对准 | 第二轮有两次**我自己算错路径深度**（`detail_body` 少一层、`catalog_dir` 少一层），导致先报"无泄漏"。修正层级后复现成功 | `probe_gui_slug2.py`、`verify_two.py` 的修正版 |
| 第三轮我把 `measure.py` 的坏帧测成「安全」 | **我写错了测试**：坏帧被重复压缩了两次。重测后确认真问题 —— 一帧字节损坏，整个会话统计静默归零（S27） | 两次对照实测 |
| 第三轮我把 XSS 的 `md()` 判成「有可执行标签」 | **我的检测正则把 JSON 的键算进去了**。只看值：6 个 payload 全部被转义，0 个可执行。`md()` 是安全的 | `verify_xss3.py` |
| 第四轮我把 `version.collect()` 当成判定函数 | `collect()` 只采集，`report()` 才判定。用 `report()` 重测后确认 `3.2.20` 被判 ok（S47） | `verify_cb.py` + 直接读 `version.py:74` |
| 第四轮我先测出 `measure_root` 在坏数据下「OK」 | **沙盒文件名不匹配 `session*.jsonl*` 的 glob**，文件根本没被扫到。改正文件名后复现了崩溃（S43） | `verify_cb.py` |
| 第二到四轮我引用子代理结论 | **风险最高的 13 条我已亲自复跑确认**（S12/S13/S14/S19/S25/S27/S33/S36/S42/S43/S44/S46/S47）；其余为子代理实跑结论，未逐条复跑 | 见 §八 |
