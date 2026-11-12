# 超越 SOTA 蓝图 v4.0 —— dsh-memory-ecology 重构级升级设计（r3 · 经四轮批判修订）

- 状态：**蓝图（设计稿，待拍板）**。本文独立成文，不含对旧文档的阅读依赖。
- 日期：2026-11-12（r3：按终审批判逐刀回应修订，回应记录 §11.2——接受的改设计，不接受的写明反驳）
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
两种根模式**」的单源记忆内核 v4：治理纪律全保留，检索/规模/安全/协调四面全部重写。

**47 维证据等级总账**（r3 重写——r2 的「同轴超越 32」被终审拆穿为记账话术：
其中能与 holder 数字同口径对表的只有 6 行；证据等级必须如实分层，每维在 §9 带「等级」列）：

| 等级 | 维数 | 定义 | 清单 |
|---|---|---|---|
| **A** | 6 | 同口径数字对表 holder 可判（含口径注记/星号） | ①②㉑㉒㉓㉔ |
| **B** | 26 | 同轴超越主张，参照系=冻结自建语料或自家消融——兑现以 receipts 为准，**证据强度弱于 A** | ③④⑤⑦⑧⑨⑩⑪⑬⑰⑱⑲⑳㉖㉘㉙㉚㉜㉞㉟㊱㊲㊴㊵㊸㊼ |
| **C** | 15 | 轴改写或让轴声明（显式放弃原轴或部分让渡，理由随行） | ⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺ |

**B 级的诚实边界**（r3 新增）：B 级的「超越」由机制差异断言支撑、在冻结自建参照上
测量——其中出题人与机制设计人同手的残差**无法在单人项目内消除**（r2 的「先冻结再
实现」只防改题不防同手——终审成立），缓解手段是：构造 recipe 公开 + 分类学引用外部
失败模式 + 下界档约束 + 本工作流的多轮独立批判充当外部审查。B 级主张在接入公开
基准 receipts 后可升级为 A 级（升级路径写进各维）。

**交付承诺分三层**（回应「单人全量=画饼」批判；机制见 §5）：

- **必达层**（保底组合）：M0 评测地基 + M2a R4 还债 + M1 混合检索 + ⑨事务合并 +
  ⑰防写坏 + ⑱任务记忆（内部回归层）——做完这一层，系统已从「词面 300 条」进入
  「可基准化的混合检索 + 任务记忆」量级；
- **延伸层**：M2b（海+网）、M3（睡眠引擎）、M5（安全面）、M6（联邦/开放格式）；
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
- **圈配置 fail-open 是现存隔离裂缝**：`store.py:604-605`「缺失/损坏 → 空配置
  （fail-open，不抛）」——修复项进 ⑥/⑮。
- **加密环境实测**：stdlib 安全模块仅 hashlib/hmac/secrets/ssl（无对称文件加密原语）；
  `cryptography` extra 本机已安装（Fernet 可用）——加密必须走 extra，禁止自制密码学。
- **账本含全文**（r3 关键事实，终审批判㉑×V1 的解法支点）：`ledger.py:50` candidate 表
  含 `text` 列（bench.py:597-598 种子亦按此形状）——账本先行不丢内容，md 可从账本
  重放（见 V1 r3 重写）。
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

**对用户既有拍板的 honoring**（r2 起）：R9「R4 之前不动工」照办（M2a 独立还债里程碑）；
「v1 只海不网」的变更与「海检索直上混合」列为待拍板项（§7），不单方面生效。

---

## 3. 目标架构

**单源记忆内核 v4：一个账本、三个派生索引、九面投影、双轨时间结构、两种根模式。**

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
  fs+git 与账本的**互为冗余双写**（candidate 表含全文，ledger.py:50）——md 缺失/滞后时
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
- V8 **隔离强度诚实分级**：工具层 ACL=约定级边界（可直读 FS 的进程可绕过）；
  引擎级隔离只有 vault 根（直读得密文）。不宣称对齐 honcho 的 Postgres RLS。

**北极星数字（r3 重构：口径注记随行；A 级行给对表协议，倍数宣称仅同协议）**：

