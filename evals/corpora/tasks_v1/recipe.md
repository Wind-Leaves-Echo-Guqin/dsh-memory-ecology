# recipe · ⑱ 内部任务集 v1（agent 任务记忆专用能力 · M4-G3-1）

recipe-version: v1

> 蓝图 §4 ⑱（docs/超越SOTA蓝图-v3.5.0-设计.md:527-545）/ 上限表·⑱（:1106）/
> audit_batch1.md §4「⑱ 任务集源」。构造要求按 recipe_spec R1-R6 执行；冻结纪律
> 见 freeze_protocol.md §0-§1（本族**不在** freeze.py 五族注册表内——⑱ 的 pinned
> 口径是「任务集 + 判定脚本 sha256 入 receipts」（audit_batch1 §4），对账锚 =
> git HEAD，由判定脚本 `evals/task_continuation.py` 的 `_judge_pin()` 三查执行）。

## 0. 定位

内部回归层（必达）的冻结任务集：N≥50 确定性多步工具任务 + 脚本判定，判定
先于实现提交（git 历史断言），冷/带记忆 A/B ≥+15pp、token −30%（内部口径）。
公开层（τ²-bench/SWE-bench 类官方评分器）待 M0 二批审计——同轴超越宣称挂起。

## 1. 任务解剖（R4：标签单源=本目录冻结）

一个任务 = 会话一（5 步工具调用）+ 续跑问（3 问）+ 干扰条目（2 条）：

- `steps[]`：每步 `{seq, tool, cmd, out, mem}`——`cmd`/`out` 是工具命令与**原始
  输出**（冷臂全量重放的面）；`mem` 是记忆条目正文（带记忆臂注入的面，
  kind=`tool-result`，即工具输出的蒸馏形）。步序连续 1..5。
- `questions[]`：续跑会话要答的问，kind 两型——
  - `current`（当前值）：判金标条目检索 **rank==1**；带 `answer` 金标答案，
    必须出现在 expect 条目 `mem` 正文里、**绝不出现在 query 里**（防送分；
    构造期与判定脚本双侧校验）；
  - `coverage`（环节集合）：判全部 expect 条目（2-3 条）进检索前 5。
- `distractors[]`：同域近邻旧档/同适用面规约，共享领域词面、不含金标答案
  （跨任务与域内干扰真实在场，hit@窗不是空转）。
- `base_entries[]`（语料级）：8 条通用项目底档，两臂都种——冷臂=「库里有记忆、
  但从没见过会话一」，不是空库。

条目 id 拼法：会话一步=`<task>-s<seq>`，干扰=`<task>-d<n>`，底档=`base-##`；
任务 id=`tt-###`（全库唯一）。

## 2. 构造与复现命令（R1/R3）

```bash
python evals/corpora/tasks_v1/build_tasks.py   # 幂等；写 tasks.json
```

字面量直书（R1 的字面量分支）：6 域 × 10 实例，实例字段（工程名/版本/路径/
commit/数值）全部直书，模板只做拼装，**零随机自由度、零时间量**；同一
recipe-version 重跑逐字节一致（幂等性实测：连跑两次 tasks.json 逐字节相同）。
构造器自带构造期校验（id 唯一/步序连续/金标答案 ∈ expect 正文 ∧ ∉ query/
空档守卫/N≥50），校验红即拒绝出语料。

## 3. 判定契约（单源=evals/task_continuation.py）

- 判据版本：`task-continuation-internal-regression/1`（CRITERIA_VERSION；
  改判据必 bump）。
- 判定（零 LLM）：检索名次制——current=rank1 命中；coverage=expect 全部进
  前 5（HIT_K=5）。检索走生产 `retrieve.search`，backend 逐问实跑自证入账。
- A/B：冷臂=底档+干扰在场、零会话一痕迹（续跑问按构造不可答，p_cold 如实
  为 0——A/B 差即带记忆臂成功率地板），token 面=会话一全量重放（逐步
  cmd+out 原文）；带记忆臂=逐步 tool-result 记忆 + 真实检索，token 面=逐问
  检索前 3 条的 abstract 档载荷并集（`inject.derive_tier` 单源）。判据阈值：
  Δpp ≥ +15 ∧ 注入 token 相对全量重放 −30% ∧ N≥50。
- token 计账 = `chars // inject.TOKEN_CHARS`（inject 同一把尺，不另造第二套）。
- 判定脚本 sha256（`judge_sha256()`）与冻结语料 sha256（corpus sha 现算，文件
  遍历与 canonical sha 式逐字复用 `evals.freeze`）随 receipts 入账；git 历史
  断言「判定先于实现提交」= `_judge_pin()` 三查（判定脚本在史且有首次入库
  commit ∧ 是 HEAD 祖先 ∧ 判定脚本与语料逐文件磁盘字节 == HEAD 版本字节）。
  state=pinned 才是正式口径；uncommitted/drifted 的出数=试跑（receipts 带
  `trial_run=true`，不据其宣称达成——freeze_protocol §0 同款纪律）。

## 4. 规模与分布（R5；构造器实测出数）

| 域 | 任务 | 工具步 | current | coverage | 干扰 |
|---|---|---|---|---|---|
| release（发布流水线） | 10 | 50 | 20 | 10 | 20 |
| incident（事故排障） | 10 | 50 | 20 | 10 | 20 |
| refactor（重命名收口） | 10 | 50 | 20 | 10 | 20 |
| migration（表迁移切流） | 10 | 50 | 20 | 10 | 20 |
| pipeline（数据管道） | 10 | 50 | 20 | 10 | 20 |
| docs（文档发布） | 10 | 50 | 20 | 10 | 20 |
| **合计** | **60** | **300** | **120** | **60** | **120** |

另底档 8 条（两臂共种）。tasks.json ≈193 KB（<1 MiB 预算帽，audit_batch1 §4）。
空档守卫：每域 ≥5 任务且两种问型都有；每任务 3 问（2 current + 1 coverage）。

## 5. 冷/带记忆 A/B 口径

见 §3 判定契约。补充口径注记：冷臂成功率按构造为 0 是**冷启动语义的如实
形态**（跨会话事实在没有记忆时只能重探索，其中会话瞬态事实不可再现）——
+15pp 是内部回归地板，不是成绩宣称；回归保护面 = 同域跨任务干扰在场下的
检索名次（检索/注入机制退化即掉到地板以下，判据红）。

## 6. 外部效度边界（R6，如实声明）

- **同手残差**：构造者与判定脚本同批作者（蓝图 §0 B 级同手残差，单人项目内
  不可消除）——本套件是内部回归口径，不支撑同轴超越宣称（挂起条款适用，
  receipts caliber_notes 随行带全）。
- **合成替身**：零 LLM，答题者=检索（名次判定，不读语义）；
  dataset_placeholder=true、answering_model_placeholder=true 如实入账。
- **v1 判定面边界**：同任务新旧值竞争（需时序/decay 接线才能判当前值）不在
  v1 判定面——干扰面=跨任务同域混淆 + 冷库缺席；decay 接线后的 v2 再挂
  「同任务新旧值」轴。冷臂 p_cold=0 按构造（§5）。
