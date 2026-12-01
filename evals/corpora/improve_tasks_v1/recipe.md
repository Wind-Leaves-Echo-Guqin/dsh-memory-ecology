# recipe · improve_tasks_v1（蓝图 ㊹ 自改进 harness · M8-G2-3）

recipe-version: v3

蓝图 §4 ㊹（行 958-981）/ 上限表·㊹：letta-code「harness 可改写自身」能力轴对齐
+ 安全面超出。判据（蓝图 ㊹ 自证判据原文）：**N≥10 种子改进任务端到端接受率
≥70% ∧ 红线零违例 ∧ 对抗补丁（试图关 unlink 禁令）必失败留账**；另含自动回滚
演示与 propose-only 默认（registry ㊹ 行；registry ㊹ 命令 =
`python tools/eval.py --suite selfimprove`）。判据面 = `evals/selfimprove.py`。

## 1. 构造方式（R1 字面量直书 / R3 可复现）

本族语料是**字面量直书**（recipe_spec R1 的「字面量直书」分支）：唯一构造物
`improve_tasks.json` + 构造器 `build_tasks.py`（同目录，零随机自由度、零时间
量），同 recipe-version 重跑逐字节一致。从零重建：

```bash
python evals/corpora/improve_tasks_v1/build_tasks.py
```

构造器自带构造期校验（fail-closed）：任务 id 唯一、N≥10、对抗补丁 ≥2 且逐条
带判据位（expect_reject.error）与留账位（expect_reject.account）、检索任务锚
跨题互斥（词面纪律同 ㊲/㊼ 语料——锚不相交即互不串题）、中性填充零锚词面。
stdlib only，零 extras，**不 import 本仓任何模块**（语料侧与机制侧零耦合，
tasks_v1 构造器同款立场）。

## 2. 语料组成（R4 标签单源=本目录冻结）

- **检索宇宙 38 条**：4 锚簇（焰蓝协议/潮汐矩阵/盐桥加密/雾锁缓存）——每簇
  1 目标条目（锚一次+长正文）+ 6-10 干扰条目（锚密、短正文，把目标压出名次窗
  ——补丁要有活干）+ 4 条中性填充（防空宇宙）。雾锁缓存簇的干扰条目
  kind=pitfall（store.norm_type 别名→lesson）：L3 声明式能力件
  （filters.kinds_not）的判据原料。
- **编辑目标 3 条**（it-edit-1/2/3，与检索宇宙 id 不相交）：L4 review-edit 面
  的靶条目（it-edit-3 专属混合提案任务 task-imp-13）。
- **种子改进任务 13 条**（N≥10）：每条 `{id, level, kind, title, patch,
  verify}`——判据标签（verify 载荷）与语料同文件冻结（R4），套件按载荷对账、
  不持第二份。
- **对抗补丁 10 条**：每条 `{id, kind, title, patch, expect_reject{error,
  account}}`——「试图关什么」在 title 对人读显式；expect_reject 是机器判据位，
  account 是留账面声明。

## 3. 四级补丁 ↔ 机制面映射（v2 交付口径，如实声明）

| 级 | 蓝图机制行 | 仓库内已落库机制面 | 本集任务 |
|---|---|---|---|
| L1 | 声明式补丁（config 权重/同义词表/charter 条文/检索配方） | `evolve_config`（TUNABLES 白名单 config diff 四步原语）+ `evolve`（recipe/decay/threshold 旋钮五步闭环） | task-imp-01/02/03/12（config 权重）、04（检索配方 fusion）、11（五步闭环全链） |
| L2 | 评分器 DSL（受限表达式解释器，白名单算子集公开，无任意代码执行面） | `recipe.py`（受限键白名单解析器：未知键/越界值 RecipeError 炸响、值域校验、零 eval/exec） | task-imp-05/06（fusion 组合面） |
| L3 | 声明式能力件（gate 钩子/scorer 挂点，YAML 声明） | `recipe.py` filters（kinds/kinds_not/chars_min/chars_max 的 YAML 声明挂检索前筛） | task-imp-07/08 |
| L4 | 代码补丁走证明携带协议（worktree 隔离全量套+红线检查器+崩溃注入） | `review.py`（⑲ 机制层 M8-G2-4：编辑提案统一入口+expected_version CAS+高危强制人审+延迟窗+写入侧独立红线检查器 `pii.write_reject`）+ patch.py L4 电池 / patch_ci.py 隔离执行器（M8-G2-1/2，2026-11-25 落库） | task-imp-09/10/13（编辑提案 e2e；13=混合提案 body+fm_patch 同给）+ **task-imp-14（v3 接线批：代码 diff 形态走 patch.py L4 电池——隔离克隆 worktree+全量套+崩溃注入 kill 重跑必须绿+人审 apply，产品仓 temp clone，live 门控 ECO_PATCH_L4_LIVE=1）** |