| 轴 | 上限 holder（其口径注记） | v4 目标（我方协议） | 等级 |
|---|---|---|---|
| LongMemEval-S 全集 零 LLM hit@5 | 0.951（ai-memory，FTS；**holder 数据集版本与分母口径未公开——对表带星号**） | hit@5 在**金证据子集**计（abstention 题单列为 abstention accuracy 另报——本会话 WebFetch 实证 abstention 是五能力之一）；数据集版本/sha 双方入 receipts；**机制归因=消融阶梯**（FTS→+vec→+graph→full 逐档 delta 发布）；目标 0.98（全栈承诺值），**未达触发降档协议**（§5 M1） | A |
| LongMemEval-V2（agent 向，451 题/115M tok） | 上限表无 published holder | 全集跑分+receipts（挑战轴；M0 二批审计判可得后生效，不可得则回写撤轴） | A* |
| 常驻注入 tokens/query | 522.9 = **总注入账**（ai-memory FTS 路径，答题时单本账） | **总注入账（常驻+按需合计，同冻结题集同协议）≤522.9**（同账对表）；另设内部结构目标：常驻面 ≤200——**r3 撤回 2.6× 拆账宣称**（终审成立） | A |
| FTS ingest 278,946 条 | 1,031s（ai-memory，FTS 口径不含嵌入） | <500s（同口径；嵌入为后台填充另计） | A |
| 检索延迟 @50k | 22.8ms p50（agentmemory 纯 BM25，自注无预热非端到端；硬件口径未注明） | FTS p50 <10ms、hybrid p50 <30ms、向量档 <50ms（warm+cold 双报；硬件环境入 receipts；不做跨口径倍数宣称；**同硬件复测 agentmemory 口径列为可选对照**） | A* |
| 写入吞吐 | ~700/s（ai-memory，32 并发 durable） | durable（WAL 提交，单写者如实标注）≥1,000/s；缓冲（账本 WAL 提交+md 批 flush——**V1 重放保零丢失**）≥5,000/s；两数都发 | A |
| 实测入库规模 | 278,946 条 | ≥1,000,000 条 + 亚线性（斜率 <1） | A |
| 门① 100 候选 | 本机三跑 316.6–363.6ms | ≥5 轮中位 <150ms + 全距披露 | A* |
| 任务基线 | Trail-Code 66% vs 54%（SWE-bench Verified 官方评分器）；OpenViking tau2 +6.87pp | **内部回归层（必达）**：冻结 N≥50 确定性多步工具任务+脚本判定，冷/带记忆 A/B ≥+15pp、token −30%（内部口径标注）；**同轴超越主张挂起**（pending 公开层 receipts——终审成立：自建自判不支撑超越宣称，⑬㊺ 同此挂起条款） | B→A |
| 测试 | 232（本机现值） | ≥2,000 + 红线清单变异必杀 + 崩溃注入 + property + 覆盖率 ≥90%（数量轴明让：2,000 < holder 7,800） | C |

---

## 4. 逐维超越设计（47 行，r3 修订版）

> 格式：**上限** → **目标** → **机制** → **证明口径** → **等级** → **工作量**。
> 「上限表·㊓」指 ask 提供的 2026-11-12 上限表第 ㊓ 行；「上限表」本身未在本会话跨仓
> 亲验（ask 材料），引用其 caveat 时视为给定材料。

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
- **目标（等级 C——撤「打破互斥」）**：工具层（core）=bank 圈域三级 ACL+capability
  token+显式 grant，强度声明=约定级（V8）；引擎层（vault opt-in）=直读得密文；
  store.py:604-605 fail-open 洞修复（隔离字段 fail-closed+damage 标记+health 红灯）。
- **机制**：circles.json 扩 ACL；全路径走 ACL 视图；grant 是 ledger 事件可撤销。
- **证明口径**：tests/test_isolation_matrix.py：API 面全矩阵必拒+vault 直读对手得密文
  +circles 损坏注入 fail-closed；两 bank 并发写互不干扰。
- **等级**：C。**工作量**：M。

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
- **机制**：SLO 进 eco.toml+gate_status 扩 sla-violated 档。
- **证明口径**：全链遍历+SLO 违反注入必红+各段 p50/p95 落 receipts。
- **等级**：B。**工作量**：M。

### ⑫ 跨模态记忆

- **上限**：四模态 API（SimpleMem Omni F1=0.613）｜文件类型（EverOS）｜截图规模
  （MIRIX）｜工具产物一等（hindsight+MemOS）。（上限表·⑫）
- **目标（等级 C——attachment/tool-trace 同轴，规模轴让渡声明）**：attachment 一等
  （sha256 内容寻址）+tool-trace 原生 kind+PDF/图（OCR/caption 属 eco[vision]；core 档
  旗标）+音视频 optional；MIRIX 规模轴显式让渡（㊳）；caption 检索 hit@1 ≥0.9
  （自建小型摄取集+recipe 公开——同手残差按 B 级边界声明）。
- **机制**：eco attach+attachment 表；caption 进 FTS5/向量；tool-trace=门① 新 kind。
- **证明口径**：evals/multimodal roundtrip（hit@1 ≥0.9）+哈希校验+tool-trace e2e
  +core 旗标断言。
- **等级**：C。**工作量**：M。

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

### ⑭ 用户画像与个性化建模

- **上限**：supermemory profile API（~50ms）｜mem0 schema 驱动｜honcho per-peer；
  caveat：画像多面向「人」非 agent 自身。（上限表·⑭）
- **目标（等级 C——agent 语义重写）**：agent 工作区画像：多用户/多项目 per-peer
  （QQ bot 多 peer 为真实用例）；schema 驱动→字段级 provenance+confidence+矛盾旗标
  +diff 时间线；装配 ≤100ms（内部目标，不宣称超越 supermemory ~50ms 轴）。
- **机制**：门③ schema 填槽（llm 可选规则兜底）；USER.md FS 真相+profile.json 派生。
- **证明口径**：evals/persona（PersonaMem 切片，次要参照）；provenance 断言；diff
  时间线测试；装配延迟 bench。
- **等级**：C。**工作量**：M。

### ⑮ 多租户 / 多用户隔离

- **上限**：Postgres RLS 三角色+启动校验器（honcho，引擎级）｜ai-memory 认证面｜
  OpenViking ACL。（上限表·⑮）
- **目标（等级 C——r2 撤「对齐 honcho」）**：多根联邦（root registry+per-root ACL+
  fail-closed 启动校验器）+视图层行级隔离（工具/视图层约定级）；引擎级=vault 根；
  circles.json fail-open 洞修复（⑥）；Postgres RLS 平移列为可选路线不作承诺。
