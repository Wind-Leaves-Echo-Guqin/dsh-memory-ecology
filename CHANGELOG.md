# Changelog

## v3.4.2（2026-11-12）—— 运行时性能收口 + sa 兼容 role 维 + 工程闭环整治

- **热点逐项「基线 → 优化后」**（ms/操作；口径：`tools/bench.py` tempfile 沙盒 + 合成数据、预热后多次迭代取中位数）：
  - `gate3_distill_quadratic_reread` **19252.818 → 80.329**（-99.6%）
  - `gate1_integrate_similarity_pairs` **19937.898 → 340.230**（-98.3%）
  - `cmd_circles_perscope_full_reread` **606.581 → 78.280**（-87.1%）
  - `hit_stats_groupby_growth` **0.993 → 0.155**（-84.4%）
  - `config_toml_reparse_per_call` **0.177 → 0.038**（-78.5%）
  - `damage_reason_repeated_splitlines` **0.037 → 0.008**（-78.4%）
  - `ledger_log_pragma_per_row` **0.012 → 0.004**（-66.7%）
  - `cli_startup_import_chain` **126.746 → 58.756**（-53.6%）
  - `write_atomic_fsync_per_item` **1.505 → 0.699**（-53.6%）
  - `health_double_read_detail` **121.657 → 81.176**（-33.3%）
  - `catalog_payload_parse_ts_per_row` **0.006 → 0.000**（消除）
- **新交付物 `tools/bench.py`**：可重复性能基线工具（`--json` 机器可读；红线机制性保证不碰生产数据）。
- **门③ distill `--dry-run` 不再落候选文件**；**inject_summary 分母改 14 天水位**（受影响：GUI 健康面板 dead/reload 数字口径收窄；`limit_days=0/None` 回全量）。
- **sa 兼容（Router/Worker 双层 agentteam）**：`route --role` 按角色路由（圈 `match.roles` 维，空/缺=全角色开放）；`catalog --role` 顶层回显 scope（items[] 七键不变）；`l1 --role` 按 Router/Worker 分野注入；**不带 --role 输出与历史逐字节一致**（`tests/test_sa_contract.py` 逐字节 golden 钉死；`tools/sync_sa_contract.py` 双仓防漂移对账）。
- **工程闭环整治**：strict 读接进门①生产链路（读失败候选不再静默离场，落 `gate1.pending-read-failed` 账）；prune 归档窗口改本地水位（原 julianday('now') 为 UTC、与本地 ISO ts 错一时区）；`unconsumed_in_file` strict 上抛；catalog 非归一 `--scope` 口径统一；取代链补 bi-temporal（有效/失效双时间轴）；prune 自动调度。

## v3.4.1（2026-11-05）—— R8 GUI 性能 + 三件 P1 收口 + 候选键单源化

- **R8 GUI 性能**：18 个视图改 `React.lazy` + `Suspense`，vite 按 react/three/charts 分组拆包；入口 chunk **1009KB → 97.6KB**（首屏 raw 1009→316KB，gzip 280→101KB），three 552KB 独立成块、只在进 3D 视图时加载。CDP 逐视图验收 18/18 真渲染
- **05-P1-1 急救箱假修复**：`first_aid.add()` 曾把「没修」报成「已修复」（库损坏/数据根缺失/CLI 缺失/cron 报错全中招，all_ok 恒 True、退出码恒 0）；改为 `fixed` 必须真执行修复且复评通过，探针失败不算修好
- **05-P1-2 发布链清场绕过**：`publish_compat` 的 `SystemExit` 直接重抛、绕过回滚，会在写入几百文件后留下半更新树；改为同样清场再重抛，且以「已动过发布树」为闸（避免误删刚拒绝清空的陌生目录）
- **05-P1-3 meta 写副作用**：`core_call(["init"])` 在 TTL 缓存外，healthz(20s)/meta(8s) 每轮 spawn 写子进程、GET 有建根副作用；meta 改纯只读，建根拆成 `ensure_root()` 只在启动调一次
- **01-P1-2 候选匹配键单源化**：写入用 trait(80)、查重用完整正文(60)，低词密度正文两键永不相等 → 每轮重造候选（观察期归零）+ 垃圾 trait 反复晋升 + 文件无界增长；`_cand_key()` 成唯一口径，纯标点正文直接拒收
- **版本自检扩面**：`version` 增加 `gui-v3/index.html` 的 `<title>` 校验位（此前 package.json 已 3.4.0 而标签页还挂 v3.2.0，自检却报 ok）
- **测试可信度**：M2c 从「8% 概率竞态」改为确定性断言（外部持锁时必须阻塞，100% 必红）；T8d 补「显式他圈名」绕过分支

