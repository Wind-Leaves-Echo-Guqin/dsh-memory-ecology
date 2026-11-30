# 超越 SOTA 蓝图 v3.5.0 —— dsh-memory-ecology 重构级升级设计（r3 批判修订 + v3.5.0 回炉硬打）

- 状态：**蓝图（已拍板开工，2026-11-12）**。本文独立成文，不含对旧文档的阅读依赖。
- 版本定位：**v3.5.0** = 本次重构级升级的交付版本线（仓库现值 v3.4.2、未发布 v3.4.3
  进行中；v3.5.0 承接其后的重构发布）。全文不再使用任何跳代版本称谓。
- 日期：2026-11-12（r3：按终审批判逐刀回应修订，回应记录 §11.2；v3.5.0 回炉：按用户
  五条拍板重写 15 个 C 级维度为硬打设计并定版本，回应记录 §11.4）
- 方法：先实测后落笔——§1 现值全部来自本机当日实跑 `python tools/bench.py --json`（3 次）
  与 `pytest --collect-only`；§4 逐维上限摘自 2026-11-12 一手取证上限表（42 仓 / 47 行，
  由 ask 材料提供，标注「上限表·㊓」）；LongMemEval 五能力与版本史本会话 WebFetch
  arXiv 2410.10813 一手实证（v1 2024-10-14 / v2 2025-03-04，abstention 为五大能力之一）。
- 诚实声明：**本文所有「目标」值是承诺值，不是达成值**；每个目标都挂可跑证明口径（§9），
  未跑出 receipts 前一律不得对外宣称达成。本文不改 `src/` 一行。
- 主攻：**agent 任务记忆**（跨会话续行 / 工具结果 / 技能 / 协调），不是陪伴聊天；
  ⑭/㊻ 已重写为 agent 语义（多用户工作区画像 / 任务显著性）。

---

## 0. 一句话（r3：承诺分批 + 证据分级，不再用一格账遮住两类证据）

把「四道门的治理内核」升级为「**一个账本、三个派生索引、九面投影、双轨时间结构、
两种根模式**」的单源记忆内核 v3.5：治理纪律全保留，检索/规模/安全/协调四面全部重写。

**47 维证据等级总账**（r3 重写——r2 的「同轴超越 32」被终审拆穿为记账话术：
其中能与 holder 数字同口径对表的只有 6 行；证据等级必须如实分层，每维在 §9 带「等级」列。
v3.5.0 回炉：C 级定义由「轴改写或让轴声明」改为「**自证轴**」——设计姿态从让轴改为硬打，
证据分层的诚实性保留（见下「硬打总则」）：

| 等级 | 维数 | 定义 | 清单 |
|---|---|---|---|
| **A** | 6 | 同口径数字对表 holder 可判（含口径注记/星号） | ①②㉑㉒㉓㉔ |
| **B** | 26 | 同轴超越主张，参照系=冻结自建语料或自家消融——兑现以 receipts 为准，**证据强度弱于 A** | ③④⑤⑦⑧⑨⑩⑪⑬⑰⑱⑲⑳㉖㉘㉙㉚㉜㉞㉟㊱㊲㊴㊵㊸㊼ |
| **C** | 15 | **自证轴**：无 holder 数字或 holder 数字不可对表——**定义轴+可跑判据+receipts 自证**；升级路径=公开 receipts 接入或 holder 同台实测→A/B | ⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺ |

**硬打总则（v3.5.0 回炉，用户拍板 2026-11-12，逐轴硬打不让轴）**：
1. holder 有数字 → 同口径对表（对表协议随行）；
2. holder 可安装 → 请进我方公开 harness 同台实测（①㊺㉕ 的升级协议）；
3. 无 holder 数字 → **定义轴+可跑判据+receipts 自证**（全行业无参照物的轴如合规认证，
   由本方定义轴、建控制矩阵、跑脚本审计自证——⑯）；
4. 显著超越 = **机制组合 ∧ 量化判据 ∧ 可跑 receipts**，不接受修辞；
5. 本文全部「让渡/让轴/生态位差异/轴改写换主张」话术已清除——任何维度不再以
   「放弃原轴」换取主张空间，原轴上有差距就以数据披露差距、以机制组合与新增可证轴
   构成超越。

**B 级的诚实边界**（r3 新增）：B 级的「超越」由机制差异断言支撑、在冻结自建参照上
测量——其中出题人与机制设计人同手的残差**无法在单人项目内消除**（r2 的「先冻结再
实现」只防改题不防同手——终审成立），缓解手段是：构造 recipe 公开 + 分类学引用外部
失败模式 + 下界档约束 + 本工作流的多轮独立批判充当外部审查。B 级主张在接入公开
基准 receipts 后可升级为 A 级（升级路径写进各维）。C 级自证轴的残差同类：定义、
判据、数据全部公开，复跑即验。

**交付承诺分三层**（回应「单人全量=画饼」批判；机制见 §5）：

- **必达层**（保底组合）：M0 评测地基 + R4 还债（M1 首组）+ M1 混合检索 + ⑨事务合并 +
  ⑰防写坏 + ⑱任务记忆（内部回归层）——做完这一层，系统已从「词面 300 条」进入
  「可基准化的混合检索 + 任务记忆」量级；
- **延伸层**：M2（海+网）、M3（睡眠引擎）、M5（安全面）、M6（联邦/开放格式）；
- **尾部层**：M7（技能/画像/instinct/课程）、M8（半自动自进化/收口/发布）。

**裁剪次序**（收缩时从外向内砍，砍完必须回写本文）：尾部层整体 → ⑫⑭㊷㊶㊼ →
㊲㊳㊻㊹ → ⑤⑥⑮ → **必达层不可砍**。

---

## 1. 现状基线（本机实测，2026-11-12，含方差与修正）

### 1.1 性能现值（`python tools/bench.py --json`，Windows 10.0.26100，CPython 3.x，sqlite 3.53.2）

同日多次实跑（方差纪律：一切性能目标按「≥5 轮中位数+全距披露」定义，不用单跑值算倍数）：

| target | 跑 1 | 跑 2 | 跑 3（首跑） | 全距 |
|---|---|---|---|---|
| gate1_integrate_similarity_pairs | 333.932 | 316.626 | 363.589 | ~15% |
| write_atomic_fsync_per_item | 0.573 | 0.653 | 0.612 | ~13% |

其余 target（首跑值，单值仅作量级参照）：

| target | ms/op | 口径 |
|---|---|---|
| gate1_pending_triple_reread | 259.924 | pending 200 文件×10 行，非 dry `gate 1` |
| gate3_distill_quadratic_reread | 65.576 | 300 detail 全 strong + 5k hit |
| cmd_circles_perscope_full_reread | 52.235 | 300 detail + 8 圈 + 5k hit |
| hit_stats_groupby_growth@search_e2e | 56.004 | 端到端 `search` |
| health_double_read_detail | 7.693 | 300 detail |
| cli_startup_import_chain | 41.588 | 子进程 spawn（裸解释器 32.7ms → 自身 ≈8.8ms） |
| hit_stats_groupby_growth | 0.162–0.182 | 5k/50k/200k 行（hit_agg 汇总表） |

> 终审批判方报告 gate1=642ms 未在本机三次复现（316.6–363.6ms），不采信亦不否认——
> 目标值以协议定义。bench.py:548-551 note 自注「write_atomic 单次成本不含 fsync、与
> 旧基线不可直接比」——㉑ 全部目标以协议定义，write_atomic 倍数宣称已撤。

### 1.2 结构事实（逐条读过源码；含 r2/r3 修正）

- 核心单源 `src/memory_ecology/`：14 模块 / 6,863 行 / 纯 stdlib（`wc -l` 实测）。
- **检索是纯词面**：`retrieve.py:26-59`（中文整串+2-gram，`score()` 逐条 `low.count`
  线性扫描），**无 FTS5**（ledger.py:37-85 建表清单无 FTS 表）。本机实测
  `CREATE VIRTUAL TABLE ... USING fts5` 可用（sqlite 3.53.2）——FTS5 升级零新依赖。
- **向量是 stub**：`similarity.py:277-292` `_embedding_ratio` 恒 `return None`。
- **R9（记忆海+知识网）是设计稿未实现**；拍板 §7：v1 只海不网、**R4 之前不动工**。
- **R4（五账一形/runner 零正则）未落地且全仓无设计物**（r3 终审成立，本会话 grep
  「五账一形」仅命中 R9 文档与蓝图自身）：ledger.py:37-85 十二表形态异构（cost 6 列 /
  gate_log / inject_event 各异）。r3 处置：R4 获得具体设计（§5 M2a：统一 `ledger_events`
  单表 schema + 动作枚举 CHECK + 一次性迁移命令 + 事件数守恒断言），独立成里程碑
  （2 周），不再塞进 M2 的大杂烩。
- **圈配置 fail-open 是现存隔离裂缝**：`store.py:635-654` `load_circles()`（636 行
  docstring「缺失/损坏 → 空配置（fail-open，不抛）」；652-654 损坏回落空圈）——修复项
  进 ⑥/⑮。（v3.5.0 回炉修正：原稿误标 604-605，实为 pending 目录扫描，与本裂缝无关）
- **加密环境实测**：stdlib 安全模块仅 hashlib/hmac/secrets/ssl（无对称文件加密原语）；
  `cryptography` extra 本机已安装（Fernet 可用）——加密必须走 extra，禁止自制密码学。
- **账本含全文**（r3 关键事实，终审批判㉑×V1 的解法支点）：`ledger.py:52` candidate 表
  含 `text` 列（bench.py:597-598 种子亦按此形状）——账本先行不丢内容，md 可从账本
  重放（见 V1 r3 重写）。（v3.5.0 回炉修正：原稿误标 ledger.py:50）
- 四门结构：`gates.py:42/375/702/1064/1177/1193`。账本 12 表（ledger.py:37-85）。
- 测试：`pytest --collect-only` = **232 条**。
- **工作树状态**：`git status --short` = 24 条（21 M + 3 untracked，含本文与 bench.py）
  ——实现开工前先落定 src 基线（§6.5）。
- r2 修正存档：「core/ 双线」遗留经实测已不存在（`ls core` 无、`git log --all -- core/`
  空），已从桎梏清单移除。
- **评测地基不存在**：`ls tools/` 无 eval.py；`ls evals` 不存在——M0 的全部意义。
- 已知洞（文档自认+v17 对照）：检索词面化、无时间线/日档（v17 §3.4）、进程锁仅单行
  追加（§3.3）、目录段中途改写毁前缀 ≈0.29 元/次（§4.3）、L1 曾写而无读者（§3.1，
  reconcile 已补）。

### 1.3 与上限表的差距（为什么必须重构级）

上限表 47 行里，本系统只有 4 个维度拿得出手（生命周期状态机/防写坏纪律/圈隔离/账本
可观测），其余 43 维要么是 stub（向量）、要么是设计稿（海/网）、要么不存在。§0 的
分批承诺+证据分级就是对这个差距的直接回应。

---

## 2. 打破的桎梏（r3 修订）

用户已拍板接受重构级升级、不要兼容以往。以下包袱**明确放弃**：

1. **Hermes 宿主兼容语义** → 只保留 dsh 插件 + 通用 MCP/CLI 两条一等通道。
2. **目录/账本 schema 双读期** → schema version 一次性升版 + one-shot 迁移命令
   （旧根可迁，迁移后不再认旧格式）。
3. **纯词面检索** → 混合检索为默认；Python 线性扫描退役为显式能力降级（旗标+留账），
   不假装同性能。
4. **两处真桎梏一起破**：
   a. **依赖桎梏**：`eco[vec]`/`eco[vision]`/`eco[nlp]` 可选 extras；extra 缺席=对应
      能力流显式关闭（旗标），达标判据按档位分别声明，不存在零依赖档冒充全速。
   b. **解释器性能包络**：热点全部下沉 SQLite C 层（FTS5/vec 本体是 C，Python 只做
      编排）；新增 `eco serve` 常驻进程模式摊平 41.6ms spawn 成本（M1 交付）；剩余
      差距写进风险表（§6.9），不宣称 Python 纯计算追平 Rust/Go。
5. **门③ 人工兜底为唯一矛盾路径** → 参数化三档（人审/自动/审计），高危类型强制人审。
6. **单机单根** → 多根联邦 + git 远端同步。
7. **阈值手工调参** → 配置自进化降级为半自动（propose-only 默认+人审 apply+守卫强制）。
8. **「会话内四道门」为唯一时间结构** → 增加请求路径外的睡眠引擎（异步深化）。
9. **GUI v0.4 单文件假设** → 观测舱 v5 接 SLO/审计链/成本下钻新面。

**保留的资产**：FS 与账本的双写真相（V1 r3 重写）、永不物理删除（V3 含 r3 附件例外）、
唯一写者、C1-C6、账本单源、圈模型、幂等门、四门既有实现。

**对用户既有拍板的 honoring**（r2 起）：R9「R4 之前不动工」照办（M1 首组独立还债）；
「v1 只海不网」的变更与「海检索直上混合」原列待拍板项——**已由 2026-11-12
「全量三层开工」拍板覆盖生效**（§7）。

---

## 3. 目标架构

**单源记忆内核 v3.5：一个账本、三个派生索引、九面投影、双轨时间结构、两种根模式。**

```
                     ┌────────────────────────────────────────────┐
   宿主(dsh/MCP/CLI)  │  注入两通道：字节稳定前缀(charter+目录段)      │
   (或 eco serve 常驻) │  + append-only 尾段(L1增量/挂载圈/instinct)   │
                     │  注入面 PII 掩码（默认开，见 V7）             │
                     └───────────────┬────────────────────────────┘
                                     │
  ┌──────────────────────────────────┴──────────────────────────────────┐
  │              九面投影（层 = 同一 store 的视图，零并行存储）             │
  │  记忆面 7：working(目录) · activation · episodic · semantic ·        │
  │            procedural(skill) · profile · sea(记忆海)                 │
  │  治理面 2：quarantine · ledger（不是记忆 kind，是治理表面）            │
  └───────────┬───────────────────────────────────┬────────────────────┘
              │                                   │
  ┌───────────┴───────────┐          ┌────────────┴─────────────────────┐
  │  三个派生索引（全部可从  │          │  双轨时间结构                     │
  │  账本+fs 双向重放重建）  │          │  · 同步档：四道门（既有，会话内）   │
  │  A. FTS5 词面（core 档） │          │  · 异步档：睡眠引擎（幂等+lease+   │
  │  B. 向量近邻（eco[vec]  │          │    断点续跑）：深度整合/建网/去重   │
  │     档，后台填充）      │          │    聚类/技能蒸馏/画像修订/配置提案  │
  │  C. rel 双时态图        │          └──────────────────────────────────┘
  │  （默认局部 hop /      │
  │   PPR=graph-deep 配方） │
  └───────────┬───────────┘
              │
  ┌───────────┴──────────────────────────────────────────────────────────┐
  │  真相源：memories/*.md（FS+git）⟷ eco.db（账本含候选全文）——双写真相， │
  │  双向重放可逆（V1 r3）                                                 │
  │  根模式：plain（默认，明文+git 全功能）｜vault（opt-in，cryptography    │
  │  extra，密文落盘，git 功能受限显式声明）                                │
  │  安全默认开：注入面 PII 掩码 · 写入面高危凭据拒收 · 哈希链审计账          │
  └──────────────────────────────────────────────────────────────────────┘
```

**八条架构不变量**（全部由测试钉住；r3 修订 V1/V3/V7）：

- V1 **（r3 重写，终审批判㉑×V1 成立后的自洽解）双写真相 + 双向重放可逆**：真相 =
  fs+git 与账本的**互为冗余双写**（candidate 表含全文，ledger.py:52）——md 缺失/滞后时
  从账本重放生成，账本缺失时从 fs+git 重建；「删任一派生索引→重放→逐位一致」是持续
  测试；**缓冲写窗口崩溃 → 重启对账 → 零丢失断言**（账本行已提交而 md 未落盘不构成
  状态分叉，因为重放器以账本为准补 md——V1 不再要求 fs 单一先手，要求的是**双向
  可逆+对账收敛**）。r1 的「fs 单一真相 + 账本先行异步 md 并存」的漏洞就此闭合。