- **机制**：root registry+owner；视图按 owner 过滤；启动校验四项。
- **证明口径**：泄漏矩阵（API 面+vault 直读对手+损毁配置拒启）；校验器拒绝测试。
- **等级**：C。**工作量**：M。

### ⑯ 隐私与合规（加密/PII/审计）

- **上限**：at-rest 加密+privacy 模块（OpenViking）｜45 regex PII opt-in（hindsight）｜
  全路径脱敏（agentmemory）；caveat：全部系统无合规认证。（上限表·⑯）
- **目标（等级 C）**：
  1. **PII 双面防护（r3 位置修订——终审成立：写入面掩码会永久毁掉任务记忆本体）**：
     **写入面=高危凭据拒收**（私钥/长期 token/密码类命中→拒收进 quarantine 留账）；
     **注入面=掩码默认开**（catalog/render/load 组装时掩码——FS 真相源与溯源链保真，
     路径/ID/错误 token 原样入库，⑱ 不受损）；完全关闭需显式配置留账。指标三面：
     红队集 recall（枚举完备性测试，不作安全宣称）+**注入面误掩码率 ≤5%**（对
     ID/path/token 密集语料计量）+精确率报告。
  2. **vault 根（opt-in，cryptography extra 唯一档）**：Fernet 落盘+密钥文件独立 0600
     +recover 演练+丢失警告；stdlib 降级档删除（自制密码学禁忌）。
  3. **哈希链审计账（core）**：主张收窄为防损坏/篡改造证（不防持钥恶意者，rebase
     如实注记）；价值参照：H1 隐匿两个月史。
- **机制**：注入面网关挂 catalog/render/load 组装（V7）；写入面拒收挂 deposit 与
  pack integrate；vault 在 write_atomic 之下透明；审计链=ledger.log chain 列。
- **证明口径**：evals/pii：红队 recall+注入面误掩码 ≤5%（ID/path/token 密集语料，
  recipe 公开）+精确率三指标同报；vault roundtrip+错误密钥拒读+无 extra fail-closed；
  链验证必红+rebase 注记。
- **等级**：C。**工作量**：L。

### ⑰ 数据安全与防写坏

- **上限**：幂等收件箱+死信+退避（agentmemory）｜Dolt schema guard（beads）｜
  fail-closed（engram/OpenViking）。（上限表·⑰）
- **目标（等级 B）**：WAL 日志+幂等键（168h）+schema version guard+proclock 泛化
  EXACT/TREE 路径锁+多文件操作单事务化+eco backup/restore 演练。
- **机制**：幂等键进 deposit 契约；WAL=先日志后执行；proclock.py 204 行扩作用域。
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
- **机制**：review 表+CLI+GUI；乐观并发=revision 字段 CAS。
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
- **目标（等级 C——轴改写：宿主计数→集成成本）**：宿主接入 ≤20 行（承诺与证明同一
  物：示例文件入库）+4 种一等形态（dsh 插件/MCP server/CLI/GUI+技能卡）+0 pip core；
  CI 烟测 ≥6 宿主形态。
- **机制**：MCP 薄壳（stdio JSON-RPC）；技能卡=charter+工具说明产物，内部仍调 CLI。
- **证明口径**：tools/smoke_matrix.py 五形态全绿；≤20 行示例入库。
- **等级**：C。**工作量**：M。

### ㉖ 可观测性与成本治理

- **上限**：Prometheus 栈（hindsight）｜token 下钻（ai-memory）｜12 标签页活流
  （agentmemory）｜sufficiency 门禁（powercontext）。（上限表·㉖）
- **目标（等级 B）**：观测舱 v5：18 视图+SLO 面板+token 总账/常驻/按需三层下钻（㉔）
  +审计链视图+sufficiency 门禁+Prometheus 端点（可选）。
- **机制**：指标全部出自账本既有表（C2）+sufficiency 表；GUI 只读。
- **证明口径**：指标契约测试；故障注入看板必红 e2e；端点格式校验。
- **等级**：B。**工作量**：M。

### ㉗ 工程成熟度

- **上限**：≈7,800 Rust 测试+in-repo eval（ai-memory）｜2,516 Go 测试+release-gates
  （beads）｜⭐68,843（mem0）。（上限表·㉗）
- **目标（等级 C——数量轴明让：2,000 < 7,800；主张轴=必杀力，r3 等级改判如实）**：
  数量 ≥2,000（8.6× 自身现值）+红线断言 100% 变异必杀+崩溃注入全写路径+property+
  覆盖率 ≥90%；红线清单 v1 先于变异实现冻结（自证残差如实声明）。
- **机制**：run_tests.py 四列报告；清单与算子集公开。
- **证明口径**：四列报告；coverage ≥90%；变异报告（清单内必杀率 100%）。
- **等级**：C。**工作量**：L。

### ㉘ 检索可配置性

- **上限**：qmd 四后端+RRF+位置融合+HyDE｜graphiti recipes｜mem0 过滤代数｜hindsight
  预算。（上限表·㉘）
- **目标（等级 B）**：声明式配方（YAML）+mem0 级过滤代数+per-recipe 解释面+配方与
  evals 联动（每配方自带数字）；PPR 属 graph-deep 配方专属。
