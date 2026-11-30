# recipe · curriculum 盲区集 v1（蓝图 ㊼ 自动课程 · M7-G1-2）

recipe-version: v1

蓝图 §4 ㊼（行 963-977）：盲区探测器（零命中查询聚类/悬而未决问题账/过期断言
清单）→课程任务生成（⑱ 通道）→回访断言闭合。判据：闭合率 ≥50% + claim-once
（上限表·㊼；registry ㊼ 命令=`python tools/eval.py --suite curriculum`）。
冻结协议见 `evals/freeze_protocol.md`（族名=`curriculum`，本目录即族目录）。

## 1. 构造方式（R1 字面量直书 / R3 可复现）

本族语料是**字面量直书**（recipe_spec R1 的「字面量直书」分支）：唯一构造物
`blindspot_set.json`，无生成步骤、零随机自由度——同 recipe-version 重放同盲区集，
manifest sha 跨机器、跨时间逐字节稳定。

从零重建 = fresh clone 本目录（构造物随 git 入库）；逐字节校验命令：

```bash
python evals/freeze.py --check
```

同一 recipe-version 下任何内容变更都会被 manifest 对账报红（冻结纪律，协议 §1）。
消费方 `evals/curriculum.py` 每次跑分先对族级 corpus_sha256 现算值与
`evals/corpora/manifest.json` 的族条目逐项对账（status=frozen + recipe_version +
corpus_sha256），漂移 fail-closed 拒跑——拿未校验语料出数禁止（协议 §0）。

**沙盒时序注记**：语料条目的 `age_days` 是种入时的回拨天数（30=新鲜对照、
120=过期目标），**不是**语料文件的属性——冻结的是「构造规则」，运行时刻由
套件按回拨规则种入沙盒（R1 的确定性指同规则重放同盲区形态）。

## 2. 盲区集三来源（recipe_spec §5：各自成节，条数与抽取规则）

盲区集 v1 = **6 gap**（`recipe_shape` 逐源钉死，套件加载时机器断言组成漂移）：

### 2a. 零命中查询聚类（3 簇）

- **原料**：语料 7 条 detail——6 filler（词面刻意避开三个 gap 话题与对照查询，
  `age_days=30` 新鲜对照）+ 1 过期断言目标 `d-s-8080`（`age_days=120`，兼源 c
  的靶）；查询尝试账 8 行——3 簇 × 2 条零命中查询（簇内第 2 条是第 1 条的
  近义改写）+ 1 条单发零命中 + 1 条命中对照（`kind` 字段标记归属）。
- **抽取规则**（套件 detect() 的判定口径，与语料同冻结的阈值来自
  `src/memory_ecology/curriculum.py` 常量）：零命中不看历史结果，对**当前宇宙**
  复探（retrieve.search，探针窗 PROBE_LIMIT=8）——查询无词面（no-terms 早退）
  的伪零不算；零命中查询按相似度带 CLUSTER_THRESHOLD=0.72 并查集成簇，
  ≥MIN_CLUSTER=2 成簇才算盲区（单发零命中是噪声，宁缺勿滥）。
- **成带机器断言**（套件加载时逐对跑 similarity.ratio）：簇内 ≥0.72（簇不散）、
  跨簇与对单发/对照 <0.72（簇不粘连）；零命中纯净性在种入后对种入宇宙逐条
  复核（污染即 RuntimeError 拒跑——filler 词面漂移在此现形）。带位按缺省
  ngram scan 后端实测标定后冻结（R6 同手残差：换相似度后端会改带位）。

### 2b. 悬而未决账（2 个未闭合 + 1 个闭合对照）

- **原料**：3 个 handoff 任务——`task-cur-701` 落了 contract+prepare（prepared）、
  `task-cur-702` 只落了 contract（contracted）、`task-cur-703` 四步全落
  （**闭合对照**，不得被探测为盲区）。
- **抽取规则**：handoff.report 投影里未到终态（contracted/prepared/in-progress）
  的任务=悬而未决盲区；四步全落（closed）不算。悬而未决账的账面真相单源=
  ledger_events 的 handoff 账行（⑱ 通道投影，零并行存储）。

### 2c. 过期断言清单（1 条）

- **原料**：`d-s-8080`（服务部署口径：主服务监听端口 8080），`age_days=120`
  > STALE_DAYS=90。
- **抽取规则**：active 条目的 last_verified（缺位退 last_seen/created）早于
  STALE_DAYS 窗口或缺失/不可解析即过期（age 解析走 paths.days_between 单源，
  缺失按超期计——门④ 同源语义）。

## 3. 逐盲区闭合判据与任务形态（R4 标签单源）

