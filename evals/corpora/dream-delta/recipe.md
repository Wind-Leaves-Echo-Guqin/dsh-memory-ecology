# recipe · dream-delta 语料 v1（蓝图 ⑧ 双档对账门 · M3-G1-2）

recipe-version: v1

蓝图 §4 ⑧（行 377-383）：**非平凡双档对账门**——duplicate-rich 档（增益上界）
与 duplicate-sparse 档（下界约束）同测，防「语料构造成分即判据注水阀」；golden
held-out 集零改写。判据：rich Δrecall@5 ≥+5pp ∧ sparse ≥0 ∧ golden ≥0 ∧ 幂等
（上限表·⑧；registry ⑧ 命令=`python tools/eval.py --suite dream-delta`）。

## 1. 构造方式（R1 字面量直书 / R3 可复现）

本族语料是**字面量直书**（recipe_spec R1 的「字面量直书」分支）：三个 JSON 文件即构造物，
无生成步骤、零随机自由度——

- `rich.json`：rich 档（62 条目 + 14 任务）
- `sparse.json`：sparse 档（18 条目 + 8 任务）
- `golden.json`：golden held-out 集（6 条目 + 6 任务）

从零重建 = fresh clone 本目录（构造物随 git 入库）；逐字节校验命令：

```bash
python evals/freeze.py --check
```

同一 recipe-version 下任何内容变更都会被 manifest 对账报红（冻结纪律，协议 §1）。

## 2. 双档构造（recipe_spec §2：两档同 recipe 分节）

域：运维决议记忆（条目=某服务的某周期参数）。每条目带唯一拉丁服务名（专属
词面）+ 中文域词。**服务名跨三文件全局唯一**，且只出现在自己的条目与自己的
查询里——每题的期望条目凭服务名词面在检索中结构性占优，跨题词面零共享
（evals/sea_ablation.py _SEA_SVCS 注的实测教训同款规避）。

- **rich 档（上界档）**：10 个重复组——5 个大组（canonical + 6 复述）+ 5 个
  小组（canonical + 2 复述）+ 4 个无重复单例 + 8 条 filler。组参数表
  （组 id / 服务名 / 域词 / 数值 / 复述数）：

  | 组 | 服务名 | 域词（查询用） | 旧称（canonical 用） | 数值 | 复述数 |
  |---|---|---|---|---|---|
  | g01 | atlas-core | 备份窗口 | 留存时限 | 30 | 6 |
  | g02 | bingo-pay | 巡检周期 | 保养规程 | 14 | 6 |
  | g03 | cobra-mq | 告警静默 | 噪声压线 | 45 | 6 |
  | g04 | dune-log | 保留天数 | 存留期 | 90 | 6 |
  | g05 | ember-ui | 轮值间隔 | 换班频次 | 7 | 6 |
  | g06 | flint-api | 配额重置 | 清零规约 | 30 | 2 |
  | g07 | gale-sync | 证书有效期 | 牌照年限 | 60 | 2 |
  | g08 | haven-vault | 密钥更替 | 口令交换 | 7 | 2 |
  | g09 | iris-queue | 重试节奏 | 回退节拍 | 10 | 2 |
  | g10 | jade-cache | 过期清理 | 失效扫除 | 180 | 2 |

  句式模板（字面量）：
  - canonical：`早期决议：{服务名} 的{旧称}定为 {数值} 天，细则记录在值班手册旧版第三章。`
  - 复述 v<k>：`会话复核：{服务名} 的{域词}维持 {数值} 天不变（第 {k} 次例行复核记录）。`
  - 查询：`{服务名} 的{域词}是多少天？`

  单例（kite-dns/moon-mesh/onyx-search/puma-batch，模板
  `运维决议：{服务名} 的{域词}为 {数值} 天，执行情况按周汇总上报。`）与
  filler（`通用记录：filler-{NN} 例行同步完成，无异常上报。`）与查询词面零共享。

- **sparse 档（下界约束档）**：同一构造器、重复稀疏——2 个小组（canonical + 1
  复述；apricot-ci 发布节奏/上线韵律 14、birch-auth 令牌时效/票据寿命 21）+
  6 个无重复单例 + 8 条 filler。任务表 8 题（2 组题 + 6 单例题）。句式模板与
  rich 档逐字相同（唯一变量=重复密度——下界档的非劣断言因此可归因于档差）。