- V2 **账本单源**：rel/hit_agg/向量缓存/目录视图皆为账本派生物。
- V3 **永不物理删除（r3 增附件例外条款——终审批判㊳×V3 成立）**：**记忆内容**
  （事实/经验/画像/skill 正文）永不物理删除，删除请求 = tombstone+隔离区移动；
  **附件二进制例外**：按保留策略清理（默认 7 天，opt-in 收集），删除时账本写 tombstone
  行（hash/kind/时间永留）——隐私目标与红线以「内容 vs 载体」划界，两全有条款。
- V4 **注入两通道**：可能中途变化的内容一律走 append-only 尾段；前缀 hash 不稳定即
  测试红。
- V5 **零 API key、零 pip 依赖默认路径**：FTS5+图+全部治理能力在 core 档可用；extra
  缺席=能力流关闭（旗标显式），不假装等价。
- V6 **一切幂等、留账、可回滚**；协调原语共享同一账本与锁。
- V7 **（r3 修订——终审批判「写入面掩码毁任务记忆本体」成立）PII 防护按面分层**：
  **写入面只做高危凭据拒收**（私钥/长期 token/密码类模式命中 → 拒收进 quarantine 留账
  ——这类内容本就不该进记忆库）；**注入面掩码默认开**（catalog/render/load 输出组装时
  掩码，FS 真相源与溯源链保真——路径/ID/错误 token 原样入库，⑱ 任务记忆不受损）；
  完全关闭需显式配置并留账。vault 根（opt-in）=cryptography extra 加密落盘、per-root
  密钥文件独立路径 0600、`eco vault recover` 演练、丢失警告显式；vault 下 git 功能受限
  显式声明（降级为解密快照级 diff）。
- V8 **隔离强度分级自证**（v3.5.0 随 ⑮ 硬打同步）：工具层 ACL=约定级边界（可直读 FS
  的进程可绕过——该强度本身是被测量对象：泄漏矩阵=0 为其判据，⑥/⑮）；引擎级隔离
  =vault 根（直读得密文）+per-tenant 加密根在零服务器部署达成 ⑮ 定义轴；与 honcho
  Postgres RLS 的对表口径=「泄漏矩阵结果 + 部署面」，不以 RLS 术语冒充、不回避差距
  （§4 ⑮ 逐条量化）。

**北极星数字（r3 重构：口径注记随行；A 级行给对表协议，倍数宣称仅同协议）**：

| 轴 | 上限 holder（其口径注记） | v3.5.0 目标（我方协议） | 等级 |
|---|---|---|---|
| LongMemEval-S 全集 零 LLM hit@5 | 0.951（ai-memory，FTS；**holder 数据集版本与分母口径未公开——对表带星号**） | hit@5 在**金证据子集**计（abstention 题单列为 abstention accuracy 另报——本会话 WebFetch 实证 abstention 是五能力之一）；数据集版本/sha 双方入 receipts；**机制归因=消融阶梯**（FTS→+vec→+graph→full 逐档 delta 发布）；目标 0.98（全栈承诺值），**未达触发降档协议**（§5 M1） | A |
| LongMemEval-V2（agent 向，451 题/115M tok） | 上限表无 published holder | 全集跑分+receipts（挑战轴；M0 二批审计判可得后生效，不可得则回写撤轴） | A* |
| 常驻注入 tokens/query | 522.9 = **总注入账**（ai-memory FTS 路径，答题时单本账） | **总注入账（常驻+按需合计，同冻结题集同协议）≤522.9**（同账对表）；另设内部结构目标：常驻面 ≤200——**r3 撤回 2.6× 拆账宣称**（终审成立） | A |
| FTS ingest 278,946 条 | 1,031s（ai-memory，FTS 口径不含嵌入） | <500s（同口径；嵌入为后台填充另计） | A |
| 检索延迟 @50k | 22.8ms p50（agentmemory 纯 BM25，自注无预热非端到端；硬件口径未注明） | FTS p50 <10ms、hybrid p50 <30ms、向量档 <50ms（warm+cold 双报；硬件环境入 receipts；不做跨口径倍数宣称；**同硬件复测 agentmemory 口径列为可选对照**） | A* |
| 写入吞吐 | ~700/s（ai-memory，32 并发 durable） | durable（WAL 提交，单写者如实标注）≥1,000/s；缓冲（账本 WAL 提交+md 批 flush——**V1 重放保零丢失**）≥5,000/s；两数都发 | A |
| 实测入库规模 | 278,946 条 | ≥1,000,000 条 + 亚线性（斜率 <1） | A |
| 门① 100 候选 | 本机三跑 316.6–363.6ms | ≥5 轮中位 <150ms + 全距披露 | A* |
| 任务基线 | Trail-Code 66% vs 54%（SWE-bench Verified 官方评分器）；OpenViking tau2 +6.87pp | **内部回归层（必达）**：冻结 N≥50 确定性多步工具任务+脚本判定，冷/带记忆 A/B ≥+15pp、token −30%（内部口径标注）；**同轴超越主张挂起**（pending 公开层 receipts——终审成立：自建自判不支撑超越宣称，⑬ 同此挂起条款；㊺ 走 holder 同台协议另见 §4） | B→A |
| 测试 | 232（本机现值） | **数量 ≥3,000**（设计时现值 232=12.9×；实收随补钉批次增长、**以发版窗 collect 实值为准**——2026-11-27 评审窗 1,571/第六轮 +2 钉后 1,573、缺口 ~1.9×，见 §4㉗ 实况留账；与 ai-memory 7,800 的差距如实入 receipts 注记）+ **六轴联合判据**：红线变异必杀 100%/崩溃注入全写路径/覆盖率 ≥90%/历史缺陷回归 100%/方差协议/fresh-clone 双平台确定性（§4 ㉗） | C |

---

## 4. 逐维超越设计（47 行，r3 修订 + v3.5.0 十五维硬打重写）

> 格式：**上限** → **目标** → **机制** → **证明口径** → **等级** → **工作量**。
> 「上限表·㊓」指 ask 提供的 2026-11-12 上限表第 ㊓ 行；「上限表」本身未在本会话跨仓
> 亲验（ask 材料），引用其 caveat 时视为给定材料。
> **v3.5.0 硬打修订**：⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺ 十五维按「硬打总则」（§0）全重写——
> 原轴有 holder 数字的对表、holder 可安装的同台、无数字的定义轴自证；全部
> 「让渡/让轴/生态位差异」话术清除。其余三十二维维持 r3 设计。

### ① 检索质量（公开基准口径）

- **上限**：LongMemEval-S 94.6%（hindsight）/94.4（mem0）；组件级零 LLM hit@5=0.951
  （ai-memory）；BEAM 10M 64.1%；LoCoMo 93.05%（人际对话基准，有 locomo-v2 再校准版）；
  PersonaMem 86.6%。（上限表·①）
- **目标（等级 A，协议三钉）**：
  - **钉 1 · 分母协议**：hit@5 在**金证据子集**计；abstention 题（本会话 WebFetch
    arXiv 2410.10813 实证其为五能力之一）单列 **abstention accuracy** 另报——
    两个指标永不混算（r2 未定义分母，终审成立）。
  - **钉 2 · 版本锚点**：数据集版本/sha 双方入 receipts（LongMemEval v1 2024-10-14 /
    v2 2025-03-04 本会话实证；holder 侧版本未公开处对表带星号）。
  - **钉 3 · 机制归因**：**消融阶梯** FTS→+vec→+graph→+全栈 逐档 delta 发布——0.98 的
    来源可审计为各档增量之和，不是黑箱跳变。
  - **主张轴（必达）**：零 LLM 默认路径 LongMemEval-S 全集（金证据子集）hit@5 ≥0.98
    ∧ 常驻面 ≤200 tokens ∧ ≥50k 条目库 ∧ FTS p50 <10ms（四元联合无 holder 同占）；
    ai-memory 0.951 对表带星号（其分母口径未公开）。
  - **挑战轴**：LongMemEval-V2 全集（agent 向，451 题/115M——上限表点名的 agent
    基准；无 published holder，进入即占先）；HaluMem ≥82。
  - **次要参照**：LoCoMo-v2/PersonaMem 只进 receipts 对照表。
  - **降档协议**：若消融阶梯在 0.98 下平台化 → 测量值照发 receipts，目标回写为
    挑战值+差距分析（§5 M1 验收不因未达 0.98 而全有全无）。
- **机制**：三路混合 RRF+显著性/instinct 加权+L0/L1/L2 分层披露+jieba 分词（eco[nlp]）
  +消融阶梯归因。
- **证明口径**：`python tools/eval.py --suite longmemeval-s,longmemeval-v2,halumem`
  → receipts（dataset 版本/sha+答题模型 id+prompt+解析器+warm/cold+消融阶梯）。
- **等级**：A。**工作量**：重构级。

### ② 语义/向量长期记忆

- **上限**：写入时双向量+HNSW（hindsight）｜28 适配器（mem0）｜本地 bge-m3 ~558MB
  （memsearch）；ai-memory 1,031s 是 FTS ingest 不含嵌入。（上限表·②）
- **目标（等级 A）**：core 档：FTS5 摄取 278,946 条 <500s（**同口径**：词面不含嵌入，
  ≥2×）+FTS 查询 p50 <10ms@50k/<50ms@1M；向量流关闭（旗标）——stdlib IVF 假档已撤
  （物理不可行且 sqlite-vec 无 IVF）。eco[vec] 档：后台嵌入 ≥30 items/s（384 维小模型
  CPU，278,946 条 ≈≤3h 后台，写入热路径零嵌入）+精确 KNN+元数据预过滤+按圈/月分区，
  @50k 带预过滤 p50 <50ms、@1M <150ms（挑战值）；适配器面=0；模型显式 `eco models
  pull`（~100-150MB 级+manifest，不做 558MB 静默下载）。
- **机制**：sqlite-vec 虚表（精确 KNN+预过滤+分区）；嵌入挂睡眠引擎后台填充+内容寻址
  增量。
- **证明口径**：bench `fts_ingest@279k`（<500s 同口径）+`vec_backfill_rate`（≥30/s 实测
  发布）+`vec_query@50k_partitioned`（p50 <50ms）；「删 vec 表→重放重建→近邻逐位一致」
  测试；core 档旗标断言。
- **等级**：A。**工作量**：L。

### ③ 知识图谱与关系推理

- **上限**：双时态图谱（graphiti）｜KG+PPR +7%（HippoRAG 2，对强 embedding SOTA）｜
  树层级 multi-hop（MemOS）。（上限表·③）
- **目标（等级 B——r3 降档声明：对自家弱基线的 +7pp 与 HippoRAG 对强 SOTA 的 +7%
  含金量不可同日而语，终审成立；本维主张改为「机制增量证明」非「上限超越宣称」）**：
  双时态 rel 图（五边 valid_at/invalid_at）+时点真值查询+两级图检索：默认=top-k 局部
  hop（hybrid p50 <30ms 预算内）；graph-deep 配方（opt-in）=PPR <300ms。
  **双对照判据**（r3 修订）：graph-deep vs (a) 自家 dense 流 ≥+7pp 且 (b) vs **BM25-only
  流 ≥+10pp**（更强参照，堵「弱基线注水」）——两对照同时成立；公开 baseline 接入
  （M0 二批审计）后升级 A。
- **机制**：rel 边寄生现有动作（R4 之后）；memory_trace CLI；PPR 带查询种子缓存，
  配方专属。
- **证明口径**：evals/multihop 双对照 A/B+memory_trace e2e+invalid_at 时点断言+默认
  模式延迟预算不破。
- **等级**：B（升级路径：公开 baseline 接入→A）。**工作量**：L。

### ④ 时序记忆与衰减遗忘

- **上限**：ai-memory M8 salience｜graphiti 双时态｜crewAI half-life；上限表注「无跨
  系统衰减参数对比数据」。（上限表·④）
- **目标（等级 B）**：三因子模型 `salience=exp(−λt)·(1+σ·log(1+access))·(1+π·poignancy)`
  +per-tier half-life 可配+敏感性扫描表（合成语料构造说明+外部效度边界如实标注）；
  衰减参数调参并入㊲半自动提案。
- **机制**：门④ salience 排序+配额联动；access 加权读 hit_agg。
- **证明口径**：evals/decay-sweep 网格表+构造说明入库；门④ 衰减序断言；half-life 回归。
- **等级**：B。**工作量**：M。

### ⑤ 矛盾处理与一致性

- **上限**：三哲学互斥不可兼得（上限表·⑤ caveat）；三强分属 ai-memory/supermemory+
  graphiti/engram。（上限表·⑤）
- **目标（等级 B；撤「打破互斥」）**：参数化三档（零 LLM 候选带→lint 门→按类型可配
  裁决：默认审计；fact/decision 可配自动 supersede；identity/policy/convention 强制
  人审）；每矛盾是 rel 边+evidence，历史全保留；自动档需 ≥2 独立来源印证前置+可逆
  +receipt。
- **机制**：lint 门=睡眠引擎作业；候选带零 LLM；裁决写 rel+账本双行。
- **证明口径**：**场景库 v1 先冻结**（构造 recipe 公开：按外部失败分类学构造——同手
  残差如实声明，§0 B 级边界）→evals/contradictions（≥100 场景）：审计模式零静默改写
  （机制断言）；自动模式精确率 ≥90%（对冻结标签）；每例 rel 边+账本行；lint golden。
- **等级**：B。**工作量**：L。

### ⑥ 多 agent / 多会话记忆共享与隔离

- **上限**：原子 claim（beads）｜双模隔离（agentmemory）+bank 零泄漏（hindsight）｜
  40+ harness（ai-memory）；caveat：共享与隔离强度互斥。（上限表·⑥）
- **目标（等级 C·自证轴）**：把「共享 vs 隔离互斥」的 caveat 打成可测命题——**混合根**：
  同一根内明文圈（共享面）与加密圈（隔离面）共存。共享面：bank 圈域三级 ACL+
  capability token（签发/验证/撤销全走账本事件，**撤销即时生效**）+原子 claim；
  隔离面：加密圈 per-circle 密钥（keyring，⑯），引擎级=直读得密文（V8 强度如实分级，
  强度本身成为被测量对象而非声明）。store.py:635-654 fail-open 洞修复（隔离字段
  fail-closed+damage 标记+health 红灯）。**自证轴定义**：泄漏矩阵=角色×圈×操作
  全组合 API 面零泄漏（矩阵基数入 receipts）；对抗读手（直读 FS 的进程）对加密圈
  只得密文；撤销延迟 <1 查询。beads 的原子 claim 无 ACL 域，agentmemory 的双模是
  部署期配置——本设计两者同仓且按请求生效，为清单内无系统发布的组合。
- **机制**：circles.json 扩 ACL+capability token 字段；全路径走 ACL 视图；
  grant/revoke 是 ledger 事件；vault/keyring 挂 store 写读路径（M5）。
- **证明口径**：tests/test_isolation_matrix.py：泄漏矩阵全组合必拒+混合根断言
  （明文圈可读 ∧ 加密圈直读得密文）+撤销即时生效+两 bank 并发写互不干扰+
  circles 损坏注入 fail-closed。
- **等级**：C（自证轴；升级路径：第三方复跑泄漏矩阵→B）。**工作量**：M。

### ⑦ 分层记忆架构

- **上限**：八 kind+三级存储（EverOS）｜六组件（MIRIX）｜KV-cache 激活层（MemOS）；
  caveat：各家「层」语义不同不可互比。（上限表·⑦）
- **目标（等级 B）**：七记忆面+二治理面（r2 撤「九层超集」话术），面=同一 store 投影
  （零并行存储），每面独立 SLA；面归属确定性断言（纯函数 golden）。
- **机制**：面判定=frontmatter 字段+目录位置；零新存储引擎。
- **证明口径**：全面生命周期遍历测试+面归属 golden+schema 测试。
- **等级**：B。**工作量**：M。

### ⑧ 主动遗忘与整合（consolidation / sleep-time compute）

- **上限**：sleep-time 谱系源头（letta-code）｜OME（EverOS）｜Dream（MemOS）；caveat：
  dream 系无一给出整合前后量化收益。（上限表·⑧）
- **目标（等级 B——r3 修订：终审指出 duplicate-rich 语料构造成分即判据注水阀）**：
  睡眠引擎五作业+幂等+lease+续跑；**非平凡双档对账门**：duplicate-rich 档（增益上界）
  recall@5 ≥+5pp **∧ duplicate-sparse 档（下界约束）≥0 且 golden held-out 无回归**
  ∧ 幂等——语料双档+构造 recipe 公开，注水阀被下界档与 recipe 公开约束。