每条盲区带**期望课程任务形态**（`task_template`，⑱ 通道闭合模板 id）与
**可闭合判据**（closure 字段：闭合动作 + 回访断言载荷）。不可闭合的盲区
不许入集（闭合率分母失真）——本集 6 条全部可闭合，闭合判定三合一（补全后
全部由套件机器断言）：

| gap | 源 | probe（闭合复探查询） | expect | task_template | closure.action | 可闭合判据 |
|---|---|---|---|---|---|---|
| gap-zh1 | zero-hit | 对外接口的限流阈值是多少？ | c-zh1 | revisit-assertion | write | 盲区不再现 ∧ probe 进前 5 ∧ 条目在场 |
| gap-zh2 | zero-hit | 画像数据能导出成什么格式？ | c-zh2 | revisit-assertion | write | 同上 |
| gap-zh3 | zero-hit | 注入的 token 预算是怎么分配的？ | c-zh3 | revisit-assertion | write | 同上 |
| gap-ot1 | open-task | 驯化阈值上调后的回归结论是什么？ | c-ot1 | revisit-handoff-close | handoff-close | 盲区不再现 ∧ probe 进前 5 ∧ handoff 状态=closed |
| gap-ot2 | open-task | 本月预算水位盘点的结论是什么？ | c-ot2 | revisit-handoff-close | handoff-close | 同上 |
| gap-st1 | stale | 主服务现在监听哪个端口？ | c-st1 | revisit-supersede | supersede | 盲区不再现 ∧ probe 进前 5 ∧ 旧条目 fate=superseded |

- `task_template` 三值就是 ⑱ 通道的三种闭合执行形态：`revisit-assertion`=
  补写回访断言（root 写面+门① ADD 账行）、`revisit-handoff-close`=沿 ⑱ 四步
  （contract→prepare→ack→outcome）补齐到 closed、`revisit-supersede`=新断言经
  gates.supersede 取代旧条目（取代不删文件，bi-temporal 落账）。
- `expect` 是回访断言 id，探针判定按检索名次（进前 RECALL_K=5 名，无词面
  模糊，单源 harness_judge.HIT_K）——词面相似度不参与判定。
- 零命中 gap 的 `probe` 必须是本簇 `queries` 成员之一、`queries` ≥2 条才成簇
  （套件加载时机器断言）。
- **规模（R5 本族声明）**：v1 = 6 gap（zero-hit 3 + open-task 2 + stale 1），
  语料 7 条 + 尝试账 8 行 + handoff 3 个。v1 不设更大下限——组成即规格
  （`recipe_shape` 逐源钉死），扩集随 v2 bump。

## 4. claim-once 语义子集（recipe_spec §5 单独标记）

`claim_once_probe: true` 标记 claim-once 语义测试条目——**v1 全集 6 条都是
claim-once 探针**：课程任务=候选任务行 claim-once（蓝图 ㊼ 机制行），每盲区
恰一行候选任务落 dream_queue（job="curriculum"），领班原语单源=dream.claim/
complete（M3-G1-1 队列侧先声，本族不重复造领班、不经第二张表）。闭合执行
严格按领走行驱动（不按本表直跑）：同一盲区被第二个课程任务重复认领、或
显式 claim_id 复用、或 complete（done）后再领，都直接违反 claim-once——
套件对三条违约路径逐一机器断言（整批领走→二遍零行 ∧ claim_id 复用被拒 ∧
done 后零再领）。

## 5. 幂等基准（recipe_spec 通用 §5 口径）

整目录快照由 manifest sha 承担（协议 §0/§1 对账，漂移 fail-closed 拒跑）。
套件内的 propose-only 断言 = generate 前后 detail 逐文件 sha 零变化（课程
任务是候选行，不写记忆面）；generate 幂等 = 二遍零新行（key 全内容派生 +
INSERT OR IGNORE，同窗重放同 key）。

## 6. 外部效度边界（R6 同手残差声明）

出题人（盲区集构造）与机制设计人（探测器/课程生成）同手（B 级同轴残差，
蓝图 §0 行 45-46）：三个 gap 话题（限流/画像导出/token 预算）、查询簇的
改写方式、相似度带位都由同一人挑选并按本机缺省 ngram scan 后端实测标定后
冻结——本语料出的是**盲区探测→课程生成→回访闭合全链路的参照数字**
（闭合率与 claim-once 违约断言），不是自然查询分布上的盲区召回估计；带位
换相似度后端会漂（宿主旗标启动即摘，套件恒跑缺省档）。合成替身口径如实
登记：冻结合成语料（dataset_placeholder=true）+ 脚本判定（非 LLM，
answering_model_placeholder=true）。跨语料外推要等真实检索日志接入后另行
出证；当前数字的用途=上限表 ㊼ 判据的可复跑对账（冻结集→任务生成→补全后
召回提升，闭合率 ≥50% 才过）。
