# 变更记录

版本号唯一权威来源：`src/memory_ecology/__init__.py: __version__`。
一致性由 `python -m memory_ecology version` 校验（八处：核心 / pyproject / plugin/package.json / VERSION.md 首条 / CHANGELOG 首条 / run_tests 横幅 / gui-v3 的 package.json 与 index.html 标题；gui-v3 两处为可选位，文件存在才查）。

---

## 未发布（v3.4.3 进行中；发版时并入对应 `## vX.Y.Z` 小节）

> 本节登记工作区已落库、随下一版发布的**输出语义变化**——受影响调用方逐条对号。

- **`eval.py --suite` 新增外部套件分发**（tools/eval.py `_external_suites` /
  `_run_external`，M1-G4-2 授权改动；evals/__init__.py 未动）：`--suite`
  的名字全部命中**显式分发面** `_EXTERNAL_SUITE_MODULES` 时逐套件独立临时
  沙盒跑分——4 对映射：`longmemeval-s`→evals.longmemeval（唯一不等名映射，
  模块名不带档位后缀）/ `longmemeval-v2`→evals.longmemeval_v2 /
  `halumem`→evals.halumem / `ablation`→evals.ablation（实现在 evals/ 各模块，
  共享判定器 evals/harness_judge.py；数据缺位 fail-closed，pinned sha 不符
  不出数）。**受影响：`--suite` 传未知名**——不命中显式分发面（含别名拼写
  `halumem_s`、裸模块名 `longmemeval`、混内置套件 / all）一律回主管线
  exit 2，不猜、不静默跳过（评审必改：初版按连字符→下划线 import 成功即
  准入 + `removesuffix("_s")` 别名回退，未注册名照跑、回执 suite 标签与
  输入不一致——已收紧）。**受影响：已注册名模块坏**（import 失败 / 无
  `run()`）——不再谎报「未注册套件」exit 2，改为 RuntimeError 带真因 →
  ❌ exit 1。smoke / all 主管线零改动；`--limit` 为新增旗标，仅外部套件
  分发生效。**受影响：外部分发下 `--out` 语义**——收**回执目录**（套件
  自装配 receipts-<套件>-*.json 文件名），与主管线（回执文件路径）相反；
  传文件路径 / `.json` 后缀在进沙盒跑题前 fail-fast exit 2 带指引（不再
  是 WinError 183 被泛 except 包成「套件失败」exit 1 的误导报因）。
- **`eval.py` / `evals/ablation.py` 启动红线加摘 `MEMORY_ECOLOGY_SEARCH_BACKEND`**
  （同 bench.py 批次；评审必改）：宿主设 scan 时旧版 eval 回执硬钉
  `mode="fts"` 却真跑 scan 降级档、ablation 阶梯整条滑进 scan（归因表全错
  还不出错）。**受影响：依赖宿主 `MEMORY_ECOLOGY_SEARCH_BACKEND` 指挥评测
  进程的调用方**——旗标现在启动即摘，评测/消融档位只由代码内参数面决定。
- **`harness_judge` abstention 判据变更 judge/1 → judge/2**（evals/
  harness_judge.py `abstained`，三套件回执输出语义变化）：judge/1 的
  「top-1 名次深于阈值」判据在单通道 RRF 下数学不可实现（top-1 融合分恒
  1/(RRF_K+1)×significance ≥ 1/61≈0.0164，任何钉死阈值够不着，三套件实测
  abstention_accuracy 全 0.0 的死占位）；judge/2 如实降格为**空结果代理**
  （检索零命中判 abstain）。**受影响：消费三套件（longmemeval-s /
  longmemeval-v2 / halumem）回执 `abstention_accuracy` 与 `judge_version`
  字段的调用方**——口径按 `judge_version` 区分，judge/1 旧值与 judge/2 新值
  不可纵向比；历史回执的 judge/1 口径不变。
- **`tools/bench.py --variance` 方差协议修复：缓存型靶逐轮真测**（M0-G3 评审
  必改）：`--variance N>1` 下第 2..N 轮此前直接复用第 1 轮的进程内缓存读数
  （vec 回填墙钟 `_VEC_BUILD`、warm p50 `_WARM_P50`），输出 `rounds=N`、
  `range` 恒 0.0——把「只测一轮」谎报成「N 轮完美复现」。现在**被计量量**逐轮
  绕缓存重测（vec 回填每轮统一走 `similarity.vec_rebuild` 删表重放，空库首嵌
  同量纲；warm p50 逐轮重测覆写缓存；沙盒/语料**建库成本**仍建一次复用，
  其量纲不在计时区）。**受影响：`--variance N>1` 消费方**——warm/斜率/vec 行
  的 min/max/range 从恒等值变为真实全距；**受影响：比对 bench 行注的调用方**
  ——`vec_backfill_rate` 与 `scale_curve@1M` 两行 note 文本随口径注更新
  （基线 note 已同步重归档，护栏测试逐字对表仍绿）。
- **`scale_curve@1M` 斜率行护栏改专口**（同批评审必改）：该行 ms 列是 4 个亚
  毫秒 warm p50 的 log-log 拟合斜率，单点 ±0.02ms 抖动即摆动斜率 ±0.07——
  普通 2×（旧上限 0.064）下三次独立测量 0.043/0.087/0.095 可红可绿。改走
  固定判据 <1 + 专口倍数 4×（基线按 `--variance 5` 中位 0.031 重归档，判据
  常量与基线 `guardrail.slope_row` 互钉，实现仍单源在
  tests/test_bench_guardrail.py `violations()`）；斜率可合法为负（修后单跑
  实测 -0.086——p50 全在抖动带内时拟合斜率过 0，平/降仍满足 <1 亚线性判据），
  与 bench 失败标记 -1.0 的相撞以 `==-1.0` 单判失败，其余负值照常绿；p50 原值由
  `fts_query@*_warm` 四行普通 2× 逐行覆盖不变。**受影响：无**（唯一判据
  实现一处内部分流，普通行 2× 判据逐字不变）。