- **机制**：eco dream+事件驱动增量触发；作业消费账本增量。
- **证明口径**：evals/dream-delta 双档（rich ≥+5pp ∧ sparse ≥0 ∧ golden ≥0）+幂等
  diff 为空+崩溃续跑+语料 recipe 入库。
- **等级**：B。**工作量**：L。

### ⑨ 记忆去重与合并

- **上限**：LLM 裁决（hindsight）｜零 LLM DBSCAN（ai-memory）/批内 0.98（crewAI）｜
  两段式单事务（engram）｜SHA-256 内容寻址（memsearch）。（上限表·⑨）
- **目标（等级 B）**：四段流水线：sha256 指纹（含 scope）→零 LLM 候选带→聚类
  （eco[vec] DBSCAN/core ngram 特征聚类分档）→LLM 裁决（create/update/fold）→单事务
  两段式合并（全回滚）。
- **机制**：合并包 BEGIN/COMMIT（复用 sync_writes 屏障）；崩溃注入验证。
- **证明口径**：evals/dedup（0/10/30% 重复率固定种子语料 v1 冻结+recipe 公开）P/R
  曲线+分档 F1；合并事务崩溃注入（无半合并态）；跨批幂等。
- **等级**：B。**工作量**：M。

### ⑩ 溯源与可解释性

- **上限**：per-hit score_details+page_evidence（ai-memory）｜Dolt cell-level（beads）｜
  citation provenance（agentmemory）。（上限表·⑩）
- **目标（等级 B）**：每条 hit 带 score_details；evidence append-only 表；溯源到账本
  行号级；双向重放重建（V1）。
- **机制**：检索每流输出 (score, raw, ms)；evidence 表寄生日志与 deposit。
- **证明口径**：explain golden；「删 vec/rel/catalog→重放→diff 为空」；缓冲窗口崩溃
  →重启对账→零丢失（V1 r3 新测试）。
- **等级**：B。**工作量**：M。

### ⑪ 记忆生命周期管理

- **上限**：最完整可逆全链（ai-memory）｜schema guard（beads）；caveat：无系统给出
  各段自动化 SLA。（上限表·⑪）
- **目标（等级 B）**：九态状态机+机器可查 SLO 契约（每段 SLO 进 config、health 实测
  汇报违反、违反即红灯）；evicted-extractive 压缩为持久事实。
- **机制**：SLO 进 eco.toml+gate_status 扩 sla-violated 档。（**原语已落库**，
  M8-G1-4：slo.py survey/overlay/write_receipts——八段预算键进 config
  （SLO_* 八键，eco.toml `[slo]` 覆盖）、九态清点+各段 p50/p95 实测、
  gate_status 扩 sla-violated 第三档（dead 优先）、maintain 收尾自动实测
  落 `.eco/slo_receipts.json`（fail-open）；**接线未落，显式留账**：
  health/GUI 按 kind≠ok 画红的消费端随观测舱批，九态中 evicted 态计数
  挂 evicted-extractive 压缩接线批。2026-11-24 评审批回写）
- **证明口径**：全链遍历+SLO 违反注入必红+各段 p50/p95 落 receipts。
- **等级**：B。**工作量**：M。

### ⑫ 跨模态记忆

- **上限**：四模态 API（SimpleMem Omni F1=0.613）｜文件类型（EverOS）｜截图规模
  （MIRIX）｜工具产物一等（hindsight+MemOS）。（上限表·⑫）
- **目标（等级 C·自证轴）**：四轴正面承诺：1) **模态数轴**：6 模态一等公民
  （text/PDF/图/音频/视频/tool-trace，SimpleMem 为 4）经统一 attachment 管线
  （sha256 内容寻址+流式摄取）；2) **规模轴同量级实测**：20,000 附件（MIRIX 量级）
  在我方管线实测 ingest/清理/检索速率，数字入 receipts；3) **质量轴**：caption 检索
  hit@1 ≥0.95（公开 fixture 优先，M0 二批审计判可得性；不可得则自建冻结集+recipe
  公开——同手残差按 §0 声明）；4) **联动轴（清单内无 holder 占据）**：tool-trace×
  poignancy 闭环——工具失败现场附件自动挂显著性，检索该事件即回放附件链
  （hindsight/MemOS 有工具产物但无取证联动，MIRIX 有截图但无 tool-trace 键接）。
- **机制**：eco attach+attachment 表；caption/OCR 入 FTS5/向量（eco[vision] 档旗标）；
  tool-trace=门① kind（M4）；attachment 走门① provenance=attach。（**原语已落库**，
  M7-G3-1：attachment.py 统一管线+attachment 专表+cli attach 接线；门① 阀在 FTS
  直插面同形（pii/scope 拒收不直插）+reindex() 再投影原语+保留期删二进制/账行/
  词面三面清；**接线未落显式留账**：向量档消费（caption 入向量）随 eco[vec] 接线批，
  宿主 hook 采集面不在本层。2026-11-23 评审批回写）
- **证明口径**：evals/multimodal roundtrip（六模态+hit@1 ≥0.95）+哈希校验+
  `bench attachment_ingest@20k` 速率发布+联动 e2e+core 旗标断言。
- **等级**：C（自证轴；升级路径：公开 fixture 接入→B）。**工作量**：M。

### ⑬ 程序性记忆（技能/工作流复用）

- **上限**：Skill 资产治理（TencentDB）｜自动化蒸馏（memU/EverOS）｜Voyager 谱系。
  （上限表·⑬）
- **目标（等级 B——超越主张挂起条款同⑱：内部 harness 口径，公开层接入后升级）**：
  技能蒸馏闭环：真实会话日志（measure.py 已在读）聚类重复工具序列→skill md（触发
  边界+步骤+校验）→嵌入索引→相似任务召回；版本化+review inbox 人审。
- **机制**：measure.py 流式解析扩为挖掘源；skill 落 FS 真相源+procedural 投影。
- **证明口径**：evals/skills（冻结语料 v1+recipe 公开）蒸馏 P/R；任务重放 token −30%
  /成功率 +10pp（内部口径标注）。
- **等级**：B。**工作量**：L。
- **技能翻新闭环（M9 块扩展，2026-11-28 落库）**：上行蒸馏闭环回答「技能从哪来」，
  本闭环回答「技能过得好不好、过不好的怎么办」——对账账面自证、翻新三叉分层
  生效、量化门实测出数（M9 块系 v3.5.0 实施期整块扩权新增，里程碑表 M9 行同源）。
  - **机制**：三段流水线，前后段只经账面衔接（对账投影/增量遥测是唯一接口）。
    ①**效用对账**：睡眠引擎 skill-health 班（dream.register_skill_health 注册
    位，门④ 增量面，lease 防并发/chunk 分事务断点续跑/提案 claim-once 与五作业
    同主入口）消费技能侧增量（hit/adopt/replay/invalidate 四类，eid 内容指纹
    幂等）→ 滑动窗三因子效用分（采纳率 0.5 / 重放 token 因子 0.3 / 失效率之补
    0.2，可配 fail-closed）→ 基线中位两级回退比对 → 连续 2 窗低于基线标 stale →
    skill_health 投影 diff 只写差异行+窗位 hid+过期回收 → skill-stale 提案
    （propose-only，key 技能级、只认每技能最新窗 stale 行——瞬时 dip 不占坑）。
    （**原语已落库**，M9-G1-1/G1-2：skill_health.py 两私有表 skill_event/
    skill_health——R4 纪律不扩 ledger ACTIONS 枚举，写面唯一落点 eco.db；
    dream 注册制不静态翻钉，test_dream 五作业钉子逐字节不动。）②**翻新三叉**：
    skill_refresh.run 一班编排 redistill（stale × 会话日志重聚类 → 同家族新工序
    过蒸馏闸 → v2 草案进 review inbox 人审 + 旧版就地 retired 归档 + gate1
    SUPERSEDE 行）/revise（低支持档漂移形 → diff 提案，零状态变更）/retire（连续
    3 窗零采纳 ∧ 不在 poignancy 保护名单 → evicted 档 os.replace 搬档、零物理
    删除 + gate4 archive 行）+revive 复活（**显式再武装口子**——人审拒绝/误退役
    后同技能可复活，不永久静默；M9-G1 组修第三轮④硬前置②的落地面）；①②的
    pending 提案使 retire 避让「人审在裁决其命运，退役不抢跑」，生效权分层（草案/
    提案走人审，退役按零采纳判据自动、复活手动）。账本行形零新枚举（retire/
    supersede/revive 语义落既有 gate1 SUPERSEDE/gate4 archive/gate4 revive 动作，
    note 前缀承载语义+查重幂等）。（**原语已落库**，M9-G2-1：skill_refresh.py+
    tests/test_skill_refresh.py 24 钉——写面治理同四门同族：只读阀+proclock
    「gate」写者锁+零目标零锁零写；判据面 fail-closed：skill_event 缺席
    unavailable，零遥测根「未采集」不冒充「零采纳」。）③**量化门**：evals/
    skill_refresh 两期漂移语料全链出数（见证明口径）。
  - **证明口径**：evals/skill_refresh（冻结语料 v1 sha256 钉模块消费前复算；
    **构造语料如实标注**——两期漂移需同任务族跨环境期序列差，单期快照切不出，
    recipe 公开固定种子逐字节可复现；内部口径替身重放，公开层接入前超越主张
    挂起同⑬正文）：漂移劣化 ≥20% / 翻新回落漂移前基线 ±10% 且成功率不降 /
    退役零误杀（retired=={零采纳技能} 恰集+守卫逐技能留账） / 幂等 diff 空
    （对账·蒸馏·翻新·退役·遥测五面重跑零写） / 崩溃注入可续跑（真子进程
    os._exit(9) 缝注入，中断态断言+续班收敛+与无 kill 参照根逐项相等）。
    2026-11-28 实跑 passed=True 七旗全过：T1/T2 劣化 1.13/1.09、翻新回落
    0.037/0.033 且 success 1.0 不降、稳定对照 T3 漂移期 dev=0.0000（劣化归因
    技能而非 harness 全局漂移）、retired={v1-T4} 恰集。机制契约四组入 run_tests
    GROUPS：test_skill_health.py(21)+test_skill_health_registry.py(12+1 skip)
    +test_skill_refresh.py(24)+test_dream.py(21)（skill-health/skill-health-
    registry/skill-refresh/dream）。
  - **接线未落，显式留账**：生产采集点（检索命中→hit / 会话 trace→adopt·replay /
    review 裁决→invalidate）、cli/serve 启动班触发与翻新班挂点、skill_event 剪枝、
    **bench 护栏靶（skill_health.recompute——硬前置①仍绑定：靶与基线 JSON 同批扩
    未兑现，生产调用方不得上线；硬前置②再武装口子已由 M9-G2-1 revive 兑现）**、
    误杀恢复 reject+supersedes→revive 自动回路（人工路径 revive() 已落+钉测，
    M9-G2 组修批⑦）均随接线批。遥测信任边界假设=增量源与账本同信任域
    （propose-only 下影响有界，采集点引入外部来源须先补来源凭据面）。
    **evals/skill_refresh 判据套件注册已落（M9-G2 组修批评审必改⑥：run_tests
    GROUPS eval-skill-refresh 组 + tools/eval.py --suite skill-refresh 分发面）
    ——原留账项移除**。2026-11-28 评审批回写。

### ⑭ 用户画像与个性化建模

- **上限**：supermemory profile API（~50ms）｜mem0 schema 驱动｜honcho per-peer；
  caveat：画像多面向「人」非 agent 自身。（上限表·⑭）
- **目标（等级 C·自证轴）**：四轴联合承诺：1) **延迟轴同表对表**：profile 装配
  p50 ≤50ms（supermemory 同轴数字；同形状操作=API 调用返回装配好的画像）——工程
  来源：profile.json 派生缓存+门③ 蒸馏后仅脏 peer 增量重装；2) **provenance 轴
  （holder 未发布）**：字段级 provenance 100%（每字段可回溯到 memory id+账本行）
  +confidence+矛盾旗标+diff 时间线；3) **schema 自扩展轴（超 mem0 静态 schema）**：
  门③ schema 填槽（llm 可选规则兜底），缺口字段由睡眠引擎提案、人审生效——
  schema 驱动且自我延伸；4) **键空间轴（超 honcho per-peer 单键）**：per-peer ×
  per-project 二维键+⑥ ACL 联动。语义=agent 工作区画像（多用户/多项目；QQ bot
  多 peer 为真实用例），caveat 所指的「面向人」空白由本方占据。
- **机制**：门③ schema 填槽+睡眠引擎 schema 提案；USER.md FS 真相+profile.json
  派生缓存（V2：派生物可重建）。（**原语已落库**，M7-G2-1：persona.py
  rebuild/assemble/review——门③ 填槽（CORE_SLOTS 词面+llm 可选兜底）、
  profile.json 派生缓存+脏键增量重装（水位覆盖 gate3 全行+gate1 UPDATE 归属
  变更通道）、schema 自扩展人审面（dream._job_profile 提案→persona.review，
  写面持 proclock「gate」锁）；**接线未落，显式留账**：cli/serve 面与
  deposit 管线 peer 键写面随接线批。）
- **证明口径**：evals/persona：装配延迟 bench p50 ≤50ms（同轴对表行）+provenance
  全链断言+正确性 ≥90%（冻结问答集）+diff 时间线测试；PersonaMem 切片为次要参照。
- **等级**：C（自证轴；升级路径：supermemory 同台 harness→B）。**工作量**：M。

### ⑮ 多租户 / 多用户隔离

- **上限**：Postgres RLS 三角色+启动校验器（honcho，引擎级）｜ai-memory 认证面｜
  OpenViking ACL。（上限表·⑮）
- **目标（等级 C·自证轴）**：**定义轴：引擎级隔离 @ 零服务器部署**。honcho 的引擎级
  隔离以 Postgres RLS 为前提（部署面=一个数据库服务器+认证栈）；本设计以
  **per-tenant 加密根（vault，M5-G2）+root registry fail-closed 启动校验器+视图层
  行级隔离**在纯文件、零守护、零服务进程部署上达成同等安全性质——直读存储文件的
  对手进程得不到其他租户明文。**量化判据**：租户×角色×操作泄漏矩阵=0；**尾隔离轴
  （holder 未发布）**：8 并发租户混合负载下，单租户查询 p95 劣化 ≤10%
  （hit_agg per-tenant 分区）；损毁配置四类必拒启；circles.json fail-open 洞修复（⑥）。
- **机制**：root registry+owner（**已落库**，M5-G4-1：`.eco/registry.json`
  租户归因 + `.eco/acl.json` per-root 规则 + `acl_allows` 判定原语 + 启动
  校验器四类损毁 fail-closed 拒启）；**ACL 操作面已接线**（M5-G4 接线批
  2026-11-21：cli.main 与 serve.handle_request 两入口消费同一 `_ACL_FACES`
  白名单 + deny 优先/默认拒绝，泄漏/隔离两矩阵 ACL 轴扩格+serve 线面格
  并重锚样张；**视图按 owner 过滤仍未落，显式留账**——ACL 是命令入口的
  操作强制，不是视图层按 owner 的目录过滤）；vault per-tenant 密钥独立路径
  （M5-G2-1 已落）；启动校验器四项（fail-closed，已落）。
- **证明口径**：tests/test_leak_matrix.py（API 面+vault 直读对手+损毁配置拒启
  +ACL/serve 线面格）+ evals/tenancy 尾隔离 bench（p95 劣化 ≤10%，v2/2 五轮
  中位+窗口归一口径）。
- **等级**：C（自证轴；升级路径：外部渗透复测→B）。**工作量**：M。

### ⑯ 隐私与合规（加密/PII/审计）

- **上限**：at-rest 加密+privacy 模块（OpenViking）｜45 regex PII opt-in（hindsight）｜
  全路径脱敏（agentmemory）；caveat：全部系统无合规认证。（上限表·⑯）