## v3.4.0（2026-11-05）—— 3.4.0 重构：R1 测试可信度 + R7 版本大一统

- **R1**：compat 门②③封零断言随 H1 作废（判红结论：断言过期），改 TestGateStatusSemantics 语义回归；run_tests 假绿四路全堵；三套件入 pytest；12 条恒真清零
- **R7**：core 五处 + gui-v3 版本收敛 3.4.0（GUI 版本线并入产品版本，待拍板 #8 落定）；version.py 扩面 + S47 精确比对
- **R0 拆雷**：堆 A（10-31 生产修复 6 文件）/堆 B（root.py）/堆 D（文档更正）分堆落库；aicr 基建两仓（gear:auto）

## v2.5.0（2026-10-18）——入口纪律统一 · 并发写入修复 · 第一公里补齐

> 驱动：三轮用户模拟测试（纯新手 / 英文老手 / 大库用户）+ 独立终审 + OCR 规则审查。
> 主题不是加功能，是把散落在 26 个 CLI 里的公共纪律收敛为一个强制入口，并做成 CI 门禁。

### 新增
- `lib/cli_base.py`：`bootstrap()` / `resolve_root()` / `ensure_dirs()` / `ensure_parent()` /
  `locked()` / `fail()`。零依赖，POSIX 上编码修复是 no-op。
- `test_concurrent_writes.py`：C1 同门并发 / C2 跨门并发 / C3 stale 锁回收 /
  C4 原子写可见性（13 万次并发读）/ C5 同进程锁重入。
- `test_mutation.py`：6 个变异体验证上述测试的有效性。
- `check_entry_discipline.py`：CI 门禁（D1 编码 / D2 数据根 / D3 建目录 / D4 锁成对）。

### 修复
| 现象 | 级 |
|---|---|
| `write_gate` 数据已落盘却 exit 1（崩在收尾 print 的 emoji） | Blocker |
| 异常处理里的 print 自身崩，真错被编码错掩盖 | Blocker |
| 门④ 自算数据根，无视 `MEMORY_ECOLOGY_ROOT` | Blocker |
| 门② 锁文件不建父目录，自定义数据根必崩 | Blocker |
| `gatekit` 锁把本进程持有当残留回收 → 同进程重入不互斥 | 并发 |
| `atomic_write` 在 Windows 上遇读者占用失败 | 并发 |
| pending 带 BOM 时第一条候选静默丢失 | 静默丢数 |
| type 枚举报错不说合法值 | 可用性 |
| `eco_health_check` 忽略 `--help`、无开关写 3 处、空库给健康分 | 可用性 |

### 测试
新增 5 并发用例 + 6 变异体；回归 150 个既有测试全绿；门禁 39 个脚本 0 违规。
代码换行统一为 LF。

## v2.4.0（2026-10-07）——向量缓存（灰度）· OR 召回 + RRF 融合

> 外部调研落地第二期。纪律不变：**新能力全部默认关闭**，观察期后另行决定默认化。

- **S6 向量缓存 shadow index（memory_query --semantic / lib/vector_cache.py）**：
  SQLite BLOB 存归一化向量（零 numpy，array('f') 互转）；条目级 content_hash(sha256)
  增量——未变跳过重嵌（memsearch/EverOS 同配方）；模型名变化整库失效（向量空间不可混）；
  prune 镜像删除；单条重嵌失败跳过不阻塞（**缓存一律可丢弃：坏/删=无损，源真源仍是 Markdown**）。
  `--semantic` 向量检索路（余弦 + 时间衰减 + 状态罚分），embedding 不可用自动回退词面并提示；
  `MEMORY_ECOLOGY_VECTOR_CACHE` 可覆盖缓存路径。**灰度：默认后端仍 difflib，观察期后定默认**