- **闸门运行器 env 红线补齐 + 回写账面入库收口**（同批评审必改）：
  run_tests.py 与 tests/test_sa_contract.py 的 child_env 补摘
  `MEMORY_ECOLOGY_SIM_BACKEND` / `MEMORY_ECOLOGY_SEARCH_BACKEND`（与
  bench/eval/ablation 同一红线——宿主 export 检索后端旗标此前会流入 sa
  golden 逐字节重放）；evals/receipts/ 的 `writeback_queue.jsonl`（回写触发
  留痕）与样张 `sample-smoke-synth-tier-all.json`（sandbox_root 已剥离占位串，
  TestCommittedSamples 守门）随本批 commit 入库，兑现 .gitignore 自订规则
  （「追加的条目须随收口 commit 入库」）。
 - **`gate all` 新增自动 prune 调度**（src/memory_ecology/gates.py `_auto_prune`）：
  四门顺跑收尾**每天至多一次**归档 `hit` / `circle_hit` 账本与备份（水位文件
  `.eco/prune.watermark`，ARCHITECTURE §12 已知边界 4 收口）。**受影响：`gate all`
  输出新增 `auto_prune` 字段**（dry-run 为 null；其余调用方未知字段自动忽略）。
- **归档范围扩到 `inject_event` 账**（ledger.py `prune_inject_event` +
  config.py `INJECT_KEEP_DAYS`；cli.py `cmd_prune` 人工口、gates.py `_auto_prune`
  自动口同批并入，同 hit/circle_hit 口径默认保留 180 天）。**受影响：`eco prune`
  载荷**——新增 `inject_event_rows_deleted` 字段；**sys 账 prune 事件 note**——
  人工口（`deleted=… circle_hit=… inject_event=… moved_backups=…`）与自动口
  （`hit=… circle_hit=… inject_event=… moved_backups=…`）都新增 `inject_event`
  段；`gate all` 的 `auto_prune` 载荷**不带**该计数（sa 契约 golden 逐字节钉死，
  不动）。受影响调用方：消费 prune 载荷 / 账 event note 的解析方按新字段对号
  （对未知段自动忽略则零影响）。
- **门① 归档段不再读 limit 截断后的文件**（src/memory_ecology/gates.py 归档段 +
  store.py `iter_candidates(text_cache=)` / `unconsumed_counts()`）：在读文件只读
  一遍。**受影响：积压超过门① limit（500 行）时的 `consumed_files` 数字**——
  旧实现会把"没上场但全是已见指纹"的文件直接归档（未走 dup 印证），现在留到
  下轮按同一口径处理；积压在限内的行为不变。顺带修正：已消费指纹的剔除
  （H3）从"改名后回读原路径（读失败落空）"改为改名前用缓存正文完成。
- **取代链补 bi-temporal 双时间轴**（src/memory_ecology/gates.py `supersede`）：
  detail frontmatter 新增 `invalid_from`（有效时间：旧事实在现实中何时失效），
  与 `superseded_at`（记账时间）分离；`supersede()` 新增可选参数 `invalid_from`，
  缺省=记账当天且 SUPERSEDE 账行记 `(defaulted)`；`restore_superseded()` 双轴
  同时清空。**受影响：读 detail 全字段的调用方**（新键为空串=未取代，旧条目
  无此键按缺省处理）。
- **`version` 自检缺席位显式化**（src/memory_ecology/__main__.py `report()`）：
  gui-v3 两处可选位缺席时输出新增 `absent_optional` 列表——"八处口径、实查六处"
  不再是静默降级（ok 判定不变，缺席仍不算 mismatch）。
- **sa 兼容 role 维（P0/P1，四项 wire 变化；契约钉在 tests/test_sa_contract.py）**：
  - **`route` 新增 `--role`，命中时输出新增 `role` 键**（src/memory_ecology/cli.py
    `cmd_route`）：给了 `--role` 时输出为 `{ok,cwd,scope,role}`；**不带 `--role`
    输出仍是 `{ok,cwd,scope}`**，匹配语义与 3.4.x 逐字节一致（roles 维不感知）。
    带圈 `roles`（空/缺=全角色开放）的路由在**对该角色开放的圈里**做前缀最长匹配，
    全不开放回落 global。
  - **`catalog` 新增 `--role`，顶层新增 `scope` 回显键**（cli.py `cmd_catalog`）：
    effective scope 与预算同一口径（`--scope or "global"`）；`items[]` 七键
    （id/kind/scope/line/chars/updated/hits）不动。不带 `--role` 输出不动。
  - **`circles.json` 圈条目新增 `roles` 字段**（src/memory_ecology/store.py
    `save_circles`/`validate_circles`/`_role_allows`）：圈声明只对哪些宿主角色
    开放（非空字符串数组；空/缺=全角色开放）。手改文件允许写 `match.roles`
    （读侧兜底）；写侧 circles-write 会把它**归位**到顶层 `roles`——不再剥成
    空（那会无声扩权为全角色开放）；畸形形态（对象等）写侧拒绝、读侧
    fail-closed。旧配置（无 roles）语义一字不变。
  - **`l1` 新增 `--role`，注入文本按角色分野**（cli.py `cmd_l1` +
    retrieve.py `render_l1_injection(role=)`）：Router 用户气候段进前缀、
    Worker 维持基础段在前的现序；只动 `inject_text` 拼装次序——`memory`/`user`
    两键归属语义与 `sections[]` 的 `text`/`hash` 载体不动（插件 `{file}:{hash}`
    增量指纹账依赖它们）。**不带 `--role` 拼装次序与 3.4.x 逐字节一致**。
  - **受影响调用方对号**：plugin/index.js（首轮 inject_text + L1 指纹增量）、
    GUI core 客户端、任何直接解析 `route`/`catalog` 输出的消费方——新键未知
    字段忽略即可；依赖 `route` 输出恰好三键的调用方需适配。
  - **威胁模型拍板（--role 自声明）**：`--role` 不带凭据，本机任何调用方可
    自称 Router 读 Router 专属圈——roles 维**不防谎报角色**，防的是配置畸形
    与意外扩权（写侧校验 + 读侧 fail-closed）。拍板依据：本机单用户前提下，
    能写 `circles.json` 的调用方本就全权（与 `attachable` 同一信任边界）；
    跨机/多租户场景需要凭据化角色时另立设计，不在 sa 兼容范围内。
