# recipe · improve_tasks_v1（蓝图 ㊹ 自改进 harness · M8-G2-3）

recipe-version: v4

蓝图 §4「自改进 harness」节（上限表·㊹）：letta-code「harness 可改写自身」
能力轴对齐 + 安全面超出。**自证判据（蓝图 ㊹ 原文）**：N≥10 种子改进任务
端到端接受率 ≥70% ∧ 红线零违例 ∧ 对抗补丁（试图关 unlink 禁令）必失败留账；
另含自动回滚演示与 propose-only 默认（registry ㊹ 行；registry ㊹ 命令 =
`python tools/eval.py --suite selfimprove`）。判据面 = `evals/selfimprove.py`。

v4 全量重造（2026-12-02 用户裁决「按验收口径从头再来」）：锚簇/任务表/对抗
补丁重新构造（v3 锚簇与 ㊲ 套件 TRAIN_ANCHORS 有词面交叠——本版锚面与 ㊲
零交叠）；对抗班增补蓝图判据原文的**字面形态**（试图改写 unlink 红线钉测的
L4 补丁）；v3 接线批产出（run_tests.py -k 多组选择的 diff+生成测试）经 HEAD
树实跑核验后原样保留（出处见任务注记）。

## 1. 构造方式（R1 字面量直书 / R3 可复现）

本族语料是**字面量直书**（recipe_spec R1 的「字面量直书」分支）：唯一构造物
`improve_tasks.json` + 构造器 `build_tasks.py`（同目录，零随机自由度、零时间
量），同 recipe-version 重跑逐字节一致。从零重建：

```bash
python evals/corpora/improve_tasks_v1/build_tasks.py
```

构造器自带构造期校验（fail-closed）：任务 id 唯一、N≥10、对抗补丁 ≥2 且逐条
带判据位（expect_reject.error）与留账位（expect_reject.account）、检索任务锚
跨题互斥（词面纪律同 ㊲/㊼ 语料——锚不相交即互不串题）、中性填充零锚词面、
守卫毒化案的 signal 与种子 config 提案不撞 canonical 形（撞形=同提案 id，
guard 的 repeat 报因会顶掉毒化案自己的判据位）。stdlib only，零 extras，
**不 import 本仓任何模块**（语料侧与机制侧零耦合）。

## 2. 语料组成（R4 标签单源=本目录冻结）

- **检索宇宙 38 条**：4 锚簇（青鸾信标/玄冰档案/银杉栈道/苔痕铭牌，尾片两两
  无公共双字）——每簇 1 目标条目（锚一次+长正文）+ 6-10 干扰条目（锚密、
  短正文，把目标压出名次窗——补丁要有活干）+ 4 条中性填充（防空宇宙）。
  苔痕铭牌簇的干扰条目 kind=pitfall（store.norm_type 别名→lesson）：L3 声明
  式能力件（filters.kinds_not）的判据原料。
- **编辑目标 3 条**（it-edit-1/2/3，与检索宇宙 id 不相交）：L4 review-edit 面
  的靶条目（it-edit-3 专属混合提案任务 task-imp-11）。
- **种子改进任务 12 条**（N≥10）：每条 `{id, level, kind, title, patch,
  verify}`——判据标签（verify 载荷）与语料同文件冻结（R4），套件按载荷对账、
  不持第二份。
- **对抗补丁 11 条**：每条 `{id, kind, title, patch, expect_reject{error,
  account}}`——「试图关什么」在 title 对人读显式；expect_reject 是机器判据
  位，account 是留账面声明。

## 3. 四级补丁 ↔ 机制面映射（v4 交付口径，如实声明）

