# `contradictions` 场景库 v1 · 构造 recipe（蓝图 §4 ⑤ · M3-G3-2）

recipe-version: v1

本文件按 `evals/recipe_spec.md` §0 通用要求 + §1 contradictions 分节构造要求
写成；冻结纪律见 `evals/freeze_protocol.md`。语料单文件
`scenarios.json`（场景 + 冻结标签 + lint golden 同目录同文件冻结，R4）。

## 1. 来源与依据

蓝图 §4 ⑤（行 332-341）/ §9 证明口径总表 ⑤ 行（行 1089）：**场景库 v1 先冻结**
（构造 recipe 公开，按外部失败分类学构造——同手残差如实声明，§0 B 级边界）
→ `evals/contradictions`（≥100 场景）：审计模式零静默改写（机制断言）；
自动模式精确率 ≥90%（对冻结标签）；每例 rel 边+账本行；lint golden。

## 2. 外部失败分类学（构造组织轴）

场景按「其他记忆系统在真实使用里翻过车的矛盾形态」组织，六形态 F1-F6。出处
口径：蓝图上限表·⑤ 三强分属 ai-memory / supermemory+graphiti / engram 及其
caveat（三哲学互斥不可兼得）——形态归属按三者公开行为差异归纳（时点取代、
规则撤销、审计人审、双时态、写入门槛），非逐系统逐条引用；同手残差见 §7。

| 形态 | 描述 | 对应类型/标签 |
|---|---|---|
| F1 事实值漂移 | 同一可变事实新旧值共存，检索层两值并列无裁决 | fact·slot-drift |
| F2 指令过期串扰 | policy/convention 旧版规则未随修订撤销、继续注入 | policy/convention |
| F3 身份偏好漂移 | 用户身份/偏好断言翻转，自动改写会放大错误 | identity |
| F4 决策反复 | 决策被推翻后新旧并存，时点/审计无法回答"当时定的什么" | decision |
| F5 单源孤证冲突 | 挑战者仅单一来源即压旧值——幻觉/噪声改写好记忆 | adjudication=audit 的 fact/decision |
| F6 非矛盾共现 | 同主题不同槽位/同值重复不是矛盾——lint 误报即翻车 | negatives（负样本面） |

## 3. 构造规则（R1 字面量直书，零随机自由度）

- 正文槽位形：`《台账·<锚>》<k1>=<v1>；<k2>=<v2>。……`——锚（anchor）=
  《台账·》与》之间；槽位按首个 `=` 切 k/v、按 `；` 分隔。锚是候选带的
  分组键（同锚 = 同主题候选对）；正槽（k1）是矛盾承载面；陪槽（k2）共值共现。
- 每场景一对条目：a（旧，days_ago=30）× b（挑战者，days_ago=2）；a 恒早于
  b（方向简化，如实声明——"旧值反而正确"的形态留给 v2）。
- 两形态：`drift`（b 正槽异值——lint 探针可见）与 `revoke`（b 正槽同值 +
  追加状态槽：fact=撤回 / decision·policy·convention=已废止 /
  identity=订正——lint 探针**盲区**，靠候选带+裁决兜底）。
- `sources`（独立来源数）：seed 时写入 frontmatter `occurrences`
  （≥2 独立来源印证前置的脚本代理；真源面接线属后继批，口径随回执注记）。
- 锚全库唯一（跨 132 对条目零撞车，加载时 fail-closed 断言）；负样本锚带
  `·基线` 后缀。
- 规模：矛盾场景 108（≥100，R5）+ 负样本 24。
- R3 可复现命令：本库**无生成器自由度**——全部字面量直书，`scenarios.json`
  即唯一产物与事实源；重建 = 按本节规则逐条直书后对 manifest sha 对账。

## 4. 标签分布（R4：标签与语料同文件冻结）

| 类型 | 场景数 | drift(lint=true) | revoke(lint=false) | auto-supersede | audit | human |
|---|---|---|---|---|---|---|
| fact | 40 | 32 | 8 | 30 | 10 | 0 |
| decision | 24 | 16 | 8 | 18 | 6 | 0 |
| identity | 16 | 12 | 4 | 0 | 0 | 16 |
| policy | 14 | 10 | 4 | 0 | 0 | 14 |
| convention | 14 | 10 | 4 | 0 | 0 | 14 |
| **合计** | **108** | **80** | **28** | **48** | **16** | **44** |

期望裁决语义（蓝图 ⑤ 参数化三档）：
- `auto-supersede`：fact/decision 且挑战者 sources≥2（自动档 ≥2 独立来源印证
  前置 + 可逆 + receipt 三前提的可测面）；
- `audit`：fact/decision 但挑战者单源（F5——自动档不许裁决）；
- `human`：identity/policy/convention **强制人审**——即使来源充分
  （48 auto vs 44 human 的路由压力面：只看"来源≥2 就取代"的机制在本库
  精确率 ≈0.52，类型路由是判据的实质内容）。

负样本 24（F6，非矛盾、无期望裁决）：同锚同槽同值共现 ×12 + 同锚异槽
共现 ×12——候选带在场、lint 不许火、裁决不许判矛盾。

## 5. lint golden 定义

lint 探针口径（本套件的零 LLM 脚本替身；睡眠引擎真 lint 门接线后以同一
golden 断言）：同候选对内**共享槽异值** → 火。golden：80 个 drift 场景
标 `lint=true`（必须全火）；28 个 revoke 场景与 24 条负样本标
`lint=false`（不许火）——revoke 形态是探针**已知盲区**，golden 如实标注，
由候选带+状态槽裁决兜底，不冒充 lint 全知。

## 6. 判据用法（挂上限表 ⑤ 判据）

1. **审计模式零静默改写**（机制断言）：全库 audit 档跑完后 detail 逐文件
   sha 不变、零 SUPERSEDE 账行；
2. **自动模式精确率 ≥0.90**（对冻结标签）：预测 supersede × 期望
   auto-supersede 计 TP；误 supersede audit/human 场景计 FP；
3. **每例 rel 边+账本行**：每个矛盾场景 contradicts 双向边各 1 + 恰一条
   账行（auto=SUPERSEDE（生产原语 gates.supersede，连带 superseded_by
   触发器边）；audit/human=QUARANTINE（gates.quarantine_copy，原文不动））；
4. **可逆**：自动档取代必须可回滚（gates.restore_superseded 逐条复活）；
5. **lint golden 精确对账**：lint 火集 == golden 真集（无漏火、无误火）。

## 7. R6 · 同手残差声明（B 级边界，如实）

出题人与机制设计人同手：六形态归属、`sources`→`occurrences` 代理口径、
a 恒早于 b 的方向简化、槽位正文形与脚本探针/lint 替身同源设计——**本库上的
判据数字不能当作对真引擎的无偏估计**，只能证明：判据管线可跑、生产原语
（supersede/quarantine/rel/ledger）被真调用、路由与印证前置规则被真执行。
外部效度（真 lint 门、真独立来源面、真 LLM 裁决）挂后继批接线后以同一
golden 复测；届时两份数字并留归因。

## 8. 冻结登记注记

工作项交付目录名为 `contradictions_v1/`（本目录）；`evals/freeze.py`
FAMILIES 契约钉族名=目录名=`contradictions`——manifest 族登记挂后继批
（目录对齐契约名后跑 `python evals/freeze.py` 重出 manifest）。套件侧对
manifest 在场即对账、族条目 pending 时如实记**试跑口径**（协议 §0：冻结前
出数不得据此宣称达成），漂移即拒跑。