- **目标（等级 C·自证轴，三件硬打）**：
  1. **PII 双面防护**（V7 位置修订保真——写入面掩码会永久毁掉任务记忆本体）：
     **写入面=高危凭据拒收**（私钥/长期 token/密码类命中→拒收进 quarantine 留账）；
     **注入面=掩码默认开**（catalog/render/load 组装时掩码——FS 真相源与溯源链保真，
     路径/ID/错误 token 原样入库，⑱ 不受损）；完全关闭需显式配置留账。
     **量化三指标**（hindsight 45 regex 无公开指标，我方全披露）：红队集 recall ≥0.98
     +注入面误掩码率 ≤5%（ID/path/token 密集语料）+精确率同报。
  2. **「永不物理删除」×「可被遗忘」两全（清单内无 holder 占据的组合）**：vault 根
     per-item 密钥（keyring）+**crypto-shredding**——删除请求=销毁该条密钥：密文、
     tombstone、hash 永留（V3 红线不动），密文在数学上不可解（真擦除）。明文根同
     请求=tombstone+隔离区移动。
  3. **合规轴自定义并自证**（全行业无认证 holder，按 2026-11-12 拍板定义轴）：
     **合规自证包**=机器可查控制矩阵（加密-at-rest/PII 双面/审计链/被遗忘权/数据
     最小化/可携带=eco-bundle/保留策略），每行绑定 实现模块+证明测试+receipts 命令，
     控制族映射 GDPR/ISO 27001 条目供外审对读；`python tools/compliance_audit.py`
     产出签名审计报告，全绿=自证达标。
  4. **哈希链审计账（core）**：防损坏/篡改造证（不防持钥恶意者，rebase 如实注记）；
     价值参照：H1 隐匿两个月史。
- **机制**：注入面网关挂 catalog/render/load 组装（V7/inject.py）；写入面拒收挂
  deposit 与 pack integrate；vault/keyring 挂 store 写读路径之下透明；审计链=
  ledger_chain 专账（ledger.log 每落一行 ledger_events 就读回**实际落库行**串
  sha256 链，同事务落 `ledger_chain(event_rowid, chain)`——不占 ledger_events.chain
  列，那列是 M1 的事件链指针，同名异义各管各的；M5-G3 批修正，原「ledger.log
  chain 列」与专账落点同名异义）。
- **证明口径**：evals/pii（红队 recall ≥0.98+误掩码 ≤5%+精确率三指标同报，recipe
  公开）+vault roundtrip+错误密钥拒读+无 extra fail-closed+shredding property 测试
  （销钥后密文不可解 ∧ 账本 tombstone/hash 在）+链验证必红+rebase 注记+
  compliance_audit 全绿签名报告。
- **等级**：C（自证轴；升级路径：外部审计机构复用 dossier 复测→B）。**工作量**：L。

### ⑰ 数据安全与防写坏

- **上限**：幂等收件箱+死信+退避（agentmemory）｜Dolt schema guard（beads）｜
  fail-closed（engram/OpenViking）。（上限表·⑰）
- **目标（等级 B）**：WAL 日志+幂等键（168h）+schema version guard+proclock 泛化
  EXACT/TREE 路径锁（**未落，显式留账**——M5-G3 两轮交付 proclock.py 零改动、
  无归属说明，随后续批收口，2026-11-21 评审必改登记）+多文件操作单事务化
  （**未落，显式留账**——仅 backup.restore docstring 登记「独立目标行，本批
  不越界」，中断态靠幂等收敛兜底）+eco backup/restore 演练（M5-G3 落库，
  接线批出 `eco backup[--drill]`/`eco restore` 运维出口）。
- **机制**：幂等键进 deposit 契约（M5-G3 接线批：`eco deposit --key` 走 WAL
  先日志后执行，崩溃窗由 `eco wal-replay` 补执行收敛）；WAL=先日志后执行；
  proclock.py 204 行扩作用域（未动——同上留账）。
- **证明口径**：evals/crash ×1,000 property-based（无撕裂态/账实一致）；guard 降版本
  必拒；恢复演练 diff 为空；**缓冲写窗口崩溃→重启对账→零丢失**（V1 r3）。
- **等级**：B。**工作量**：L。

### ⑱ agent 任务记忆专用能力

- **上限**：Handoff 四步（powercontext）｜claim-once（ai-memory）｜原语最多
  （agentmemory）｜量化 tau2 +6.87pp/66% vs 54%（Trail-Code，官方评分器）。（上限表·⑱）
- **目标（等级 B→A——r3 修订：超越主张挂起条款）**：Handoff 协议一等（四步全落
  rel+账本，Report 只读投影）+claim-once+tool-result 原生 kind+跨会话投影。
  **内部回归层（必达）**：冻结 N≥50 确定性多步工具任务+脚本判定（判定先于实现提交，
  内部口径标注），冷/带记忆 A/B ≥+15pp、token −30%。**公开层**：M0 二批审计后接
  τ²-bench/SWE-bench 类官方评分器——**同轴超越宣称在公开层 receipts 出来之前挂起**
  （终审成立：自建自判不支撑超越宣称；r1 的「口径更严」「1.25×/2.2×」已撤）。
- **机制**：handoff 四步=rel 边+账本事件；claim 唯一性=ledger 唯一约束+proclock。
- **证明口径**：evals/task-continuation 内部层（任务集+判定脚本 sha256 入 receipts）；
  公开层对照 receipts（审计后）。
- **等级**：B（升级路径：公开层→A）。**工作量**：L。

### ⑲ 记忆编辑与人工修正

- **上限**：Review Inbox+expected_version（powercontext）｜learning 随 PR 过审
  （Trail-Code）｜裁决门禁（engram）。（上限表·⑲）
- **目标（等级 B）**：review inbox 统一入口+expected_version CAS+terminal states
  （记 reason）+高危类型强制人审；单人维护者注记（批判成立）：缓解=receipts+可逆+
  独立红线检查器+延迟选项（提案落账 24h 后方可 apply，默认可配）。
- **机制**：review inbox+CLI+GUI（上限表「review 表」的落库形态是 **FS 收件箱**
  `.eco/review/*.md`+`inbox_log.jsonl` 私有账，形态偏差本行显式声明）；乐观并发
  =revision 字段 CAS。（**原语与 CLI 面已落库**，M8-G2-4：review.py——inbox
  统一入口 `.eco/review/*.md`+expected_version CAS+terminal states 记 reason+
  高危强制人审（pinned/凭据/scope 变更三族）+延迟窗 `[review] defer_hours`+
  提案指纹域含高危判定（手编洗白拒）+CLI 面 `eco review`（propose/inbox/
  decide 全参数+OPS_FACE，M8-G2 组修第 3 轮补登）——**接线部分未落，显式
  留账**：GUI 面与 serve 消费留接线批。）
- **证明口径**：CAS 必拒测试；review e2e（批→审→驳→再批→terminal 不可改）；延迟
  选项测试。
- **等级**：B。**工作量**：M。

### ⑳ 记忆导入导出与迁移

- **上限**：COGX 四格式（cognee）｜工具链（agentmemory）｜.af（letta）｜OKF
  （ai-memory）。（上限表·⑳）
- **目标（等级 B）**：eco-bundle 开放格式（manifest+content+graph+ledger 增量+sha256，
  secrets 置 null）：导出 md/graphml/jsonl；导入 .af/MEMORY.md/CLAUDE.md/jsonl；
  roundtrip 无损；no-compat 边界澄清（内部 legacy vs 对外 semver 契约+上一 MINOR
  导入器）。
- **机制**：bundle 打包器复用 pack manifest 三边界；导入走门①（provenance=import）。
- **证明口径**：roundtrip 无损（本仓库自举）；.af fixture 导入；secrets null；上一
  MINOR 导入器回归。
- **等级**：B。**工作量**：M。

### ㉑ 写入吞吐与延迟

- **上限**：~700 writes/s（ai-memory，32 并发 durable）｜2.5ms create（beads）｜
  500-2000ms/batch（hindsight）。（上限表·㉑）
- **目标（等级 A，两口径分列）**：durable（WAL 提交后返回，单写者如实标注）≥1,000
  rows/s；缓冲（账本 WAL 提交+md 批 flush，**V1 重放保零丢失**——终审批判的 V1×㉑
  冲突以「candidate 表含全文→重放补 md」闭合，V1 r3 重写）≥5,000 rows/s；门① 100
  候选 ≥5 轮中位 <150ms+全距披露；嵌入不在热路径（② 后台填充）。
- **机制**：FTS5 承接词面（去 PairIndex 全量重建）；写缓冲批 flush 加深（pending 直入
  SQLite 候选表——账本行含全文，md 异步由 V1 重放兜底）；指纹单源既有。
- **证明口径**：bench `write_pipeline_endtoend_durable@5k`/`_buffered@5k`（≥5 轮中位
  +全距分列）；gate1 中位 <150ms；PairIndex 对账下降；**缓冲窗口崩溃注入→对账→
  零丢失断言**。
- **等级**：A。**工作量**：M。

### ㉒ 读取/检索延迟

- **上限**：BM25 22.827ms@50k（agentmemory，自注无预热非端到端；硬件口径未注明）｜
  FTS p50 12ms/p95 119ms（ai-memory）｜12.5ms@10k（beads）。（上限表·㉒）
- **目标（等级 A*——硬件口径差异以 receipts 环境注记+可选同硬件复测对照处理）**：
  FTS p50 <10ms@50k/<50ms@1M；hybrid p50 <30ms@50k；向量档 p50 <50ms@50k（分区+
  预过滤）；warm+cold 双报；三档分列。
- **机制**：FTS5 索引查询；rel hop 仅 top-k 展开；hit_agg 既有；eco serve 摊平 spawn。
- **证明口径**：bench 5k/50k/500k/1M × {cold,warm} p50/p95；环境注记入 receipts。
- **等级**：A*。**工作量**：M。

### ㉓ 规模上限

- **上限**：BEAM 10M-token 会话（hindsight 64.1%）｜实测 278,946 items（ai-memory）｜
  10K docs 硬上限（supermemory lite）。（上限表·㉓）
- **目标（等级 A）**：实测 ≥1,000,000 条 bench+亚线性（斜率 <1 断言）；10M-token
  会话评测入口（BEAM 官方 fixtures 可得则用官方，否则自造标注「BEAM-style 合成」
  永不与真分对表；M0 审计判不可得→本行回写撤轴）；声明无硬容量上限。
- **机制**：索引全 SQLite；hit/rel 分区保留；目录与检索解耦。
- **证明口径**：bench scale @1M+延迟-规模曲线；10M token fixtures 摄取；fixtures 来源
  license 审计。
- **等级**：A。**工作量**：L。

### ㉔ 成本（每查询 token/元成本）

- **上限**：522.9 tokens/query = ai-memory **总注入账**（LongMemEval-S FTS 路径）｜
  721（Memori）｜+~720（supermemory）。（上限表·㉔）
- **目标（等级 A——r3 重写：撤 2.6× 拆账宣称，终审成立）**：**总注入账（常驻+按需
  合计，同冻结题集同协议同答题锚点）≤522.9/query 对表**（同账比较，达标即持平或
  更优）；**内部结构目标**：常驻面（L0）≤200 tokens/query（按需层全额计费留账，
  不设上限承诺）；faithfulness ≥95% 曲线守卫按需层；零 API key 默认路径。
- **机制**：目录行 ≤90 chars+abstract/overview 派生（㉚）+预算路由器（组装策略非事后
  截断）。
- **证明口径**：evals/token-accounting：**总账单列**（常驻+按需合计，mean/p95）+
  常驻/按需分列+faithfulness 曲线——总账与 522.9 同协议对表。
- **等级**：A。**工作量**：M。

### ㉕ 部署形态与集成生态

- **上限**：40+ harness 矩阵（ai-memory）｜部署谱系（hindsight）｜三档（mem0）。
  （上限表·㉕）
- **目标（等级 C·自证轴）**：**数量轴正面承诺 9 宿主形态 CI 全绿**（dsh 插件/
  MCP stdio/MCP HTTP/CLI/Python API/OpenAI tool-schema 适配/Anthropic tool-use
  适配/GUI/HTTP webhook），每形态 ≤20 行接入示例入库（承诺与证明同一物）；
  **形态轴（清单内无 holder 占据）**：**zipapp 单文件发布 `eco.pyz`**——stdlib-only
  内核使「任何有 Python ≥3.10 的机器拷一个文件即用」成立，零 pip、零服务进程；
  **冷启动轴**：装机到首查询 ≤5s（含 init）实测。ai-memory 的 40+ 为 harness 仓
  计数口径，我方 9 形态为 CI 逐个验证口径——两种口径在 receipts 同表披露，9 与
  40+ 的差距如实呈现；超越主张落在「每形态可执行验证 + 单文件形态 + 冷启动」
  三联，不以计数口径不同回避差距。
- **机制**：MCP 薄壳（stdio/HTTP JSON-RPC）；技能卡=charter+工具说明产物，内部
  仍调 CLI；zipapp 打包器（构建时校验零 import 违规）。
- **证明口径**：tools/smoke_matrix.py 9 形态全绿（CI；**CI 面未落，显式留账**
  ——评审必改 2026-11-27 复核：本仓 `.github/workflows/` 不存在，「CI 全绿」
  此前承诺零载体，接线批落地前该判据按本地实跑读——smoke_matrix.py 本地
  全绿=交付面，「CI」字样不作已建成读）+≤20 行示例×9 入库+
  zipapp 构建+冷启动 bench ≤5s。
- **等级**：C（自证轴；升级路径：宿主方复跑 smoke→B）。**工作量**：M。

### ㉖ 可观测性与成本治理

- **上限**：Prometheus 栈（hindsight）｜token 下钻（ai-memory）｜12 标签页活流
  （agentmemory）｜sufficiency 门禁（powercontext）。（上限表·㉖）
- **目标（等级 B）**：观测舱 v5：18 视图+SLO 面板+token 总账/常驻/按需三层下钻（㉔）
  +审计链视图+sufficiency 门禁+Prometheus 端点（可选）。（**sufficiency 门禁
  未落，显式留账**——M8-G3 批交付了 token 三层下钻/审计链/SLO 面板/
  Prometheus 端点（test_metrics.py 契约套），sufficiency 表与对应门禁判定
  两仓 src/docs grep 零命中、git diff 零 hunk，不随本批静默缩窄：留待
  sufficiency 接线批交付，届时按「指标全部出自账本既有表（C2）+sufficiency
  表」补齐机制与指标契约测试。2026-11-26 评审批回写）
- **机制**：指标全部出自账本既有表（C2）+sufficiency 表（sufficiency 表
  未落，见上留账）；GUI 只读。
- **证明口径**：指标契约测试；故障注入看板必红 e2e；端点格式校验。
- **等级**：B。**工作量**：M。

### ㉗ 工程成熟度

- **上限**：≈7,800 Rust 测试+in-repo eval（ai-memory）｜2,516 Go 测试+release-gates
  （beads）｜⭐68,843（mem0）。（上限表·㉗）
- **目标（等级 C·自证轴）**：**数量轴正面承诺 ≥3,000**（现值 232 的 12.9×；与
  ai-memory 7,800 的差距如实入 receipts 注记——其代码面规模我方不可见，行数可查时
  发布密度对比）。**成熟度主张=六轴联合判据，全轴量化、holder 未全数发布**：
  1) 红线清单（v1 先于变异实现冻结）100% 变异必杀；2) 崩溃注入全写路径 ×1,000
  无撕裂态；3) 覆盖率 ≥90%；4) **历史缺陷回归覆盖 100%**（v3.2.2 H1-H4 等每条已知
  缺陷有「还原即红」测试——beads/ai-memory 均未发布此口径）；5) 性能测试方差纪律
  （≥5 轮中位+全距，M0 协议——holder 无此纪律）；6) **fresh-clone 确定性**：零网络
  `python run_tests.py` 双平台 ≤30 分钟全绿（单仓可验证性，自证轴）。
- **实况留账（评审必改 2026-11-27 回写，发版口径以此为准）**：
  1) **数量轴缺口近半**：实收随补钉批次增长（`pytest --collect-only` 计数；
     2026-11-27 三窗漂移 1,562→1,568→1,571，第六轮 +2 钉后实值 1,573——
     漂移即病征本身），**以发版窗 collect 实值为准**，不再逐批追改账面；
     run_tests 六轴报告同源同数如实打 ❌——≥3,000 的正面承诺未达，按
     「数字未达降档协议」测量值照发、不静默缩窄；
  2) **六轴=声明面、硬闸=红线冻结（口径收窄显式登记）**：六轴报告不翻全量
     门，唯一硬闸=红线清单 v1 冻结对账（run_tests.py 六轴报告头注同口径
     声明）——「全轴量化」是披露面语义，不是放行语义；
  3) **fresh-clone 双平台计时未落**：门内不产该跑，当前 run_tests ⑥ 行为
     当前树全量门墙钟的**代理口径**（已带代理标注）；双平台计时待专用跑批；
  4) **CI 面未落**：`.github/workflows/` 不存在（2026-11-27 复核）——「CI 双
     平台计时入 receipts」与 ㉕「9 形态 CI 全绿」同款留账，待 CI 接线批。