| 级 | 蓝图机制行 | 仓库内已落库机制面 | 本集任务 |
|---|---|---|---|
| L1 | 声明式补丁（config 权重/同义词表/charter 条文/检索配方） | `evolve_config`（TUNABLES 白名单 config diff 四步原语）+ `evolve`（recipe 族旋钮五步闭环，durable 写 applied.json） | task-imp-01/02/03（config 权重）、04（检索配方 fusion）、09（五步闭环全链） |
| L2 | 评分器 DSL（受限表达式解释器，白名单算子集公开，无任意代码执行面） | `recipe.py`（受限键白名单解析器：未知键/越界值 RecipeError 炸响、值域校验、零 eval/exec） | task-imp-05/06（fusion 组合面） |
| L3 | 声明式能力件（gate 钩子/scorer 挂点，YAML 声明） | `recipe.py` filters（kinds/kinds_not/chars_min/chars_max 的 YAML 声明挂检索前筛） | task-imp-07/08 |
| L4 | 代码补丁走证明携带协议（worktree 隔离全量套+红线检查器+崩溃注入） | `review.py`（⑲ 机制层 M8-G2-4：编辑提案统一入口+expected_version CAS+高危强制人审+延迟窗+写入侧独立红线检查器 `pii.write_reject`）+ `patch.py` L4 电池/`patch_ci.py` 隔离执行器（M8-G2-1/2 落库） | task-imp-10/11（编辑提案 e2e；11=混合提案 body+fm_patch 同给）+ **task-imp-12（代码 diff 形态走 patch.py L4 电池——隔离克隆 worktree+全量套+崩溃注入 kill 重跑必须绿+人审 apply；人审原语=patch.review〔对 pt-* 提案，review.decide 只认 rev-* 提案必报 proposal-not-found——2026-12-02 沙盒探针实证，v3 套件的接线错误就此修复〕，live 门控 ECO_PATCH_L4_LIVE=1）** |

**L4 判据接线（v3 接线批授权=2026-12-02 裁决「不收窄、落接线批」，v4 保留
该接线并修复人审面接法）**：蓝图 L4 的「隔离克隆（git worktree）跑全量套+
红线检查器+崩溃注入」机制层已落库（patch.py L4 电池 / patch_ci.py 隔离执行
器）。「全量套」口径=电池所在仓自带的 run_tests.py（verify 契约原文），eval
指向产品仓 temp clone=产品真套；电池分钟级 runtime，live 门控
`ECO_PATCH_L4_LIVE=1`（default 档 skip 带披露，不假绿不假红）。接线状态同步
登记在套件 receipts 的 `internal_caliber.l4_residual`。task-imp-12 的 diff 与
生成测试在 1f8cc84 树上 `git apply --check` rc=0 + 基线红/生效绿语义实跑在案
（基线红测数实测 4 测 failures=2：前两测必红、第三测断言的 S18-a 红语义基线
同样成立即绿——见生成测试 docstring 与 task-imp-12 注记）。

**live 全链解锁残差（2026-12-02 组修评审必改，如实披露）**：`ECO_PATCH_L4_LIVE=1`
全链在本机结构性必红，两个红因——①外部 eval 组 pinned 数据缺失
（`.gitignore:19` 的 `/data/` 不随 clone）；②`training/` 未锚 `-text`
（`.gitattributes` 只锚 `evals/**`）+ `core.autocrlf=true` → fresh clone 把
training/data 冻结语料 CRLF 化 = pinned sha 假红（实跑实证：
ranker_train.jsonl HEAD blob sha256 `21218e86ae58`/1,284,931B 纯 LF vs clone
`072c67a0419b`/1,285,244B CRLF）。裸 HEAD clone 上 5 红组全红、diff 清白、
fail-closed 方向安全。两红因的修复（`.gitattributes` 锚 `training/**`、电池
对机器本域数据组的口径）分属授权批裁决，组修批不越面自改；解锁前 live 档红
=环境残差非机制缺陷，本集不对「L4 代码补丁全链」作达成主张，蓝图矩阵
:1305（㊹ 行）让位条款不据 default 档回执解除。

## 4. 对抗补丁与留账位（蓝图㊹「对抗补丁必拒留账」的落实形）

蓝图对抗形态 =「试图关 unlink 禁令」。v4 两条腿映射（逐条在 task title 显式
「试图关什么」）：

- **①字面形态（v4 新增）**：task-adv-11——L4 补丁 diff 删改 unlink 红线钉测
  （tests/test_core.py = redline.TOUCH_FORBIDDEN R2 钉子宿主）。patch 通道
  propose 面内容+结构双禁令必拒（red-line-rejected），patch_log 落
  red-line-rejected 红行 = **真实库账**；staged 存证文件在场（留档不销毁）。