- **S7 OR 召回 + RRF 融合（memory_query --recall）**：原计划 FTS5 双路，实测三配置均不适合中文
  （porter 英文专用；trigram 要求 ≥3 字符而中文常用词恰 2 字，「备份」「框架」全零；unicode61
  与子串路高度重合）——按「对比排序变化幅度后才合入」纪律改道：**or_recall** 任一 term 命中即召回
  （补多词 AND 的召回缺口：实测「记忆 检索」AND=0 而 OR=5），**rrf_fuse**（Cormack 2009，K=60）
  按名次融合两路（两路分值口径不同，只吃名次）。`--recall` 默认关闭=**行为锁定**；
  实测 91 条语料「记忆 检索」默认零命中 → `--recall` 召回 5 条相关条目
- 测试：新增 test_vector_cache（9）/ test_recall_rrf（10）共 19 用例
- FTS5 降级登记为 >1000 条的规模化路径（ARCHITECTURE_TODO §三）

## v2.3.0（2026-10-07）——时间维检索 · 证据链 · 零结果率观测

> 本轮源自 20+ 外部记忆系统调研（~/.memory-ecology/designs/外部记忆系统调研-v1.0.md）：
> 三个被多项目独立收敛的原则中，superseded 隔离区与 git 基因库已被验证，**证据链溯源**是补上的那块。

- **S1 时间维检索（memory_query）**：score_entry 时间衰减扩为三档半连续
  （≤7d +10 / ≤30d +5 既有操作点不动，31–120d 线性 5→0 消除 30 天硬悬崖）；回退链
  last_hit→last_seen→valid_time→first_seen——旧格式无 last_hit 的存量条目零迁移参与打分；
  新增 `--since/--until/--window` 按「发生时间」（valid_time→transaction_time→first_seen）过滤，
  无时态条目跳过并计数（Hindsight time-window 语义：时间窗查询只匹配有时间的记忆）；
  json 补 valid_time/transaction_time。首次消费 Graphiti 双时态轻量版的时间维
- **S2 矛盾三态+失效带理由（write_gate/memory_query）**：门① CONFLICT 失效理由入条目
  （superseded_reason=LLM reason 键 + superseded_at 失效日期）——隔离区从垃圾箱变可查历史
  时间轴（graphiti/EverOS deprecated_by/deja-vu rejected 五处独立收敛的「失效不删除」补全）；
  memory_query 命中失效条目返回「已失效：理由（被 X 取代）」，复活提案表带失效原因列
- **S3 证据链（write_gate/distill_stage/memory_query）**：CONFLICT 换代的新条目 evidence
  指向被取代旧条目（与旧条目 superseded_by 互指，换代链双向可溯）；门③候选落盘即登记源条目
  distilled_at（Hindsight consolidated_at 同思想，只标记不判定）；源失效/复活清空 distilled_at
  → 下轮门③重蒸馏，「源变→结论待更新」可逆闭环
- **S4 零结果率观测（新 eco_retrieval_report + GUI）**：聚合 .memory_hits.jsonl（零结果也落行）
  → 按日零结果率/平均命中/零结果查询 Top N；GUI health 页新增「检索质量」页签。
  零结果率是 difflib→ngram→embedding 默认化决策的在线证据（OpenViking observer 同思想）
- **修复**：memory_query.scan_memory_dirs/revive 默认参数 def 时绑定 → 测试 patch 模块路径失效
  （改调用时解析）；sync_trees_check 行尾归一化（CRLF 幻影漂移 34→16，剩余为真实内容漂移）
- **回迁**：live 2026-10-05 蒸馏三修复（STABLE_DAYS=14 稳定口径 / 推理模型预算阶梯 / 批量 env）
  进 compat 与兼容版；live eco_git_commit 基因库排除 .lock 修复进兼容版
- 测试：新增 test_memory_query_time（7）/ test_write_gate_conflict_tri（10）/
  test_evidence_chain（8）/ test_retrieval_report（6）共 31 用例

## v2.2.5（2026-09-30）

- **修复（关键）**：dsh 内核 v4 拒收 `source.kind='plugin'` 的注入消息——改为 producer 自己的
  名字 `'eco-note'`（官方 time-context/tmux-context 同款）。v2.2.4 的发布物在 dsh 0.2.0-rc.2
  上注入通道必被拒收（`format v4 message requires a producer-owned source kind`）