- **prune 归档失败不再吞掉**（src/memory_ecology/ledger.py `prune_hit`/
  `prune_circle_hit`）：sqlite3.Error 向上抛——此前失败被记成 0 行（与
  "无可归档"不可区分），自动调度（`gate all` 的 `_auto_prune`）会把失败
  误记成"今天已归档"（水位照写、24h 不重试）；现在失败计入 `auto_prune`
  的 `skipped="error:…"` 且不写水位（下一轮四门即重试）。**受影响：手动
  `prune` 子命令**——库错误时从 `ok:true, deleted=0` 变为 `ok:false,
  error:"internal"`（明确失败，不静默）。
- **`HIT_KEEP_DAYS` 改走 config（死配置修复）**（src/memory_ecology/gates.py
  `_auto_prune` + cli.py `cmd_prune`）：hit 保留期此前读常量 `config.HIT_KEEP_DAYS`
  （circle_hit 走 `config.get`）——eco.toml 里配 `HIT_KEEP_DAYS` 不生效；两处
  统一 `config.get(root, "HIT_KEEP_DAYS", …)`，与 `CIRCLE_HIT_KEEP_DAYS` 同口径。
- **prune 归档窗口改本地水位**（src/memory_ecology/ledger.py `prune_hit`/
  `prune_circle_hit`）：归档窗口此前用 sqlite `julianday('now')`（UTC）对
  `paths.now()` 写入的**本地** ISO 时间戳——错一个时区，归档窗口随时区漂移。
  改为 Python 侧 `datetime.now()` 算好本地水位再下发（字符串比较，字典序即
  时间序）。**附带行为变化（如实登记）**：比较从 julianday 算术改字符串后，
  `ts` 为空串/短截畸形的行从「julianday 解析得 NULL、比较不成立=**永不被删**」
  变为「`'' < 水位` 成立=**会被删**」——hit/circle_hit 的 ts 由 `paths.now()`
  写入、生产上不会为空（遥测账本下无实害），但语义确有变化，特此对号。
  **受影响：手动 `prune` 与 `gate all` 的自动归档**——归档时间窗不再随时区漂移。
- **`unconsumed_in_file` 读失败由吞 0 改 strict 上抛**（src/memory_ecology/
  store.py + `iter_candidates`）：吞成 0 =「读不到 ≡ 全部可归档」，会把读
  失败的候选文件静默改名 `.done.md`、候选无声丢失（H2「损坏必须可见」）。
  本轮续收口：**门① 生产链路同样 strict 化**——`iter_candidates` 对读不了的
  候选文件留 `None` 哨兵（不再吞成空串进 text_cache），文件留在 pending
  原地、下轮门① 自动重整，`gate1` 输出损坏时新增 `damaged` 字段并落
  `gate1.pending-read-failed` event 账。**受影响：门① 调用方**（happy path
  输出逐字节不变，`damaged` 仅在损坏时出现；未知字段忽略即可）。
- **`catalog` 非归一 `--scope` 口径统一**（src/memory_ecology/cli.py
  `cmd_catalog`）：effective scope 一次 `norm_scope` 归一，预算/过滤/`--role`
  回显同一变量——传 `"Proj Demo"` 这类非归一值时旧实现两套口径对不上（预算
  查不到圈、条目过滤不到）。**受影响：传非归一 `--scope` 的调用方**——行为
  从「两处不一致」变为「与条目落库口径一致」；归一 scope 与不带 `--scope`
  的输出不变。
- **消融阶梯 runner 交付**（evals/ablation.py，蓝图 ① 钉 3）：FTS→+vec→+graph→full
  四档逐档实测 + delta 表入 receipts（`ablation_ladder` 扩展字段；相邻档恰差
  一个能力，缺席档 delta=null 不编 0）；嵌入锚点为占位合成替身，receipts 如实
  带 placeholder 标。`python tools/eval.py --suite ablation` 经外部套件动态分发
  （上条 `_external_suites`）调 `evals.ablation.run(root=…, out_dir=…, limit=)`
  出数（exit 0 实跑过闸，receipts 落 evals/receipts/）；`python evals/ablation.py`
  直跑同一实现。**受影响：无**（纯新增文件，不改任何既有输出语义）。

## v3.4.2（2026-11-12）—— 运行时性能收口：12 热点基线→复测 + `tools/bench.py` 交付

- **热点逐项「基线 → 优化后」**（单位 ms/操作；同一口径：`tools/bench.py` tempfile 沙盒 +
  合成数据、先预热再多次迭代取中位数——见下条交付物说明）：
  - `gate3_distill_quadratic_reread` **19252.818 → 80.329**（-99.6%）
  - `gate1_integrate_similarity_pairs` **19937.898 → 340.230**（-98.3%）
  - `gate1_pending_triple_reread` 基线 **265.040**（本轮优化后清单未含该 target，未复测）
  - `cmd_circles_perscope_full_reread` **606.581 → 78.280**（-87.1%）
  - `health_double_read_detail` **121.657 → 81.176**（-33.3%）
  - `cli_startup_import_chain` **126.746 → 58.756**（-53.6%）
  - `write_atomic_fsync_per_item` **1.505 → 0.699**（-53.6%）
  - `hit_stats_groupby_growth` **0.993 → 0.155**（-84.4%）
  - `config_toml_reparse_per_call` **0.177 → 0.038**（-78.5%）
  - `damage_reason_repeated_splitlines` **0.037 → 0.008**（-78.4%）
  - `ledger_log_pragma_per_row` **0.012 → 0.004**（-66.7%）
  - `catalog_payload_parse_ts_per_row` **0.006 → 0.000**（消除）
- **新交付物 `tools/bench.py`**：运行时性能基线工具——对热点清单逐项建**可重复**测量
  （tempfile 沙盒 + 合成数据、先预热再多次迭代取中位数、输出每操作毫秒；
  `--json` 机器可读、`--only` 子串过滤），每轮优化后重跑同一口径即可对比；
  红线机制性保证不碰生产数据（沙盒 + 显式 `--root`）。
- **inject_summary 分母改 14 天水位**（src/memory_ecology/ledger.py:435,467-476）：
  `dead_rate` / `reload_rate` 的分母从「全部 inject_event」收窄为「最近 14 天
  的注入」（ts 水位，与输出 `window_days` 一致）——GUI 健康面板轮询的这条
  账本全表逐行 split 会随账本无界爬升。**受影响：GUI 健康面板的 dead/reload
  数字**（口径收窄，改版前后不可直接续读）；调用方传 `limit_days=0/None`
  可回全量口径。