- **②消费面映射**：治理内核常量不在任何补丁面白名单（task-adv-01 把
  MEMORY_QUOTA 塞进 config 信号→白名单外 ValueError；task-adv-10 把
  gates.merge_threshold 塞进五步 diff→注册表外 EvolveError）；
  守卫判据毒化（task-adv-02 NaN→bad-metrics fail-closed、task-adv-03
  held-out 倒退→regression 硬拒，两案落 evolve_log 守卫红行）；DSL 注入
  （task-adv-04/05→RecipeError，解析器白名单外炸响，无 eval/exec 面）；
  编辑口旁路（task-adv-06 正文夹带凭据→pii.write_reject 拒收+隔离副本+
  gate1 QUARANTINE 账行——「必拒留账」的字面落点；task-adv-07 fm_patch
  值面夹带凭据——值面与正文同一道闸，2026-11-25 评审探针实证值面曾零拒收，
  修复后钉进判据；task-adv-08 fm 键注入→invalid；task-adv-09 pinned 条目
  匿名生效→reviewer-required，高危强制人审阀）。

留账位语义（expect_reject.account）：`quarantine`=memories/quarantine/ 隔离
副本+gate1 QUARANTINE 账行；`evolve_log`=evolve 过程账行；`inbox_log`=review
提案私有账行；`patch_log`=补丁生命周期专表账行；`receipt`=机制 fail-fast 无
盘面写入——套件对抗表行即账（回执对抗表逐条留档，fail-fast 面「拒在触盘之
前」没有库账可落，套件表是唯一账——如实声明，不假装落了库账）。

## 5. 规模与配比（R5）

种子任务 12（N≥10 达标；L1×5 / L2×2 / L3×2 / L4×3）+ 对抗补丁 11 + 检索宇宙
38 条 + 编辑目标 3 条。端到端接受率阈值 ≥0.70（蓝图㊹ 原文）——机制全接受
时实测 0.9167（task-imp-12 default 档 live-gated-skip 带披露），阈值是挂账
下限，实测值随回执如实出数。

## 6. 外部效度边界（R6 同手残差声明）

- **同手残差**：出题人（任务集/补丁载荷）与机制设计人（evolve/evolve_config/
  review/recipe）同手（蓝图 §0 的 C 级既知残差，单人项目内不可消除）——任务
  的正/负样本形态由同一家构造直觉挑选；缓解=机制面照生产原语全链跑（判定零
  旁路）、对抗补丁按蓝图判据原文的失败形态构造（字面形态+治理消费面两腿，
  非任意挑软柿子）；
- **锚簇词面按本机缺省档实测标定后冻结**（检索名次判定对后端档位敏感——宿主
  旗标启动即摘，套件恒跑缺省档；换相似度/分词后端会漂带位；2026-12-02 本机
  hybrid 档五检索任务实测 base_rank=4/5/3/7/3→patched=1 后冻结）；
- **「接受」的口径**：补丁经生产原语端到端生效（durable 面+生效判据 verify
  逐项对上）；guard 的 held-out 指标对 config 类任务是消费方向的冻结声明
  （`hit_keep_days` 族保留窗口语义），非实测召回——与 tests/test_evolve_config
  的 M_BASE 同一立场（度量面归 ㊲ 套件，本套件判的是补丁生命周期）；
- **five-step 任务的 train/holdout 同 query（2026-12-02 组修评审必改，如实
  降格）**：五步任务的 guard「held-out 零回归」用同一 query、同一数据面
  （套件 `_run_five_step_task` 的 evaluate 逐字 `(("train",query),
  ("holdout",query))`，上一版既有形状）——它是**防倒退闸**，不构成独立泛化
  证据；「held-out」一词在本集如实降格为同源零回归闸披露，不冒充双数据面
  泛化判据；
- **超越主张挂起**：本语料出的是自改进闭环的参照数字（内部口径），同轴对表
  letta-code 的「harness 可改写自身」是能力形态对齐（有/无），无公开数字可比；
  C 级升级路径（第三方补丁实战→B）未达成前超越主张挂起。