- **机制**：recipe 解析器→引擎参数面；默认配方由㊲提案产出。
- **证明口径**：recipe 测试矩阵；evals/recipe-grid 网格出表。
- **等级**：B。**工作量**：M。

### ㉙ 记忆即文件系统

- **上限**：viking://（OpenViking）｜git wiki（ai-memory）｜markdown 导出（EverOS）。
  （上限表·㉙）
- **目标（等级 B）**：FS 真相源+eco ls/tree/read/grep 虚拟视图+git 时间旅行（门跑自动
  commit、checkout 任意历史、圈=分支可选）+双向重放重建证明；vault 下 git 受限声明。
- **机制**：门 maintain 收尾自动 commit（账本含 git ref）；虚拟视图映射 memories/ 树。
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
- **目标（等级 C——轴改写：「零模型也到位、有模型更省」分层）**：embed=eco models
  pull 显式拉取（~100-150MB 级 384 维+manifest+license，不做 558MB 静默下载）；
  rerank=确定性特征重排（零模型先行）；decide=规则蒸馏 ≤5MB 分类器（optional，与
  0.8B 不同物不做同级宣称）；训练大模型不做。
- **机制**：模型管理器（pull/校验/锁定；缺依赖=能力流关闭留痕）；三档可插拔流。
- **证明口径**：evals/model-tiers 三档对照表；pull 幂等/校验；降级旗标 CI 档。
- **等级**：C。**工作量**：L。

### ㉜ 库内管线模型路由与决策模型

- **上限**：LLMRuntime/PromptRoutes+Jev（graphiti）。（上限表·㉜）
- **目标（等级 B）**：任务级路由注册表：每子任务独立 route+预算+降级链（LLM→规则→
  拒绝留账）；核心零 LLM（V5）。
- **机制**：llm_routes 配置段；注入模式泛化。
- **证明口径**：路由契约测试（三态断言）；账本按子任务计成本。
- **等级**：B。**工作量**：S。

### ㉝ KV-cache 激活记忆层

- **上限**：KVCacheMemory 唯一（MemOS）。（上限表·㉝）
- **目标（等级 C）**：激活层形式化（activation_log 记账+V4 前缀稳定性）；KV 本体不做
  （属宿主推理层，明确边界）。
- **机制**：pre-step 通道泛化为 activation 通道；进出全记账。
- **证明口径**：前缀字节稳定+activation_log 聚合+变更才注入断言。
- **等级**：C。**工作量**：M。

### ㉞ 版本化分布式记忆存储（Dolt 类）

- **上限**：Dolt cell-level/branch/push-pull/schema guard（beads 唯一）。（上限表·㉞）
- **目标（等级 B）**：git 即 Dolt：记忆根=git 仓（门跑自动 commit）、per-detail 文件
  历史=cell 级近似、push/pull 走普通 git remote、frontmatter 字段级三路合并驱动；
  vault 根走密文快照受限声明。
- **机制**：合并驱动=frontmatter 解析器+字段级三路合并（时间戳取新）；冲突入 quarantine。
- **证明口径**：双克隆同步（冲突→字段级合并断言+冲突入隔离）；time-travel 测试。
- **等级**：B。**工作量**：M。

### ㉟ 多 agent 协调原语

- **上限**：54 tools 五原语（agentmemory）｜原子 claim+federation（beads）。（上限表·㉟）
- **目标（等级 B）**：五原语共享一个账本+一把锁：lease(TTL)/signal(回执)/checkpoint/
  watcher(mtime 签名)/action+claim-once handoff；工具面 ≤15（同力面小 3.6×）。
- **机制**：全落 ledger 表+proclock 泛化；watcher=mtime 签名。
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
  +多样性约束；应用=config 写回+git commit。
- **证明口径**：evals/evolve：recall@5 ≥+10% ∧ held-out 零回归；坏提案必回滚；
  propose-only 默认断言；全过程账本行。
- **等级**：B（升级路径：公开题集→A）。**工作量**：M。

### ㊳ 屏幕活动/视觉记忆

- **上限**：持续截获 20,000 截图/序列+ScreenshotVQA +35%（MIRIX 唯一）。（上限表·㊳）
- **目标（等级 C——轴改写：「持续录屏」→「按需取证」）**：工具失败现场自动截图
  （opt-in 默认关）+OCR 入检索（eco[vision]）+保留期上限（默认 7 天）；**V3 例外条款
  （r3）**：附件二进制按保留策略清理（账本 tombstone 永留），记忆内容红线不受影响。
- **机制**：宿主 hook→attachment 通道→OCR→caption 入索引；保留期走 review 门。
- **证明口径**：截图 e2e roundtrip；保留期清理测试（附件删/账本 tombstone 在——V3
  例外断言）；opt-in 默认关断言。
- **等级**：C。**工作量**：S。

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
- **目标（等级 C）**：原文零翻译保留（FS 真相源机制性保证——结构性事实非特性宣传）
  +jieba 可选（eco[nlp]；2-gram 降级保留）+zh/en/ja 评测切片固定入库。
- **机制**：分词器进 retrieve.terms 可插拔位；FTS5 tokenizer 随语言。
- **证明口径**：evals/multilingual 三语分档；jieba on/off 对照。
- **等级**：C。**工作量**：S。