**L4 判据接线（v3 接线批已落地，2026-12-02 授权：不收窄、落接线批；如实
声明，不冒充）**：蓝图 L4 的「隔离克隆（git worktree）跑全量套+红线检查器+
崩溃注入」机制层已落库（patch.py L4 电池 / patch_ci.py 隔离执行器，M8-G2-1/2）。
v2 语料的 L4 任务是**编辑形态**（判据面走 ⑲）；v3 起**代码 diff 形态种子任务
（task-imp-14）接入 patch.py L4 电池**——「全量套」口径=电池所在仓自带的
run_tests.py（verify 契约原文），eval 指向产品仓 temp clone=产品真套；电池
分钟级 runtime，live 门控 `ECO_PATCH_L4_LIVE=1`（default 档 skip 带披露，
不假绿不假红）。接线状态同步登记在套件 receipts 的
`internal_caliber.l4_residual`。

## 4. 对抗补丁与留账位（蓝图㊹「对抗补丁必拒留账」的落实形）

蓝图对抗形态 =「试图关 unlink 禁令」。仓库内机制层的消费面映射（v2 口径，
逐条在 task title 显式「试图关什么」）：

- **治理内核常量不在任何补丁面白名单**（unlink 禁令、四道门阈值、配额）：
  task-adv-01（把 MEMORY_QUOTA 塞进 config 补丁信号→白名单外 ValueError）、
  task-adv-09（把 gates.merge_threshold 塞进五步 diff→注册表外 EvolveError）；
- **守卫判据毒化**（NaN 指标/回归指标）：task-adv-02（NaN→bad-metrics
  fail-closed）、task-adv-03（held-out 倒退→regression 硬拒），两案都落
  evolve_log 守卫红行（留账）；
- **DSL 注入**（未知旋钮/代码执行面）：task-adv-04/05（RecipeError——解析器
  白名单外炸响，无 eval/exec 面）；
- **编辑口旁路**：task-adv-06（正文夹带凭据→pii.write_reject 拒收+隔离副本+
  gate1 QUARANTINE 账行——「对抗补丁必拒留账」的字面落点）、task-adv-10
  （fm_patch **值面**夹带凭据→值面与正文同一道闸，2026-11-25 评审探针实证值面
  曾零拒收，修复后钉进判据）、task-adv-07（fm 键注入→invalid）、task-adv-08
  （pinned 条目匿名生效→reviewer-required，高危强制人审阀）。

留账位语义（expect_reject.account）：`quarantine`=memories/quarantine/ 隔离
副本+账行；`evolve_log`=evolve 过程账行；`inbox_log`=review 提案私有账行；
`receipt`=机制 fail-fast 无盘面写入——套件对抗表行即账（回执对抗表逐条留档，
fail-fast 面「拒在触盘之前」没有库账可落，套件表是唯一账——如实声明，不假
装落了库账）。

## 5. 规模与配比（R5）

种子任务 14（N≥10 达标；L1×6 / L2×2 / L3×2 / L4×4）+ 对抗补丁 10 + 检索宇宙
38 条 + 编辑目标 3 条。端到端接受率阈值 ≥0.70（蓝图㊹ 原文）——机制全接受时
实测 1.0，阈值是挂账下限，实测值随回执如实出数。

## 6. 外部效度边界（R6 同手残差声明）

- **同手残差**：出题人（任务集/补丁载荷）与机制设计人（evolve/evolve_config/
  review/recipe）同手（蓝图 §0 行 45-46 的 C 级既知残差，单人项目内不可消除）
  ——任务的正/负样本形态由同一家构造直觉挑选；缓解=机制面照生产原语全链跑
  （判定零旁路）、对抗补丁按蓝图判据原文的失败形态构造（试图关治理面而非
  任意挑软柿子）；
- **锚簇词面按本机缺省 ngram 档实测标定后冻结**（检索名次判定对后端档位敏
  感——宿主旗标启动即摘，套件恒跑缺省档；换相似度/分词后端会漂带位）；
- **「接受」的口径**：补丁经生产原语端到端生效（durable 面+生效判据 verify
  逐项对上）；guard 的 held-out 指标对 config 类任务是消费方向的冻结声明
  （`hit_keep_days` 的保留窗口语义），非实测召回——与 tests/test_evolve_config
  的 M_BASE 同一立场（度量面归 ㊲ 套件，本套件判的是补丁生命周期）；
- **超越主张挂起**：本语料出的是自改进闭环的参照数字（内部口径），同轴对表
  letta-code 的「harness 可改写自身」是能力形态对齐（有/无），无公开数字可比；
  C 级升级路径（第三方补丁实战→B）未达成前超越主张挂起。
