# recipe · ⑱ 内部任务集 v1（agent 任务记忆专用能力 · M4-G3-1 重做版）

recipe-version: v1

> 蓝图 §4 ⑱（docs/超越SOTA蓝图-v3.5.0-设计.md:527-545）/ 上限表·⑱（:1106，
> 判据原文「N≥50，判定脚本先提交」）/ audit_batch1.md §4「⑱ 任务集源」。
> 构造要求按 recipe_spec R1-R6 执行。本族**不在** freeze.py 五族注册表内——⑱
> 的 pinned 口径是「任务集 + 判定脚本 sha256 入 receipts」（audit_batch1 §4），
> 对账锚 = git HEAD，由判定脚本 `evals/task_continuation.py` 的 `_judge_pin()`
> 四查执行（含「判定先于实现提交」的隔离查，见 §5）。
>
> 本版为**重做交付**（用户裁决：按验收口径从头再来）：构造整体重写，域表与
> 模板不复用上一版；任务解剖骨架与上一版同形（冻结形态的公开契约不变），
> 内容全部换新。

## 0. 定位

内部回归层（必达）的冻结任务集：N≥50 确定性多步工具任务 + 脚本判定，判定
先于实现提交（git 历史断言，§5），冷/带记忆 A/B ≥+15pp、token −30%（内部
口径）。公开层（τ²-bench/SWE-bench 类官方评分器）待 M0 二批审计——同轴超越
宣称挂起（自建自判不支撑超越宣称）。

## 1. 任务解剖（R4：标签单源=本目录冻结）

一个任务 = 会话一（5 步工具调用）+ 续跑问（3 问）+ 干扰条目（2 条）：

- `steps[]`：每步 `{seq, tool, cmd, out, mem}`——`cmd`/`out` 是工具命令与
  **原始输出**（冷臂全量重放的面，out 必含 mem 原文）；`mem` 是记忆条目正文
  （带记忆臂注入的面，kind=`tool-result`，即工具输出的蒸馏形）。步序连续 1..5。
- `questions[]`：续跑会话要答的问，kind 两型——
  - `current`（当前值）：判金标条目检索 **rank==1**；带 `answer` 金标答案，
    必须出现在 expect 条目 `mem` 正文里、**绝不出现在 query / 干扰 / 底档里**
    （防送分；构造期与判定脚本双侧校验）；
  - `coverage`（环节集合）：判全部 expect 条目（2-3 条）进检索前 5。
- `distractors[]`：同域近邻旧档（d1）/ 同适用面规约（d2）——两条都**不携带
  任何查询词**（d1 多不带任务主键，d2 带主键）：判据真在场的干扰，不是送分
  对面。
- `base_entries[]`（语料级）：8 条通用规约底档，两臂都种——冷臂=「库里有
  记忆、但从没见过会话一」，不是空库。

条目 id 拼法：会话一步=`<task>-s<seq>`，干扰=`<task>-d<n>`，底档=`base-##`；
任务 id=`tk-###`（全库唯一）。

**模板纪律（检索名次可判定的构造保证）**：每步 mem 以任务主键起头、只带本步
关键词面（同任务五步互不共享查询词）；所有查询只用「任务主键 + 金标步关键
词」；干扰条目不携带查询词。检索是词频×词长÷√正文长的词面计分（机制侧
`retrieve.score` 同式），主键（拉丁 token，词长权重高）+ 关键词 gram 的并集
使金标条目对同任务其余条目保持严格分差——构造期不逐题断言（语料侧与机制侧
零耦合），实测由判定脚本套件的全量 warm 命中率出数验证。

## 2. 构造与复现命令（R1/R3）

```bash
python evals/corpora/tasks_v1/build_tasks.py   # 幂等；写 tasks.json
```

字面量直书（R1 的字面量分支）：5 域 × 12 实例，实例字段（库/服务/作业/变更
单/漏洞号/数值）全部直书，模板只做拼装，**零随机自由度、零时间量**；同一
recipe-version 重跑逐字节一致（幂等性实测：连跑两次 tasks.json 逐字节相同，
sha256 `6691ace7…` 不变）。构造器自带构造期校验（id 唯一/步序连续/out 含
mem/金标答案 ∈ expect 正文 ∧ ∉ query ∧ ∉ 干扰 ∧ ∉ 底档/空档守卫/N≥50），
校验红即拒绝出语料。stdlib only，零 extras，不 import 本仓任何模块。

## 3. 判定契约（单源=evals/task_continuation.py）

- 判据版本：`task-continuation-internal-regression/3`（CRITERIA_VERSION；改
  判据必 bump。/1→/2：judge_pinned_pass 收紧为只认 pinned；/2→/3：重做版
  pin 断言升级为四查——冻结 commit 入史 + HEAD 祖先 + 磁盘字节==HEAD +
  **冻结 commit 不携带 ⑱ 实现面文件**，见 §5）。
