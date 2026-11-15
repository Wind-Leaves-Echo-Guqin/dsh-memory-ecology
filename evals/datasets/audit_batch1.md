# 数据集获取审计 · 一批（承重）——LongMemEval-S（含 V2 判可得）/ HaluMem / ⑱ 任务集源

> 工作项：M0-G2-1（蓝图 §5 M0「数据集两批审计」第一批）。挂账两处：
> **上限表 ①（钉 2 · 版本锚点：数据集版本/sha 双方入 receipts）** 与
> **㊴（数据集获取两批审计 + pinned 脚本 + 审计判不可得 → 北极星表回写触发器）**。
> 取证日期：2026-11-12，本会话一手 WebFetch 实证（HF API `tree/main` 的 LFS sha256
> oid、HF 页面 license tag、GitHub README news 行），逐项标注来源。pinned sha 不止
> 纸面取证——已由配套脚本实测下载并逐字节比对通过（§7 复验记录）。
> 配套脚本（pinned 清单的**执行抄本**）：`fetch_longmemeval.py` / `fetch_halumem.py`。

## 0. 审计结论一览

| # | 语料 | 上游 | license | 版本锚点（实测） | 可得性判定 | pinned 脚本 | 实测体积 |
|---|---|---|---|---|---|---|---|
| 1 | LongMemEval-S | GitHub `xiaowu0162/LongMemEval` + HF `xiaowu0162/longmemeval-cleaned`（官方清洗版） | MIT（GitHub README + 两 HF 仓 tag `license:mit` 一致） | v1 2024-10-14（arXiv 2410.10813）；cleaned 2025-09（HF lastModified 2025-09-19） | **可得**（官方 HF 在架） | `fetch_longmemeval.py` | 279.2 MiB（S+oracle） |
| 2 | LongMemEval-V2（挑战轴） | HF `xiaowu0162/longmemeval-v2`（官方） | Apache-2.0 | 发布 2026-05（arXiv 2605.12493，GitHub news 2026/05） | **可得**（判可得，见 §2；medium 文本轴子集已钉定） | `evals/longmemeval_v2.py`（PINS/PIN_SIZES + --check §2↔抄本双向断言，2026-11-14 回写） | 7.12 GB 全量不取；已钉子集 1.20 GB（§2） |
| 3 | HaluMem | GitHub `MemTensor/HaluMem` + HF `IAAR-Shanghai/HaluMem`（官方） | CC-BY-NC-ND-4.0（GitHub README SPDX + HF tag 一致；**NC/ND 红线见 §6**） | arXiv 2511.03506（2025-11）；EMNLP 2026 Main 录用；HF lastModified 2025-11-06 | **可得**（官方 HF 在架） | `fetch_halumem.py` | 133.6 MiB（Medium+Long） |
| 4 | ⑱ 任务集源 | **自建冻结集**（本仓 `evals/task-continuation`，后续批次按 freeze_protocol 落地） | 随本仓库（无第三方依赖） | 蓝图 ⑱：N≥50 确定性多步工具任务+判定脚本先提交，sha256 入 receipts | **自证可得**（不依赖外部源） | 不适用（pinned=任务集+判定脚本自身 sha256） | <1 MiB |

**一批判定：三项全部可得/自建，无「判不可得」条目 → 北极星表回写触发器本批不触发**（§7）。

## 1. LongMemEval-S（① 主张轴：零 LLM 金证据子集 hit@5 ≥0.98）

上游版本史（GitHub README news 行实测）：v1 基准 2024/10 发布（arXiv 2410.10813，
ICLR 2025）→ 2025/09 官方清洗（「further cleaned up the history sessions to prevent
interference on answer correctness」）→ 2026/05 宣布 V2（§2）。