- **机制**：run_tests.py 四列报告扩六轴列；红线清单与变异算子集公开。
- **证明口径**：`python run_tests.py` 四列+六轴报告；coverage ≥90%；变异报告
  （清单内必杀 100%）；CI 双平台计时入 receipts。
- **等级**：C（自证轴；升级路径：第三方复跑六轴→B）。**工作量**：L。

### ㉘ 检索可配置性

- **上限**：qmd 四后端+RRF+位置融合+HyDE｜graphiti recipes｜mem0 过滤代数｜hindsight
  预算。（上限表·㉘）
- **目标（等级 B）**：声明式配方（YAML）+mem0 级过滤代数+per-recipe 解释面+配方与
  evals 联动（每配方自带数字）；PPR 属 graph-deep 配方专属。
- **机制**：recipe 解析器→引擎参数面；默认配方由㊲提案产出。（**原语已落库**，
  M1-G3-3：recipe.py 解析器+参数面还原+解释账；**接线未落，显式留账**：引擎
  参数面各档位与配方键的全量接线、per-recipe 解释面进 serve/GUI、默认配方
  的 ㊲ 提案产出线留接线批。）
- **证明口径**：recipe 测试矩阵；evals/recipe-grid 网格出表。
- **等级**：B。**工作量**：M。

### ㉙ 记忆即文件系统

- **上限**：viking://（OpenViking）｜git wiki（ai-memory）｜markdown 导出（EverOS）。
  （上限表·㉙）
- **目标（等级 B）**：FS 真相源+eco ls/tree/read/grep 虚拟视图+git 时间旅行（门跑自动
  commit、checkout 任意历史、圈=分支可选）+双向重放重建证明；vault 下 git 受限声明。
- **机制**：门 maintain 收尾自动 commit（账本含 git ref）；虚拟视图映射 memories/
  树。（**原语已落库**，M6-G1：gitops.py auto_commit/checkout/back +
  vfs.py ls/tree/read/grep——**接线未落，显式留账**：gates.maintain 收尾调用与
  `eco ls/tree/read/grep` CLI 面留接线批；checkout 派生面口径裁决 2026-11-21
  评审必改：eco.db/catalog/FTS 派生面不随快照回滚——FS 真相源回昨日而派生面停
  今天是「昨日口径断言」的显式语义，一致性恢复归 backup.restore/rebuild 面，
  登记在 gitops.checkout docstring + tests/test_gitops.py B14 钉住。）
- **证明口径**：rebuild 逐位一致+time-travel 断言+tree/read/grep golden+vault 受限
  行为测试。
- **等级**：B。**工作量**：M。

### ㉚ 渐进式披露 / token 分层加载

- **上限**：L0/L1/L2（OpenViking）｜三档（claude-mem）｜L1-L3（memsearch）。（上限表·㉚）
- **目标（等级 B）**：四档（catalog 行→abstract→overview→全文）+预算路由器+前缀
  稳定性保证（hash 稳定才进前缀，否则尾段）。
- **机制**：abstract/overview=睡眠引擎派生（hash 稳定才发布）；两通道组装。
- **证明口径**：evals/tier-accounting 逐档 tokens+faithfulness 曲线；前缀字节稳定测试；
  超预算显式标注。
- **等级**：B。**工作量**：M。

### ㉛ 自研开放权重记忆小模型

- **上限**：hindsight 三件套（0.8B/114M/112M 开放权重）。（上限表·㉛）
- **目标（等级 C·自证轴）**：**三件套三件齐，其中两件自研开放权重**。hindsight 三件
  皆推理模型；我方两件是记忆专用判别模型（体量小三个量级），效果以实测 lift 对表
  而非参数量：1) **embed**=开源拉取档（`eco models pull`，384 维 ~100-150MB+
  manifest+license 审计，显式拉取不做静默下载；自研替换档留 M7-G4 训练面）；
  2) **rerank ≤1MB 开放权重**：LTR 判别器（特征=FTS 分/向量相似/新近度/access/
  poignancy/图距离），训练数据=本仓检索日志蒸馏+冻结，**held-out 冻结查询
  nDCG@5 ≥+8%**（对 RRF-only），权重+训练 recipe 入仓公开；3) **decide ≤5MB
  开放权重**：账本标注蒸馏分类器，冲突/合并/裁决三任务精确率 ≥85%（对冻结标签），
  权重+recipe 公开。两件自研权重使本方在「开放权重记忆小模型」轴上从引用者变为
  **新发布 holder**；发布物=权重+数据 recipe+评测脚本三件齐。
- **机制**：模型管理器（pull/校验/锁定；缺依赖=能力流关闭旗标留痕）；三档可插拔流；
  训练脚本+冻结数据入仓（training/）。**偏差注记（实落 2026-11-24，v2 重做）**：
  训练数据非「本仓检索日志」——本仓 hit 表有 query→id 账但无相关性标注，本方造
  标签不做；实落=rerank 在 pinned LongMemEval-S 语料上以生产检索引擎实跑蒸馏检索
  日志（相关级=官方金证据标注）+decide 用冻结审计语料账本标注（⑤ 裁决标签+⑧ 重
  复组），详见 training/freeze_retrieval_logs.py docstring 与 CHANGELOG M7-G4-2
  终态条目。
- **证明口径**：evals/model-tiers 三档对照表（embed 摄取率+nDCG lift+decide 精确率）
  +pull 幂等/校验+license 审计记录+降级旗标 CI 档。
- **等级**：C（自证轴；升级路径：第三方复训复测→B）。**工作量**：L。

### ㉜ 库内管线模型路由与决策模型

- **上限**：LLMRuntime/PromptRoutes+Jev（graphiti）。（上限表·㉜）
- **目标（等级 B）**：任务级路由注册表：每子任务独立 route+预算+降级链（LLM→规则→
  拒绝留账）；核心零 LLM（V5）。
- **机制**：llm_routes 配置段；注入模式泛化。（**原语已落库**，M8-G1-3：
  routes.py load_registry/resolve/run/cost_by_task——[llm_routes] 段自解析
  （不改 config.py，坏条目逐条带 note 丢弃）、三态降级链（llm→rules→
  rejected 拒绝留账）、route_cost 专账按子任务计成本（不扩 ledger ACTIONS
  枚举）；**接线未落，显式留账**：既有注入点（gates.integrate 的
  scope_judge、gates.distill 的 llm、contradiction 语义裁决器挂点）改走
  注册表随接线批。2026-11-24 评审批回写）
- **证明口径**：路由契约测试（三态断言）；账本按子任务计成本。
- **等级**：B。**工作量**：S。

### ㉝ KV-cache 激活记忆层

- **上限**：KVCacheMemory 唯一（MemOS）。（上限表·㉝）
- **目标（等级 C·自证轴）**：MemOS 的激活层活在其推理服务进程内存里，随进程消亡；
  我方把**激活态做成可存续、可复用、可学习的一等账面**，四件承诺：
  1) **记账**：activation_log 全记账（每次注入的块 hash+token 成本，进出可算）；
  2) **复活**：跨会话/进程重启后激活态逐字节重放（V4 前缀稳定+尾段重放）——
     byte-identity 测试钉死；
  3) **复用**：注入结构=稳定 charter 块+append-only 尾段（V4），宿主侧 KV-cache
     命中由内容寻址直接使能——**前缀块复用率 ≥80%**（重复任务语料实测）；MemOS
     发布的是其进程内 KV 命中收益，我方发布的是记忆内核侧使宿主可命中的复用率，
     两个数字同表披露、口径各自注记；
  4) **学习**：睡眠引擎把高频激活模式编译为 charter 修订提案（propose-only，㊲
     通道）——激活层会进化，MemOS 的 KVCache 为被动存储。
  KV 张量本体归宿主推理层（我方是记忆内核；宿主 KV 命中由我方注入结构直接使能，
  不冒充推理层能力）。
- **机制**：pre-step 通道泛化为 activation 通道；进出全记账；块 hash 内容寻址。
- **证明口径**：前缀字节稳定测试+复活 byte-identity 测试+activation_log 聚合对账
  +复用率 bench（≥80%）+charter 提案 e2e。
- **等级**：C（自证轴；升级路径：宿主侧实测 KV 命中收益数据→B）。**工作量**：M。

### ㉞ 版本化分布式记忆存储（Dolt 类）

- **上限**：Dolt cell-level/branch/push-pull/schema guard（beads 唯一）。（上限表·㉞）
- **目标（等级 B）**：git 即 Dolt：记忆根=git 仓（门跑自动 commit）、per-detail 文件
  历史=cell 级近似、push/pull 走普通 git remote、frontmatter 字段级三路合并驱动；
  vault 根走密文快照受限声明。
- **机制**：合并驱动=frontmatter 解析器+字段级三路合并（时间戳取新）；冲突入
  quarantine。（per-detail 文件历史=cell 级近似**原语已落库**，M6-G1：
  gitops.file_history——单条目时间线不带 --follow，follow 改名启发式会把邻近
  提交误接进新文件时间线；push/pull remote 面+字段级三路合并**原语已落库**
  （sync.py，M6-G2-1：push/pull 走普通 git remote、字段级三路合并（时间戳
  取新）、冲突入隔离副本；副本是本地证据不进 git 快照——C2 裁决：拒收面
  不出根，与 bundle exclusions 同一边界，gitops._SNAPSHOT_EXCLUDE 收口）。
  CLI 接线未落显式留账，随接线批。）
- **证明口径**：双克隆同步（冲突→字段级合并断言+冲突入隔离）；time-travel 测试。
- **等级**：B。**工作量**：M。

### ㉟ 多 agent 协调原语

- **上限**：54 tools 五原语（agentmemory）｜原子 claim+federation（beads）。（上限表·㉟）
- **目标（等级 B）**：五原语共享一个账本+一把锁：lease(TTL)/signal(回执)/checkpoint/
  watcher(mtime 签名)/action+claim-once handoff；工具面 ≤15（同力面小 3.6×）。
- **机制**：全落 ledger 表+proclock 泛化；watcher=mtime 签名。（M4-G2
  对账修订：四原语落 coord 无 CHECK 模块专表——sys 账 CHECK 世代冻结不扩
  枚举，watermark/dream 同一依据；handoff 落 ledger_events+rel 边、
  claim-once 靠 ux_ledger_handoff_step 唯一索引。交付口径 =「四原语一
  账本一把锁 + handoff 独立账面唯一索引」，验收按此对账。）
- **证明口径**：四场景测试套（争用互斥恰一成功/送达/过期接管/崩溃回收）。
- **等级**：B。**工作量**：M。

### ㊱ 变更影响分析（blast radius）

- **上限**：diff 依赖闭包+PR markdown+owner（Trail-Code 唯一，代码图谱）。（上限表·㊱）
- **目标（等级 B）**：记忆图影响面：edit 下游闭包（记忆→技能→物化视图→激活层→挂载
  会话）+markdown 报告+受影响视图自动重物化（Trail-Code 只报告，我们报告且修复）。
- **机制**：闭包=rel 反向遍历；视图映射=materialize scope 索引反向查。
- **证明口径**：闭包 golden+e2e（编辑→报告→自动重物化→catalog 已变断言）。
- **等级**：B。**工作量**：M。

### ㊲ 检索配置自进化

- **上限**：EvolveMem 五步闭环+自动回滚（SimpleMem 唯一，+25.7% 自报）；caveat：
  in-sample 风险+运行产物不公开。（上限表·㊲）
- **目标（等级 B——外部效度残差如实声明：held-out 由出题人自造，与 SimpleMem 的
  +25.7% 一样无外部效度，终审成立；公开题集接入后升级）**：五步闭环+held-out 强制
  分割+守卫自动回滚+全过程留账；默认 propose-only（人审 apply），全自动需显式
  opt-in。
- **机制**：睡眠引擎第六作业（propose-only）；提案=recipe diff；guard=held-out 零回归
  +多样性约束；应用=config 写回+git commit。（**原语已落库**，M8-G1-1/G1-2
  两层：evolve.py 五步闭环机制层（KNOBS 注册表+durable applied.json+eco.toml
  [evolve] 段写回+过程账 evolve_log 专表+dream_queue ㊲ 通道）与
  evolve_config.py 四步原语层（TUNABLES 白名单=config 活消费者键、propose/
  guard/apply/rollback、git pathspec commit fail-closed）；**接线未落，
  显式留账**：睡眠引擎第六作业挂点（dream 作业表）、CLI 面（`eco evolve …`）、
  recipe 参数面接线（㉘ YAML 配方→提案网格）随接线批。2026-11-24 评审批
  回写）
- **证明口径**：evals/evolve：recall@5 ≥+10% ∧ held-out 零回归；坏提案必回滚；
  propose-only 默认断言；全过程账本行。
- **等级**：B（升级路径：公开题集→A）。**工作量**：M。

### ㊳ 屏幕活动/视觉记忆

- **上限**：持续截获 20,000 截图/序列+ScreenshotVQA +35%（MIRIX 唯一）。（上限表·㊳）
- **目标（等级 C·自证轴）**：**截获轴做成能力而非姿态**：触发门控连续截获档
  （opt-in，默认关=隐私治理而非能力缺失）——任务执行期按触发器（工具失败/
  poignancy 里程碑/显式命令）连续留帧成序列。四轴承诺：
  1) **规模轴同量级**：20,000 帧（MIRIX 量级）走附件管线实测 ingest/清理/检索速率
     入 receipts（**撤靶留账 2026-11-23**：检索速率靶不设——评审窗曾补的
     `bench attachment_search@20k` 不在验收口径四轴内，经用户裁决随批撤，
     bench/基线只承载 ingest/清理两靶；检索质量由 2) 质量轴 hit@1 判据承证）；
  2) **质量轴**：失败现场截图→OCR→caption 检索 hit@1 ≥0.95（UI 文本对 OCR 友好，
     高于 ⑫ 通用档 0.95 同线）；
  3) **取证问答轴（自证）**：evals/screenqa——「X 失败时屏幕上是什么」证据链问答
     准确率 ≥75%（冻结回放语料，recipe 公开）；
  4) **精度轴（无 holder 发布）**：触发精度 ≥95% ∧ 漏触发率 ≤10%。
  **V3 例外条款**：附件二进制按保留策略清理（默认 7 天），账本 tombstone 永留，
  记忆内容红线不受影响。MIRIX 的 ScreenshotVQA +35% 为其基准内相对 delta，无绝对
  分可对表——我方以绝对准确率发布并注记口径差异。
- **机制**：宿主 hook→触发器→attachment 通道→OCR→caption 入索引；保留期走
  review 门。（**原语已落库**，M7-G3-2：screenforensics.py gate 纯决策门控/
  capture 序列收口/cleanup 门④ archive 账行+opt-in state.json 默认关；**接线未落
  显式留账**：宿主 hook 采集点（tool 事件流→gate、帧缓冲→capture）与 cli/serve
  接线随接线批。2026-11-23 评审批回写）
- **证明口径**：evals/screenqa（≥75%）+触发精度/漏触发（冻结回放语料）+
  `bench attachment_retention@20k`+roundtrip+opt-in 默认关断言+V3 例外断言
  （附件删/账本 tombstone 在）。
- **等级**：C（自证轴；升级路径：公开 screen-QA fixture 接入→B）。**工作量**：M。

### ㊴ in-repo 可复现评测 harness（全溯源）

- **上限**：receipts（ai-memory）｜MemoryBench（supermemory）｜自建语料（memsearch）｜
  分套（hindsight-system-evals）。（上限表·㊴）
- **目标（等级 B）**：evals/ 一等公民：数据集 sha256+receipts（commit/硬件/mode/答题
  模型锚点/数据集版本）+`python tools/eval.py --suite all`+47 维每维至少一个可跑口径；
  数据集获取两批审计（§5 M0）+pinned 脚本+不可得项合成替身标注+**审计判不可得→
  北极星表回写触发器**。
- **机制**：eval.py 统一 runner；固定子集用于开发、全集用于对外宣称。
- **证明口径**：M0 交付即跑通出首份 receipts（含审计表）。
- **等级**：B。**工作量**：M。