### ㊷ 习惯置信度学习（instincts）

- **上限**：continuous-learning-v2（ECC 唯一）。（上限表·㊷）
- **目标（等级 C——校准主张收窄：合成日志验自家规则是循环，终审成立）**：instinct 表
  +adopt 信号学习+SessionStart 按置信度×相关度排序注入（预算内）+/instinct 全套；
  ECE<0.1 仅作内部一致性检查，真实 adopt 账积累后重测（v4.x 后续项）。
- **机制**：adopt 信号=inject_event 与后续 tool 事件关联窗口；更新规则显式可配。
- **证明口径**：evals/instinct（内部一致性口径标注）ECE<0.1；注入排序+预算截断显式
  标注测试。
- **等级**：C。**工作量**：M。

### ㊸ agent 状态开放格式（.af 类）

- **上限**：.af 单文件序列化+secrets 置 null（letta agent-file 唯一）。（上限表·㊸）
- **目标（等级 B）**：eco-bundle 开放格式候选（memory+graph+ledger+charter+skills 单
  bundle，secrets 置 null）+.af 导入器；schema 演进同⑳（semver+上一 MINOR 导入器）。
- **机制**：与⑳共基建；格式 spec 独立成文。
- **证明口径**：spec+roundtrip 无损+.af fixture 导入（license 记录进 M0 审计表）。
- **等级**：B。**工作量**：M（与⑳共基建后边际成本低）。

### ㊹ 自改进 harness（mods 类）

- **上限**：mods 可重写自身 harness（letta-code 唯一）。（上限表·㊹）
- **目标（等级 C——有意收窄+propose-only 降级）**：有界自改进：类型化补丁（config
  权重/同义词表/charter 条文/检索配方）默认 propose-only（人审 apply），补丁范围不含
  代码（显式让轴声明）；红线不可补丁（独立红线检查器）。
- **机制**：补丁=结构化提案→review（延迟选项）→guard→apply（git commit）；红线
  检查器 apply 前硬拒。
- **证明口径**：补丁生命周期测试；propose-only 默认断言；红线防御测试（试图关掉
  unlink 禁令必失败留账）。
- **等级**：C。**工作量**：M。

### ㊺ 上下文文件系统与 xAFS token 效率

- **上限**：SMFS xAFS：Claude 3.0×、Codex 1.75×（supermemory 自报，其自家 harness）。
  （上限表·㊺）
- **目标（等级 C——轴改写+超越主张挂起条款同⑱）**：任务导向虚拟视图（/by-topic
  /timeline /skills 按需物化）+内部回归目标 ≥6× vs naive full-context（我方公开
  harness 口径声明，supermemory 3.0× 在其不公开 harness 不可对表）；跨口径倍数宣称
  撤回。
- **机制**：虚拟视图=物化视图家族新成员；视图选择挂㉚预算路由。
- **证明口径**：evals/xafs：N 任务 with/without tokens+成功率（harness 公开，口径
  声明入库）。
- **等级**：C。**工作量**：M。

### ㊻ 记忆节点情绪显著性（poignancy）

- **上限**：poignancy 字段参与检索打分（generative_agents 谱系唯一）。（上限表·㊻）
- **目标（等级 C——agent 语义重写）**：任务显著性：poignancy=任务损失/错误严重度
  信号（工具失败代价、返工量、里程碑中断、用户强调），进④第三因子+dream 优先级；
  规则赋值+可选 LLM。
- **机制**：frontmatter 字段+门④ 第三因子+dream 队列优先。
- **证明口径**：赋值矩阵单元测试；半衰期延长断言；dream 优先级测试。
- **等级**：C。**工作量**：S。

### ㊼ 自动课程（探索驱动任务生成）

- **上限**：Voyager curriculum 3.3×（谱系源头，Minecraft）；caveat：课程生成质量无
  现代复现。（上限表·㊼）
- **目标（等级 B）**：覆盖缺口驱动的课程：盲区探测器（零命中查询聚类/悬而未决问题
  账/过期断言清单）→课程任务生成（⑱ 通道）→回访断言闭合；盲区集 v1 先冻结
  （构造 recipe 公开——同手残差按 B 级边界声明）。