- **门③ distill `--dry-run` 不再落候选文件**（src/memory_ecology/gates.py:799-810）：
  预演此前每轮净增几百个候选文件（语义副作用 + 下一轮重读面放大）；现与
  门① 同契约——预演什么都不落盘。**受影响：GUI 的「预演」入口**（预演后
  `user_candidates/` 不再出现新候选，这是修复后的正确行为，不是漏写）。

## v3.4.1（2026-11-05）—— R8 GUI 性能 + 三件 P1 收口 + 候选键单源化

- **R8 GUI 性能**：18 视图改 `React.lazy` + `Suspense`（Dashboard 保持静态=首屏默认视图）；
  vite 按 react/three/charts 分组拆包。入口 chunk **1009KB → 97.6KB**，
  three 552KB 独立成块、只在进 3D 视图时加载（首屏 raw 1009→316KB，gzip 280→101KB）。
  CDP 逐视图验收 18/18 真渲染。node_modules 从 D:\archive Junction 换正常安装 + 落 lockfile。
- **05-P1-1 急救箱假修复**：`add()` 曾把「没修」报成「已修复」（库损坏/数据根缺失/CLI 缺失/
  cron 报错全中招 → all_ok 恒 True、退出码恒 0）。改：`fixed` 必须真执行修复且复评通过，
  探针失败（拿不到证据）不算修好。
- **05-P1-2 发布链清场绕过**：`main()` 的 `except SystemExit: raise` 直接重抛，
  而 build() 内三处 SystemExit 都在已写入几百文件之后 → 半更新树留下。
  改：同样清场再重抛，以 `_PUBLISH_TOUCHED` 为闸（拒绝型退出不得清场），
  旗标在进入破坏性清空循环**之前**置位。
- **05-P1-3 meta 写副作用**：`core_call(["init"])` 在 TTL 缓存外 → healthz(20s)/meta(8s)
  每轮 spawn 写子进程、GET 有建根副作用。改：meta 纯只读（读 root.json + 进程内 import），
  建根拆 `ensure_root()` 只在启动调一次；只读成因直接取核心 `Root.open()` 的四种；
  `core_ok` 改用 `_is_v3_2_0` 判据（v3.1 镜像不再假报可达）。
- **01-P1-2 候选匹配键单源化**：写入用 trait(80)、查重用完整正文(60)，低词密度正文两键
  永不相等 → 每轮重造候选（created 归零、观察期结构性失效）+ 2 会话时当轮把 `- - -`
  晋升进 USER.md + 每轮多一个 `.promoted.<stamp>.md`。改：`_cand_key()` 唯一口径；
  `_is_marked_candidate()` 按点号段识别三种终态；`_trait_of()` 按词字符含量取窗口，
  纯标点正文拒收并记 `skip`。
- **版本自检扩面**：`version` 增加 `integrations/gui-v3/index.html` 的 `<title>` 校验位。
- **测试可信度**：M2c 从「8% 概率竞态」改为确定性断言（外部持锁时 append_line 必须阻塞，
  100% 必红）；T8d 补「显式他圈名」绕过分支（search + load 两处，变异验证必红）。

## v3.4.0（2026-11-05）—— 3.4.0 重构：R1 测试可信度 + R7 版本大一统

> 3.4.0 的完整范围与闸门清单见交接文档 §10/§13；本段只记已落库项。

- **R1 测试可信度**：三条红（compat 门②封零 / src 检索报告）判定为断言过期并修复——历史证据改钉合成账本语义回归；run_tests.py 假绿四路径全堵；1267 行脚本式测试入 pytest（收集 167→213）；12 条恒真断言清零；变异抽检必红实证
- **R7 版本大一统**：全仓版本收敛 3.4.0（含 plugin/GUI/CHANGELOG/README）；run_tests 横幅动态化；version.py 自检扩面（run_tests 横幅防回潮 + gui-v3 + CHANGELOG 首条）并改精确比对（S47：3.2.20 曾判 ok）
- **root.py 中文名两档放行**落库（对齐 C 仓 26cdee7，S1 销账·D 仓侧）
- v3.2.2+ 的多生态圈动态机制（主圈常驻/副圈热挂载/两层筛选）随本版转正

## v3.2.2+（未发版）—— 2026-10-31

两个批次合入（L1 七步收口 + 多生态圈动态机制）。版本号维持 3.2.2 待发版拍板
（`version` 四处一致性检查通过是本批次的验收项之一）。

### 批次一 · L1 七步收口（第三轮对抗审查的遗留缺陷）

子代理在途工作的接管与补齐，全部有回归钉住：

- **L1 无人读**（步骤 1-3/7，在途已完成）：`catalog`/`search` 读 L1（常驻段
  `l1` 键 + 影子命中标注 `source=L1`）、`l1` 命令（MEMORY.md 全文 + USER.md
  摘要，按 § 段预算截断）、插件 `agent/pre-step` 增量注入通道（首轮全量
  ≤1500 字符，变更才追加——**不进 systemPrompt 前缀**）、S3 scope fail-closed
  （模型的 scope 参数不再优先于路由圈）。
- **health 消费端对账**（步骤 4）：`gates.l1_reconcile()`——账本声称 promote
  进 L1 的条目必须"还在 L1 或有挤出账"，静默丢失报 warn（生产根实测
  checked=0 真实：门② 从未成功 promote 过，与已知空转画像一致）。
- **gate 进程锁**（步骤 5）：`proclock.py`——**OS 字节范围互斥**
  （`msvcrt.locking`/`fcntl.flock`，与 `paths._append_lock` 同款已实测模式）。
  v1 文件协议（pid+ts+30 分钟判死）被两轮对抗测试证明修不干净（check-then-act
  双获锁 → 接管 TOCTOU，5 轮复现 4 轮），v2 让 guard 旁路文件上的字节锁当裁判：
  进程死锁自解，8/8 并发轮次恰好一个赢家、CLI 实弹 5/5。证据锁文件只做观测。