- 修复：检索工具"未命中（exit 1）"被报成"检索不可用"；检索词以 `-` 开头被 argparse 当选项；
  `top` 非法值原样透传（现夹 1..20）
- 修复：开源 `src/memory_ecology` 布局下数据根默认值算成 `<repo>/src`（核心认定 `<repo>`）→
  注入永远 no-hit
- 安全：解释器解析为绝对路径（CWE-427 当前目录植入）；子进程默认最小环境
- 修复：会话定位改用 `agent.id` 精确匹配；冷却/节流按会话隔离（id 合法但文件未落盘也不借用别的会话）
- 修复：报错识别只认 `tool/result` + 强证据（`message.isError` / Traceback / 独占一行的非零
  `[exit code: N]`）。真机样本：原整行正则 19 条命中里只有 3 条真失败；**残余路径**：read 工具
  读一个含 traceback 的日志文件仍会被当成失败（README 已知边界）
- 修复：有界解压（流式；尾部 2MB + 总长 64MB 上限）；状态**每会话一个文件** + 原子写
  （原单文件 RMW：6 并发实测丢 4/6 桶 → 丢冷却与去重）
- 卫生：注入载荷加来源/非指令声明、中和哨兵、总长上限；探针 reason 两端都落日志（含 EAC）
- 性能：核心 `eco_note_query` 库快照缓存（`rank()` 368ms → 31ms 冷；同进程第二次 1ms。
  探针每步是新进程，故每步实际 ≈150-200ms）
- 测试：新增 3 个测试文件（JS 23 项 + Python 17 项，含 6 并发状态分片用例）；`run_tests.py`
  glob 自动纳入 JS 测试；核心护栏缺依赖时显式失败（不再静默 skip）
- 工程：`publish_compat.py` 增发布守卫（source kind / JS 本地 import（先剥注释）/ 必需文件
  （含两端 package.json + GUI/Hermes 入口）/ .py 可编译 / `from lib.X` 随发）；守卫与敏感词
  扫描一律回滚；删掉重复定义的 `_norm_bytes`/`_deploy_sources` 死代码
- 插件包版本 `0.1.0` → `0.1.1`（两端同步，装到机器上可区分代际）

## v2.2.4（2026-09-30）

- 新增 dsh 官方桌面版（cordis patch 层）适配器 `integrations/dsh/package-cordis/`：
  `agent/pre-step` 报错根因注入 + `eco_note_query` / `eco_note_error_query` 原生工具，
  官方 `dsh plugin --profile desktop add` 路径安装，宿主包运行期动态解析，fail-open 只读
- 发布集扩展：package-cordis 三件（package.json / index.js / cordis.patch.yml）随发
- EAC Extension SDK 适配器（`package/`）保持不变；Python 侧单源共用
- 核心脚本零改动（与生产树 v2.2.0 内容一致，对齐核查 2026-09-30）

## v2.2.3（2026-09-16）

- 观测舱 GUI v0.3.3：技能星图双形态（3D WebGL 玻璃球体 + 简单光追 / 2D 力导向平铺深空玻璃版）、
  血缘谱系真图（分层布局 + 方向箭头 + 流动光点）、记忆库与孵化台/时间线/体检/动作日志形象化动效、
  动效基座（anim.js + CSS token + 三档强度 + 低帧率自动降级）、内联 SVG 图标集与空态插画
- Three.js 3D 星图纳入主线（库随发布，懒加载，WebGL 不可用自动回退平铺视图）
- 核心脚本零改动；两树版本号同步

## v2.2.2（2026-09-15）

- 观测舱 GUI v0.3.2：视觉重构（三色板精修 + 自托管屏显字体 + 毛玻璃质感 + 响应式凝练布局）
- 体验升级：键盘快捷键与 Ctrl+K 命令面板、检索历史、一键导出、桌面通知、诊断包、
  动画强度三档、星图力导向物理引擎、粒子光晕、自动轮询、全屏巡航双模式
- 桌面集成：`setup_ecology.py` 一键安装（环境体检 → 依赖引导 → 端口探测 → 桌面入口 →
  首跑自检）、`tray.py` 托盘常驻 + 开机自启（当前用户级、默认关、可逆）