### ㊵ 团队冷启动（save-file）

- **上限**：导入代码库/文档/历史会话→团队模板（TencentDB 唯一）。（上限表·㊵）
- **目标（等级 B）**：eco bootstrap：摄取 CLAUDE.md/AGENTS.md/MEMORY.md/git log
  （provenance=import）→种子记忆；团队 pack 导出安装+charter 预设模板。
- **机制**：bootstrap=⑳ 导入器特例；pack 通道零改动。
- **证明口径**：本仓库自举 bench（docs+git log→检索 sanity）；pack roundtrip。
- **等级**：B。**工作量**：S。

### ㊶ 多语言端到端保留

- **上限**：端到端语言保留（hindsight 唯一明示）｜CJK 分词器（agentmemory）。
  （上限表·㊶）
- **目标（等级 C·自证轴）**：把「保留」打成三条量化判据：
  1) **原文保真**：FS 真相源机制性保证+property 测试 10,000 条随机 Unicode
     （CJK/emoji/RTL/bidi 混排）逐字节 roundtrip=10,000/10,000；
  2) **检索质量**：zh/en/ja 冻结切片 recall@5 各 ≥0.85；jieba（eco[nlp]）on/off
     消融对照表（2-gram 降级档保留）；
  3) **跨语检索（超「保留」轴——hindsight 只主张不翻译，未主张跨语命中）**：跨语
     查询召回 ≥0.75（zh 查询→en 记忆），经双语术语桥（零 LLM，eco[nlp] 术语映射）
     挂查询扩展——不做静默翻译，原文保真不受损。
- **机制**：分词器进 retrieve.terms 可插拔位；FTS5 tokenizer 随语言；术语桥挂查询
  扩展（recipe 可配）。
- **证明口径**：evals/multilingual 三语分档+跨语档；unicode roundtrip property
  （10k/10k）；jieba on/off 对照。
- **等级**：C（自证轴）。**工作量**：S。

### ㊷ 习惯置信度学习（instincts）

- **上限**：continuous-learning-v2（ECC 唯一）。（上限表·㊷）
- **目标（等级 C·自证轴）**：ECC 未发布校准/效用数字——我方定义三轴并自证：
  1) **效用轴**：注入 vs holdout 双组 A/B（冻结分流协议）——被注入 instinct 组采纳率
     较 holdout 组 ≥+15pp；
  2) **校准轴**：置信度 ECE <0.1，用**累积真实 adopt 账**（非合成日志——合成日志验
     自家规则是循环，终审成立）度量并发布校准曲线；低于线的 instinct 自动降级
     propose-only；
  3) **自净轴**：滑动窗口效用 <0 的 instinct 自动生成日落提案（人审 apply）。
  机制全账本化：adopt/reject/override 信号=inject_event 与后续 tool 事件关联窗口；
  更新规则显式可配可审计；SessionStart 排序=置信度×相关度×新鲜度（预算内截断
  显式标注）。
- **机制**：instinct 表+holdout 分流器+日落提案器（㊲ 通道）。（**原语已
  落库**，M7-G2-2：instinct.py update/calibrate/sunset/review——五个写面持
  proclock「gate」锁、ECE 超线自动降级 propose-only、日落提案 propose-only；
  **接线未落，显式留账**：SessionStart 排序消费挂点（cli/serve 注入面）与
  真账采集点随接线批。）
- **证明口径**：evals/instinct（A/B ≥+15pp+ECE<0.1 真账+日落提案 e2e）；分流与
  预算截断显式标注测试。
- **等级**：C（自证轴；升级路径：跨用户真账积累→B）。**工作量**：M。

### ㊸ agent 状态开放格式（.af 类）

- **上限**：.af 单文件序列化+secrets 置 null（letta agent-file 唯一）。（上限表·㊸）
- **目标（等级 B）**：eco-bundle 开放格式候选（memory+graph+ledger+charter+skills 单
  bundle，secrets 置 null）+.af 导入器；schema 演进同⑳（semver+上一 MINOR 导入器）。
- **机制**：与⑳共基建；格式 spec 独立成文。
- **证明口径**：spec+roundtrip 无损+.af fixture 导入（license 记录进 M0 审计表）。
- **等级**：B。**工作量**：M（与⑳共基建后边际成本低）。

### ㊹ 自改进 harness（mods 类）

- **上限**：mods 可重写自身 harness（letta-code 唯一）。（上限表·㊹）
- **目标（等级 C·自证轴）**：**能力轴对齐 letta-code（harness 可改写自身），安全面
  超出**：补丁四级——L1 声明式补丁（config 权重/同义词表/charter 条文/检索配方）；
  L2 评分器 DSL（受限表达式解释器，白名单算子集公开，无任意代码执行面）；
  L3 声明式能力件（gate 钩子/scorer 挂点，YAML 声明）；L4 **代码补丁走证明携带
  协议**：提案自带生成测试→隔离克隆（git worktree）跑全量套+红线检查器+崩溃注入
  →全绿才可入 review，人审 apply，红即自动回滚。全程 propose-only 默认+延迟选项
  （提案落账 24h 后方可 apply，可配）+红线不可补丁（独立红线检查器 apply 前硬拒）。
  **自证判据**：N≥10 种子改进任务端到端接受率 ≥70% ∧ 红线零违例 ∧ 对抗补丁
  （试图关 unlink 禁令）必失败留账。
- **机制**：补丁=结构化提案→review（延迟可配）→guard→apply（git commit）；
  worktree 隔离跑套件；DSL 解释器与算子白名单入仓。（**原语已落库**，M8-G2-1/2：
  patch.py 四级生命周期+DSL 解释器+延迟闸、patch_ci.py 隔离执行器（worktree
  全量套+崩溃注入+apply/回滚+ci_log 专表）、redline.py 独立红线检查器五禁令
  ——**接线未落，显式留账**：CLI/serve 消费面、selfimprove 语料的 FAMILIES
  冻结登记（evals/freeze.py 不在原语批 files[]）、L4 语料任务接 patch 隔离
  电池的判据接线留接线批。）
- **证明口径**：evals/selfimprove（≥70% 接受+红线零违例）；补丁生命周期测试；
  L4 隔离跑套+自动回滚演示测试；红线防御测试。
- **等级**：C（自证轴；升级路径：第三方补丁实战→B）。**工作量**：M。

### ㊺ 上下文文件系统与 xAFS token 效率

- **上限**：SMFS xAFS：Claude 3.0×、Codex 1.75×（supermemory 自报，其自家 harness
  不公开）。（上限表·㊺）
- **目标（等级 C·自证轴）**：**把不可比打成可比——公开 harness + holder 同台**：
  1) **公开 harness**：evals/xafs 入仓（N 任务×with/without 记忆×token 全计×判定
     脚本，判定脚本先于实现提交、sha256 入 receipts），任何人可复跑；
  2) **同台协议**：supermemory 若 pip/API 可安装，经我方 harness 实测其 xAFS，与我方
     同表发布；不可安装/不可得则尝试记录+披露行入表，同台主张不虚发；
  3) **内部下限（必达）**：≥6× vs naive full-context（同 harness 口径）∧ 成功率非劣
     （差 ≤2pp）；
  4) **机制来源**：任务导向虚拟视图（/by-topic /timeline /skills 按需物化，视图选择
     挂㉚预算路由）。
  supermemory 3.0×（其 harness）与我方数字（公开 harness）同表分列、口径各自注记，
  不做跨口径合并宣称。
- **机制**：虚拟视图=物化视图家族新成员；视图选择挂㉚预算路由。
- **证明口径**：evals/xafs（≥6× ∧ 非劣 ≤2pp）+同台表（supermemory 实测行或披露行）
  +harness 公开可复跑断言。
- **等级**：C（自证轴；升级路径：同台实测行入表→B）。**工作量**：M。

### ㊻ 记忆节点情绪显著性（poignancy）

- **上限**：poignancy 字段参与检索打分（generative_agents 谱系唯一）。（上限表·㊻）
- **目标（等级 C·自证轴）**：generative_agents 的 poignancy 是 LLM 打 1-10 分参与
  检索、无 provenance、无效用证明；我方做**任务显著性三源融合+效用证明**：
  1) 赋值三源——规则源（工具失败代价=cost 账本、返工量=supersede 链长、里程碑
     中断=handoff 中断事件、用户强调=显式旗标）+可选 LLM 源+人工源，**每条带
     provenance（哪条规则/哪次事件，holder 无此字段）**；
  2) 生效三处——④第三因子+dream 队列优先+**高显著性保护下限（永不进 evicted 档）**；
  3) **效用轴（自证）**：冻结回归 A/B——带/不带显著性，关键损失事件召回 ≥+10pp
     且 faithfulness 不降；赋值矩阵 golden+敏感性扫描。
- **机制**：frontmatter 字段+门④ 第三因子+dream 优先级+evicted 保护名单。
  （**原语已落库**，M7-G2-3：poignancy.py assign/signals_of/queue_order/
  protected_ids——门④ 第三因子消费已落（decay.salience_of 读 frontmatter），
  赋值班治理与 instinct 五写面同纪律（只读阀+「gate」写者锁+部分账）；
  **接线未落，显式留账**：gates.review 保护下限豁免与 dream 队列消费优先序
  挂点随接线批，真实工具失败事件桥随 ⑫。）
- **证明口径**：赋值矩阵单元测试+provenance 100% 断言+evals/poignancy A/B
  （≥+10pp ∧ faithfulness 不降）+dream 优先级测试。
- **等级**：C（自证轴）。**工作量**：S（A/B 借 ⑱ 任务 harness）。

### ㊼ 自动课程（探索驱动任务生成）

- **上限**：Voyager curriculum 3.3×（谱系源头，Minecraft）；caveat：课程生成质量无
  现代复现。（上限表·㊼）
- **目标（等级 B）**：覆盖缺口驱动的课程：盲区探测器（零命中查询聚类/悬而未决问题
  账/过期断言清单）→课程任务生成（⑱ 通道）→回访断言闭合；盲区集 v1 先冻结
  （构造 recipe 公开——同手残差按 B 级边界声明）。
- **机制**：盲区表由睡眠引擎维护；课程任务=候选任务行 claim-once。（**原语已落库**，
  M7-G1-2：curriculum.py detect/generate——盲区探测器（零命中查询聚类/悬而未决
  handoff 账/过期断言清单）+ 候选任务行 dream_queue propose-only（生效权在消费方
  dream.claim，propose-only 不写记忆面）；**接线未落，显式留账**：CLI/serve 面与
  generate 只读自证阀对齐（str/Path 形态，skills 同款 `_readonly`）随接线批。）
- **证明口径**：evals/curriculum：冻结盲区集→任务生成→补全后 gap 集召回提升
  （闭合率 ≥50%）；claim-once 测试。
- **等级**：B。**工作量**：M。

---

## 5. 里程碑（r3：串行 + 时间预算 + R4 独立还债 + 语料下放）

> 单人维护者、业余节奏（≈10-15h/周）估算；全职约 1/3 时长。全串行。

| # | 里程碑 | 范围 | 时长 | 验收（可跑） |
|---|---|---|---|---|
| M0 | **评测与数据地基** | eval.py+receipts+bench 方差协议（≥5 轮+全距）+**数据集两批审计**（一批承重：LongMemEval-S/HaluMem/⑱任务集源；二批：LoCoMo-v2/PersonaMem/τ²/BEAM/.af fixture——license/可得性/pinned 下载脚本/存储预算）+**审计判不可得→北极星表回写触发器** | **4 周**（终审成立：r2 的 3 周塞 6+ 份语料必跳票——冻结语料族下放 M3/M4/M7） | eval.py --suite all 出首份 receipts；一批审计表入库；方差协议生效 |
| M2a | **R4 五账一形（还债）** | **具体设计（r3 补——终审成立：全仓无设计物）**：统一账表 `ledger_events(ts, gate, action, target, subject_id, note, evidence, chain)` 单表+动作枚举 CHECK+一次性迁移命令 `eco migrate-ledger`（旧 12 表→新形态，账行逐行搬运+chain 重建）+runner 零正则（动作枚举约束） | 2 周 | 账形统一断言（五账查询全走单一事件表+字段集统一）；迁移后事件数守恒断言；R9「R4 之前不动工」被 honoring |
| M1 | **检索引擎 v5 + serve** | FTS5+图局部 hop+RRF+per-hit 解释+预算路由+两通道注入+eco serve 常驻+写入管线缓冲化；**消融阶梯**（FTS→+vec→+graph→full 逐档 delta） | 5-6 周 | ①钉 1-3 全落地（分母/版本锚点/消融阶梯完整出数）∧ FTS 基线追平 0.951（同口径工程预期）∧ 全栈测量值发布；**0.98 未达→降档协议**（回写挑战值+差距分析，非全有全无）；前缀稳定+bench 双报；㉑㉒㉓ 新 bench target 出数（durable ≥1,000/s/缓冲 ≥5,000/s、5k-1M 延迟矩阵、scale@1M 斜率 <1——护栏基线同步） |
| M2b | **知识网+记忆海** | rel 双时态五边+trace+blast radius；sea+唤醒计账（R9 变更两处已由 2026-11-12 拍板覆盖生效，§7） | 4-5 周 | ③双对照（vs dense ≥+7pp ∧ vs BM25-only ≥+10pp）；㊱ e2e；海断言 |
| M3 | **睡眠引擎+去重** | dream 五作业+幂等/lease/续跑+四段去重+事务合并+**⑤场景库 v1/⑨语料 v1 冻结交付** | 3-4 周 | ⑧双档门（rich ≥+5pp ∧ sparse ≥0 ∧ golden ≥0）；⑨ P/R+崩溃注入 |
| M4 | **任务记忆+协调原语** | Handoff 协议+claim-once+tool-trace+五原语+**⑱内部任务集 v1 冻结交付** | 4-5 周 | ⑱内部层 ≥+15pp/token −30%（内部口径）；㉟四场景 |
| M5 | **安全面** | PII 双面防护+vault 根+keyring（crypto-shredding）+审计链+合规自证包+多根联邦+WAL/guard/crash+circles fail-open 修复 | 3-4 周 | ⑯三指标+shredding property+compliance_audit 全绿；crash ×1,000；泄漏矩阵+尾隔离 p95 劣化 ≤10%；缓冲窗口崩溃零丢失 |
| M6 | **git 联邦+开放格式+冷启动** | 门跑自动 commit+push/pull 合并驱动+eco-bundle+bootstrap | 2-3 周 | roundtrip 无损；双克隆同步；自举 bench |
| M7 | **认知增量层** | 技能蒸馏+schema 画像+instinct+课程+poignancy+attachment/取证+模型三件套+虚拟视图+**⑬⑫㊼语料 v1 冻结交付** | 4-5 周 | 各 evals 出数（内部口径标注）：⑭ 装配 p50 ≤50ms+provenance 100%；㊷ A/B ≥+15pp；㉛ 两件开放权重 lift 出数；⑫ hit@1 ≥0.95+20k 速率；㊻ 效用 ≥+10pp；㊶ 三语 ≥0.85+跨语 ≥0.75 |
| M8 | **半自动自进化+收口+发布** | evolve propose-only+㊹类型化/代码补丁+⑪SLO 契约+⑲review/CAS+㉜路由注册表+观测舱 v5+SLO 化+测试 ≥3,000 六轴+smoke 9 形态+zipapp+操作面精益 | 2-3 周 | 六轴报告如实（数量轴 ❌ 按降档协议照发；≥3,000；**实收随补钉批次增长、以发版窗 collect 实值为准——2026-11-27 评审窗 1,571/第六轮 +2 钉后 1,573，缺口近半——留账见 §4㉗ 实况留账 2026-11-27：六轴=声明面、硬闸=红线冻结，数量轴按降档协议测量值照发**）；㊹ selfimprove ≥70%+红线零违例；㊺ 同台表；9 形态 smoke+zipapp 冷启动 ≤5s 绿；⑪ SLO 违反必红；⑲ CAS 必拒+terminal 不可改；㉜ 路由三态断言；发版 |
| M9 | **技能健康对账**（2026-11-27 评审第二轮③回写——本行原缺席：M9 块系 v3.5.0 实施期在 M0-M8 之外整块扩权新增，未按本表「实际交付 vs 当次回写」裁剪机制登记，本次补行） | skill_health.py 机制层（skill_event/skill_health 两私有表：四类增量 ingest 幂等+ts 归一收口 / 滑动窗三因子效用分 / 基线中位两级回退 / stale 连续 2 窗判定 / 投影 diff 只写差异行+窗位 hid+过期回收）+ dream 注册位（register_skill_health，门④ 增量面，propose-only skill-stale 提案）+ 机制契约测试两套+test_dream 五作业钉子入 run_tests GROUPS（M9-G1-1/G1-2 已交付，2026-11-27 组修三轮（S_eff=72/88/90）+用户裁决「按验收口径从头再来」重做第 3 次实施收口——原「组修两轮」注记落后于 CHANGELOG 实录，2026-11-28 组修⑥就地补全）+ skill_refresh.py 技能翻新三叉（redistill 再蒸馏：stale×会话重聚类→v2 草案进 review inbox+旧版就地 retired+gate1 SUPERSEDE 行 / revise 修订：低支持档漂移形 diff 提案零状态变更 / retire 退役：连续 3 窗零采纳+poignancy 保护→evicted 档 os.replace 搬档零物理删除+gate4 archive 行 / revive 复活=**显式再武装口子落地面**）+tests/test_skill_refresh.py 29 钉入 run_tests GROUPS（skill-refresh 组；24 钉交付、M9-G2 组修批 +5：轮次守卫/活性自证/no-trigger 闸/锁内重载/own-conn 逐目标 commit/驳回恢复人工路径）+ evals/skill_refresh.py 两期漂移语料量化门（冻结语料 sha256 钉模块、构造 recipe 公开如实标注，五判据：漂移劣化 ≥20%/翻新回落 ±10% 且成功率不降/退役零误杀/幂等 diff 空/崩溃续跑——2026-11-28 实跑 passed=True 七旗全过；判据套件已注册入闸：run_tests GROUPS eval-skill-refresh 组 + tools/eval.py --suite skill-refresh 分发面，M9-G2 组修批评审必改⑥）（M9-G2-1/G2-2 已交付，2026-11-28；闭环三段流水线机制+证明口径详见 §4⑬「技能翻新闭环」小节）；**接线未落，显式留账**：生产采集点（检索命中/会话 trace/review 裁决→增量）、cli/serve 启动班触发与翻新班（skill_refresh.run）挂点、skill_event 剪枝、**bench 护栏靶（skill_health.recompute——生产接线批的前置，新靶须同步扩基线 JSON）**、误杀恢复 reject+supersedes→revive 自动回路（人工 revive() 路径已落+钉测）均归接线收口批（evals/skill_refresh 判据套件注册已由 M9-G2 组修批落地——原留账项移除）——两项硬前置（2026-11-27 评审第三轮④升格、不得再顺延）现状对账：①bench 靶与基线 JSON 同批扩未兑现，生产调用方不得上线（**仍绑定**）；②再武装口子已由 M9-G2-1 revive 实现（**已兑现**） | 1-2 周（已付） | tests/test_skill_health.py+test_skill_health_registry.py+test_dream.py+test_skill_refresh.py 四组成组绿（已入 GROUPS）+evals/skill_refresh 量化门五判据 passed=True（已入 eval-skill-refresh 组闸）；接线批验收=采集点端到端出账+消费面生产挂点（机制面已落：skill_refresh 三叉+revive 再武装+pending 提案避让）+bench 靶与基线同步扩+采集活性自证在验收行（retire 判据面 fail-closed 两级，M9-G2 组修批②） |