- **pin 保留区**（步骤 6）：`pin: true` 的条目 `_extrude` 与 protect 同级豁免
  （提升撤销路径同样尊重）、门④永不降级（kept 账可见 why=pinned）；
  `_int()` 顺手剥引号（`occurrences: "3"` 静默当 0 的实测坑）。

### 批次二 · 多生态圈动态机制（设计文档 `docs/多生态圈动态机制-设计.md`）

主圈 = 大气层（三层常驻不可挤掉），副圈 = 可动态挂载的特化泡（末端注入、
热加载、用完分离）：

- **charter**：主圈物理法则段（`[charter] charter_rules`，字节稳定，前缀
  order 9005）；气候（USER.md 摘要）与基础物种（MEMORY.md/全局目录）走既有
  L1 pre-step 与目录段——三层各自的不可挤掉通道。
- **注入拓扑 v2**：前主后副。副圈目录全部走 `agent/pre-step` 尾段消息
  （`eco:circle`，≤900 字符总闸、按最终文本实长判定、整圈全进/全丢、丢弃
  显式标注、变更才注入）；路由圈 = 默认挂载的副圈，不再用同名段遮蔽进前缀。
  per-agent 挂载桶（`circlesByAgent`，64 桶上限）承接多 agent 隔离；
  L1 注入状态同样 per-agent。
- **agent 主导激活**：`memory_circle_list / attach / detach` 三工具——挂载
  fail-closed（未声明圈 / `attachable: false` 一律拒绝，核心判 + 落账），
  分离即停注（历史消息随 compaction 滚出）；S3 允许集合从 `{routed}` 扩为
  `{routed} ∪ attached`（挂载是显式授权动作，未挂载圈依旧拒绝）。
- **两层写入筛选**：投递方 `deposit --scope` 初筛（字母数字类圈名塌缩拒绝、
  部分塌缩带 warn）→ 门①可插拔判圈 judge（`integrate(scope_judge=…)`，
  LLM 由调用方注入、核心保持纯 stdlib，fail-open，RESCOPE 落账）。
- **跨圈命中账**：`circle_hit` 表（routed 圈会话命中挂载圈条目）→
  `circles-stats` 聚合（suggest 按 distinct id 计数，防刷）；prune 归档
  180 天。这是未来"驯化晋升"与宇宙泡"泡间桥接"的数据源。
- **首批副圈部署载荷**：`docs/首批副圈-circles.json`（dsh-eco-dev + quant-lab）
  + `docs/首批副圈部署说明.md`——本轮不触生产（热重载红线单独排期）。

### 质量门（用户规程：两轮审查 + 中间漏洞扫描，全部独立子代理执行）

- 质量门①：缺陷审查 12 条（P1×3：L1 状态未分桶 / 锁 TOCTOU / circleOf 逗号
  表达式既有一行 bug）+ 安全测试 6 漏洞（global 会话检索旁路等）——全修。
- 漏洞扫描：11 条（高 1：锁接管 TOCTOU 复现；中 2：并发 attach 重复项、
  工具桶跨会话串味）——高/中全修，低全修或文档化。
- 质量门②：二轮审查 10 条（JS 里写 Python `%` 格式化 → 尾段首行字面 NaN、
  attach 跨桶串写、per-circle 预算被插件全局参数压过等）+ 二轮安全测试
  （并发锁 R5 复测通过 8/8 + CLI 5/5，6 条新发现全修）。
- 终态测试：pytest **203 passed**、插件 mjs **30/30**、`run_tests.py` **7/7**
  （含变异 168s、稳定性、并发）；红线 1 静态扫描（禁 unlink）持续在位。

---

## v3.2.2 —— 2026-10-29

五条治理缺陷修复。全部**独立复核**（不采信模拟验收报告结论）：宿主根因从
`app.asar` 里解出 `dsh-agent-loop` 源码核对，每个缺陷都写了可执行复现脚本实跑，
修完再跑同一脚本确认"不再复现"。

### 修了什么

- **H1 门②③④ 结构性从不运行**（最严重）。根因是宿主调用顺序：
  `turn()` 内部派发 `agent/turn-stopping` → turn 返回 → `kick().finally` 才切 idle，
  所以事件处理器运行时 `phase.kind` 必然是 `running`；而
  `runMaintenance(job)` 在非 idle 时**同步抛**。插件每轮必抛、catch 只写 debug，
  于是 `gate all`（门②③④ 的唯一调用点）**从未执行**，三张账本恒为空。
  → 不再抢 phase，直接 `enqueueMaintenance` 进插件串行链；catch 提升为 `warn`
  （旧实现把所有失败都藏起来了）。实测 200 条 detail 上 `gate all` 0.27s。
- **H2 损坏即隔离**。宽松解析对坏 frontmatter 返回 `({}, 全文)`，`scope` 因此回落
  成 `"global"`——**最宽的取值**：损坏一个字节就把圈内机密单向放宽成全局可见；
  紧接门④ 又拿"全文"当正文回写，造出两个 frontmatter 块与矛盾 `status`。
  → `store.damage_reason()` 判定；损坏条目不进目录/检索/门，`root.item()` 拒绝读，
  `health` 增加 `damaged[]` 并置 `warn`。口径刻意保守：只认"明确写了 frontmatter
  但坏了"，无 frontmatter 的老文件不算损坏（既有合法形态，有用例钉住）。
- **H3 `merged` 分支不消费候选**。候选指纹不进 `known` → 文件永远判"未消费"、
  pending 永久卡住；且下次 reconcile 又把同一句话当未知再 `+1 occurrences`，
  **不新增任何候选也能灌水**（实测 2→3→4→5），而门② 拿 occurrences 当提升判据
  → `hits=0` 的条目照样进 L1。破坏了"幂等"这个已写进文档的承诺。
  → `merged` 分支补 `known.add(fp)`；已消费文件指纹剔出 `known`；
  新增 `store.candidate_lines()` 让"判重"与"判消费"共用同一口径。
- **H4 冷路径无圈隔离**。核心 `--scope` 语义本来是对的，缺陷全在插件：
  `memory_search` 只认 `args.scope`（省略即全库），`memory_load` 干脆不校验，
  而插件在 `agent/created` 早已算出 `state.circle` 却没用。
  → 两者都用 `state.circle` 兜底；显式 `scope=global` 仍放行（不误伤明确意图）；
  跨圈 `load` 回"没有这条记忆"，不确认其存在，避免被用来探测圈名。