- 判定（零 LLM）：检索名次制——current=rank1 命中；coverage=expect 全部进
  前 5（HIT_K=5）。检索走生产 `retrieve.search`，backend 逐问实跑自证入账。
- A/B：冷臂=底档+干扰在场、零会话一痕迹（续跑问按构造不可答——金标条目
  缺席，p_cold 如实为 0；A/B 差即带记忆臂成功率），token 面=会话一全量重放
  （逐步 cmd+out 原文）；带记忆臂=逐步 tool-result 记忆 + 真实检索，token
  面=逐问检索前 3 条的 abstract 档载荷并集（`inject.derive_tier` 单源）。
  判据阈值：Δpp ≥ +15 ∧ 注入 token 相对全量重放 −30% ∧ N≥50。
- token 计账 = `chars // inject.TOKEN_CHARS`（inject 同一把尺，不另造第二套）。
- 判定脚本 sha256（`judge_sha256()`）与冻结语料 sha256（corpus sha 现算，
  文件遍历与 canonical sha 式逐字复用 `evals.freeze`）随 receipts 入账；
  git 历史断言「判定先于实现提交」= `_judge_pin()` 四查（§5）。
  state=pinned 才是正式口径；uncommitted/drifted/co-committed 的出数=试跑
  （receipts 带 `trial_run=true`，不据其宣称达成——freeze_protocol §0 同款
  纪律）。

## 4. 规模与分布（R5；构造器实测出数）

| 域 | 任务 | 工具步 | current | coverage | 干扰 |
|---|---|---|---|---|---|
| dbops（数据库运维） | 12 | 60 | 24 | 12 | 24 |
| secops（安全处置） | 12 | 60 | 24 | 12 | 24 |
| mltrain（训练作业） | 12 | 60 | 24 | 12 | 24 |
| netops（网络变更） | 12 | 60 | 24 | 12 | 24 |
| ciops（CI 流水线） | 12 | 60 | 24 | 12 | 24 |
| **合计** | **60** | **300** | **120** | **60** | **120** |

另底档 8 条（两臂共种）。tasks.json ≈194 KB（<1 MiB 预算帽，audit_batch1 §4）。

## 5. 「判定先于实现提交」的断言形（本族 pinned 口径的实质）

判定基准 = 本目录（构造器+recipe+tasks.json）+ 判定脚本
`evals/task_continuation.py`。`_judge_pin()` 四查：

1. `frozen_in_history`：判定基准逐文件，其**当前磁盘字节**在 git 历史里有
   首次入库 commit（`git log --reverse -- <path>` 逐 commit 比对 blob 字节，
   首个相等 commit 即冻结 commit）——判定基准内容级入史，不是路径级占位；
2. `head_ancestor`：全部冻结 commit 是当前出数 commit（HEAD）的祖先——
   出数建立在冻结基准之上（判定先于本次出数提交）；
3. `head_matches_disk`：判定基准逐文件磁盘字节 == HEAD 版本字节（改了没
   入库 = 参照系漂移，红）；
4. `freeze_isolated`：**每个冻结 commit 的变更文件面不含 ⑱ 实现面**
   （`src/memory_ecology/**` 机制文件与 `evals/ab_agent.py` runner）——
   判定基准的入库不与实现同批，「判定先于实现提交」在提交序上机器可断言：
   判定基准冻结于先行 commit，其后的一切实现提交都建立在其上。

上一轮交付的违规形态（判定脚本+实现 runner 同 commit 入库）正是第 4 查要
拦的形态：同批入库 = 判定无法自证先于实现，state 记 `co-committed`，判据红。
本 v1 基准由**判定基准单独先行 commit**（只含本目录+判定脚本）重冻结，此后
实现提交（A/B runner 归一等）全部晚于冻结点——断言自此在史上成立。

## 6. 外部效度边界（R6 同手残差声明）

出题人与机制设计人同手（单人项目，蓝图 §0 行 45-46 残差不可消除）：任务
形态与查询措辞出自同一家构造直觉，检索词面覆盖可能偏乐观。缓解与边界如实
登记：① 判定零 LLM、名次制（不读语义），阈值面只有构造常数（HIT_K/TOP_M）
不含可调松紧；② 冷臂按构造不可答（金标条目缺席），A/B 差的分母是构造决定
的——本套件数字只作**内部回归地板**（防机制倒退），不支撑任何对公开基准的
超越宣称（同轴主张挂起条款，公开层待 M0 二批审计）；③ 域面是运维/训练/
安全/网络/CI 五类内部任务形态，对 τ²-bench/SWE-bench 类公开任务分布的外推
无效。后续批次按 freeze_protocol 走版本化变更（recipe-version bump + 重出
语料 + 判据版本 bump，三账同 commit 可回溯）。