- **机制**：盲区表由睡眠引擎维护；课程任务=候选任务行 claim-once。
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
| M1 | **检索引擎 v5 + serve** | FTS5+图局部 hop+RRF+per-hit 解释+预算路由+两通道注入+eco serve 常驻；**消融阶梯**（FTS→+vec→+graph→full 逐档 delta） | 5-6 周 | ①钉 1-3 全落地（分母/版本锚点/消融阶梯完整出数）∧ FTS 基线追平 0.951（同口径工程预期）∧ 全栈测量值发布；**0.98 未达→降档协议**（回写挑战值+差距分析，非全有全无）；前缀稳定+bench 双报 |
| M2b | **知识网+记忆海** | rel 双时态五边+trace+blast radius；sea+唤醒计账（R9 拍板变更两处待拍板，§7） | 4-5 周 | ③双对照（vs dense ≥+7pp ∧ vs BM25-only ≥+10pp）；㊱ e2e；海断言 |
| M3 | **睡眠引擎+去重** | dream 五作业+幂等/lease/续跑+四段去重+事务合并+**⑤场景库 v1/⑨语料 v1 冻结交付** | 3-4 周 | ⑧双档门（rich ≥+5pp ∧ sparse ≥0 ∧ golden ≥0）；⑨ P/R+崩溃注入 |
| M4 | **任务记忆+协调原语** | Handoff 协议+claim-once+tool-trace+五原语+**⑱内部任务集 v1 冻结交付** | 4-5 周 | ⑱内部层 ≥+15pp/token −30%（内部口径）；㉟四场景 |
| M5 | **安全面** | PII 双面防护+vault 根+审计链+多根联邦+WAL/guard/crash+circles fail-open 修复 | 3-4 周 | ⑯三指标；crash ×1,000；泄漏矩阵两腿；缓冲窗口崩溃零丢失 |
| M6 | **git 联邦+开放格式+冷启动** | 门跑自动 commit+push/pull 合并驱动+eco-bundle+bootstrap | 2-3 周 | roundtrip 无损；双克隆同步；自举 bench |
| M7 | **认知增量层** | 技能蒸馏+schema 画像+instinct+课程+poignancy+**⑬⑫㊼语料 v1 冻结交付** | 4-5 周 | 各 evals 出数（内部口径标注） |
| M8 | **半自动自进化+收口+发布** | evolve propose-only+观测舱 v5+SLO 化+测试 ≥2,000+smoke matrix | 2-3 周 | 四列报告全绿；五形态 smoke 绿；发版 |

总计 ≈ **33-41 周**（单人业余）≈ 3 个月全职。每步交付不依赖后续步。

**裁剪机制**：§0 裁剪次序+每里程碑强制范围对账（实际交付 vs 本表，砍掉的维度当次
回写：§0 等级账+§9 判据表改「放弃/降档」态）+保底组合失败→蓝图标「部分交付」并改写
§0 头条。**数字未达降档协议**（r3 新增，终审成立）：A 级承诺值未达时，测量值照发
receipts+目标回写挑战值+差距分析入 CHANGELOG——测量与承诺分离，永不静默。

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
11. **历史兑现率** → R4=M2a 独立还债里程碑（有具体设计物，r3 补）；范围对账使挂账
    可见。
12. **自证同手残差**（r3 新增，终审成立：冻结只防改题不防出题人=设计人同手）→
    B 级边界声明（§0）+构造 recipe 公开+下界档约束+本工作流多轮独立批判充当外部
    审查+公开基准接入后升级 A。
13. **M0 跳票连锁**（r3 新增）→ M0 扩 4 周+语料下放对应里程碑+两批审计分轻重。

---

## 7. 与 R9 设计的关系

R9 两块地基采纳升格；对用户拍板的 honoring（r2 起）：

| R9 拍板 | 蓝图处置 |
|---|---|
| 「R4 之前不动工」 | **照办**：R4=M2a 独立还债里程碑（2 周，r3 补具体设计物），海/网排其后 |
| 「v1 只海不网」 | 变更列为待拍板项①（不单方面生效） |
| 海检索「先词面后向量」 | 变更列为待拍板项②（海 v1 直上混合，向量 M1 已就绪） |
| 海/网数据形态三原则 | 保留（零并行存储/账本派生/动作旁账） |

---

## 8. 明确不做（诚实边界）

- Parametric 参数记忆；KV-cache 本体管理；持续录屏（做按需取证）；训练自有大模型；
  合规认证（做可审计证据面）；**自制密码学**（⑯ r2 起）；静默模型下载；engine 级 RLS
  冒充；默认路径上的 PPR 全图迭代；「业界第一」类修辞；写入面 PII 掩码（r3 起：掩码
  移注入面，写入面只拒收高危凭据）；陪伴式对话记忆。

---

## 9. 证明口径总表（47 维 → 可跑命令 + 等级）