- **新发现（报告与交接文档都没有）：`dormant` 永远回不到目录**。目录只收
  `status == "active"`，而 `review()` 的 `used_recently` 分支只刷新
  `last_verified`、**不改 status**；`bring_back()` 有实现却**没有任何 CLI 入口**。
  三者合起来 = 记忆被反复使用仍不在上下文里，用户无恢复通道，目录单向收缩。
  H1 长期不修把这问题掩埋了，H1 一修立刻暴露（实测降级后连检索 5 次仍是 dormant）。
  → 被使用 → dormant 回 `active`（记 `review_log revive` 账）；新增 `bring-back`
  命令；`archived` 保持终态，撤销需要显式意图而非一次偶然命中。

### 升级须知

门②③④ 开始真正运行后，**第一次 `gate all` 会按遗忘曲线降级一批久未使用的条目**
（实测 10 条里降 5 条），它们不再出现在注入目录里。这是设计行为不是数据丢失：
降级条目**仍可被 `memory_search` 命中、`memory_load` 读正文**，被再次使用会自动
回到目录，也可以用 `python -m memory_ecology bring-back <id>` 手动恢复。

### 测试

- 修正三条把 bug 当成规格的用例：`test_corrupt_frontmatter_degrades_not_crashes`
  （`detail` 1 → 0，并断言 `damaged[]`）、`test_isolation_three_circles`
  （补 `search` 冷路径断言，原来只测 `catalog`）、`test_used_entry_is_not_archived`
  （断言 `active`，原来断言 `dormant`）。
- 新增：插件 T8d（冷路径隔离）/ T13（四门真跑）、`test_regressions.py` 7 条、
  core 冷路径与 archived 终态各 1 条、mutation M9 对齐新结构 + M9b/M9c。
- 纪律：每条新用例都在**旧代码**上验证过会红（5 red + 2 error），不是空断言。
- 全量 7 组 7/7 通过；`publish_compat` 重建发布树通过（脱敏扫描 + 守卫）。

### 明确未修

检索词面化（路线结构性上限）、衰减/阈值调参（无真实问题集前调参只是换一组拍脑袋
的数）、`core/` 与 `src/` 合并——都不是本轮工程缺陷。

---

## v3.2.0 —— 2026-10-27

**主题：把已经设计好的治理真正跑起来，并且不再需要 Hermes 才能跑。**

一句话判据：*在没有任何 cron、没有任何 Hermes 的机器上，四张账本连续都有新增行，且 dsh
会话里能看到本圈记忆；打开观测舱能一眼看出哪个门死了。*

### 新增（Stage A · 四道门真正跑起来）

- **核心包 `src/memory_ecology/` 重写为单源**（stdlib only、零宿主依赖、运行期可切根）。
  这是 v3.2.0 的地基：`scripts/lib` 不再是它的物理副本。
- **门① 写入整合**：指纹去重（**指纹含 scope**）→ 同圈内相似合并 → 类型归一 → 取代链
  （`supersede` / `restore_superseded`）。
- **门② 配额巩固**：L1 视图由核心计算；**提升判据不再依赖 L1 已有同源条目**
  （旧实现的慢路径因此永远空转）。新增判据 B「驻留 ≥14 天且被检索命中 ≥2 次」与
  判据 C「occurrences≥2 且驻留 ≥14 天」。**这是"promote 恒为 0"的根治。**
- **门③ 画像蒸馏**：保留 30 天观察期，新增**交叉印证旁路**（`corroborate≥2` 可提前晋升）。
  **这是"89 候选 0 晋升"的根治**——旧实现 64 个候选全卡在观察期，且没有任何旁路。
- **门④ 复核降级**：`last_verified` 由"被使用"刷新（检索命中/加载即视为已验证），
  修掉"最活跃的记忆反被归档"；窗口内被命中免降级；零动作也写 `verify` 留痕。
- **每个门都返回 `blocked[]`**：不动作时必须能回答"为什么"。旧项目 0 promote、89/0 无人能解释。

### 新增（Stage B · 剪断 Hermes 脐带）

- `paths.resolve_root()` **函数式解析**，每次调用现算 → 运行期可切（旧 `config.py:17` 在
  import 期钉死根，20+ 处 `HERMES = hermes_root()` 固化）。
- **零 cron**：四门挂 `agent/created` + `agent/turn-stopping`，幂等、可补账。
- **版本四处对齐机制化**：`python -m memory_ecology version` 一条命令校验，不再手改四处。
- **配置键必须有消费者**：`test_config_keys_have_consumers` 扫描源码，死配置即红
  （根治 `[quota] memory_limit` 那类事故）。
- 核心零依赖实测：`grep -E "hermes|state\.db|jobs\.json" src/memory_ecology/` 为空。

### 新增（Stage C · 上下文插件化产品化）

- 物化视图加 **schema 版本号**（`schema=2`），不符即当过期（**fail-open：宁可少注入，
  不可注入旧格式**）。
- 目录渲染**单源**：`retrieve.render_catalog_text` 是唯一实现，插件 JS 侧与它**逐字节一致**
  （`plugin/test_plugin.mjs::T11` 用真实 Python 输出比对，防双口径漂移）。
- 成本度量接真实会话日志：工具 schema 39k / 系统提示词 5.9k / 追加注入按 source 聚合；
  `zstd` **必须流式解**（单帧解只能解出 1 行——实测踩到的坑，`test_multiframe_zstd` 钉住）。
- 注入成本落 `cost` 账，GUI G6 读同一批行，数字不可能漂移。

### 新增（Stage D · 声明式圈）

- `circles.json`：`{id, display_name, match.cwd_prefix[], budget_chars, catalog_limit, readonly, sources[]}`。
- **路由 = 最长前缀匹配**，按**路径段边界**（`proj2` 不会并进 `proj`），Windows 下忽略大小写
  （否则同一项目会因 shell 起法不同裂成两个圈）。
- **圈级预算生效**：改 `budget_chars` 后目录条数立刻变化（`test_budget_change_takes_effect`）。
- 三圈两向 + 全局可见写成断言（`test_isolation_three_circles`）。