- **golden held-out 集**：6 条（lumen-dir/mesa-store/nimbus-ci/opal-gw/
  prairie-db/quay-ci，模板 `平台决议：{服务名} 的{域词}预算为 {数值} 分钟，超限
  上报值班负责人复核。`）。**不在任何 dup_group**——整合（fold）不应触碰；
  两档沙盒各自种入同一份 golden，逐文件 sha 零改写 + recall@5 非回归双断言。

## 3. 标签单源（R4）

判据用的期望标签全部与语料同目录冻结、在语料文件内部：

- `dup_group`：同组=同一事实的会话复述（真重复组）；
- `role`：`canonical`（组内存续代表，检索判定的 expect）/
  `member`（复述副本，fold 计划的折叠对象）；
- golden 集以独立文件 + 无 dup_group 字段表达 held-out 身份。

规模下限（R5，本族声明）：rich 档 ≥60 条目（实 62）+ 任务 ≥12（实 14）；
sparse 档 ≥16 条目（实 18）+ 任务 ≥8（实 8）；golden ≥6（实 6）。

## 4. 注水阀上限（recipe_spec §2 注水防线）

rich 档的增益**不许**来自语料埋的「送分重复」。上限值与计算式（套件加载时
机器断言，超限拒跑）：

- **逐字节相同成对条目占比 = 0**：计算式
  `Σ_g C(|g|,2) 中 body 逐字节相同的对数 / Σ_g C(|g|,2)`，上限 0——组内全部
  是复述（逐字不同），没有任何"复制粘贴对"；
- **同指纹对占比 = 0**：计算式
  `组内 candidate_fp（scope+正文，store.candidate_fp 单源）相同的对数 /
  Σ_g C(|g|,2)`，上限 0——平凡指纹折叠吃不到增益，折叠必须吃标签语义。

**构造成分如实声明（增益机理）**：复述与查询同代词面（晚近会话怎么写、用户
就怎么问），canonical 用旧称——整合前 canonical 被 ≥5 条同组复述挤出
recall@5 窗口（这正是"重复密集未整合"的真实形态：旧条目词面过时沉底），
整合折叠复述后 canonical 回到窗口。rich 档按设计就是**增益上界**（语料给出
整合最有利的形态）；上界的正当性由三面约束兜住：sparse 下界档 ≥0（注水
策略在稀疏档翻车）、golden held-out 零改写 + 非回归（不许动不该动的）、
幂等（不许靠反复跑增量刷数）。fold 计划只吃本文件的 `dup_group/role` 标签
（R4），执行器走生产原语 `gates.supersede`（取代不删文件、逐条落账）。

## 5. 幂等基准（recipe_spec §2）

整目录快照由 manifest sha 承担：套件每次跑分先对 `corpus_sha256` 现算值与
`evals/corpora/manifest.json` 的族条目对账（manifest 在场时，漂移 fail-closed
拒跑——拿未校验语料出数禁止，协议 §0）。沙盒内的幂等断言 = 第二遍 fold
对 detail 逐文件 sha 与 ledger SUPERSEDE 账行数零变化；续跑等价 = 半途中断
（fold 一半）后续跑全计划的终态逐字节等于一遍跑完的终态。

## 6. 外部效度边界（R6 同手残差声明）

出题人（语料构造）与机制判定口径（套件 expect/判据）同手（B 级同轴残差，
蓝图 §0 行 45-46）：域词/旧称/服务名由同一人挑选，"复述与查询同代、canonical
用旧称"的增益机理是构造决定而非机制发现——本语料出的是**双档对账门的参照
数字**（rich=增益上界、sparse=下界约束、golden=不触碰控制），不是自然分布
上的收益估计；跨语料外推与真实会话分布的适用边界，要等 ⑨ dedup 语料与真实
日志语料接入后另行出证。当前数字的用途=上限表 ⑧ 判据的可复跑对账（同语料
同口径下 rich/sparse/golden 三面同时成立才过）。