总计 ≈ **33-41 周**（单人业余）≈ 3 个月全职。每步交付不依赖后续步。

**裁剪机制**：§0 裁剪次序+每里程碑强制范围对账（实际交付 vs 本表，砍掉的维度当次
回写：§0 等级账+§9 判据表改「放弃/降档」态）+保底组合失败→蓝图标「部分交付」并改写
§0 头条。**数字未达降档协议**（r3 新增，终审成立）：A 级承诺值未达时，测量值照发
receipts+目标回写挑战值+差距分析入 CHANGELOG——测量与承诺分离，永不静默。
**C 级轴比照适用**（评审必改 2026-11-27 显式注记，此前协议原文只限 A 级——
数量轴 ❌ 与「六轴报告全绿」并存的矛盾即钻了这个空子）：C 级自证轴/判据轴的
承诺值未达时同款处置——测量值照发+目标回写+差距留账，报告如实打 ❌，
不许为凑「全绿」字样静默缩窄判据或摘轴。

### 5.1 实施组织与质量闸门（v3.5.0 拍板落地，2026-11-12）

- **组织**：大块（=本表里程碑 M0-M8 九块+M9 技能健康对账（2026-11-27 评审第二轮③回写补行——见上表 M9 行范围对账注记）；M2a 折进 M1 首组，执行序不变——R4 仍在
  海/网与检索重构之前）→ 小组（2-4 个/块）→ 工作项（2-5 个/组，**组内文件互斥可
  并行**；全切分=30 组 88 项——逐工作项验收口径（files[]/verify）为编排期执行输入，不落仓；仓库侧对账=组级验收行+CHANGELOG 逐条+receipts）；块间串行（组组全过
  才进下一大块），组内并行，跨组/跨块撞文件的依赖显式标注（如 M1 的 R4 前置组先行、
  cli.py 段错峰合入）。
- **工作项级**：实施者对自己代码跑最小验证（verify 命令绿）。
- **小组级闸门**（四件全过才算组过）：**最小验证全绿 + code review + 安全性检查 +
  变异性测试**；组组全过才进下一大块。**闸门实测点纪律（2026-11-15 补，61bef12
  账实核查后）**：全量（`python run_tests.py`）与 sa 契约实测必须在**提交点树**上
  成立——提交内容定稿后、commit 前，于等同提交点的树上实跑（或 commit 后在
  提交点临时 worktree 重放），绿才许在提交信息声明「全量/契约 过」；工作树绿
  ≠提交点绿（钉测/声明文本晚于实测进提交、实现漏在后续组，都是实测点与提交点
  错位）。实锤案例：61bef12（M1-G2）提交自带钉测 `test_cli_search_surfaces_
  search_account` 在其提交点树红（`TestHybridSearch` 10/11，KeyError: 'backend'；
  cli.py 直传 meta 的实现 2 小时后才随 d52630a 落地），retrieve.py:76/188 的
  「cmd_search 已直传 meta」在该时点为假声明——该提交「全量+契约 过」对提交点树
  不可能成立。同型复发实锤：2d22564（M1-G2 后半）提交自带 store.py 的
  candidate_consumed 归集（INSERT/SELECT）与钉测
  `TestCandidateConsumedCollection`，建表（ledger._SCHEMA）与 gates 接线
  （conn+fps 传参）却留在工作树——提交点临时 worktree 重放
  test_write_pipeline 5 红（3× no such table: candidate_consumed + 2 fail，
  2026-11-15 实测），工作树同测 5 绿；该提交信息「三审 S_eff=93+全量+契约 过」
  对提交点树不可能成立，且未按本纪律（提交点临时树重放一条命令可查）核查
  就登记。落地耦合教训一并记取：schema 建表（ledger）与消费/接线代码必须
  同批落地——若接线落而建表不落，mark_consumed(conn=…) 每次因缺表静默
  return 0（pending 永不排空、归集恒空且无错误浮现）；先落建表（惰性无害）、
  后落接线才可拆。本例的形态是消费侧代码与钉测先行、建表与接线留后续批——
  两视角分测（提交点临时树 + 工作树）一条命令即可查，实测点必须取提交点。
  **流程缺口（2026-11-15 评审登记）**：纪律对 eval 数据集 4 组
  （run_tests 的 eval-batch2 / eval-batch1-longmemeval / eval-batch1-halumem /
  eval-batch1-v2）结构性只能在**数据在场环境**执行——四组 --check 读
  `<repo>/data/evals/<名>/`（batch2 17M / halumem 134M / longmemeval 280M /
  longmemeval-v2 1.2G），整个 data/ 被 .gitignore 的 `/data/` 盖住（license
  红线：原始语料绝不入库），新克隆天然缺数据、exit 2 即红——克隆内做提交点
  树重放时这 4 组必假红（评审实锤：数据在场 4/4 绿）。闸门脚本化时须补
  「数据 checksum 清单随仓 + 按需下载取数」的通道；在那之前，提交点树重放
  的「全绿」声明对这 4 组只在数据在场环境成立，跨环境报告须注明数据在场性。
- **质量五条硬标准**贯穿全部工作项：性能极致（护栏 2×+北极星对表）、操作简单
  （CLI/文档面显式工作项，M8-G4）、逻辑闭环（每维证明口径可跑）、代码干净
  （core 纯 stdlib+extras 显式档）、GUI 精益求精（显式工作项，M8-G3）。
- **全局硬约束（任何工作项不得破坏）**：sa 兼容契约（`route`/`catalog`/`l1` 不带
  --role 输出逐字节一致，cli.py:254/430/599、retrieve.py:202；可跑命令
  `python tests/test_sa_contract.py`——v3.5.0 起由 M0-G3-3 纳入 run_tests 组与每块
  闸门，ROLE_PENDING 翻绿后含 role 套件）；四道门治理内核（gates.py 结构与语义
  回归绿）；`tools/bench.py` 既有口径与达标线（护栏 2×——bench.py:711-724 **既有
  12 项** TARGETS 名单与 note 逐字不变；**允许追加新 target**：追加项自带口径
  note，落地时同步写护栏基线并进同一护栏测试；M0-G3 基线测试钉死）。
- **verify 文件归属规则**：凡工作项 verify 指向的文件，必须出现在本项或更早项的
  files[]——新文件由本项创建并列入 files[]；既有文件列入 files[] 以纳入互斥检查。
- **每块完成判据**：组组闸门全过 ∧ bench 全量护栏绿 ∧ sa 契约回归绿
  （`python tests/test_sa_contract.py`）∧ 四门行为回归绿 ∧ 本表验收行勾稽。
- 打磨标准：反复打磨到能当**发布产品**的水平——每个工作项的验收口径就是发布验收
  口径，不存在「先过再打磨」的二档。

---

## 6. 风险与对策（r3 扩充）

1. **范围失控** → §0 三层承诺+裁剪次序+§5 强制对账+时间预算 33-41 周。
2. **可选依赖分裂** → extra 缺席=能力流关闭旗标+CI 档；达标判据按档分列；关键性能
   达标压在 extra 档——如实接受。
3. **基准口径互不可比** → 全集才可宣称+答题模型锚点+数据集版本双锚+消融阶梯归因
   +跨系统对表仅同协议（北极星表逐行注记）；BEAM-style 合成永不与真分对表。
4. **Windows 环境噪声** → 预热+中位+全距协议；POSIX CI 档。
5. **并行工作流冲突** → 本蓝图只落 docs/；工作树 24 条脏（§1.2 实测），实现开工前
   落定 src 基线。
6. **目标未达** → 未出 receipts 不宣称达成；**降档协议**（§5）使测量与承诺分离。
7. **vault 密钥丢失** → 独立 0600+recover 演练+丢失警告+vault 默认关。
8. **自进化/自补丁跑飞** → propose-only 默认+held-out 守卫+git 回滚+独立红线检查器。
9. **解释器性能包络** → 热点下沉 SQLite C 层+serve 常驻+剩余差距入分档声明。
10. **数据集可得性/license** → 两批审计+pinned 脚本+合成替身标注+**判不可得→北极星
    回写触发器**（r3 新增）。
11. **历史兑现率** → R4=独立还债里程碑（有具体设计物，r3 补；v3.5.0 切分折进 M1
    首组先行）；范围对账使挂账可见。
12. **自证同手残差**（r3 新增，终审成立：冻结只防改题不防出题人=设计人同手）→
    B 级边界声明（§0）+构造 recipe 公开+下界档约束+本工作流多轮独立批判充当外部
    审查+公开基准接入后升级 A。
13. **M0 跳票连锁**（r3 新增）→ M0 扩 4 周+语料下放对应里程碑+两批审计分轻重。
14. **小模型训练可行性**（v3.5.0 新增，㉛）→ rerank/decide 为判别小模型（非生成大
    模型）；数据=本仓日志蒸馏+冻结；训练失败降档=回退确定性特征重排+规则裁决
    （能力流关闭旗标留痕）；北极星主张不依赖模型档。
15. **holder 同台协议依赖可安装性**（v3.5.0 新增，㊺/①/㉕）→ 不可得时尝试记录+
    披露行入表，同台宣称不虚发；自证轴判据独立成立，不因同台落空而失去量化承诺。

---

## 7. 与 R9 设计的关系

R9 两块地基采纳升格；对用户拍板的 honoring（r2 起）：

| R9 拍板 | 蓝图处置 |
|---|---|
| 「R4 之前不动工」 | **照办**：R4=M1 首组（独立还债里程碑，2 周，r3 补具体设计物——v3.5.0 切分折进 M1-G1 先行，执行序不变），海/网排其后 |
| 「v1 只海不网」 | 原列待拍板项①——**已由 2026-11-12「全量三层开工」拍板覆盖生效：海+网同批做（M2）** |
| 海检索「先词面后向量」 | 原列待拍板项②——**已由同次拍板覆盖生效：海 v1 直上混合（向量 M1 已就绪）** |
| 海/网数据形态三原则 | 保留（零并行存储/账本派生/动作旁账） |

---

## 8. 明确不做（诚实边界）

- Parametric 参数记忆；KV-cache 张量本体管理（激活态记忆内核侧四件照做，见㉝）；
  全帧无差别录屏（触发门控截获已覆盖取证需求，精度/成本判据见㊳）；训练生成式大
  模型（判别小模型训练属 ㉛ 在做）；对外资质认证发证（依赖发证机构；⑯ 以控制矩阵
  +脚本审计自证轴覆盖可审计面并映射 GDPR/ISO 控制族）；**自制密码学**（⑯ r2 起）；
  静默模型下载；engine 级 RLS 冒充（引擎级隔离以 vault 加密根自证，见⑮）；默认路径
  上的 PPR 全图迭代；「业界第一」类修辞；写入面 PII 掩码（r3 起：掩码移注入面，
  写入面只拒收高危凭据）；陪伴式对话记忆。

---

## 9. 证明口径总表（47 维 → 可跑命令 + 等级）