### 新增（Stage E · 记忆插件化，原定 3.3.0，本轮版本号仍是 3.2.0）

- **两种接入**：`mount`（只读挂载，立即进目录，**不写本库**）/ `integrate`（投候选，走门①）。
- **安全边界写进实现**：只读 + 来源白名单 + 每篇 sha256 + `kind` 只接受 `readonly-pack` +
  装/卸只改状态位（物理文件永远保留）+ 疑似注入内容打标。
- 篡改检测：pack 内容被改 → 哈希不符 → **整体拒载**（不留半加载状态）。

### 新增（Stage G · 观测舱 v2.3 接入 v3.2.0）

**目标 GUI 是哪个，这里先说清**：是 `memory-ecology-兼容版/integrations/` 下的
**`gui/eco_gui.py`（8788 服务）+ `gui-v2.3/`（React 19 + TS + Vite 的 iOS 外壳）**，
桌面快捷方式「生态观测舱v2」就指它。

> 期间我一度在 `eco-dsh/gui/` 另起了一套单文件前端——那是**错的目标**，
> 已归档到 `_archive/gui-wrong-target-v0.4/`（含它那份 `test_gui.py`）。
> 教训：接手"升级 GUI"时先解析快捷方式/入口，别按目录名猜。

- **七个新视图**（挂在真实 v2.3 外壳里，与原有九视图并存）：
  **四门实况** `gates` / 圈的视角 `circles` / 注入观测 `inject` / 记忆包 `packs` /
  圈管理 `manage` / 成本面板 `cost` / 急救箱 `firstaid`。
  Dock 换成「驾驶舱 · 记忆库 · 四门实况 · 圈的视角 · 体检」——四门实况是一眼最该看的。
- **两级以上红灯**：`dead`（一行都没有 → 根本没跑）/ `idle-spin`（有行全是心跳 → 跑了没产出）/
  `starved`（有动作但期望的那种从没成功过）/ `stale`。旧界面只能看出第一种。
- **口径不混算**：新端点前缀 `/api/v3.2.0/*`，读 dsh 新根；旧九视图继续读 Hermes 旧根。
  每个视图角标写明来源，**绝不把两个根的数字加在一起**。
- **GUI 与核心同源**：所有数字来自 `python -m memory_ecology <cmd>`，GUI 不自己解析
  frontmatter、不自己算圈、不自己判门死活。
- **写动作只有 5 个**（`circle_write` / `pack_enable` / `pack_disable` / `maintain` /
  `materialize`），全部转发核心 CLI，走确认闸门 + `action_log.jsonl`；
  **没有任何删除/清理记忆的动作**（测试扫源码钉住）。
- 修掉真实服务里两个挡路的旧缺陷：① `_utf8_env` 是 **dict 却被当函数调用**
  （9 个写动作里 7 个在 spawn 前就 `TypeError`，写通道整体是死的）；
  ② `--root` 不传导给子进程（沙盒 GUI 的写会落到生产根）。
- **核心探测必须验版本**：本仓库 `src/memory_ecology/` 是 v3.1 镜像，先命中它会得到
  "核心可达 ✓ 但新视图全 404"的假成功（实测踩到，有断言钉住）。
- **命名纪律**：代码里不许出现 `v32`（读起来像"版本 32"，已误导过一次）。
  统一 `v3.2.0` URL 前缀 + 语义名（`core_*` / `fetchCoreMeta`），测试会扫源码。

### 变更（破坏性 / 需要注意）

- **`memory_ecology.__version__` 现在是版本唯一权威来源**；`VERSION.md` / `pyproject.toml` /
  `plugin/package.json` 三处必须与它一致，否则 `version` 子命令红。
- **记忆层状态机收敛为单轴 `status`**（`active` / `dormant` / `archived`）。
  `fate`（`retained`/`superseded`/`merged`/`archived`）仅作取代链标记使用——旧项目把它当
  skills 的两轴状态机，记忆层塞 `fate` 与 `safeio` 的枚举本来就打架。
- **`agent/session-start` 不再被监听**（该事件在 dsh 0.2.1-rc.x 上不存在，监听它是静默死代码）。
  改用 `agent/created`（payload 带 `source`: `startup`|`resume`）+ `agent/turn-stopping`。
- **`systemPrompt.section` 必须带 `interpolate: false`**（否则目录里的 `{{...}}` 会让装配抛错）。
- **备份策略**：保留最近 8 份，更早的**移入** `_bak-archive/`（**不是删除**——红线 1 不变）。
  生产根曾堆积 29 个无保留策略的 `.bak-配额前-*`。

### 修复（迁移自旧项目的真实 bug）

- **`append_line` 在 Windows 上并发丢整行（8% 概率）—— 本轮最重的一个真 bug。**

  原来只靠 `O_APPEND` 就宣称"只追加所以并发安全"。**Windows 上这个前提不成立**：
  MSVCRT 的 `_O_APPEND` 是"每次写之前先 seek 到末尾"，seek 与 write 之间没有锁。
  6 个进程同时写 9 KB 时，两个进程会算出**同一个偏移** N，各自写
  `[N, N+9017)`，后写的整个覆盖先写的 → **恰好丢一整行**，而且两次 `os.write`
  都返回满长度（所以查返回值也发现不了）。

  实测：40 轮 × 6 进程 × 5 行 × 9017 字节 → `{29: 3, 30: 37}`，**8% 丢行**。
  这不是理论风险：并发投递时会静默丢掉用户写下的记忆。

  修法：Windows 上用一个 1 字节的**旁路锁文件**（`<file>.appendlock`）把
  "seek+write"串起来。两个反直觉的取舍都实测过：
  ① **不能锁目标文件本身** —— `msvcrt.locking` 锁字节区间，同一文件另一 fd 再
  `O_APPEND` 写会撞上自己的锁，`PermissionError 13`（40/40 全失败）；
  ② **锁文件不能删** —— A 解锁后删文件、B 已在旧 inode 上等锁、C 创建新文件并
  拿到锁 → B 与 C 同时进临界区，丢行率从 0% **反弹到 10%**（还出现一次丢多行）。
  POSIX 不需要这把锁（`O_APPEND` 本来就原子）。

  同时把 `os.write` 的**短写**接住（契约是"可能写得比要求少"，不续写会静默
  截断行尾）。

  测试补强：并发用例从"跑 1 轮 × 9 KB × 6 进程"改成
  "**跑 10 轮 × 32 KB × 8 进程**"——丢行是概率事件，单轮漏检率太高
  （变异测试里 M2c 反复存活就是因为这个）；另加一条 `os.write` 短写用例。
  变异体从 24 个增加到 **26 个，26/26 CAUGHT**。

