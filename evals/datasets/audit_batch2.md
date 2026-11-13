# 数据集获取审计 · 二批（次要参照/fixture）——LoCoMo-v2 / PersonaMem / τ² / BEAM fixtures / .af fixture / 公开 caption fixture（⑫）

> 工作项：M0-G2-2（蓝图 §5 M0「数据集两批审计」第二批，同 G2-1 口径逐项审计）。
> 挂账四处：**上限表 ㊴（两批审计 + pinned 脚本 + 审计判不可得 → 北极星表回写触发器）**、
> **㉓（BEAM 官方 fixtures 可得则用官方，判不可得→本行回写撤轴）**，以及
> **⑭⑳㊸ 的 fixture 依赖**（PersonaMem 切片 / .af 导入 fixture ×2）。取证日期
> 2026-11-12，本会话一手实证：GitHub API contents + raw 现场下载逐字节 sha256、
> HF API 经镜像（huggingface.co 直连在本环境超时——同一批注记，镜像不改变逐字节
> 内容）、COCO S3 HEAD。配套脚本（pinned 清单的**执行抄本**）：`fetch_batch2.py`。
> 一批审计表：`audit_batch1.md`（口径同源，不复述）。

## 0. 审计结论一览

| # | 语料/fixture | 上游 | license | 版本锚点（实测） | 可得性判定 | pinned 脚本 | 实测体积 |
|---|---|---|---|---|---|---|---|
| 1 | LoCoMo（v1，① 次要参照） | GitHub `snap-research/locomo` | CC BY-NC 4.0（LICENSE.txt 现场实证） | ACL 2024（Maharana et al.；repo README 自述）；`data/locomo10.json`（10 会话） | **可得**（官方在架；图未发布，仅 BLIP caption——对 ⑫ 是上游侧缺模态注记） | `fetch_batch2.py` | 2.7 MiB |
| 2 | LoCoMo-v2（官方再校准版，① 引用） | **官方无**：`snap-research/locomo` releases/tags 空、README 无 v2（2026-11-12 实证）；唯一可得为社区仓 `BrianV1981/locomo-v2`（CC BY-NC 4.0 沿袭，9 stars，非官方口径） | 上游 CC BY-NC 4.0 | 社区版 1,860 题/5 变体（自述） | **判不可得**（官方再校准版不存在；社区版非同协议源，不得当 holder 对表）——合成替身标注 + **回写触发器触发**（§7） | 不设 pin（理由 §1） | 不取 |
| 3 | PersonaMem（①⑭ 次要参照） | GitHub `bowen-upenn/PersonaMem` + HF `bowen-upenn/PersonaMem`（官方） | MIT（GitHub license 标 + HF tag `license:mit` 一致） | COLM 2025（arXiv 2504.14225）；32k/128k/1M 三档 | **可得**（HF 在架；直连超时、镜像实测可用——同批注记） | `fetch_batch2.py`（32k 最小切片） | 6.6 MiB（32k 一对） |
| 4 | τ²-bench（⑱ 公开层对照源） | GitHub `sierra-research/tau2-bench` | MIT（LICENSE 现场实证） | commit 锚定 `c06b07dd7c4d…`（2026-11-12 HEAD）；domains：airline/retail/telecom/banking_knowledge/mock/intake | **可得**（官方在架，GitHub 直连 200） | `fetch_batch2.py`（airline tasks+db） | 6.9 MiB |
| 5 | BEAM fixtures（㉓ fixture 依赖） | GitHub `mohammadtavakoli78/BEAM`（in-repo `chats/`）+ HF `Mohammadta/BEAM`、`Mohammadta/BEAM-10M`（官方） | code MIT / **data CC BY-SA 4.0**（HF tag `license:cc-by-sa-4.0`；README 分列） | ICLR 2026 论文官方仓；100 会话（20×128K/35×500K/35×1M/10×10M），10M 档 2,000 探测题 | **可得**（官方 fixtures 在架：in-repo 10M 档 + HF parquet，HEAD 200 实测）→ **㉓ 不撤轴**（§4） | `fetch_batch2.py`（仅 topics.json 锚点；10M 语料另批，§5） | 0.1 MiB（本批） |
| 6 | .af fixture（⑳㊸ fixture 依赖） | GitHub `letta-ai/agent-file`（官方格式仓） | Apache-2.0（LICENSE 现场实证） | `agents/@letta-ai/loop/loop.af`（89,367 B，sha256 现场实测） | **可得**（官方样例在架；⑳/㊸ 的「.af fixture 导入」依赖满足，license 记录按 ㊸ 落本表） | `fetch_batch2.py` | 0.1 MiB |
| 7 | 公开 caption fixture（⑫ 质量轴） | COCO Captions（`images.cocodataset.org` S3） | annotations CC BY 4.0（**官网 ToU 页 JS 渲染未能直验正文**，广泛引用口径，标 caveat 待 receipts 锚定）；images 走 Flickr ToU | annotations_trainval2017.zip（Last-Modified 2018-07-10；ETag `f4bbac642086de4f52a3fdda2de5fa2c`） | **可得**（S3 HEAD 200 + Content-Length 实测；不入本批 pinned——1.02 GB 超本批预算，取数归 ⑫ 语料批，§5） | 暂无（取数另批） | 1.02 GB（不取） |