| 维 | 等级 | 证明口径（命令/套件） | 达标判据 |
|---|---|---|---|
| ① | A | `python tools/eval.py --suite longmemeval-s,longmemeval-v2,halumem` | 金证据子集 hit@5 ≥0.98（消融阶梯归因+双方版本锚点+ai-memory 0.951 对表带星号）∧ 常驻 ≤200 ∧ ≥50k 条 ∧ FTS p50 <10ms；abstention accuracy 单列；未达→降档协议回写 |
| ② | A | bench `fts_ingest@279k`+`vec_backfill_rate`+`vec_query@50k_partitioned`+rebuild | FTS <500s（同口径）；backfill ≥30/s；向量 p50 <50ms@50k 分区档；重建逐位一致；core 旗标断言 |
| ③ | B | `evals/multihop` 双对照 | graph-deep vs dense ≥+7pp ∧ vs BM25-only ≥+10pp；时点断言；默认模式延迟不破 |
| ④ | B | `evals/decay-sweep` | 敏感性表+语料构造说明入库；判据序断言 |
| ⑤ | B | `evals/contradictions`（场景库 v1 先冻结+recipe 公开） | 审计模式零改写（机制断言）；自动模式精确率 ≥90%；全留痕 |
| ⑥ | C | `tests/test_isolation_matrix.py` | API 面全拒+vault 直读得密文+circles 损坏 fail-closed |
| ⑦ | B | 全生命周期遍历+面归属 golden | 遍历绿；归属纯函数断言 |
| ⑧ | B | `evals/dream-delta` 双档 | rich ≥+5pp ∧ sparse ≥0 ∧ golden ≥0 ∧ 幂等；recipe 公开 |
| ⑨ | B | `evals/dedup`（语料 v1 冻结+recipe） | P/R 曲线；无半合并态；分档 F1 |
| ⑩ | B | explain golden+rebuild+缓冲崩溃对账 | 逐字段断言；diff 为空；零丢失 |
| ⑪ | B | SLO 注入+遍历 | sla-violated 必红 |
| ⑫ | C | `evals/multimodal` roundtrip | caption hit@1 ≥0.9；哈希校验；core 旗标 |
| ⑬ | B | `evals/skills`（语料 v1 冻结）+任务重放 | 蒸馏 P/R；token −30%/+10pp（内部口径，公开层接入前超越主张挂起） |
| ⑭ | C | `evals/persona`+provenance | 字段可回溯；装配 ≤100ms（内部目标） |
| ⑮ | C | 泄漏矩阵+校验器 | API 面零泄漏+vault 直读密文+拒启 |
| ⑯ | C | `evals/pii`+vault roundtrip+链测试 | 红队 recall（完备性测试）+注入面误掩码 ≤5%+精确率同报；无 extra fail-closed；篡改必红 |
| ⑰ | B | `evals/crash` ×1,000 | 无撕裂态；guard 必拒；恢复演练 diff 为空；缓冲窗口零丢失 |
| ⑱ | B→A | `evals/task-continuation`（N≥50，判定脚本先提交） | 内部层 ≥+15pp/token −30%（内部口径）；公开层待 M0 二批审计 |
| ⑲ | B | 并发编辑+review e2e | CAS 必拒；terminal 不可改；延迟选项可配 |
| ⑳ | B | roundtrip+.af fixture+上一 MINOR 导入 | 无损；secrets null；向后一版导入器绿 |
| ㉑ | A | bench `write_pipeline_endtoend_{durable,buffered}@5k` | durable ≥1,000/s ∧ 缓冲 ≥5,000/s（两口径分列，≥5 轮中位+全距）；gate1 中位 <150ms；缓冲崩溃零丢失 |
| ㉒ | A* | bench 5k/50k/500k/1M × {cold,warm} | FTS p50 <10ms@50k；hybrid <30ms；向量档 <50ms；环境注记+双报 |
| ㉓ | A | bench scale @1M+曲线 | 亚线性（斜率 <1）；10M token 摄取；fixtures 审计；不可得→回写撤轴 |
| ㉔ | A | `evals/token-accounting` | **总注入账（常驻+按需合计）≤522.9 同协议对表**；常驻 ≤200 内部目标分列；faithfulness ≥95% |
| ㉕ | C | `tools/smoke_matrix.py`+≤20 行示例入库 | 五形态全绿；示例与承诺同一物 |
| ㉖ | B | 指标契约+故障看板 e2e | 契约断言；必红 |
| ㉗ | C | `run_tests.py` 四列报告 | ≥2,000 条（数量轴明让 <7,800）；覆盖率 ≥90%；红线清单（v1 冻结）必杀 100%；crash 全写路径 |
| ㉘ | B | recipe 测试+`evals/recipe-grid` | 网格表产出 |
| ㉙ | B | rebuild+time-travel | 逐位一致；昨日口径断言；vault 受限测试 |
| ㉚ | B | `evals/tier-accounting`+前缀测试 | 曲线入库；prefix 逐字节相等 |
| ㉛ | C | `evals/model-tiers`+models pull 测试 | 三档对照表；显式拉取幂等/校验；降级旗标 |
| ㉜ | B | 路由契约测试 | 三态断言；成本落账 |
| ㉝ | C | 前缀稳定+activation 账 | 字节相等；进出可算 |
| ㉞ | B | 双克隆同步+time-travel | 字段级合并断言；冲突入隔离 |
| ㉟ | B | 协调四场景测试套 | 互斥/送达/接管/回收 |
| ㊱ | B | 闭包 golden+重物化 e2e | 视图已变断言 |
| ㊲ | B | `evals/evolve` | +10% ∧ held-out 零回归；propose-only 默认；坏提案必滚；外部效度残差声明 |
| ㊳ | C | 截图 e2e+保留期+V3 例外断言 | roundtrip；默认关；附件删/账本 tombstone 在 |
| ㊴ | B | `python tools/eval.py --suite all` | receipts 样张+两批审计表入库；判不可得→北极星回写触发器 |
| ㊵ | B | 自举 bench+pack roundtrip | sanity 断言 |
| ㊶ | C | `evals/multilingual` | 三语分档输出；jieba on/off |
| ㊷ | C | `evals/instinct` | ECE<0.1（内部一致性口径）；排序断言 |
| ㊸ | B | spec+roundtrip+.af 导入 | 无损；导入绿；license 记录 |
| ㊹ | C | 补丁生命周期+红线防御 | propose-only 默认；必滚；红线必守 |
| ㊺ | C | `evals/xafs` | 内部回归目标 ≥6× vs naive full-context（口径声明）；跨口径倍数宣称撤回 |
| ㊻ | C | 赋值矩阵+衰减/dream 联动 | 半衰期延长断言；agent 语义 |
| ㊼ | B | `evals/curriculum`（盲区集 v1 冻结+recipe） | 闭合率 ≥50%；claim-once |

---

## 10. 现值 → 目标对照（诚实表，含方差）