**本批钉 cleaned 源**（HF `xiaowu0162/longmemeval-cleaned`，lastModified
2025-09-19）：上游 README 的数据下载指令已指向清洗版文件；v1 原始仓
（`xiaowu0162/longmemeval`，HF lastModified 2025-09-19）保留不钉。钉定清单
（sha256 = HF LFS oid，`tree/main` API 实证；**判定源在本表，脚本 `PINNED` 常量是
执行抄本——换源先改本表再改脚本，两边逐字一致；该一致由各 pinned 脚本 --check
的审计表↔PINNED 逐行机器断言钉死（2026-11-13 收口），单方改一侧必红**）：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `longmemeval_s_cleaned.json` | 277,383,467 | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` | S 档语料（500 题 haystack，① 主张轴） |
| `longmemeval_oracle.json` | 15,388,478 | `821a2034d219ab45846873dd14c14f12cfe7776e73527a483f9dac095d38620c` | 金证据子集口径对照（钉 1 分母协议） |

交叉取证：oracle 文件在 v1 仓与 cleaned 仓 **sha256 逐字节相同**（同
`821a2034…`）——清洗只动了 S/M 的 haystack，金证据题面未变，钉哪边等价。
500 题/五能力（information extraction、multi-session reasoning、knowledge updates、
temporal reasoning、abstention）与蓝图 §5 行 235 的口径一致。

## 2. LongMemEval-V2（挑战轴 · 判可得）

HF `xiaowu0162/longmemeval-v2`（官方）实测：**Apache-2.0**；451 题人工精标（与蓝图
§5 行 236「451 题」一致）；1,870 条 agent 轨迹（WebArena/ServiceNow 风格环境）；
五能力（static state recall、dynamic state tracking、workflow knowledge、
environment gotchas、premise awareness）；发布 2026-05-12（arXiv 2605.12493）。
在架文件：`questions.jsonl`、`trajectories.jsonl`（1.12 GiB）、`haystacks/`、
`question_screenshots/`、`trajectory_screenshots/`、**自带 `checksums.sha256`**——
总 7.12 GB。

**判定：可得**（文件在架 + 官方发布 + 自带校验和文件）。蓝图行 236 写「M0 二批审计
判可得后生效」，本工作项把 V2 判定提前到一批落账：挑战轴**生效**；7.12 GB 全量
不入一批 pinned（预算理由 §5），取数批与 receipts 挂 M1 挑战轴预算另立。

**钉定清单（2026-11-14 回写，评审必改「暂无」销账）**：medium 文本轴子集已取数
落盘并钉定（questions + trajectories + medium haystack ≈1.20 GB；screenshots 不取）。
**2026-11-15 复盘更正**：small 档 haystack 实测已随同会话落盘（822,632 B，sha256
`9b5301de…b46593` 与随包 checksums.sha256 逐字相符），但**不入钉定清单**——本表与
PINS 钉定面仍 3 行，全仓无代码引用，按未钉定余量记账（§5）；原「不取」记录与盘面
不符，以本更正为准。判定源在本表，`evals/longmemeval_v2.py::PINS`/
`PIN_SIZES` 是执行抄本（sha256 单源=上游 checksums.sha256 现场复算）——两边逐字
一致由 `python -m evals.longmemeval_v2 --check`（或脚本直跑
`python evals/longmemeval_v2.py --check`，模块已补 REPO 入 sys.path——两入口
均实测可跑）的 §2↔抄本**双向**断言钉死
（本模块是 V2 pin 唯一执行抄本，正反两向都红），单方改一侧必红：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `questions.jsonl` | 286,186 | `0a3ae5ebea938c24d7800e1e0b0828e08ae1646f939a53853b2b8cdc08e292b7` | 451 题（medium 档主档） |
| `trajectories.jsonl` | 1,195,604,539 | `363cec9a8e87aa8d9101ce4e600aadbf7031d674056ebe4f969e8424abc5f3c6` | 1,870 条 agent 轨迹（记忆单元=trajectory state） |
| `haystacks_lme_v2_medium.json` | 4,054,244 | `4756d5126347f0d18f045bb6c47b08cb3b23e9db24386cc48a9b2879e7969b59` | medium 档 haystack（500 轨迹/题） |

**与蓝图钉 2 的差异（如实修正）**：蓝图 §① 钉 2 记「v2 2025-03-04」，本次实测
V2 官方发布为 **2026-05**（arXiv 2605.12493；GitHub README news 2026/05）——钉 2
的 v1 日期 2024-10-14 与 arXiv 2410.10813 投稿日相符，v2 日期按实测修正；蓝图文档
本身不在本工作项可动范围（只动三文件），修订随收口 commit 另行。

## 3. HaluMem（① 挑战轴 ≥82）

上游 GitHub `MemTensor/HaluMem`（论文「HaluMem: Evaluating Hallucinations in
Memory Systems of Agents」，arXiv 2511.03506，EMNLP 2026 Main）+ HF 数据集
`IAAR-Shanghai/HaluMem`（lastModified 2025-11-06）。license **CC-BY-NC-ND-4.0**
（repo README SPDX 与 HF tag 双侧一致）。官方规模表（GitHub README）：

| 档 | #Users | #Dialogues | #Memory Points | #QA Pairs | 上下文 |
|---|---|---|---|---|---|
| Halu-Medium | 20 | 30,073 | 14,948 | 3,467 | ~160k tokens/user |
| Halu-Long | 20 | 53,516 | 14,948 | 3,467 | ~1M tokens/user |

钉定清单（同 §1 纪律：判定源在本表，脚本为执行抄本）：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `HaluMem-Medium.jsonl` | 33,511,525 | `486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7` | Medium 档（≥82 挑战轴主档） |
| `HaluMem-Long.jsonl` | 106,535,674 | `dfdbed570b402b7b8c17e0d7808fc6f3ae7a53b6144f18feb16bbdd3f55cb0c9` | Long 档（~1M tokens/user） |

## 4. ⑱ 任务集源（内部回归层）

蓝图 ⑱（行 527-545）：公开层对照（τ²-bench/SWE-bench 类官方评分器）归**二批**
（§5 M0 二批明列 τ²）；一批审计的「任务集源」指**内部回归层**的冻结任务集——
自建冻结 N≥50 确定性多步工具任务 + 脚本判定（判定先于实现提交），pinned =
任务集 + 判定脚本 sha256 入 receipts。判定：**自证可得**（零外部依赖，无第三方
license 约束），落 `evals/task-continuation`（后续批次按 `evals/freeze_protocol.md`
冻结纪律 + `evals/recipe_spec.md` R1-R6 构造要求执行），预算 <1 MiB。

## 5. 存储预算总账

- **本批取数**（已实测落盘 `<repo>/data/evals/`）：longmemeval 279.2 MiB
  （S 264.5 + oracle 14.7）+ halumem 133.6 MiB（Medium 32.0 + Long 101.6）
  **≈ 412.8 MiB < 512 MiB（一批预算帽）✓**。
- **V2 文本轴子集回写（2026-11-14）**：questions/trajectories/medium haystack
  共 1,199,944,969 B ≈1.20 GB 已落盘并钉定（§2）——按 §2 原账走 **M1 挑战轴预算
  另立**，**不计入**上条一批 412.8 MiB 的一批预算帽；盘面另有未钉定余量
  `haystacks_lme_v2_small.json` 822,632 B ≈0.8 MiB（同会话落盘、不进钉定清单，
  见 §2 复盘更正），V2 目录实计 ≈1.20 GB + 0.8 MiB，仍在 M1 挑战轴预算账内。
- **落盘纪律**：原始数据只进 `/data/`（.gitignore 已盖）——实测 `git status`
  干净、原始数据不入库；receipts 只带 dataset sha256 + 版本（钉 2），不带数据本体。
- **不取挂账**：`longmemeval_m_cleaned.json` 2.55 GiB（S 档口径用不到；除非改口径
  先改本表）；LongMemEval-V2 其余文件（screenshots 等；small 档 haystack 已随取
  落盘但未钉定，见 §2 复盘更正，不再列「未取」）——全量 7.12 GB 中已取文本轴
  子集 ≈1.20 GB（上条），剩余部分仍挂账，再取需单项预算审批（建议「全库评测
  语料 ≤8 GiB」帽下的最大单项）。

## 6. license 红线

- **HaluMem NC/ND**：研究评测用途可用；**不得再分发修改副本**——数据不入库
  （/data/ ignore）、不派生重发，receipts 只发 sha256+指标+口径；对外宣称引用
  arXiv 2511.03506。商业化场景启用前需单独过 license 评审。
- **LongMemEval MIT / V2 Apache-2.0**：可再分发，但本仓口径仍为「sha 锚点+现场
  下载、原始数据不入库」，两套件同纪律，不因 license 宽松开例外。
- **⑱ 自建**：随本仓库；判定脚本先于实现提交（蓝图 ⑱ 纪律），sha 入 receipts。

## 7. 回写触发器与复验记录

- **跑分边界**：本工作项交付止于「sha 锚点 + pinned 脚本 + 本审计表入库」，本表
  不含任何分数主张；三套件跑分执行（`python tools/eval.py --suite
  longmemeval-s,longmemeval-v2,halumem`，蓝图 ① 行）归 **M1-G4-2** 出数。
- **回写触发器**：一批三项判定均为可得/自建——`evals/receipts/writeback_queue.jsonl`
  本批**无新增**（该文件是「判不可得 → 北极星表回写」的留痕通道，只在出不可得项时
  追加并随收口 commit 入库；2026-11-13 复验：现存唯一条目 `locomo-v2` 来自二批）。
- **复验命令**（--check 离线不联网；缺失 exit 2、损坏 exit 1、全一致 exit 0）：

```
python evals/datasets/fetch_longmemeval.py --check   # exit 0：2/2 sha256 一致 + 审计表↔PINNED 逐行断言过（2026-11-12 实测；2026-11-13/2026-11-15 复验）
python evals/datasets/fetch_halumem.py --check       # exit 0：2/2 sha256 一致 + 审计表↔PINNED 逐行断言过（2026-11-12 实测；2026-11-13/2026-11-15 复验）
python -m evals.longmemeval_v2 --check               # exit 0：3/3 sha256 一致 + §2↔PINS 双向断言过（2026-11-14 实测；2026-11-15 复验；脚本直跑亦可，模块已补 REPO 入 sys.path）
```

- **2026-11-15 复验**（本会话，盘面侧）：上三条 --check 重跑全 exit 0；`git
  status` 对 evals/datasets/ 干净（审计表已入库）——此断言**以收口 commit 为
  准**：复验当下审计表本身还是未提交改动（` M evals/datasets/audit_batch1.md`），
  收口 commit 落库后该断言才重新为真；收口前的读者按字面核对会得到与记录矛盾
  的盘面，以 commit 后的盘面为准；`/data/` ignore 实测在
  .gitignore:17。盘面盘点发现 V2 目录含未钉定 `haystacks_lme_v2_small.json`
  （822,632 B，sha256 实算与随包 checksums.sha256 逐字相符）——§2/§5 已按盘面
  如实更正，钉定面不变；`writeback_queue.jsonl` 现存仍唯一条目 `locomo-v2`
  （二批），本批无新增，与上条判定一致。

- **2026-11-13 源侧复验**（hf-mirror API 独立重证，非缓存）：四个 pinned 文件的
  size/sha256 与镜像侧 LFS oid 逐一相符；license 双侧再证（longmemeval-cleaned
  `mit`、HaluMem `cc-by-nc-nd-4.0`、v2 `apache-2.0`）；§1 的 oracle v1/cleaned
  逐字节同物再证（v1 仓 `longmemeval_oracle` 同 oid `821a2034…`）；§2 判可得再证
  （v2 `questions.jsonl` 实测 451 行、官方 DATA_CARD 记 1,870 条轨迹、tag 带
  `arxiv:2605.12493`）。

- 下载命令（huggingface.co 在本取证环境不可达，镜像实测可用；sha256 为源侧 LFS
  oid，镜像不改变逐字节内容——下载后 --check 复核即证）：

```
python evals/datasets/fetch_longmemeval.py --mirror https://hf-mirror.com   # exit 0
python evals/datasets/fetch_halumem.py --mirror https://hf-mirror.com       # exit 0
```