**二批判定：6/7 可得，1 项判不可得（LoCoMo-v2 官方再校准版）→ 北极星表回写触发器
本批触发一次**（§7）。⑭（PersonaMem 切片）、⑳/㊸（.af fixture）的 fixture 依赖
**全部满足**；㉓ 的 BEAM fixtures **可得，不撤轴**；⑫ 的「公开 fixture 优先」**成立**
（COCO Captions 可得，无需自建合成集）。

## 1. LoCoMo（v1 可得 / v2 官方判不可得）

v1 官方仓 `snap-research/locomo`（README 自述 ACL 2024 论文数据与代码）实测：
数据在 `data/locomo10.json`（10 会话，含 QA/event summarization/多模态对话生成
标注；**图未发布**，只发 web URL+BLIP caption+检索 query——⑫ 用它做视觉轴 fixture
时缺原图，只剩 caption 文本轴可用，属上游侧缺模态注记）。钉定清单（sha256 现场
下载逐字节实测）：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `locomo10.json` | 2,805,274 | `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` | ① 次要参照（receipts 对照表，蓝图行 275：LoCoMo-v2/PersonaMem 只进对照表） |

**版本锚点交叉验证（GitHub 源四件全过）**：每个 GitHub 源 pin 的内容都按
`sha1("blob <len>\\0" + bytes)` 反推 git blob sha1，与 contents API 返回的仓库侧
blob sha1 逐字一致（locomo10.json=`d95b8724…`、loop.af=`97d509e5…`、
tau2 tasks=`ea4ff5e3…`、tau2 db=`c6a1e817…`、beam topics=`bf478aa4…`）——取证链
不依赖单次传输；HF 源两件用落盘二次下载哈希互证（同值）。注：取证过程中管道直传
哈希曾出现过一次不一致值（弃用），一律以落盘文件哈希+git blob 交叉验证为准。

**LoCoMo-v2（再校准版）判不可得，证据三行**：
- 官方仓 releases 页空（"There aren't any releases here"）、tags 无、README 无 v2/
  再校准字样（2026-11-12 WebFetch 实证）；
- 唯一可得是社区仓 `BrianV1981/locomo-v2`（自述 community-corrected，1,860 题/
  5 变体，含 99 幻觉修复+82 死链修复；9 stars，维护者个人，LICENSE.txt 实为上游
  同款 CC BY-NC 4.0）——**非官方口径**，按蓝图 §6.3「跨系统对表仅同协议」不得当
  holder 同协议源，上限表·① caveat「有 locomo-v2 再校准版」按实测只能是此仓；
- **处置**：不设 pin（非官方口径不进 receipts）；v2 口径评测如需进行，用
  `locomo10.json` 官方冻结切片标「LoCoMo-style 合成/非官方再校准」，永不与真分
  对表（同 §6.3 的 BEAM-style 纪律）；北极星表·① 次要参照行的 v2 引用回写（§7）。

## 2. PersonaMem（①⑭ 次要参照：⑭ 证明口径点名「PersonaMem 切片为次要参照」）

官方仓 `bowen-upenn/PersonaMem`（COLM 2025，arXiv 2504.14225「Know Me, Respond
to Me」）+ HF 数据集 `bowen-upenn/PersonaMem`。license **MIT**（GitHub license 标
与 HF tag `license:mit` 双侧一致——比一批 HaluMem 的 NC/ND 宽，但本仓纪律不变：
sha 锚点+现场下载、原始数据不入库）。三档上下文：32k/128k/1M tokens（1M 档
`shared_contexts_1M.jsonl` 160.9 MB 实测）。HF 直连在本环境超时（DNS 解析
108.160.169.175 连接超时，同批注记），经镜像 `hf-mirror.com` 实测可用。