| 维 | 等级 | 证明口径（命令/套件） | 达标判据 |
|---|---|---|---|
| ① | A | `python tools/eval.py --suite longmemeval-s,longmemeval-v2,halumem` | 金证据子集 hit@5 ≥0.98（消融阶梯归因+双方版本锚点+ai-memory 0.951 对表带星号）∧ 常驻 ≤200 ∧ ≥50k 条 ∧ FTS p50 <10ms；abstention accuracy 单列；未达→降档协议回写 |
| ② | A | bench `fts_ingest@279k`+`vec_backfill_rate`+`vec_query@50k_partitioned`+rebuild | FTS <500s（同口径）；backfill ≥30/s；向量 p50 <50ms@50k 分区档；重建逐位一致；core 旗标断言 |
| ③ | B | `evals/multihop` 双对照 | graph-deep vs dense ≥+7pp ∧ vs BM25-only ≥+10pp；时点断言；默认模式延迟不破 |
| ④ | B | `evals/decay-sweep` | 敏感性表+语料构造说明入库；判据序断言 |
| ⑤ | B | `evals/contradictions`（场景库 v1 先冻结+recipe 公开） | 审计模式零改写（机制断言）；自动模式精确率 ≥90%；全留痕 |
| ⑥ | C | `tests/test_isolation_matrix.py` | 泄漏矩阵=0（角色×圈×操作全组合必拒）+混合根（明文圈可读∧加密圈直读得密文）+capability 撤销即时生效+双 bank 并发不互扰+损坏 fail-closed |
| ⑦ | B | 全生命周期遍历+面归属 golden | 遍历绿；归属纯函数断言 |
| ⑧ | B | `evals/dream-delta` 双档 | rich ≥+5pp ∧ sparse ≥0 ∧ golden ≥0 ∧ 幂等；recipe 公开 |
| ⑨ | B | `evals/dedup`（语料 v1 冻结+recipe） | P/R 曲线；无半合并态；分档 F1 |
| ⑩ | B | explain golden+rebuild+缓冲崩溃对账 | 逐字段断言；diff 为空；零丢失 |
| ⑪ | B | SLO 注入+遍历 | sla-violated 必红 |
| ⑫ | C | `evals/multimodal`+`bench attachment_ingest@20k` | 六模态 roundtrip；hit@1 ≥0.95（公开 fixture 优先）；20k 速率发布；tool-trace×poignancy 联动 e2e；core 旗标 |
| ⑬ | B | `evals/skills`（语料 v1 冻结）+任务重放 | 蒸馏 P/R；token −30%/+10pp（内部口径，公开层接入前超越主张挂起） |
| ⑭ | C | `evals/persona`+provenance | 装配 p50 ≤50ms 同轴对表 supermemory；provenance 100%（字段→memory id→账本行）；正确性 ≥90%（冻结集）；diff 时间线 |
| ⑮ | C | `tests/test_leak_matrix.py`+`evals/tenancy` | 引擎级@零服务器（vault per-tenant 直读得密文）+泄漏矩阵=0+损毁拒启+尾隔离 p95 劣化 ≤10% |
| ⑯ | C | `evals/pii`+vault/shred 测试+`tools/compliance_audit.py` | 红队 recall ≥0.98+注入面误掩码 ≤5%+精确率同报；shredding（销钥密文不可解∧tombstone 在）；无 extra fail-closed；链必红；控制矩阵全绿签名报告 |
| ⑰ | B | `evals/crash` ×1,000 | 无撕裂态；guard 必拒；恢复演练 diff 为空；缓冲窗口零丢失 |
| ⑱ | B→A | `evals/task-continuation`（N≥50，判定脚本先提交） | 内部层 ≥+15pp/token −30%（内部口径）；公开层待 M0 二批审计 |
| ⑲ | B | 并发编辑+review e2e | CAS 必拒；terminal 不可改；延迟选项可配 |
| ⑳ | B | roundtrip+.af fixture+上一 MINOR 导入 | 无损；secrets null；向后一版导入器绿 |
| ㉑ | A | bench `write_pipeline_endtoend_{durable,buffered}@5k` | durable ≥1,000/s ∧ 缓冲 ≥5,000/s（两口径分列，≥5 轮中位+全距）；gate1 中位 <150ms；缓冲崩溃零丢失 |
| ㉒ | A* | bench 5k/50k/500k/1M × {cold,warm} | FTS p50 <10ms@50k；hybrid <30ms；向量档 <50ms；环境注记+双报 |
| ㉓ | A | bench scale @1M+曲线 | 亚线性（斜率 <1）；10M token 摄取；fixtures 审计；不可得→回写撤轴 |
| ㉔ | A | `evals/token-accounting` | **总注入账（常驻+按需合计）≤522.9 同协议对表**；常驻 ≤200 内部目标分列；faithfulness ≥95% |
| ㉕ | C | `tools/smoke_matrix.py`+zipapp 构建+冷启动 bench | 9 形态 CI 全绿（**CI 面未落，留账见 §4㉕ 2026-11-27**——按本地实跑读）；≤20 行示例×9 入库（承诺与证明同一物）；`eco.pyz` 单文件冷启动 ≤5s；与 ai-memory 40+ 口径差异同表注记 |
| ㉖ | B | 指标契约+故障看板 e2e | 契约断言；必红 |
| ㉗ | C | `run_tests.py` 四列+六轴报告 | ≥3,000（与 7,800 差距注记入 receipts；**实收随补钉批次增长、以发版窗 collect 实值为准——2026-11-27 评审窗 1,571/第六轮 +2 钉后 1,573；缺口与口径收窄留账见 §4㉗ 实况留账 2026-11-27——六轴=声明面、硬闸=红线冻结；fresh-clone 双平台与 CI 计时未落**）；红线清单（v1 冻结）必杀 100%；crash 全写路径 ×1,000；coverage ≥90%（⏳ 挂起：stdlib-only 门内无测量面是设计事实非欠账，待独立出数——run_tests 六轴③行同口径）；历史缺陷回归 100%；fresh-clone 双平台 ≤30min（门内为当前树墙钟代理口径，已带标） |
| ㉘ | B | recipe 测试+`evals/recipe-grid` | 网格表产出 |
| ㉙ | B | rebuild+time-travel | 逐位一致；昨日口径断言；vault 受限测试 |
| ㉚ | B | `evals/tier-accounting`+前缀测试 | 曲线入库；prefix 逐字节相等 |
| ㉛ | C | `evals/model-tiers`+pull 测试+训练 recipe | 三件套对照表；rerank ≤1MB 开放权重 nDCG@5 ≥+8%（held-out）；decide ≤5MB 精确率 ≥85%；权重+recipe+license 公开；pull 幂等/校验；降级旗标 |
| ㉜ | B | 路由契约测试 | 三态断言；成本落账 |
| ㉝ | C | 前缀稳定+复活测试+复用率 bench+activation 账 | 复活 byte-identity；前缀块复用率 ≥80%；进出可算；charter 提案 e2e |
| ㉞ | B | 双克隆同步+time-travel | 字段级合并断言；冲突入隔离 |
| ㉟ | B | 协调四场景测试套 | 互斥/送达/接管/回收 |
| ㊱ | B | 闭包 golden+重物化 e2e | 视图已变断言 |
| ㊲ | B | `evals/evolve` | +10% ∧ held-out 零回归；propose-only 默认；坏提案必滚；外部效度残差声明 |
| ㊳ | C | `evals/screenqa`+触发精度+`bench attachment_retention@20k`+V3 例外断言 | 问答 ≥75% ∧ hit@1 ≥0.95（冻结回放语料）；触发精度 ≥95%∧漏触发 ≤10%；20k 速率（bench attachment_retention@20k）；默认关；附件删/账本 tombstone 在；V3 例外断言 |
| ㊴ | B | `python tools/eval.py --suite all` | receipts 样张+两批审计表入库；判不可得→北极星回写触发器 |
| ㊵ | B | 自举 bench+pack roundtrip | sanity 断言 |
| ㊶ | C | `evals/multilingual`+unicode property | 三语 recall@5 各 ≥0.85；跨语 ≥0.75（术语桥）；roundtrip 10k/10k；jieba on/off 对照 |
| ㊷ | C | `evals/instinct`（A/B 分流） | 效用 ≥+15pp（vs holdout）；ECE<0.1（累积真账+校准曲线）；自动日落提案 e2e；截断显式标注 |
| ㊸ | B | spec+roundtrip+.af 导入 | 无损；导入绿；license 记录 |
| ㊹ | C | `evals/selfimprove`+补丁生命周期+红线防御 | 四级补丁生命周期全链（L1-L3 声明面 + L4 编辑任务走 ⑲ review 面——语料 L4 是编辑形态；L4 **代码补丁**的 worktree 隔离全量套判据接线显式留账，接线批落地前 ㊹ 判据不对「L4 代码补丁全链」背书）；≥70% 接受+红线零违例；对抗补丁必拒留账；自动回滚演示；propose-only 默认 |
| ㊺ | C | `evals/xafs`（公开 harness）+同台表 | ≥6× vs naive full-context ∧ 成功率非劣 ≤2pp；supermemory 同台实测行或披露行；harness 公开可复跑断言 |
| ㊻ | C | `evals/poignancy` A/B+赋值矩阵 | 关键损失事件召回 ≥+10pp ∧ faithfulness 不降；provenance 100%；dream 优先级 |
| ㊼ | B | `evals/curriculum`（盲区集 v1 冻结+recipe） | 闭合率 ≥50%；claim-once |

---

## 10. 现值 → 目标对照（诚实表，含方差）

| 轴 | 本机现值（2026-11-12 实测） | v3.5.0 目标 |
|---|---|---|
| 检索 | 纯词面线性扫描，无向量/图 | 三路混合+解释面（core=FTS+图；向量属 extra） |
| search e2e | 56.0ms @300 条（单跑） | FTS p50 <10ms @50k（≥5 轮中位+全距） |
| gate1 100 候选 | 316.6/333.9/363.6ms（三跑，全距 ~15%） | 中位 <150ms |
| 写入 | write_atomic 0.573-0.653ms/条（口径不含独立 fsync，与旧基线不可比——bench note 自注） | durable ≥1,000/s / 缓冲 ≥5,000/s（两口径分列） |
| 规模 | bench 口径 300 条 | 1M 条实测 |
| 注入成本 | 目录 600 字符 ≈400 token+L1 增量 | 总账 ≤522.9 对表；常驻面 ≤200 内部目标 |
| 测试 | 232 条（pytest collect） | ≥3,000+六轴联合判据（必杀/崩溃/覆盖/历史缺陷回归/方差/fresh-clone） |
| 基准分 | 无（从未跑过） | ①A 级协议三钉+挑战轴+receipts |
| 任务基线 | 无 | 内部套件 ≥+15pp（挂起条款标注） |
| 海/网/技能/PII/协调/多租户 | 不存在（store.py:635-654 圈 fail-open 为现存裂缝；R4 无设计物→r3 已补设计） | 全部落地；R4=独立还债里程碑（v3.5.0 切分折进 M1 首组先行） |

---

## 11. 批判回应记录

### 11.1 r2（三份批判：工程量/成色鉴定/桎梏换血——29 项处置已存档）

要点：接受分批承诺/口径纪律/永真门修复/双根模式/删自制密码学/PPR 分档/嵌入后台化/
R4 honoring/serve 常驻/方差协议；反驳并记档：不砍 47 行设计（ask 要求逐行覆盖），
⑭/㊻ 留主线（agent 语义重写），哈希链不因防不了国家队归零，工具层隔离非无用
（同级竞品皆如此+多 vault 档）。全表见 r2 存档（本文 git 历史）。

### 11.2 r3（终审批判：记账口径审计——10 项处置）

| # | 终审要点 | 判定 | 处置/反驳 |
|---|---|---|---|
| 1 | ㉔「2.6×，同为注入面口径」是拆账比较，违反自家 §6.3——522.9 是对方总账，我方总账含无上限的按需列 | 接受 | ㉔ 重写：**总注入账（常驻+按需合计，同冻结题集同协议）≤522.9 对表**；常驻 ≤200 降为内部结构目标；2.6× 撤回；等级 A（同账对表）。北极星表同步修 |
| 2 | ① 0.98 无机制因果+abstention 分母未定义（WebFetch 实证 abstention 是五能力之一）+holder 数据集版本不可审计+M1 全有全无无降档协议 | 接受 | ① 协议三钉：金证据子集分母+abstention accuracy 单列；双方数据集版本/sha 入 receipts（LongMemEval v1/v2 日期本会话 WebFetch 实证）；**消融阶梯**（FTS→+vec→+graph→full 逐档 delta）作机制归因；M1 验收改「机制落地+消融完整+FTS 追平 0.951+全栈测量发布」，0.98 未达触发**降档协议**（回写挑战值+差距分析） |
| 3 | §0「同轴超越 32」记账话术：真正同口径可对照仅 ~5-6 行；㉗ 数量让轴却记混合 | 接受 | §0 重写为证据等级 A6/B26/C15（A=同口径对表可判；B=同轴自建参照、强度弱于 A、升级路径写明；C=轴改写/让轴——**v3.5.0 已改：C=自证轴，见 §11.4**）；㉗ 改 C（数量轴明让——**v3.5.0 已改：数量 ≥3,000 正面承诺+六轴判据**）；B 级诚实边界声明入 §0 |
| 4 | ⑱⑬㊺ 自建自判按自家口径纪律永远支撑不了「同轴超越」，公开层又可砍 | 接受 | **超越主张挂起条款**：三维的超越宣称在公开层 receipts 出来前挂起（内部层=回归口径必达）；等级 B（升级路径：公开层→A）；r1 的跨口径倍数早已撤，r3 补挂起机制 |
| 5 | ③ +7pp 对自家弱基线与 HippoRAG 对强 SOTA 的 +7% 不可同日而语；⑧ duplicate-rich 语料构造成分即注水阀；冻结不防同手 | 接受 | ③ 改「机制增量证明」定位+双对照（vs dense ≥+7pp ∧ vs BM25-only ≥+10pp）；⑧ 双档门（rich 上界档+sparse 下界档 ≥0+golden）+recipe 公开；§0 B 级边界声明（同手残差无法单人消除，缓解=recipe 公开+下界档+多轮独立批判+公开基准升级路径） |
| 6 | ㉑ 缓冲写路径使 V1 静默降级：账本先行+md 异步 → V1 反转或静默丢 | 接受 | V1 重写为**双写真相+双向重放可逆**（账本 candidate 行含全文，ledger.py:50 实证——md 缺失从账本重放，零丢失有断言；v3.5.0 修正：实为 ledger.py:52）；缓冲窗口崩溃→重启对账→零丢失进 ⑩/⑰/㉑ 证明口径 |
| 7 | ㊳ 保留期清理与 V3 永不物理删除正面冲突，无 carve-out | 接受 | V3 增附件例外条款：记忆内容永不删；**附件二进制按保留策略清理（账本 tombstone 永留）**——隐私与红线以「内容 vs 载体」划界；㊳ 证明口径加 V3 例外断言 |
| 8 | ⑯ 写入面 PII 掩码永久毁任务记忆本体（路径/ID/token 恰是 ⑱ 最需要的），与主攻互斥 | 接受 | V7/⑯ 位置修订：**写入面只拒收高危凭据类**（进 quarantine 留账）；**掩码移注入面**（默认开）——FS 真相源与溯源链保真，⑱ 不受损；误掩码率改在注入面对 ID/path/token 密集语料计量 |
| 9 | M2a(R4) 全仓无设计物、范围不明、锁死海/网、5-6 周无依据 | 接受 | R4 独立成 M2a（2 周）+具体设计物入蓝图（统一 ledger_events 单表 schema+动作枚举 CHECK+eco migrate-ledger 一次性迁移+事件数守恒断言）；M2b 海/网 4-5 周 |
| 10 | M0 三周塞 6+ 份冻结语料必跳票；审计判不可得无回写触发器 | 接受 | M0 扩 4 周+数据集两批审计（一批承重/二批次要）+冻结语料族下放 M3/M4/M7+**判不可得→北极星表回写触发器**入 ㊴/㉓/§6.10 |

### 11.3 终审中站不住而反驳的（无整项；两处半反驳已记）

- 「㉗ 数量 2,000 也是堆砌」——数量目标保留但已声明为副产品（C 级让轴+必杀力主张轴
  ——**v3.5.0 已改：数量 ≥3,000 正面承诺+六轴判据，见 §11.4**），r2 处置不变。
- 「冻结语料同手残差使 B 级自证循环」——残差成立且已声明（§0 B 级边界）；但「循环」
  不等于「无效」：下界档约束（⑧ sparse 档）+BM25 强参照（③）+recipe 公开+多轮独立
  批判已把同手风险压到可披露、可升级（公开基准接入→A）的程度。单人项目里这是
  能做到的诚实上限，不是伪装的免疫。

### 11.4 v3.5.0 回炉（用户拍板 2026-11-12：五条处置）

| # | 拍板 | 处置 |
|---|---|---|
| 1 | 全量三层开工（M0-M8 全做），版本号定为 v3.5.0（否决跳代称谓方案） | 全文版本定位改 v3.5.0；「内核」称谓改 v3.5；文档改名《超越SOTA蓝图-v3.5.0-设计.md》且旧文件删除；r3 的「待拍板项①②」（海+网同批/海检索直上混合）由「全量三层开工」拍板覆盖生效 |
| 2 | 15 个 C 级维度逐轴硬打不让轴：撤「让渡/让轴/生态位差异」话术，重新设计成真实的显著超越；无 holder 的轴（如合规认证）定义轴并自证 | §0 硬打总则（五条）+C 级定义改「自证轴」；§4 十五维全重写（⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺——同口径对表/holder 同台/定义轴自证三路打法）；§9/§10 判据同步；§8 措辞清理 |
| 3 | 质量五条硬标准（性能极致/操作简单/逻辑闭环/代码干净/GUI 精益求精） | §5.1 质量闸门落地；GUI（M8-G3）与操作面（M8-G4）为显式工作项 |
| 4 | 实施组织：大块→小组→工作项；工作项级最小验证；小组级四件闸门（最小验证+code review+安全性+变异性测试）；组组全过才进下一大块 | §5.1 实施组织与质量闸门；TaskBreakdown（九大块 30 组 88 工作项）另行交付 |
| 5 | 全局硬约束：sa 兼容契约/四道门治理内核/bench.py 既有口径与达标线（护栏 2×） | §5.1 硬约束条（含代码锚点 cli.py:254/430/599、retrieve.py:202、bench.py:711-724）+M0-G3 护栏基线测试 |