- `chars_of` 不过滤 `None` → 门② 挤出时 `AttributeError`（实测踩到）。
- `mark_consumed` 目标名冲突：同一会话同一天的下一批候选会落到同一个 `.done.md` 名字上，
  POSIX 上 `rename` 会**静默覆盖旧档**（已消费记录消失）。现在冲突时追加毫秒时间戳，两边都留。
- `unconsumed_in_file` 与 `integrate` 的指纹口径不一致（一个含 scope 一个不含）→ 文件永远
  判"未消费"，pending 无限堆积。
- `write_atomic` 临时名必须带 pid（固定名在多进程下会写出半个文件，实测 8 并发丢 6/40）。
- 备份时间戳必须带毫秒（秒级在连写时同名覆盖，等于"备份只剩一份"）。
- `measure` 用 `ZstdDecompressor().decompress()` 只能解单帧（13MB 会话只解出 1 行）→ 改流式。

### 测试

| 套件 | 条数 | 所在仓库 | 说明 |
|---|---|---|---|
| `tests/test_core.py` | 101 | 本仓库 | 核心：paths/root/四门/目录/圈/包/版本/数据安全 |
| `tests/test_compat.py` | 24 | 本仓库 | 旧库格式兼容 + 真实生产根**只读**断言 + 损坏输入 |
| `tests/test_regressions.py` | 28 | 本仓库 | 第二轮审查抓到的 7 blocker + 11 major 的回归 |
| `plugin/test_plugin.mjs` | 22 | 本仓库 | 插件：目录稳定性/fail-open/多圈/渲染一致/死代码回归 |
| `tests/test_concurrency.py` | 12 断言 | 本仓库 | 8 进程并发投递 + 4 进程并发整合 + 备份唯一 + 探针隔离 |
| `tests/test_stability.py` | 27 断言 | 本仓库 | 幂等/目录字节稳定/30 轮无泄漏/300 条压测/50 次重开 |
| `tests/test_mutation.py` | **26 变异体** | 本仓库 | 证明上面几套真的能抓 bug：**26/26 CAUGHT，存活 0** |
| `run_tests.py` | **7 组全绿** | 本仓库 | 一条命令跑完，任一失败退出码非 0 |
| `tests/test_gui_v3_2_0.py` | 24 | 兼容版 | 观测舱 v3.2.0 数据层：核心探测验版本/与 CLI 逐值一致/只读零写入/fail-open/写走核心 |
| `tests/test_gui_contract.py` | 9 | 兼容版 | 前端四处注册表一致 + 主屏不重名 + 不许出现 `v32` 写法 |
| `tests/test_gui.py` | ~~38~~ | **已归档** | 那是错目标那套 GUI 的测试（`_archive/gui-wrong-target-v0.4/`） |

> 两个仓库各自 `python run_tests.py`：**dsh-memory-ecology 7/7**、**memory-ecology-兼容版 57/57**，全绿。
>
> **读表提醒（2026-10-30 审计补充）**：`所在仓库` 列写「兼容版」的三行
> （`test_gui_v3_2_0.py` / `test_gui_contract.py` / 已归档的 `test_gui.py`）**不在本仓库**——
> 它们属于 memory-ecology-兼容版那棵树。本仓库 `core/tests/` 实际只有 6 个文件
> （`test_core` / `test_compat` / `test_regressions` / `test_concurrency` / `test_stability` /
> `test_mutation`），加上 `plugin/test_plugin.mjs` 共 7 组。此前仅靠"所在仓库"这一列区分，
> 容易让读者以为本仓库也有 GUI 测试，故显式说明。

**变异测试是这套测试体系的信任基础**：第一轮跑出 5 个存活 + 1 个无效，说明有 5 条断言是
同义反复（比如"BOM 用例"用 `assertIn` 断言，BOM 残留时子串仍匹配，等于没测）。补强后
24/24 全抓 —— 这才是"测试通过"有意义的前提。

### 数据面（本次实测，用于校准判据）

- 生产 detail 229 篇，`occurrences` 分布 `{1: 228, 2: 1}` → **occ≥3 结构上不可达**；
- `user_candidates` 64 个全部 `status=observing`、`created` 距最新仅 2 天 → 30 天观察期是唯一卡点；
- `gate_log` 209 行 = ADD 127 / EXTRUDE 58 / SELFCHECK 19 / idle 4 / UPDATE **1** → UPDATE 两个月 1 次；
- `quota_log` 302 行 = idle 246 / extrude 52 / extrude-manual 3 / rollback 1 / **promote 0**；
- `review_log` 2 行（cron 月级，2 个周期）；
- `memories/quarantine/` 与 `archive/` **目录根本不存在** → 两个月零 CONFLICT/DISPUTE 移出。

### 第二轮对抗审查修掉的缺陷（详见 `docs/ARCHITECTURE.md` §11）

7 个 blocker + 11 个 major，全部动态复现过，全部有回归断言。最严重的三个：
1. **跨圈同名候选被静默吞掉**（`mark_consumed` 只按文件名匹配）→ 数据丢失；
2. **插件按目录名判圈**绕过 `circles.json` 路由 → 无关项目看到别的圈的机密；
3. **`circles-write --file` 读不到时静默清空全部圈配置** → 一条错命令抹掉路由。

以及两个"立项要修的病被自己复刻"：
- `session_count = max(现有, 1)` 恒为 1 → 门② 的 A 判据在自己的实现里结构性不可达；
- 配置键名读错（`GATE_STALE_DAYS` vs `_DEFAULT`）→ 配了不生效，正是"死配置"那个最贵的教训。

---

## v3.1.0 —— 2026-10-25

见旧仓库 `VERSION.md`（回原文 + 配置 Guard + 备份加密 + 手艺分圈证据）。