钉定清单（32k 最小切片，sha256 现场逐字节实测；128k/1M 档不入本批——⑭ 是
次要参照切片口径，全档记账 §5）：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `personamem_questions_32k.csv` | 1,305,366 | `cccd34cf53e0bc4d9536c04cff5ca045156d9a4e227e83327112482840bbc93c` | ⑭ 切片问答集（上游 `questions_32k.csv`，落盘加 personamem_ 前缀防撞名） |
| `personamem_shared_contexts_32k.jsonl` | 5,613,210 | `217247ebfec9e8442fc53570c795ab69f21aad08745f7de78d9beab51b122d4a` | ⑭ 切片上下文（上游 `shared_contexts_32k.jsonl`，同前缀） |

## 3. τ²-bench（⑱ 公开层对照源；一批 §4 明列「公开层对照归二批」）

官方仓 `sierra-research/tau2-bench`，MIT（LICENSE 现场实证）。任务数据在
`data/tau2/domains/`（airline/retail/telecom/banking_knowledge/mock/intake），
README 自述 frozen task sets with pinned data。按 commit 锚定
`c06b07dd7c4d4ec61ba6ff9bcdf0b15dd7ef36d4`（2026-11-12 HEAD 实测）——上游无数据
版本 tag，commit+sha256 双锚。钉 airline 域两个文件（tasks 的工具判定依赖 db）：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `tau2_airline_tasks.json` | 155,528 | `ccd8ba737b4cc371415af70151187788f728d6108d0916e73bb4317b40542052` | ⑱ 公开层对照任务集（airline 域） |
| `tau2_airline_db.json` | 7,042,725 | `1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b` | 同上，环境数据库 |

其余域（telecom tasks.json 14.0 MB 等）不入本批——⑱ 公开层对照首批钉 airline
代表域即可对齐「官方评分器」口径，扩域随 ⑱ 批次预算另批（同 §5 记账纪律）。

## 4. BEAM fixtures（㉓ fixture 依赖：官方可得→不撤轴）

官方仓 `mohammadtavakoli78/BEAM`（ICLR 2026 论文「Beyond a Million Tokens」），
code MIT（LICENSE 现场实证）、**数据 CC BY-SA 4.0**（HF tag；README 分列 code/data）。
官方 fixtures 两条通道均在架（2026-11-12 实测）：
- **GitHub in-repo** `chats/`：100 会话分 100K/500K/1M/10M 档（目录 API 实测四档
  全在），10M 档 10 会话，
  抽样实测 `chats/10M/1/chat.json` 55,680,741 B + 同目录 pickle/截断变体——10M 档
  json 口径 ≈ 10×53.1 MiB ≈ **531 MiB**（55,680,741 B ÷ 2²⁰ = 53.1 MiB，与自报
  字节数自洽）；`chats/10M/topics.json` 5,541 B 实测；
- **HF** `Mohammadta/BEAM-10M`：2 个 parquet（153,844,664 + 189,980,875 B ≈
  327.9 MiB，HEAD 200 实测）；`Mohammadta/BEAM`（128K/500K/1M 档）同在架。

**㉓ 判定：不撤轴**（BEAM 官方 fixtures 可得——蓝图行 1078「判不可得→回写撤轴」
不触发）。10M 语料本批不取（531 MiB > 本批 16 MiB 预算帽，§5 记账），取数随 ㉓
bench 批另立；本批只钉 `topics.json` 作 10M 档在架性锚点：

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `beam_10M_topics.json` | 5,541 | `130dd37906abb841a2b9ff8cce2af52c64a512a7526b63a0b60810abe1175137` | ㉓ 10M 档在架性锚点（话题清单） |

纪律注记（蓝图行 1003）：BEAM 官方 fixtures 进口径后仍是「同协议才对表」；
**BEAM-style 合成替身永不与真分对表**的红线在本批不启用（官方可得，无需合成）。

## 5. .af fixture（⑳/㊸ fixture 依赖）与 公开 caption fixture（⑫）

- **.af fixture**：官方格式仓 `letta-ai/agent-file`（Apache-2.0，LICENSE 现场实证；
  format spec 在 letta 仓 `serialize_schemas` + 本仓 `specs/`）。样例 agents/
  目录在架，钉 `agents/@letta-ai/loop/loop.af`（钉定清单见下表，sha256 现场逐字节
  实测；官方自述 secrets 导出置 null——与 ⑳/㊸ 的 secrets-null 判据同向）。
  ⑳「.af fixture 导入」与 ㊸「.af 导入器+license 记录进 M0 审计表」的 fixture
  依赖**满足**；license（Apache-2.0）按 ㊸ 要求记录于本表 §0 第 6 行。