| 轴 | 本机现值（2026-11-12 实测） | v4 目标 |
|---|---|---|
| 检索 | 纯词面线性扫描，无向量/图 | 三路混合+解释面（core=FTS+图；向量属 extra） |
| search e2e | 56.0ms @300 条（单跑） | FTS p50 <10ms @50k（≥5 轮中位+全距） |
| gate1 100 候选 | 316.6/333.9/363.6ms（三跑，全距 ~15%） | 中位 <150ms |
| 写入 | write_atomic 0.573-0.653ms/条（口径不含独立 fsync，与旧基线不可比——bench note 自注） | durable ≥1,000/s / 缓冲 ≥5,000/s（两口径分列） |
| 规模 | bench 口径 300 条 | 1M 条实测 |
| 注入成本 | 目录 600 字符 ≈400 token+L1 增量 | 总账 ≤522.9 对表；常驻面 ≤200 内部目标 |
| 测试 | 232 条（pytest collect） | ≥2,000+必杀力四列（数量轴明让） |
| 基准分 | 无（从未跑过） | ①A 级协议三钉+挑战轴+receipts |
| 任务基线 | 无 | 内部套件 ≥+15pp（挂起条款标注） |
| 海/网/技能/PII/协调/多租户 | 不存在（store.py:605 圈 fail-open 为现存裂缝；R4 无设计物→r3 已补 M2a 设计） | 全部落地；R4=M2a 独立还债 |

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
| 3 | §0「同轴超越 32」记账话术：真正同口径可对照仅 ~5-6 行；㉗ 数量让轴却记混合 | 接受 | §0 重写为证据等级 A6/B26/C15（A=同口径对表可判；B=同轴自建参照、强度弱于 A、升级路径写明；C=轴改写/让轴）；㉗ 改 C（数量轴明让）；B 级诚实边界声明入 §0 |
| 4 | ⑱⑬㊺ 自建自判按自家口径纪律永远支撑不了「同轴超越」，公开层又可砍 | 接受 | **超越主张挂起条款**：三维的超越宣称在公开层 receipts 出来前挂起（内部层=回归口径必达）；等级 B（升级路径：公开层→A）；r1 的跨口径倍数早已撤，r3 补挂起机制 |
| 5 | ③ +7pp 对自家弱基线与 HippoRAG 对强 SOTA 的 +7% 不可同日而语；⑧ duplicate-rich 语料构造成分即注水阀；冻结不防同手 | 接受 | ③ 改「机制增量证明」定位+双对照（vs dense ≥+7pp ∧ vs BM25-only ≥+10pp）；⑧ 双档门（rich 上界档+sparse 下界档 ≥0+golden）+recipe 公开；§0 B 级边界声明（同手残差无法单人消除，缓解=recipe 公开+下界档+多轮独立批判+公开基准升级路径） |
| 6 | ㉑ 缓冲写路径使 V1 静默降级：账本先行+md 异步 → V1 反转或静默丢 | 接受 | V1 重写为**双写真相+双向重放可逆**（账本 candidate 行含全文，ledger.py:50 实证——md 缺失从账本重放，零丢失有断言）；缓冲窗口崩溃→重启对账→零丢失进 ⑩/⑰/㉑ 证明口径 |
| 7 | ㊳ 保留期清理与 V3 永不物理删除正面冲突，无 carve-out | 接受 | V3 增附件例外条款：记忆内容永不删；**附件二进制按保留策略清理（账本 tombstone 永留）**——隐私与红线以「内容 vs 载体」划界；㊳ 证明口径加 V3 例外断言 |
| 8 | ⑯ 写入面 PII 掩码永久毁任务记忆本体（路径/ID/token 恰是 ⑱ 最需要的），与主攻互斥 | 接受 | V7/⑯ 位置修订：**写入面只拒收高危凭据类**（进 quarantine 留账）；**掩码移注入面**（默认开）——FS 真相源与溯源链保真，⑱ 不受损；误掩码率改在注入面对 ID/path/token 密集语料计量 |
| 9 | M2a(R4) 全仓无设计物、范围不明、锁死海/网、5-6 周无依据 | 接受 | R4 独立成 M2a（2 周）+具体设计物入蓝图（统一 ledger_events 单表 schema+动作枚举 CHECK+eco migrate-ledger 一次性迁移+事件数守恒断言）；M2b 海/网 4-5 周 |
| 10 | M0 三周塞 6+ 份冻结语料必跳票；审计判不可得无回写触发器 | 接受 | M0 扩 4 周+数据集两批审计（一批承重/二批次要）+冻结语料族下放 M3/M4/M7+**判不可得→北极星表回写触发器**入 ㊴/㉓/§6.10 |

### 11.3 终审中站不住而反驳的（无整项；两处半反驳已记）

- 「㉗ 数量 2,000 也是堆砌」——数量目标保留但已声明为副产品（C 级让轴+必杀力主张轴），
  r2 处置不变。
- 「冻结语料同手残差使 B 级自证循环」——残差成立且已声明（§0 B 级边界）；但「循环」
  不等于「无效」：下界档约束（⑧ sparse 档）+BM25 强参照（③）+recipe 公开+多轮独立
  批判已把同手风险压到可披露、可升级（公开基准接入→A）的程度。单人项目里这是
  能做到的诚实上限，不是伪装的免疫。