- Three.js 3D 星图：已评估、暂不纳入主线（原型不随发布）
- 核心脚本零改动；两树版本号同步

## v2.2.1（2026-09-15）

- 集成层新增观测舱 GUI v0.3（`integrations/gui/`）接入开源发布树：
  - 可操作驾驶舱：九视图只读观测 + 四类写操作（配额挤出/写入门整合/经验采纳/技能孵化），
    全部经确认闸门（高风险红字 + 勾选）转交核心 CLI 子进程执行，动作前后记 action_log.jsonl
  - 急救箱（first_aid.py）：自检 → 修复 → 重启服务 → 开窗；生产 cron 领地只诊断不动手
  - 启动器三入口：`启动生态观测舱.cmd`（相对路径）/ `启动生态观测舱.pyw`（无黑框）/
    `install_desktop.py`（按机器生成桌面指针入口，杜绝手工复制绝对路径）
- 启动器修复（安全）：急救箱 cmd 路径拼接 bug（原 `%~dp0integrations\gui\...`
  在桌面/仓库两个位置均指向不存在文件，双击失败且伪装成功）；补 python/py 探测链与
  errorlevel 失败提示；cmd 统一 CRLF
- 发布流水线：敏感词扫描扩展名白名单新增 .cmd/.html/.css/.pyw（堵住启动器与前端页面
  不被扫描的盲区）；scripts_dir 探测新增发布树 src/memory_ecology 布局
- 核心脚本零改动；数据根/检索 CLI 定位链保持 参数 > 环境变量 > 探测 > 兜底

## v2.2.0（2026-09-06）

- 阶段 C 评测验收：新增 eco_eval_gold.py 伪 gold 构建器（命中=实际使用，会话文本即证据）；
  eco_eval 新增 INJ（注入超限 ≤5 次/30 天）与 GOLD（top5 相关率 ≥60%）两条门禁判定线，
  INSUFFICIENT（数据不足）诚实单列不计 FAIL；--gate 纯规则模式可入 cron/回归
- 安全写路径：新增 lib/safeio.py（条目名白名单+防穿越、detail/experience frontmatter schema
  校验、原子写+备份、JSONL 容量护栏）；write_gate/eco_note_adopt/注入 hook 全部条目写入方接线
- 注入文本压缩为每条目 1 行（体积约减半）；.injected.jsonl 新增 chars/error 遥测字段
- 独立 code review 15 项 findings：14 项修复（adopt per-candidate 异常隔离、gold 时间归因、
  CONFLICT 时序、时区归一、原子化收口等），1 项记录为不可达口径（白名单小项）

## v2.1.2（2026-09-06）

- dsh 适配器修复：会话文件 glob 对齐真实命名（session.jsonl.zstd）、流式 zstd 解压
  （read_across_frames）、原生工具指向核心 scripts 目录、只扫最新活跃会话
- 注入质量门：verified 经验优先 + 注入文本标注状态 + 三次态确认命中 ≥2 自动 draft→verified
- hit 反馈回路修复（entry_ids 键名 + 判定记账去重），last_hit 真实回写
- write_gate 消费后标记 .done.md；健康告警产出探针复活且排除已消费件
- 数据根：开源 src 布局默认落到仓库根（原落 src/）；实现 MEMORY_ECOLOGY_API_KEY 环境变量
- 发布流水线：保留 .git、--out 守卫、敏感词扫描失败自动回滚
- 测试：日期炸弹修复 + 新增 mark_consumed / auto-verify 用例，全绿

## v2.1.1-compat.1（2026-09-05）

- 首个兼容版：自上游 v2.1.1 复制（四道门 + eco_note 家族 + lib + 测试，76 用例基线全绿）
- 多宿主化：全部路径常量收敛 `lib/config.py`（`MEMORY_ECOLOGY_ROOT` 可覆盖）
- 新增 dsh 适配器（Extension SDK：provideContext 根因注入 + eco_note_query/error_query 原生工具）
- 报错检索新增**根因分层**（异常类名提取：同根因 > 泛化 > 异根因沉底），修复按词匹配误注入
- eco_version 健康行字符数口径修复（len() 即字符数，删除 //3）