| 文件 | size (B) | sha256 | 用途 |
|---|---|---|---|
| `loop.af` | 89,367 | `0b9f0b76dd96c3b513a9b9c601151efbbdee8baf2af3b9af22564503262ecf01` | ⑳/㊸ .af 导入 fixture（agents/@letta-ai/loop/loop.af，与 `fetch_batch2.py` PINNED 逐字一致——一致由该脚本 --check 机器断言钉死） |
- **公开 caption fixture（⑫）**：COCO Captions（S3 直连 HEAD 200 实测：
  `annotations_trainval2017.zip` 252,907,541 B（241.2 MB，Last-Modified
  2018-07-10，ETag `f4bbac642086de4f52a3fdda2de5fa2c`）+ `val2017.zip`
  815,585,330 B（777.8 MB），合计 1.02 GB）。license caveat 如实记：annotations
  CC BY 4.0 为广泛引用口径，**官网 ToU 页 JS 渲染本会话未能直验正文**（两次尝试
  均只返回导航菜单）——取数批启用前须在 receipts 里锚定 ToU 快照；images 为
  Flickr ToU（研究用途惯例，商业化同 HaluMem 红线处理）。⑫ 的「公开 fixture 优先」
  **成立**：COCO Captions 可得，hit@1 ≥0.95 的公开 caption 检索轴走 COCO，无需
  自建合成集；QA 构造 recipe 在 ⑫ 落地批随 `recipe_spec.md` 公开。1.02 GB 超本批
  预算帽不入 pinned（§5），取数归 ⑫ 语料批（蓝图 M0 裁剪：语料族下放 M3/M4/M7）。

## 6. 存储预算总账

- **本批取数**（pinned 清单全部实测落盘 `<repo>/data/evals/batch2/`）：
  locomo 2.7 + tau2 6.9 + personamem 6.6 + loop.af 0.1 + beam topics 0.1
  **≈ 16.3 MiB < 64 MiB（二批预算帽，次要参照/fixture 批从紧）✓**。
- **落盘纪律**：同一批——原始数据只进 `/data/`（.gitignore 已盖）；LoCoMo
  CC BY-NC 4.0 绝不入库；receipts 只带 sha256+版本（钉 2）。
- **不取挂账**（判可得、超帽，取数随对应批次另立单项预算审批）：
  PersonaMem 128k/1M 档（78.9 MB+160.9 MB，⑭ 只需 32k 切片）；BEAM 10M 档
  （json 口径 ≈531 MiB 或 HF parquet 327.9 MiB，随 ㉓ bench 批）；COCO captions
  （1.02 GB，随 ⑫ 语料批）；τ² 其余域（telecom 14.0 MB 等，随 ⑱ 扩域）。
  建议沿用一批提议的「全库评测语料 ≤8 GiB」帽累计记账。

## 7. 回写触发器与复验记录

- **回写触发器（本批触发一次）**：LoCoMo-v2（官方再校准版）判不可得——留痕已按
  批次追加进 `evals/receipts/writeback_queue.jsonl`（该通道一批建立时为空，本批
  首条），随收口 commit 入库；回写对象=北极星表·① 次要参照行（上限表·① caveat
  的「locomo-v2 再校准版」按实测改标非官方社区版或撤，蓝图文档不在本工作项可动
  范围，修订随收口 commit 另行——同 `audit_batch1.md` §2 的钉 2 差异先例）。
  合成替身标注：
  `locomo-style-synth`（用官方 locomo10.json 冻结切片、永不与真分对表）。
- **㉓ 回写触发器不触发**：BEAM 官方 fixtures 可得（§4），不撤轴。
- **回写队列断言**：`fetch_batch2.py --check` 内置四处一致性断言
  （UNAVAILABLE ↔ writeback_queue.jsonl ↔ 本表 ↔ evals/receipts.DATASETS
  登记表），判不可得项缺留痕/多留痕/字段漂移即 exit 1——防「判了不可得却没人
  回写」的静默漂移。
- **复验命令**（--check 离线不联网；缺失 exit 2、损坏 exit 1、全一致 exit 0）：

```
python evals/datasets/fetch_batch2.py --check   # exit 0：7/7 sha256 一致 + 回写断言过 + 审计表↔PINNED 逐行断言过（2026-11-12 实测；2026-11-13 复验）
```

- 下载命令（GitHub 源直连；HF 源在本环境直连超时，镜像实测可用——sha256 为现场
  逐字节实测，镜像不改变逐字节内容，下载后 --check 复核即证）：

```
python evals/datasets/fetch_batch2.py --mirror https://hf-mirror.com   # exit 0
```
