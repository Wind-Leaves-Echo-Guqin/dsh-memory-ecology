# 变更记录

版本号唯一权威来源：`src/memory_ecology/__init__.py: __version__`。
一致性由 `python -m memory_ecology version` 校验（八处：核心 / pyproject / plugin/package.json / VERSION.md 首条 / CHANGELOG 首条 / run_tests 横幅 / gui-v3 的 package.json 与 index.html 标题；gui-v3 两处为可选位，文件存在才查）。

---

## 未发布（v3.4.3 进行中；发版时并入对应 `## vX.Y.Z` 小节）

> 本节登记工作区已落库、随下一版发布的**输出语义变化**——受影响调用方逐条对号。

- **新增 ⑱ 内部任务集 v1 冻结交付 `evals/corpora/tasks_v1/` + 判定脚本
  `evals/task_continuation.py` + `--suite task-continuation` 自注册
  （M4-G3-1）**：60 个确定性多步工具任务（5 域 × 12 实例，每任务 5 工具步
  cmd/out/mem 三面 + 3 续跑问 current/coverage + 2 干扰 + 8 条共享底档）冻结
  于 `evals/corpora/tasks_v1/`（构造器 build_tasks.py 字面量直书零随机，随
  语料同目录入史；recipe.md recipe-version v1，按 recipe_spec R1-R6）。判定
  脚本判据 `task-continuation-internal-regression/3`（挂上限表 ⑱ 内部回归层；
  版本史：/1 原版 → /2 judge_pinned_pass 收紧为只认 pinned，见下 ② → /3
  2026-11-17 M4-G3-1 重做版 pin 断言升级四查）：N≥50 ∧ 冷/带记忆 A/B
  ≥+15pp ∧ 注入 token 相对会话一全量重放 −30% ∧ git 历史断言「判定先于
  实现提交」（/3 四查：判定基准当前字节 git 史有冻结 commit + 冻结 commit
  是 HEAD 祖先 + 逐文件磁盘字节 == HEAD 版本字节 + 冻结 commit 不携 ⑱
  实现面（freeze_isolated），recipe.md §5；judge+语料 sha256 入 receipts；
  uncommitted/drifted/co-committed 态的出数=试跑口径，receipts 带
  trial_run=true，不据其宣称达成）。
  **受影响：tools/eval.py --suite 的合法值集**——新增 task-continuation
  （M4-G3-1 授权自注册）；**套件名归一（仲裁裁决）**：同名套件曾由并行的
  M4-G3-2（evals.ab_agent，冷/带记忆 A/B runner）自注册持有，按蓝图 ⑱
  pinned 口径（任务集+判定脚本 sha256 入 receipts，audit_batch1 §4）归一为
  冻结判定基准持有方 evals.task_continuation 持名；ab_agent 的内嵌任务
  构造与自评自分属双源，归一义务（改从 evals/corpora/tasks_v1/ 取任务集、
  判定改调 task_continuation.judge_hit 出口）登记在 M4-G3-2 名下待收口。
  **该义务已收口（2026-11-17 三轮，M4-G3-2 重做版交付）**：ab_agent 重写为
  挂冻结基准的 A/B 框架面——任务集走 task_continuation._load_corpus 取数、
  判定调 judge_hit、token 尺 inject.TOKEN_CHARS、检索窗 tc.RETRIEVE_LIMIT
  四路单源；判据挂 ab_agent.CRITERIA_TABLE ⑱ 行（ab-agent-criteria/2），
  回执前缀 receipts-ab-agent-*（同上 ③）；判据边界用例与 pin 门契约入
  run_tests.py 全量门（新组 eval-ab-agent，tests/test_ab_agent.py）。
  **判定基准 pin 重收口（2026-11-17 验收）**：重做版组提交 d862fa2 曾把
  判定脚本身字节与 ab_agent runner 同批入库——冻结 commit 携 ⑱ 实现面，
  freeze_isolated 红、state=co-committed；按 recipe.md §5 以判定基准单独
  先行 commit 重冻结（只含判定脚本，判据本体零改动、CRITERIA_VERSION /3
  不变），实现面收尾 commit 晚于冻结点，pin 四查复跑全绿 state=pinned。
  **评审收口（2026-11-17 二轮，受影响调用方逐条对号）**：
  ① **CRLF 炸弹锚定**：新增仓库根 `.gitattributes`（`evals/** -text`，双向
  零转换字节往返保真）——本仓 core.autocrlf=true 曾把已入库 LF 语料的工作区
  checkout 成 CRLF（contradictions/dream-delta 等 6 个 evals 文件实爆，
  磁盘字节 ≠ HEAD blob → 逐字节 pin 假红），已全部归一回 LF（与 HEAD blob
  逐字节相等，语料内容零变化，recipe-version 不 bump）；`corpora/manifest.json`
  按现 LF 磁盘重出（旧 manifest 在 CRLF 磁盘字节上算好入库，自提交起即假），
  `python evals/freeze.py --check` 转绿并纳入 run_tests.py 全量门（新组
  freeze-check）——真实树的冻结对账从此有门拦，不再只测临时目录协议机制。
  ② **判据收紧 + 版本 bump**：`judge_pinned_pass` 由 `!= drifted` 收紧为
  `== pinned`（uncommitted 从 PASS 变 FAIL，退出码非零——只看退出码/stdout
  的消费方不再与正式达成无异），判据版本 bump
  `task-continuation-internal-regression/1→/2`（同 state 两代口径按版本串
  可分档，上轮 passed=true@uncommitted 的回执按 /1 归档）。
  ③ **回执消歧**：evals.ab_agent 回执 suite 名/文件名前缀改 `ab-agent`
  （receipts-ab-agent-*.json），与冻结基准持有方 receipts-task-continuation-*
  按名归因不混居；旧套件名时期产出的 4 份冒名回执（criteria.version=
  ab-agent-criteria/1）移入 `evals/receipts/legacy-misattributed-20261117/`
  归档，不再被按文件名扫描读到。
  ④ **回执轮换窗口按套件前缀收窄**：tools/eval.py 与
  evals/task_continuation/ab_agent 的 _prune_receipts glob 由宽配
  receipts-*.json 收窄为 receipts-<自身前缀>-*.json——共享 receipts/ 目录
  不再是同一个 50 窗，别套件跑满不再连冻结基准 pinned 回执一起删。
  ⑤ **官方分发路判据回读**：tools/eval.py _run_external 对回执
  `criteria.passed is False` 置 ok=False + ❌ 横幅（exit 1）——套件直跑路
  已 fail-closed 后，`python tools/eval.py --suite task-continuation` 不再
  在判据 FAIL 时打「完成」并 exit 0（13 个外部套件共用此消费面）。
  ⑥ **GBK 解码坑双修**：evals/harness_judge.commit_probe 与 tools/eval.py
  _commit 的 git subprocess 补 `encoding="utf-8", errors="replace"`
  （run_tests.py 同款）——GBK 码页主机上含非 ASCII 脏路径的 git status
  输出不再 UnicodeDecodeError→误报「git 不可得」（主管线 17 内置套件 +
  13 外部套件的 fail-fast 出口共用）。

- **新增 ⑱/㉟ 协调原语机制层 `src/memory_ecology/coord.py` + proclock
  EXACT/TREE 路径锁泛化 + 对外命令 `eco handoff` 工具面接线（M4-G1/G2）**：
  coord 四原语 lease(TTL 租约)/signal(回执 claim-once)/checkpoint(断点续
  跑)/watcher(mtime 签名) 落 **coord 无 CHECK 模块专表**（状态账，每
  (kind,name) 一行，迁移=条件 UPDATE 的 rowcount 库层裁判 + 一把
  proclock「coord」字节锁临界区；不落 ledger_events——sys 账 CHECK 世代
  冻结不扩枚举，watermark/dream 同一依据，coord.py 头注如实登记）。
  handoff 机制单源在 handoff.py（M4-G1 交付：四步落 ledger_events+rel 边，
  claim-once 靠 `ux_ledger_handoff_step` 唯一索引），不走 coord 表/锁。
  **口径钉死（对账注记，防按蓝图㉟ 机制行字面验收）**：交付面 =「四原语
  一账本一把锁 + handoff 独立账面唯一索引」，蓝图㉟「五原语全落 ledger 表」
  已按此修订（docs/超越SOTA蓝图 ㉟ 机制行注记）。**受影响（调用方可见）**：
  ① `eco --help` 新增三段面披露（工具面 15/运维面/兼容面，逐字节 golden
  钉在 tests/test_tool_surface.py），`handoff` 计入工具面（≤15 判据）；
  ② 新命令 `eco handoff <step>`（contract/prepare/ack/outcome/report/
  pending，协议拒绝 exit 5）；③ 跑过 coord 迁移的库新增 `coord` 表
  （coord.ensure 幂等补建，老库无世代问题）；④ `.eco/locks/` 新增路径锁
  节点目录 `paths/<sha256(realpath)[:20]>/`（x.guard/n*.guard/holder.lock；
  锁身份取 realpath——junction/symlink 解析后入键，越界防线与互斥对真实
  文件成立），sweep 死 residue 证据改名 `.swept` 归档、**不物理删除**
  （红线 1）；节点目录**无 GC、随历史用过的路径单调增长**（guard 文件的
  删除有 open-before-lock 竞态窗口，两进程各持新旧 inode 即互斥失效——
  代价如实登记，规模治理留待带协议的清理）；
  ⑤ `proclock.release_path` 返回值 None → 状态 dict（not-held/bad-scope
  如实报，scope 误用按 path 兜底另一档——评审必改：曾静默 no-op 致句柄
  泄漏同进程卡死）；⑥ coord.checkpoint_save 超限（>2000 字节）fail-closed
  拒绝不截断（评审必改：断点静默截断=残缺状态照常续跑）；⑦ **读侧 kind
  注册点**：root.py import kinds（M4-G1-2 评审必改）——root.item/items 是
  公开读侧走 store.norm_type 的必经模块，import 本模块即把 M4 原生 kind
  注册进词汇表，只 import root/store 的旁路读进程（等价 eco load/catalog/
  l1/serve 的 import 面）回读 tool-result 不再塌 semantic（覆盖边界见 kinds
  模块 docstring「注册是 import 副作用」）；⑧ **test_coord crash 场景改
  显式 now 测试缝**：ttl=1s 是秒精度串，立租落秒尾时「未到期」判定的墙钟
  余量最坏不足 1ms，2026-11-17 全量门内 early reclaim 误伤活主翻红一次
  （隔离复跑恒绿）——判据改由显式时刻驱动（coord 模块 docstring 登记的
  缝，生产调用方不传），四步验收本身不变。契约测试
  test_handoff/test_coord/test_tool_surface 已入 run_tests.py 全量门
  （同 r4-*/eval-* 条目理由：契约测试必须入组，全量门才拦得住）。

- **新增 ⑤ 矛盾参数化三档机制层 `src/memory_ecology/contradiction.py` +
  ⑤ 场景库 eval `--suite contradictions`（M3-G3-1/G3-2）**：
  `contradiction.py` = detect（零 LLM 候选带，value/negation 两类确定性
  信号，逐圈枚举）→ lint（确定性闸：self/cross-scope/no-signal/not-active/
  dedup-domain/already-filed）→ adjudicate（三档路由：audit 缺省零改写；
  human；auto 双前置=类型∈可配档 ∧ 赢家 ≥2 独立来源，identity/policy/
  convention 强制人审不可配掉，unknown fail-closed）→ apply（生效面：
  record=contradicts rel 边零 frontmatter 改写；supersede=gates.supersede+
  contradicts 边双行；生效点按在库 scope 复核同圈，跨圈 verdict 一律拒计
  failed——lint 闸可被直喂 apply 绕过，2026-11-17 评审收口）→ revert（回滚
  面，按 receipt loser 逐侧恢复，链式取代不漏不猜）。claim 类型读
  frontmatter `claim_type`（`contradiction_type` 为登记别名——冻结语料
  contradictions 的种入键，键位对齐 2026-11-17 评审；双键同场且值不一致在
  verdict receipt `claim_type_note` 留分歧注记，claim_type 优先）。
  `evals/contradictions.py` = 场景库 v1 eval：108 矛盾场景+24 负样本（外部
  失败分类学 F1-F6）冻结于 `evals/corpora/contradictions/`（recipe.md
  recipe-version v1），判据 contradictions-audit-auto/1 = 审计档零静默改写
  （detail 逐文件 sha+零 SUPERSEDE）∧ auto 精确率 ≥0.90 ∧ 每例 contradicts
  双向边+恰一条账行 ∧ lint golden 精确 ∧ 检出精确 ∧ 可逆。**语料冻结
  登记（2026-11-17）**：目录对齐 freeze.py FAMILIES 契约名（族名=目录名=
  套件名=`contradictions`，原工作项交付名 `contradictions_v1`——仅改名，
  语料文件零变化，corpus sha `0bfb8426…` 不变）后
  `python evals/freeze.py` 重出 manifest，⑤ 为第二个 frozen 族；全套件
  复跑（`python tools/eval.py --suite contradictions`，108 场景+24 负样本
  正式口径）passed=true、manifest 对账 checked=true，试跑口径解除。
  机制替身条款：套件裁决/lint 为零 LLM 脚本探针（llm_wired=false 如实带），
  接真裁决/lint 后换实现重跑两份数字并留。**受影响：tools/eval.py --suite
  的合法值集**——新增 contradictions（M3-G3-2 授权自注册，此前未注册名
  exit 2，不受影响）；**受影响：manifest 消费方**——
  `evals/corpora/manifest.json` contradictions 族条目 pending→frozen
  （带 corpus_sha256/recipe_version/逐文件 sha）。

- **新增 ④ 三因子 salience 机制层 `src/memory_ecology/decay.py` +
  `--suite decay-sweep`（M3-G3-3）**：
  salience = exp(−λt)·(1+σ·log(1+access))·(1+π·poignancy)（蓝图 §4④ 公式
  逐字实现；per-tier half-life 可配 `DECAY_HALF_LIFE_<TYPE>`，σ 与
  retrieve.significance 同式同参 σ=0.10、access 封顶 200）。**受影响：门④
  处理序（输出语义变化，调用方可见）**——`gates.review` 对全部条目的
  降级/归档判定本身逐条独立、结果不变，但**处理序改为 salience 升序**
  （decay.review_order，稳定排序+排序键 9 位量化防时钟噪声；salience 相等
  保持原读序——sa 契约 golden 的 gate4 载荷顺序靠这条保持逐字节不动）；
  salience 不同的真实库 gate4 载荷顺序会变。**受影响：eco.toml 配置面**——
  新增 `DECAY_HALF_LIFE_<TYPE>`/`DECAY_SIGMA`/`DECAY_PI` 配置键（缺省单源
  decay.py，config.py 不持第二份）；参数正性守卫（2026-11-17 评审）：
  DECAY_SIGMA/DECAY_PI 负值 fail-closed 回缺省（负 σ 大到
  1+σ·log1p(200)≤0 时门④ 排序静默翻转），σ/π=0 是合法的「该因子关掉」；
  HALF_LIFE 守卫 v>0 同前。evals/decay_sweep.py = 三因子网格
  （half-life×σ×π）+ 锚点回归（t=half_life → 时间因子恰 0.5）+ 门④ 衰减序
  对账 + 同参断言（与 retrieve.significance 公式/参数一致钉住）；判据
  decay-sweep/1。**受影响：tools/eval.py --suite 的合法值集**——新增
  decay-sweep（M3-G3-3 授权自注册，此前未注册名 exit 2，不受影响）。

- **新增 ⑨ 去重机制层 `src/memory_ecology/dedup.py` + 公开合并原语
  `store.merge_pack` / `store.replay_merges`（M3-G2-1，propose-only）**：
  流水线实为**三段+裁决**（content_fp sha256 指纹（scope 参与哈希）→ 聚类
  分档 vec/core → adjudicate 逐成员裁决 create/update/fold；裁决器可插拔，
  llm 回调缺席走脚本替身）——`dedup.candidate_band` 是独立候选带枚举原语、
  **run() 不调用**（2026-11-16 评审登记，不冒充流水线段位）。`apply()` 仅
  fold 生效（走生产 gates.supersede），生效点按在库 scope 复核 member/
  canonical 同圈（跨圈裁决一律拒并计入 failed，不静默）；update 裁决本批
  记 skipped（单事务两段式合并生效挂后继批）。**受影响（读库调用方可见的
  结构变化）**：跑过 merge_pack（建表）/replay_merges（探测）的库新增
  `merge_stage` 暂存表（DDL store.py `_MERGE_STAGE_SCHEMA`，幂等自建）；
  **受影响：tools/eval.py --suite 的合法值集**——新增 dedup（此前未注册名
  exit 2，不受影响；tools/eval.py `_EXTERNAL_SUITE_MODULES` 注册行
  "dedup"→evals.dedup，M3-G2-1 授权自注册）。**接线义务（显式验收条目）**：
  replay_merges 当前零生产调用点——接线批必须把它挂进启动/reconcile（与
  replay_pending 对账同位）后 merge_pack 才许上生产调用链。已知安全收口
  （2026-11-16 评审）：`_safe_entry_name` 拒 `:`（Windows 盘符相对路径
  绕道逐盘 cwd 越出记忆根，实测 root 在 D:、name="C:evil" 落盘
  C:\\…\\Temp\\…\\evil.md）。

- **新增 ⑧ 睡眠引擎五作业机制层 `src/memory_ecology/dream.py`（M3-G1-1，
  propose-only）**（蓝图 §3 异步档 + 上限表 ⑧ sleep-time 轴的机制层）：五作业
  consolidate/dedup/cluster/distill/profile（§3 异步档七项中「建网」已由 rel
  触发器寄生账本自动产边、「配置提案」被 ㉝ 定为 M8 批，七减二）。四件机制
  契约（tests/test_dream.py 逐条钉住）：**事件驱动增量触发**——每作业一个
  rowid 水位（dream_state），`due()` 回答「账本有没有未消费的增量」，触发方
  据此拉班；基线制（首班只立水位不回填全史——全史回填各有归宿
  rel.replay/store.replay_pending）；**幂等**——提案身份=确定性 key（作业+
  kind+主语[+动作签名/成员]，sha1 口径 paths.fingerprint）INSERT OR IGNORE，
  同窗重放零新行；计数型作业（consolidate/distill/profile）查全史非 chunk
  窗口，kill 续跑与整跑同结果；**lease**——与四门共用 proclock「gate」（写
  面同一 eco.db 单写入方不变量），争用方 {ok:false, locked:true, holder}
  零写入退出，锁 fail-open 降级在班次载荷如实带 degraded 旗；**断点续跑**——
  chunk（200 行账本增量）分事务推进、提案与水位同事务提交，`progress` 回调
  缝（serve 进度观测与测试 kill 注入共用）。**propose-only 红线**：不写记忆
  条目、不写 rel、不写四门账（不新增 ACTIONS 枚举——R4 CHECK 世代纪律），
  产出全落 dream_queue 提案队列，claim-once 消费（claim/complete，claim_id
  复用显式拒绝）；生效权在四门与人审（⑧ 整合归门①、⑨ 合并裁决归门④、
  ⑬ 人审 inbox、⑭ 门③ 槽位）。**受影响：跑过班次的库**——新增
  dream_state/dream_queue 两表+索引（首次写路径惰性 ensure，非账表不进
  ledger._SCHEMA）；既有读写路径零变化。已知边界（docstring 如实）：消费端
  接线（门④ merge_candidate 读取/门③ 槽位人审/插件 serve 触发器）与配置面
  （阈值常量在场，eco.toml 键开config._ALIASES 同批）属后继批；claimed 僵尸
  界（无超时回收）与 done 行无轮换如实登记；dedup/cluster 窗口为 chunk 内
  touched 集（跨 chunk 不聚合——带枚举欠采不是误报）。
- **新增 ⑧ 双档对账门套件 `--suite dream-delta`（M3-G1-2）**（evals/dream_delta.py
  新文件 + evals/corpora/dream-delta/ 语料 v1 冻结交付：recipe.md + rich.json/
  sparse.json/golden.json + evals/corpora/manifest.json（`python evals/freeze.py`
  生成，dream-delta 为首个 frozen 族）+ tools/eval.py
  `_EXTERNAL_SUITE_MODULES` 注册行 "dream-delta"→evals.dream_delta）：
  duplicate-rich 档（增益上界，10 重复组+4 单例+8 filler）与 duplicate-sparse
  档（下界约束，2 重复组+6 单例+8 filler）同 recipe 分节构造，golden held-out
  集（6 条，不在任何 dup_group）两档各自种入；每档整合前/后 recall@5 同表
  同配方对账（默认配方、hit_stats 恒 {}），判据 dream-delta-dualtier/1=
  **rich Δrecall@5 ≥+5pp ∧ sparse ≥0 ∧ golden ≥0（非回归+逐文件 sha 零改写）
  ∧ 幂等（第二遍 fold 逐文件 sha 与 SUPERSEDE 账行零变化）∧ 续跑等价（半程
  fold 后跑全计划终态逐字节=一遍全程）∧ fold 计划经生产 gates.supersede
  全执行**；不成立回执如实带 passed=false（直跑 exit 1）。注水阀（recipe.md
  §4）：组内逐字节相同对占比与同指纹对占比上限=0，套件加载语料时机器断言，
  超限拒跑；manifest 在场时逐项对账（漂移 fail-closed 拒跑，协议 §0）。
  **引擎适配条款（2026-11-16 升级裁定；2026-11-17 随 M3-G1-1 引擎落地闭环）**：
  整合执行器可插拔（`--consolidator` 二选一），缺省已切为
  **dream-engine-consolidate**（dream 五作业消费账本增量出 deep-consolidate
  提案 → dream_queue claim-once 消费 → 语料 dup_group 标签裁决 fold 内容 →
  gates.supersede 生效；增量面=评测脚手架 gate1 ADD 每主语 3 行
  （=dream._CONSOLIDATE_MIN 触阈），先基线后增量，行数随回执
  events_seeded 如实入账）——⑧ 由引擎执行器出数（M3 done 判据）；fold 协议档
  （fold-plan-supersede=冻结 fold 计划直执行，归因对照）经
  `--consolidator fold-plan-supersede` 出数，两份 receipts 并留。实测
  （2026-11-17，两执行器同数字）：rich +35.71pp / sparse +0.00 / golden 两档
  +0.00，判据 PASS；引擎档另出班次账（基线/夜班提案数/claim 消费/队列
  幂等=第二班零新提案），fold 协议档先于引擎落地（2026-11-16）的
  engine_wired=false 数字同在 receipts 轮换窗内并留。**工作项 ask 路径笔误登记**：
  工作项文件清单写 `evals/corpora/dream_v1/`，与冻结契约（freeze.py FAMILIES
  钉死族名=目录名=套件名，test_freeze_manifest.py 同串互证）冲突，按裁定落
  `evals/corpora/dream-delta/`。**受影响：tests/test_freeze_manifest.py**
  ——`test_missing_corpus_root_equivalent_to_empty` 的「build_manifest(None)
  ≡空根」断言夹带「默认根为空」前提，该前提随首个冻结族合法交付到期
  （默认根现在含 frozen 的 dream-delta，两 manifest 必然不同，实测变红）；
  对照改为显式空临时根，「缺根 ≡ 空根」原意保留（仅动该函数，2026-11-16
  升级裁定授权）。**受影响：tools/eval.py --suite 的合法值集**——新增
  dream-delta（此前未注册名 exit 2，不受影响）。

- **新增 ㉚ abstract/overview 睡眠派生 `src/memory_ecology/distill_md.py`
  （M3-G1-3）**（蓝图 §4㉚ 机制行「abstract/overview=睡眠引擎派生（hash 稳定
  才发布）；两通道组装」+ 上限表 ㉚ 行）：四档披露只有中间两档需要派生
  （catalog 档=目录自身、full 档=正文自身，无派生面）；派生算子**单源复用
  inject.tier_payload**（不另写第二套切句/装帽——发布物 text/hash 与两通道
  当席派生逐字节同值，后继换源时 tier-accounting 曲线不漂，
  tests/test_tier_accounting.py 曲线复验钉住）。两道 fail-closed 门：**hash
  稳定门**（同条目同档派生两遍 text/hash 不一致 → 两档都不发布——当前派生
  是确定性纯函数由构造恒过，门在场的意义=派生面将来换血（门③ LLM 摘要）
  时「不稳不出盘」仍是机制）与**内容寻址发布门**（派生 hash 与已发布文件
  一致 → 不发布零字节改动；不一致/缺席 → 原子写；发布物不带时间戳，同内容
  重发逐字节相等）。边界（docstring 如实）：不落账（ACTIONS 枚举不扩——
  落账接线属后继项）、不接线（inject 组装当席派生语义零变化，发布物缺席
  fail-open 回当席派生）、不删文件（孤儿发布物只 report stale，处置留后继
  裁决）、readonly 根不出盘（同构返回形状）。**受影响：无**——纯新增原语
  （`.eco/tiers/` 派生视图目录树，可整目录删建非第二真相源），既有读写路径
  零变化。

- **新增 ㊱ 变更影响分析套件 `--suite blast` / `--suite blast-radius`（M2-G3-1）**
  （src/memory_ecology/impact.py + evals/blast.py 新文件 + tools/eval.py
  `_EXTERNAL_SUITE_MODULES` 注册两行）：edit 下游闭包五层（记忆→技能→物化
  视图→激活层→挂载会话）+ markdown 报告 + 受影响视图自动重物化——报告且
  修复（对 Trail-Code 只报告的超越；impact.run 一体面）。闭包零新存储，全部
  从既有账面派生（rel 四类记忆边无向 BFS / TYPES 技能词汇 / materialize
  scope 索引反向查 / inject_event 激活账 / corroborates+激活行的挂载会话）。
  判据 blast-closure/2（/1 时声明圈不在沙盒语料、「局部编辑只重物化本圈视图」
  判据真空——2026-11-16 评审补 circles.json 声明空圈钉子，materialize 显式
  scopes 不再被声明圈放大）：闭包 golden ∧ 报告 golden 逐字节 ∧ 宇宙外 id
  fail-honest ∧ 重物化 e2e（编辑→报告→重物化→catalog 已变断言）∧ 局部编辑
  只重物化本圈视图 ∧ index.json 清单守护；不成立回执如实带 passed=false
  （直跑 exit 1）。**命名不一致登记**：registry ㊱ 正名命令=`--suite
  blast-radius`，工作项 M2-G3-1 冻结的最小验证命令=`--suite blast`——两名
  都注册（别名注记随注册行），裁决 2026-11-16。**受影响：tools/eval.py
  --suite 的合法值集**——新增 blast 与 blast-radius（此前未注册名 exit 2，
  不受影响）。

- **新增海消融对照套件 `--suite sea-ablation`（M2-G3-2）**（evals/sea_ablation.py
  新文件 + tools/eval.py `_EXTERNAL_SUITE_MODULES` 注册行）：记忆海 开 vs 关
  双流对照——同一配方同一引擎、唯一变量=候选宇宙是否含海面（off=detail 宇宙
  生产现状语义 / on=detail ∪ 海宇宙），海题 Δrecall@5 对照表入 receipts
  （`ablation_table`，海开启价值的第一份可跑证据）；外加 sea.search 生产通道
  e2e 探测（唤醒计账）与 setup 前提断言（gate4 入海账/宇宙分离）。判据：
  海题 Δrecall@5 ≥+50pp ∧ 对照组非劣 ∧ 通道探测/setup 全绿；不成立回执如实
  带 passed=false（直跑 exit 1）。**受影响：tools/eval.py --suite 的合法值集**
  ——新增 sea-ablation（此前未注册名 exit 2，不受影响）。

- **新命令 `eco memory-trace`：条目来龙去脉谱系面 + `--suite multihop` 注册
  （M2-G2-2，R9 §3.2 / 蓝图 §4③ ③）**（src/memory_ecology/cli.py
  `cmd_memory_trace` + `sub.add_parser("memory-trace", aliases=
  ("memory_trace",))` + `_DISPATCH` 双键；evals/multihop.py 新文件；
  tools/eval.py `_EXTERNAL_SUITE_MODULES` 增 `"multihop": "multihop"` 注册行
  ——注册随 6ab8676 落，与 blast/sea-ablation 注册同类）：memory-trace 输出
  一个条目的上游来源链（up）+ 下游影响面（down），方向对读 rel 五边
  （superseded_by src=旧/dst=新、derived_from src=新/dst=来源，ident 落在
  哪端 other 就是对端）；数据单源=rel.trace，**只读观测零写、不进 hit 账**
  （谱系查看不是检索命中）。id/name 双身份合并去重（superseded_by 的 src
  存文件名而条目面可能只认 fm.id，单查漏边——store.items_true_at 同款
  纪律）；rel 表不在场 → 空边返回但出 `rel_available=false` + `reason` 旗
  （fail-open 空值与「真没有谱系」两种形态可分）。`--limit`=单身份边数上限
  （默认 200，双身份合并去重后至多 2×limit）。multihop 套件=③ 双对照 eval
  （graph-deep vs dense vs BM25-only 三流同窗口，hit@1 主轴：vs dense
  ≥+7pp ∧ vs BM25-only ≥+10pp 两对照同时成立 + 时点断言 + 默认模式延迟
  不破；语料 multihop-synth/2 字面量冻结 sha256 入回执；`--limit`=任务表
  切片，正式口径恒跑全任务表）。**受影响：CLI 使用方**——新增子命令（既有
  命令零变化）；**受影响：tools/eval.py --suite 的合法值集**——新增
  multihop（此前未注册名 exit 2，不受影响）。
- **新增引擎侧两级图检索原语：hop 局部扩张 / deep PPR（M2-G2-1，蓝图 §4③ /
  上限表 ③ 延迟判据）**（src/memory_ecology/graphsearch.py 新文件）：一级
  `hop()` 默认路径——从查询种子沿 rel 边走 HOP_DEPTH 层邻域扩张
  （HOP_EDGE_CAP 封顶），全图迭代**结构上不在场**（「默认路径上不做 PPR
  全图迭代」的本体防线，测试钉住 hop 调用链摸不到 `_ppr_scores`）；二级
  `deep()`=graph-deep 配方（opt-in 专属）Personalized PageRank 幂迭代——
  deadline 硬闸（PPR_DEADLINE_MS=300）**只约束迭代段**，超闸返回已扩散的
  部分排名 + `deadline_hit` 旗，闸前的种子提取（O(items) 全扫）与装载建
  邻接（PPR_MAX_EDGES 有界、闸前不可中断）不在硬闸管辖——<300ms 不是端到
  端机械保证，端到端口径=「迭代段硬闸 + 装载有界」的组合（2026-11-16 评审
  收口降档）。查询种子缓存配方专属：只有 deep 读写（(词面, 圈, 语料指纹)
  → 种子集，FIFO 有界），hop 调用前后缓存零变化（测试钉住）；语料指纹含
  条目集与条目内容变形（等量重写也失配重算）。边界如实：import 零副作用
  （不注册检索通道、不改引擎旋钮，后继接线以通道契约签名挂入）；图在宇宙
  内闭合（rel 边端点经条目别名表映射，映射不到的外点舍弃）；五边同权双向
  （v1）且 invalid_at 非空的失效边不走（RESTORE 回滚后的取代关系不再扩散）；
  读侧 fail-open（连接打不开/rel 表不在场/查询失败 → 空排名 + LAST.reason，
  绝不抛）。**受影响：无**——本批纯新增原语，引擎通道/CLI 均未接线，无
  既有调用方。
- **新增 rel 双时态关系图（M2-G1-1，蓝图 §4③ 五边 valid_at/invalid_at）**
  （src/memory_ecology/rel.py 新文件）：**账本的物化视图，不是第二真相源**
  ——边的唯一事实源=ledger_events 既有动作账行，gates 动作零改动，产边两
  只手：`ensure()` 把 AFTER INSERT 触发器建进 eco.db（触发器随库文件持久，
  此后任何进程落 SUPERSEDE/RESTORE/REFER 账行都自动产边，含不 import 本
  模块的旧版代码/裸 SQL 写方）+ `replay()` 从账行重放重建有账行的两类边
  superseded_by/corroborates（对触发器缺席期写入的存量补齐 + 「重放→逐位
  一致」验收判据本体；手工三类边无账行，replay 原位保留不抹）。触发器 SQL
  版与 Python 解析版是同一套口径的两份执行体（改动必须两边同步，重放一致
  性断言钉住——hit_agg「触发器增量 + 回退聚合」同款）。双时态三列语义钉
  死：ts=记账时间（transaction time）、valid_at=有效时间起点（superseded_by
  取 supersede 的 invalid_from——「端口上周就换了，今天才记」两类时间分离
  可查）、invalid_at=有效时间终点（''=仍然成立；由 RESTORE 落，回滚日之后
  时点查询重新判真）；true_at 只走有效时间轴，记账时间绝不混入判据。五边
  KINDS（superseded_by/corroborates/derived_from/merged_into/contradicts）
  只在 Python 侧校验不烘 CHECK（ledger CHECK 世代教训不重演）。**接线边界
  如实**：ensure()/replay() 的生产常驻调用点（reconcile 尾部/root.connect）
  不在本项文件清单——先原语后接线（同 WritePipeline 节奏），对库跑过一次
  ensure 后即永久具备自动产边能力。**受影响：读库结构的调用方**——跑过
  ensure 的库新增 rel 表 + 触发器；其余既有读写路径零变化（纯新增面）。
- **新增记忆海原语面（M2-G1-2，R9 记忆海 / 蓝图 §7）**（src/memory_ecology/
  sea.py 新文件）：海面=同一 store 的投影，**零并行存储**——海条目就是
  detail frontmatter 格式（R9 拍板 #2 新枚举 `status: sea`），住
  `memories/sea/<scope>/<yyyy-mm>/` 树（拍板 #1 新建，不改造 archive/）；
  入海（sink）/提回（bring_up）是**移动不是复制**（单一副本随之换位），账
  走 eco.db 既有 gate4 枚举（dormant→demote / archived→archive / 提回→
  bring_back），不新增动作枚举、不动 ledger.py；本模块零建表（eco.db 整个
  不在场海照样可读可检——「sea 内容皆账本/FS 派生」正面判据钉住）。**海里
  默认不进上下文**：catalog 物化永不包含海条目（status: sea ≠ active，
  root.items() 只读 detail 树，海条目根本不进 catalog universe）；进上下文
  唯一通道=显式检索命中 + hit 计账（唤醒）。检索单源：海检索走 recipe
  （默认配方名 sea）→ retrieve.search 混合引擎（不另立海专用路径、不建
  sea_embedding 表）。面归属 `is_sea` 双钉缺一不可（status: sea ∧ 文件位于
  memories/sea/ 树下；只改 frontmatter 不挪位的「假海」与只挪位不改状态的
  「漏网」都不算海，fail-closed 隐身，漂移态经 search 账 drifted 计数可见）。
  **受影响：消费条目树/catalog 的调用方**——memories/sea/ 出现新目录树与
  新 status 枚举 sea；catalog 输出不含海条目（原过滤语义照常，海不进
  universe）。已知边界（docstring 如实）：门④ 第三去向与 `eco sea` CLI、
  海宇宙进 mem_fts 词面索引、「唤醒 N 次提回」的 N 判定与自动触发属后继
  接线（词面通道对海宇宙「咨询了但宇宙过滤后为零」如实出账，实际排序由
  scan 通道承担）。
- **store.py 新增段：items_true_at 时点条目宇宙 + one_line 自由文本收口
  （M2-G1 配套）**（src/memory_ecology/store.py）：① `items_true_at(items,
  conn, at)`——detail 行宇宙中在时点 at（YYYY-MM-DD）事实仍成立的子集，
  判据单源=rel.true_at 有效时间轴（superseded_by 边：旧事实从 invalid_from
  起不成立、RESTORE 回滚后恢复）；rel 表不在场/连接打不开 → **原样返回**
  （fail-open——派生索引缺席不缩小可见宇宙，绝不因图数据缺失把条目判假）；
  条目身份 **id/name 双查**（superseded_by 的 src 是文件名，单查 fm.id 会在
  id≠文件名时漏边、被取代条目留在宇宙）。**受影响：采用本原语做时点查询
  的消费方**——条目宇宙按 `at` 收窄（被取代且未回滚的条目出宇宙），属显式
  选择的查询语义变化；不调用则可见宇宙零变化（本批纯原语，生产接线随后继
  批次）。② `one_line(value, cap=80)`——自由文本收口成单行安全标量（\r\n
  与控制字符剥净、空白折叠、截断）：dump_frontmatter 逐行拼接、parse 后后
  键覆盖前键，reason 带 \n 即 frontmatter 键注入——'scope: global' 可把圈
  内条目越权放宽（2026-11-16 评审实测跨圈泄漏）；凡写进 frontmatter/账行
  note 的自由文本必须先过这里，全被剥净 → ""（调用方决定回退值）。
  **受影响：直接写 frontmatter/账行 note 的调用方**——自由文本不再原样落
  盘（换行/控制字符被剥）；本仓生产写点已接线：sea 的 sink/bring_up reason
  与 gates 的 supersede `reason`/`invalid_from` 都过此收口（6ab8676：
  invalid_from 另做 YYYY-MM-DD 日期形校验，垃圾入参显式拒绝
  bad-invalid-from）。

- **检索扩展通道出境自滤机制化 + no-terms 早退出旗（M1-G2-4 接线前收口）**
  （src/memory_ecology/retrieve.py `_channel_scope_guard`/`_call_channel`/
  `search` no-terms 分支）：① 通道 fn 收到的 items 改为在**调用边界**按
  scope+global 预滤（与融合输出侧同一谓词；scope=None 全宇宙口径不过滤、
  输出侧同）——原「必须出进程先自滤 scope+global」从 register_channel 契约
  末条的纯文档责任升为机制层（唯一咨询点强制，直接写 `_CHANNELS` 的调用方
  同受覆盖；被弃置的超时线程持有的同为预滤后列表）。② 咨询 fn 改为**线程
  起跑前快照**进闭包——起跑与执行之间同名 re-register 不再偷换本次咨询的
  配方（TOCTOU 收口）。③ no-terms 早退（纯 kana/纯符号查询）degraded=False
  → **True** + reason 讲明「查询形态的伪零，不是真没有」——早退先于一切
  通道，伪零与「小库 scan 兜底的真没有」两态可分。
  **受影响：扩展通道实现方**——通道拿到的 items 不再是全宇宙（scope 给定时
  只剩 scope+global），通道侧自留的自滤代码降为纵深防御；scope=None 口径的
  出境红线仍须通道自带或调用方显式给 scope（残余窗口如实写明于
  `_call_channel`/register_channel 注）。**受影响：消费 `degraded`/`reason`
  的调用方**——纯 kana/纯符号查询从「无旗零命中」变「有旗零命中」。
- **写管线原语收口五件（M1-G4-3 接线前，robustness 实探收口）**
  （src/memory_ecology/store.py `WritePipeline.deposit`/`commit`/`flush_md`/
  `replay_pending` + fts_index.py `upsert`/`remove` docstring）：
  ① deposit 新增 root.readonly 阀（已标记只读的根——root.json 在场而自证
  失败：损坏/schema 不匹配/探针不可写——在开库前拒绝，载荷与 cli.cmd_deposit
  的 readonly_payload 同一对象同形状；无 root.json 的裸根不在此阀，原语沙盒
  形态照旧）；② commit 水位改在提交**成功后**清零（修复前先清后提，commit
  抛错即丢行数账、未提交行滞留到 close 隐式回滚）；③ flush_md 排空 DELETE
  失败由裸抛改为同形状吸收（md 已落盘、暂存行原样保留，replay_pending 幂等
  排空——修复前是全类唯一外扔 sqlite3.Error 的账面写点）；④ replay_pending
  暂存表空 → **零扫描**（.done/.rejected 历史无界累积不进常态对账）；
  ⑤ 锁窗契约文档化（缓冲窗口=未提交事务持 WAL 写锁，serve 常驻接入必须批末
  即 flush 或写面独占——robustness 实探第二连接 3.4s 撞 database is locked）
  + fts_index.upsert/remove 不 commit 契约显式化（事务边界归接线方）。
  **受影响：管线直投调用方**——已标记只读的根从「静默写成」变「readonly 拒绝
  回执」（cli 同款，exit 3）；**受影响：消费 commit 返回值/捕获 flush 异常的
  调用方**——失败形态从抛错变回执/留批（②③）。
- **replay 恢复路径窄扫：消费指纹归集表 candidate_consumed（M1-G4-3 接线前
  收口 ③ 裁决方案②，2026-11-15）**（store.py `mark_consumed` 加可选
  `conn`/`fps` 参数 + `_collect_fps`；ledger.py `_SCHEMA` 建表；gates.py
  门① 调用点显式传 conn+fps）：带暂存行的恢复对账从**全读历史
  .done/.rejected**（无界累积）改为窄扫——已消费指纹从归集表直取，只读活
  pending 文件；语义与「已消费的候选不得复活/静默排空不重写」**逐字节一致**
  （裁决否决 mtime 截窗——那会翻转同 fp 重投语义）。mark_consumed 带 conn
  时归集**先提交、改名后行**（「已改名必已归集」；「已归集未改名」是良态：
  指纹仍在活文件里、在场判据与门① 整合照常），归集失败整批不消费
  （fail-closed，下轮重试）；conn=None 行为与旧版逐字节一致（fail-open）。
  fps 参数收调用方**单遍读**的指纹产出（gates 门① 主循环已读过，v3.4.2
  热点 9 不回归——钉测 test_gate1_reads_in_scope_files_once 把过关门）。
  归集表空而已消费文件在场（老库升级首跑）→ replay 退回全扫并**回填归集表**
  （一次性自愈，此后窄扫）。评审必改补强（S_eff=73，同批）：回填**中途失败
  显式回滚保空表**（INSERT OR IGNORE 只防约束冲突不防中途错，部分行静默坐表
  = 窄扫把缺口当已覆盖、同 fp 重投复活窗口——修后下轮仍全扫宁滥勿缺，钉测
  test_replay_backfill_midway_failure_rolls_back_to_empty）；归集表读取挂进
  「有暂存行」门内（表无剪枝、200k 行探针实测 ~62ms/次，空暂存表的常态对账
  付不起——修后同探针 0.1ms，「零扫描」名实相符，钉测
  test_replay_empty_stage_never_reads_consumed_table）；归集表**剪枝边界登记**
  见 replay_pending docstring 与 ledger._SCHEMA 注；升级时序三态统一走
  **升级水位机制**（评审必改 S_eff=88 本体 + S_eff=83 宿主收口，态②缓解
  落地——原「M1-G4-3 接线前置条件」纸面登记升格为代码）：水位缺行
  （watermark 表无「replay.backfill-done」行）一律**首跑强制全扫**，验完
  （已消费文件无一读失败 ∧ 回填成功或无可回填）才与回填行同事务落水位——
  态②（带 conn 消费先于首次 replay，升级前历史指纹从未回填）的复活窗口
  关闭且**可检查**（SELECT 1 FROM watermark WHERE name=
  'replay.backfill-done'），不再依赖「接线时记得做」。宿主是 ledger._SCHEMA
  的 **watermark 无 CHECK 专表**而非 ledger_events：后者的 CHECK 烘在
  CREATE TABLE（SQLite 不改既有表约束、_migrate 只补列不重建），R4..2dd7ed5
  代码创建的库冻结在 12 动作世代——曾落 sys 账的版本在老库群 INSERT 永久
  IntegrityError 且被吞（S_eff=83 老库端到端实测：全扫/回填照常、水位永不
  落地、事务存活，「此后窄扫/可检查/每库至多一行」三声明对老库群为假）；
  改落专表后新表随 open_rw 在既有库补建，三声明对全部库群成立，失败形态
  仅剩连接已坏等瞬态。
  **受影响：消费 ledger_events sys 账的调用方**——sys 账**不再**有新 kind
  （ACTIONS 保持 12 写入点；曾短暂收编的 replay.backfill-done 已撤）；**受
  影响：读库结构的调用方**——新增 watermark 表（name PK + ts，每库每名至多
  一行，首跑 replay 后出现）。
  已知边界（如实写明，replay_pending docstring）：
  conn=None 的消费不进归集表且表非空时窄扫探测不到缺口（生产唯一调用方
  gates 显式传 conn，缺口只在直调场景）；pending/archive 是预留槽位，未来
  写文件的机制须同步记归集表。
  **受影响：mark_consumed 调用方**——新参数可选、缺省行为不变；**受影响：
  replay_pending 直接调用方**——归集回填失败会 **rollback 整个事务**（进函数
  不得持有需保留的未提交写，docstring 契约；生产接线 replay 前置在 reconcile
  门① 写面前跑，自洽）；其余 replay 语义零变化（只变扫描面与失败收敛；
  退出码/回执键不变）。
- **新命令 `eco inject`：注入两通道组装（M1-G3-2，蓝图 §3/§4㉚/上限表㉔）**
  （src/memory_ecology/inject.py `assemble`/`seal`/`route` + cli.py
  `cmd_inject`）：稳定前缀（charter + 目录段，逐段内容寻址 hash 封存）+
  append-only 尾段（标注行 → 升档披露 → 前缀降段）+ 预算路由器（默认
  DEFAULT_BUDGET_TOKENS=500；≤0=显式关闭=全员升满档）+ 四档披露
  （catalog→abstract→overview→full）。输出 schema=1；accounting 分列
  resident/on_demand/tier/overhead（总注入账对表 ㉔）。`--prefix-manifest`
  给出上轮 `inject.seal()` 封存账时逐段核对：内容变了或未封存的段降尾段并
  显式标注，前缀保持封存时的字节（V4 回路；CLI 收 JSON 串，serve 的 params
  原生收 dict，一条校验两通道覆盖）。`--query` 给出时宇宙排序走与
  `eco search` 同一条混合检索路（degraded/reason 透账）；`--no-log` 只读
  探测。**受影响：宿主注入面**——注入组装的唯一入口，spawn 税主收款方；
  **写面只有 inject_event 一行**（readonly 根不落账照常出载荷）。
- **新常驻面 `python -m memory_ecology.serve`：JSON-RPC 薄壳（M1-G3-1）**
  （src/memory_ecology/serve.py）：stdio（stdin 每行一请求/每行一响应，EOF
  退出）与 HTTP（`--http --port N`，**只绑 127.0.0.1**、Host 精确校验防 DNS
  rebinding、1MiB 限长 + slowloris 读超时）双传输。方法白名单 = 注入热面
  只读命令（version/health/stats/circles/circles-stats/route/catalog/load/
  search/l1/charter/inject）；**写面命令（deposit/gate/migrate/circles-write/
  pack）不进白名单**——门/迁移有进程锁与账语义，网络面每少一个写方法少一寸
  攻击面。result 与 CLI stdout 是**同一 dict**（调 cli.cmd_* 同一函数、默认值
  从 build_parser 反射单源），协议错误走 -32700/-32600/-32601/-32602/-32603，
  params 未声明键报 unknown params、显式 null 回落 CLI 默认值（与「CLI 不带
  该参数」同义）。**受影响：宿主高频读面**（目录/l1/检索/inject）——可挪到
  常驻进程摊平 spawn 税（验收口径：单查询附加开销 <1ms，tests/test_serve.py
  钉住）；一次性 `eco <cmd>` 零改动，无强制迁移。
- **正文链路控制字符/ANSI 转义清洗（M1-G3 评审必改）**（**修改面**——本批
  diff 实改四处：src/memory_ecology/paths.py 新增 `strip_ctrl`、store.py
  `load_detail` 读取时清洗、cli.py `cmd_load` 直读清洗、inject.py
  `charter_text` 正则扩 C1 段；**继承面**——本批零改动，随 load_detail 的
  清洗自动生效：inject.py `derive_tier` 经 root.items()→store.load_detail
  的行继承（inject.py:230），catalog/search/l1 等吃 items 的读面同款）：
  charter 面已修的同一漏洞类（漏洞扫描低#8）此前
  只修了 charter 一段——deposit 到注入载荷的正文链路全程不洗，\x02/\x1b
  （ESC ANSI）原样透传 load body、catalog 行、inject 前缀/尾段（三条证据与
  修后口径钉在 tests/test_regressions.py `test_body_chain_strips_control_
  chars`）。清洗口径：\x00-\x08/\x0b-\x1f/\x7f/C1 段 \x80-\x9f 逐段折成单个
  空格，**保留 \t 与 \n**（正文合法多行——与 charter「法则单行」连 \n 一起
  折的口径差异写在 paths.strip_ctrl docstring）；pending/detail 文件是候选
  暂存与磁盘副本、不是 wire 面，落盘原样不改。C1 段（U+0080–U+009F）为收口
  评审 security 视角扩段：\x9b/\x9d 是单字符 CSI/OSC、\x85 是 NEL，8-bit 形态
  不需要 ESC 引导即可混淆 wire 面，deposit 来源（模型输出/外部投喂）经此同样
  能夹带转义序列；inject.py `charter_text`（法则单行契约，连 \t\n 一起折）
  同批扩段。C1 用例钉在 tests/test_regressions.py `test_charter_strips_
  control_chars` 与 `test_body_chain_strips_control_chars`（后者扩 \x9b/\x9d
  过 load/catalog/inject 四面）。**受影响：消费 load/catalog/search/inject
  载荷的调用方**——正文真含控制字符（含 C1 段）的条目，以上各面文本字节会变
  （清洗后）；
  判重口径：detail frontmatter 自带 fp 的条目（门① 落库即写）不受影响，无
  fp 老条目的 fallback 指纹改从清洗后正文算，只在正文真含控制字符（含 C1 段）
  且原样重投时错位一次（重投落新 fp 后照常判重，自愈）。
- **扩展通道调用挂起护栏（M1-G3 评审必改，真实通道接线前硬门槛）**（src/
  memory_ecology/retrieve.py `_call_channel` + 常量 `CHANNEL_TIMEOUT_S=10.0`、
  `CHANNEL_BREAKER_K=3`）：通道契约此前只兜异常与返回形违约，兜不住挂死——
  挂死通道会把 search 无限阻塞（serve 的 ThreadingHTTPServer 线程无上界，一个
  挂死通道钉死一个 worker、请求永不返回且无账可查）。现在扩展通道调用跑在
  daemon 线程、join(CHANNEL_TIMEOUT_S) 收口：超时通道本轮缺席并落
  `channel_errors`（"timeout: …"，与调用异常同出口可归因），检索照常出结果；
  被弃线程残留到进程退出、**弃置不撤销 items 交付**（被弃线程稍后完成仍可能
  外送进程外——数据出境窗口，scope 自滤责任不因弃置消失）等边界如实写在
  _call_channel docstring。契约文档同步注明**显式 scan 降级档不咨询扩展通道**（降级档上
  已注册未跑在 channels/channel_errors 两处皆无，与未注册不可分）。
  **受影响：register_channel 通道作者**——正道是通道内部自带超时快进快出；
  且单次检索的通道延迟随注册通道数**线性叠加**（逐通道串行咨询，最坏
  N×护栏秒，_search_hybrid docstring 注——接线远程通道前按这个界定预算）；
  **消费 channel_errors 的调用方**——新增四形态（默认零通道注册，现行行为
  零变化）：`timeout: …`；BaseException 击穿真类名（如 `SystemExit: 2`；
  Exception 兜不住的异常旧实现落 (None, None) 被当「成功零命中」假披露进
  channels——补洞收口，缺席不假装）；`熔断: …`（连续超时 CHANNEL_BREAKER_K=3
  次后该通道不再被咨询——弃置线程无界增长封顶在 K 个，re-register 复位恢复，
  跳过也落账，缺席不假装）；`TypeError: 返回形违约——期望 list/tuple id 排名`
  （isinstance 显式判形收口：None/0/"" 等假值旧实现经真值判别被当「成功零
  命中」**假披露进 channels**，现改判违约账；合法空列表照常披露——
  「没注册/零命中/失败」三态可分）。
- **`eval.py` 回执 `mode` 改实跑自证**（tools/eval.py `_run_pass` /
  `build_receipts`，评审必改收口）：旧版回执硬钉 `mode="fts"`（caliber_notes
  同款「词面检索 fts 档」），而 eval 全文不建 FTS、不传 conn——M1-G2 后默认
  hybrid、沙盒无 FTS 索引时实跑落降级 scan 档，回执谎报档位（env 侧摘宿主
  旗标只堵了半边，字段侧在此收口）。现在 `_run_pass` 逐题收 `retrieve.search`
  的 `meta["backend"]`，`mode` 从逐题账推导：单档如实记、混档显式
  `mixed:<档位>` 并置不挑一个谎报、推导不出（meta 契约出口失守）→ 空值由
  `validate_receipts` 按缺必填拦下，绝不静默发布坏回执。**受影响：消费主管线
  回执 `mode`/`tasks` 字段的调用方**——mode 取值变为实跑档位（现行沙盒
  =scan；种子/建库面接 FTS 后自动翻 hybrid），逐题记录新增 `backend` 键
  （扩展字段，契约只校验必填不封顶）。
- **`eval.py --suite` 新增外部套件分发**（tools/eval.py `_external_suites` /
  `_run_external`，M1-G4-2 授权改动；evals/__init__.py 未动）：`--suite`
  的名字全部命中**显式分发面** `_EXTERNAL_SUITE_MODULES` 时逐套件独立临时
  沙盒跑分——4 对映射：`longmemeval-s`→evals.longmemeval（唯一不等名映射，
  模块名不带档位后缀）/ `longmemeval-v2`→evals.longmemeval_v2 /
  `halumem`→evals.halumem / `ablation`→evals.ablation（实现在 evals/ 各模块，
  共享判定器 evals/harness_judge.py；数据缺位 fail-closed，pinned sha 不符
  不出数）。**受影响：`--suite` 传未知名**——不命中显式分发面（含别名拼写
  `halumem_s`、裸模块名 `longmemeval`、混内置套件 / all）一律回主管线
  exit 2，不猜、不静默跳过（评审必改：初版按连字符→下划线 import 成功即
  准入 + `removesuffix("_s")` 别名回退，未注册名照跑、回执 suite 标签与
  输入不一致——已收紧）。**受影响：已注册名模块坏**（import 失败 / 无
  `run()`）——不再谎报「未注册套件」exit 2，改为 RuntimeError 带真因 →
  ❌ exit 1。smoke / all 主管线零改动；`--limit` 为新增旗标，仅外部套件
  分发生效。**受影响：外部分发下 `--out` 语义**——收**回执目录**（套件
  自装配 receipts-<套件>-*.json 文件名），与主管线（回执文件路径）相反；
  传文件路径 / `.json` 后缀在进沙盒跑题前 fail-fast exit 2 带指引（不再
  是 WinError 183 被泛 except 包成「套件失败」exit 1 的误导报因）。
- **`eval.py` / `evals/ablation.py` 启动红线加摘 `MEMORY_ECOLOGY_SEARCH_BACKEND`**
  （同 bench.py 批次；评审必改）：宿主设 scan 时旧版 eval 回执硬钉
  `mode="fts"` 却真跑 scan 降级档、ablation 阶梯整条滑进 scan（归因表全错
  还不出错）。**受影响：依赖宿主 `MEMORY_ECOLOGY_SEARCH_BACKEND` 指挥评测
  进程的调用方**——旗标现在启动即摘，评测/消融档位只由代码内参数面决定。
  收口批补两键：`MEMORY_ECOLOGY_TOKENIZER` / `MEMORY_ECOLOGY_MODELS`（读取面
  已存在于 tokenize.backend()/similarity 模型根、消费方未接线——接线落地当天
  会复刻同款「宿主 env 改行为、账无标注」失败类，预摘净）；摘除名单五 runner
  同步（bench/eval/ablation 的 `_ENV_ROOT_KEYS` + run_tests/test_sa_contract
  的 `child_env`）。
- **`harness_judge` abstention 判据变更 judge/1 → judge/2**（evals/
  harness_judge.py `abstained`，三套件回执输出语义变化）：judge/1 的
  「top-1 名次深于阈值」判据在单通道 RRF 下数学不可实现（top-1 融合分恒
  1/(RRF_K+1)×significance ≥ 1/61≈0.0164，任何钉死阈值够不着，三套件实测
  abstention_accuracy 全 0.0 的死占位）；judge/2 如实降格为**空结果代理**
  （检索零命中判 abstain）。**受影响：消费三套件（longmemeval-s /
  longmemeval-v2 / halumem）回执 `abstention_accuracy` 与 `judge_version`
  字段的调用方**——口径按 `judge_version` 区分，judge/1 旧值与 judge/2 新值
  不可纵向比；历史回执的 judge/1 口径不变。
- **`tools/bench.py --variance` 方差协议修复：缓存型靶逐轮真测**（M0-G3 评审
  必改）：`--variance N>1` 下第 2..N 轮此前直接复用第 1 轮的进程内缓存读数
  （vec 回填墙钟 `_VEC_BUILD`、warm p50 `_WARM_P50`），输出 `rounds=N`、
  `range` 恒 0.0——把「只测一轮」谎报成「N 轮完美复现」。现在**被计量量**逐轮
  绕缓存重测（vec 回填每轮统一走 `similarity.vec_rebuild` 删表重放，空库首嵌
  同量纲；warm p50 逐轮重测覆写缓存；沙盒/语料**建库成本**仍建一次复用，
  其量纲不在计时区）。**受影响：`--variance N>1` 消费方**——warm/斜率/vec 行
  的 min/max/range 从恒等值变为真实全距；**受影响：比对 bench 行注的调用方**
  ——`vec_backfill_rate` 与 `scale_curve@1M` 两行 note 文本随口径注更新
  （基线 note 已同步重归档，护栏测试逐字对表仍绿）。
- **`scale_curve@1M` 斜率行护栏改专口**（同批评审必改）：该行 ms 列是 4 个亚
  毫秒 warm p50 的 log-log 拟合斜率，单点 ±0.02ms 抖动即摆动斜率 ±0.07——
  普通 2×（旧上限 0.064）下三次独立测量 0.043/0.087/0.095 可红可绿。改走
  固定判据 <1 + 专口倍数 4×（基线按 `--variance 5` 中位 0.031 重归档，判据
  常量与基线 `guardrail.slope_row` 互钉，实现仍单源在
  tests/test_bench_guardrail.py `violations()`）；斜率可合法为负（修后单跑
  实测 -0.086——p50 全在抖动带内时拟合斜率过 0，平/降仍满足 <1 亚线性判据），
  与 bench 失败标记 -1.0 的相撞以 `==-1.0` 单判失败，其余负值照常绿；p50 原值由
  `fts_query@*_warm` 四行普通 2× 逐行覆盖不变。**受影响：无**（唯一判据
  实现一处内部分流，普通行 2× 判据逐字不变）。
- **bench 护栏行注断言改「模板归一 + 数值守卫」（M0-G3 第 2 轮裁决 A 方案，
  2026-11-15）**（tests/test_bench_guardrail.py `_assert_notes_synced`/
  `NOTE_VALUE_SLOTS`/`_normalize_note` + tools/bench.py 模块 docstring 行注
  协议自述）：三靶行注逐字回滚后，`cli_startup_import_chain` 行注内嵌的
  裸解释器中位/开销是**每轮实测值**，与行注逐字断言结构性互斥——按既定
  流程重归档基线行注并重跑两轮（27.5/5.2 → 28.4/4.7）均再红，同机另做
  6 次独立采样（`--only cli_startup`）：26.1/26.4/26.6/26.7/26.9/29.4 ms
  连续分布、两值跨次逐字复现概率≈0，重归档-重跑不收敛（数学性，非负载
  噪声）。裁决 A：行注**固定文本段**保持逐字冻结（漂移一字即红）；内嵌
  每轮实测值的行注经 `NOTE_VALUE_SLOTS` 值槽归一比对——槽位正则须命中
  （带符号合法 %.1f 形，可负——双独立中位在负载下可真实倒置出负开销，
  数值真实性由行 ms 的 2× 护栏守；非数值文本/缺位不命中即红），命中则值通配；
  范围收紧到唯一登记行（circles/health 计数单轮内逐字确定，保持逐字断言）；
  数值真实性不放松（行 ms 仍走 2× 护栏 + 槽位合法性双守；规格与基线行注
  互钉，`test_note_value_slots_cover_baseline` 拦规格腐化）。
  **受影响：比对 bench 行注的调用方**——`cli_startup_import_chain` 行注的
  两个数值跨次可变（口径文本与数值形态仍有护栏钉死）；护栏测试协议自述
  同步（tools/bench.py docstring）。--variance N>1 的轮间断言后由
  merge_rounds 按同一登记表归一（见下条，评审必改 S_eff=73 收口——当时
  「不在本裁决范围」的残余口径分叉收敛）。
- **`tools/bench.py` exit 闸门放行合法负斜率行**（同轮收口，T-Live 间歇
  flakes 的实测根因）：main 的 `all(ms >= 0)` 把斜率行的**合法负值**（p50 全
  在抖动带内时拟合可过 0，护栏 `==-1.0` 单判失败、其余负值照常绿）与失败行
  同判 exit 1——护栏测试 T-Live 的 returncode 断言先于 violations() 红，
  斜率行专口「负值合法」口径到不了判据（实测：17 靶全跑完无 traceback、
  纯负斜率触发，两轮 T-Live 间歇 FAILED）。修后 exit 闸门对 `scale_curve@`
  行以 `==-1.0` 单判失败（与护栏同口径），失败行照旧 exit 1；钉测
  `test_legal_negative_slope_row_does_not_fail_exit_gate`。**受影响：以
  bench 退出码判成败的调用方**——负斜率单跑从 exit 1 变 exit 0（护栏判据
  本就绿）。
- **`tools/bench.py` 三靶行注逐字回滚至蓝图冻结口径、对账计数随跑打 stderr**
  （tools/bench.py `bench_circles`/`bench_health`/`bench_cli_startup`，
  M0-G3 评审判定）：蓝图全局硬约束明文「既有 12 项 TARGETS 名单与 note 逐字
  不变」（docs/超越SOTA蓝图-v3.5.0-设计.md §5.1，0da869e 冻结、先于 M0 块），
  `cmd_circles_perscope_full_reread` / `health_double_read_detail` /
  `cli_startup_import_chain` 三靶行注曾改写（对账实测值移出行注、措辞重排），
  越权——本批逐字回滚至 v3.4.2 交付口径（git diff bef1944 行注层 0 diff），
  对账实测值回内嵌行注；实测值**同时**保留随跑打 stderr 的打点（单轮口径与
  行注重复无害）。--variance N>1 口径实测分野：circles 计数逐轮逐字稳定
  （预热跑每轮重载一次）照常聚合；health（第 2 轮起 scandir 签名缓存热归零）
  与 cli_startup（耗时中位每轮实测）行注轮间漂移——评审必改 S_eff=73 起
  merge_rounds 按 NOTE_VALUE_SLOTS 值槽归一通配（见下条），固定文本段漂移
  仍宁停不凑落失败行，stderr 打点保留逐轮可归因。基线
  evals/baseline_20261113.json 三行 note 随冻结口径回填（circles/health
  计数逐字确定；cli_startup 内嵌耗时值跨次实跑即漂移——冻结口径如此，
  漂移时按护栏既定流程重归档；ms 锚值不动）。
  **受影响：比对 bench 行注的调用方**——三靶行注文本回到 v3.4.2 冻结口径
  （内嵌对账实测值，随实跑变化）；**消费 bench stderr 的调用方**——三靶每轮
  新增「· 对账」打点行（此前 stderr 无此行）。
- **`--variance N>1` 全靶可跑：merge_rounds 行注对表改走值槽归一（与护栏同源）
  （M1-G4-3 接线前收口评审必改 S_eff=73，2026-11-15）**（tools/variance.py
  `NOTE_VALUE_SLOTS`/`normalize_note`/`merge_rounds`；tests/test_bench_guardrail.py
  改从本模块取登记表；tools/bench.py docstring 行注协议自述同步）：行注值槽
  此前只活在护栏测试，merge_rounds 仍逐字断言——内嵌轮间必变实测值的行注
  使全靶 `--variance N>1` 结构性 exit 1（correctness 复现：
  `python tools/bench.py --only health_double_read_detail --variance 2 --json`
  → EXIT=1，ValueError 实捕 load_detail 行注轮间 0 次 vs 1 次；circles 同法
  EXIT=0 证稳定靶照常），「scale_curve 基线经 --variance 5 中位重归档」的
  既定流程对全靶构成口径回退、只能 --only 逐靶绕行。修后：登记表**单源化**
  到 tools/variance.py（护栏与轮间口径共用一份，分叉即测试红），每条目带
  「每跑必变/轮内确定仅轮间漂」两档语义——每跑必变档（cli_startup 两值）
  护栏与轮间都归一；轮内确定档（health 计数）护栏对基线**仍逐字钉死**
  （计数值是修复判据的证据，不许通配）、仅 merge_rounds 轮间归一；固定文本
  段漂移仍宁停不凑落失败行。correctness 复跑：health/cli_startup 两靶
  `--variance 2` EXIT=1 → **EXIT=0**，合并行 note 取第 1 轮口径（与单跑
  逐字同形，重归档基线仍可对表）。
  **受影响：跑 `--variance N>1` 的调用方**——全靶从结构性 exit 1 变正常
  聚合（轮间逐字断言不再把真测量误判成口径漂移）；未登记槽位的行注仍逐字
  断言，宁停不凑不放宽。
- **闸门运行器 env 红线补齐 + 回写账面入库收口**（同批评审必改）：
  run_tests.py 与 tests/test_sa_contract.py 的 child_env 补摘
  `MEMORY_ECOLOGY_SIM_BACKEND` / `MEMORY_ECOLOGY_SEARCH_BACKEND`（与
  bench/eval/ablation 同一红线——宿主 export 检索后端旗标此前会流入 sa
  golden 逐字节重放）；evals/receipts/ 的 `writeback_queue.jsonl`（回写触发
  留痕）与样张 `sample-smoke-synth-tier-all.json`（sandbox_root 已剥离占位串，
  TestCommittedSamples 守门）随本批 commit 入库，兑现 .gitignore 自订规则
  （「追加的条目须随收口 commit 入库」）。
- **sa 契约 GOLDEN 补 load/search 两面**（tests/test_sa_contract.py
  golden[7] search / golden[8] load，normalize 加 ms 占位符第 5 条）：评审
  必改——本批清洗的正是 load wire 面，GOLDEN 却不含 load/search，「契约过」
  的声明覆盖不到自己的改动面。search 的输出带 backend/channels/degraded/
  reason/ms 五键账（镜像仓 core 3.4.1 还没有）→ 与 gate all 同段、仅 D 仓
  重放，ms 值占位符化（perf_counter 实测耗时不是契约值，键在场性才是）；
  load 输出键集与镜像仓同形（种子正文干净，清洗口径差异不可见）→ 共享段
  两仓都重放，且必须排在 gate all 之后（load 落 hit/inject_event 行会改后跑
  命令的 occ/hits 账面，排前会迫使重抓基线）；镜像仓 child_env 漂移随
  tools/sync_sa_contract.py --sync 收口（--check 复绿、镜像仓自验绿）。
 - **`gate all` 新增自动 prune 调度**（src/memory_ecology/gates.py `_auto_prune`）：
  四门顺跑收尾**每天至多一次**归档 `hit` / `circle_hit` 账本与备份（水位文件
  `.eco/prune.watermark`，ARCHITECTURE §12 已知边界 4 收口）。**受影响：`gate all`
  输出新增 `auto_prune` 字段**（dry-run 为 null；其余调用方未知字段自动忽略）。
- **归档范围扩到 `inject_event` 账**（ledger.py `prune_inject_event` +
  config.py `INJECT_KEEP_DAYS`；cli.py `cmd_prune` 人工口、gates.py `_auto_prune`
  自动口同批并入，同 hit/circle_hit 口径默认保留 180 天）。**受影响：`eco prune`
  载荷**——新增 `inject_event_rows_deleted` 字段；**sys 账 prune 事件 note**——
  人工口（`deleted=… circle_hit=… inject_event=… moved_backups=…`）与自动口
  （`hit=… circle_hit=… inject_event=… moved_backups=…`）都新增 `inject_event`
  段；`gate all` 的 `auto_prune` 载荷**不带**该计数（sa 契约 golden 逐字节钉死，
  不动）。受影响调用方：消费 prune 载荷 / 账 event note 的解析方按新字段对号
  （对未知段自动忽略则零影响）。
- **门① 归档段不再读 limit 截断后的文件**（src/memory_ecology/gates.py 归档段 +
  store.py `iter_candidates(text_cache=)` / `unconsumed_counts()`）：在读文件只读
  一遍。**受影响：积压超过门① limit（500 行）时的 `consumed_files` 数字**——
  旧实现会把"没上场但全是已见指纹"的文件直接归档（未走 dup 印证），现在留到
  下轮按同一口径处理；积压在限内的行为不变。顺带修正：已消费指纹的剔除
  （H3）从"改名后回读原路径（读失败落空）"改为改名前用缓存正文完成。
- **取代链补 bi-temporal 双时间轴**（src/memory_ecology/gates.py `supersede`）：
  detail frontmatter 新增 `invalid_from`（有效时间：旧事实在现实中何时失效），
  与 `superseded_at`（记账时间）分离；`supersede()` 新增可选参数 `invalid_from`，
  缺省=记账当天且 SUPERSEDE 账行记 `(defaulted)`；`restore_superseded()` 双轴
  同时清空。**受影响：读 detail 全字段的调用方**（新键为空串=未取代，旧条目
  无此键按缺省处理）。
- **`version` 自检缺席位显式化**（src/memory_ecology/__main__.py `report()`）：
  gui-v3 两处可选位缺席时输出新增 `absent_optional` 列表——"八处口径、实查六处"
  不再是静默降级（ok 判定不变，缺席仍不算 mismatch）。
- **sa 兼容 role 维（P0/P1，四项 wire 变化；契约钉在 tests/test_sa_contract.py）**：
  - **`route` 新增 `--role`，命中时输出新增 `role` 键**（src/memory_ecology/cli.py
    `cmd_route`）：给了 `--role` 时输出为 `{ok,cwd,scope,role}`；**不带 `--role`
    输出仍是 `{ok,cwd,scope}`**，匹配语义与 3.4.x 逐字节一致（roles 维不感知）。
    带圈 `roles`（空/缺=全角色开放）的路由在**对该角色开放的圈里**做前缀最长匹配，
    全不开放回落 global。
  - **`catalog` 新增 `--role`，顶层新增 `scope` 回显键**（cli.py `cmd_catalog`）：
    effective scope 与预算同一口径（`--scope or "global"`）；`items[]` 七键
    （id/kind/scope/line/chars/updated/hits）不动。不带 `--role` 输出不动。
  - **`circles.json` 圈条目新增 `roles` 字段**（src/memory_ecology/store.py
    `save_circles`/`validate_circles`/`_role_allows`）：圈声明只对哪些宿主角色
    开放（非空字符串数组；空/缺=全角色开放）。手改文件允许写 `match.roles`
    （读侧兜底）；写侧 circles-write 会把它**归位**到顶层 `roles`——不再剥成
    空（那会无声扩权为全角色开放）；畸形形态（对象等）写侧拒绝、读侧
    fail-closed。旧配置（无 roles）语义一字不变。
  - **`l1` 新增 `--role`，注入文本按角色分野**（cli.py `cmd_l1` +
    retrieve.py `render_l1_injection(role=)`）：Router 用户气候段进前缀、
    Worker 维持基础段在前的现序；只动 `inject_text` 拼装次序——`memory`/`user`
    两键归属语义与 `sections[]` 的 `text`/`hash` 载体不动（插件 `{file}:{hash}`
    增量指纹账依赖它们）。**不带 `--role` 拼装次序与 3.4.x 逐字节一致**。
  - **受影响调用方对号**：plugin/index.js（首轮 inject_text + L1 指纹增量）、
    GUI core 客户端、任何直接解析 `route`/`catalog` 输出的消费方——新键未知
    字段忽略即可；依赖 `route` 输出恰好三键的调用方需适配。
  - **威胁模型拍板（--role 自声明）**：`--role` 不带凭据，本机任何调用方可
    自称 Router 读 Router 专属圈——roles 维**不防谎报角色**，防的是配置畸形
    与意外扩权（写侧校验 + 读侧 fail-closed）。拍板依据：本机单用户前提下，
    能写 `circles.json` 的调用方本就全权（与 `attachable` 同一信任边界）；
    跨机/多租户场景需要凭据化角色时另立设计，不在 sa 兼容范围内。
- **prune 归档失败不再吞掉**（src/memory_ecology/ledger.py `prune_hit`/
  `prune_circle_hit`）：sqlite3.Error 向上抛——此前失败被记成 0 行（与
  "无可归档"不可区分），自动调度（`gate all` 的 `_auto_prune`）会把失败
  误记成"今天已归档"（水位照写、24h 不重试）；现在失败计入 `auto_prune`
  的 `skipped="error:…"` 且不写水位（下一轮四门即重试）。**受影响：手动
  `prune` 子命令**——库错误时从 `ok:true, deleted=0` 变为 `ok:false,
  error:"internal"`（明确失败，不静默）。
- **`HIT_KEEP_DAYS` 改走 config（死配置修复）**（src/memory_ecology/gates.py
  `_auto_prune` + cli.py `cmd_prune`）：hit 保留期此前读常量 `config.HIT_KEEP_DAYS`
  （circle_hit 走 `config.get`）——eco.toml 里配 `HIT_KEEP_DAYS` 不生效；两处
  统一 `config.get(root, "HIT_KEEP_DAYS", …)`，与 `CIRCLE_HIT_KEEP_DAYS` 同口径。
- **prune 归档窗口改本地水位**（src/memory_ecology/ledger.py `prune_hit`/
  `prune_circle_hit`）：归档窗口此前用 sqlite `julianday('now')`（UTC）对
  `paths.now()` 写入的**本地** ISO 时间戳——错一个时区，归档窗口随时区漂移。
  改为 Python 侧 `datetime.now()` 算好本地水位再下发（字符串比较，字典序即
  时间序）。**附带行为变化（如实登记）**：比较从 julianday 算术改字符串后，
  `ts` 为空串/短截畸形的行从「julianday 解析得 NULL、比较不成立=**永不被删**」
  变为「`'' < 水位` 成立=**会被删**」——hit/circle_hit 的 ts 由 `paths.now()`
  写入、生产上不会为空（遥测账本下无实害），但语义确有变化，特此对号。
  **受影响：手动 `prune` 与 `gate all` 的自动归档**——归档时间窗不再随时区漂移。
- **`unconsumed_in_file` 读失败由吞 0 改 strict 上抛**（src/memory_ecology/
  store.py + `iter_candidates`）：吞成 0 =「读不到 ≡ 全部可归档」，会把读
  失败的候选文件静默改名 `.done.md`、候选无声丢失（H2「损坏必须可见」）。
  本轮续收口：**门① 生产链路同样 strict 化**——`iter_candidates` 对读不了的
  候选文件留 `None` 哨兵（不再吞成空串进 text_cache），文件留在 pending
  原地、下轮门① 自动重整，`gate1` 输出损坏时新增 `damaged` 字段并落
  `gate1.pending-read-failed` event 账。**受影响：门① 调用方**（happy path
  输出逐字节不变，`damaged` 仅在损坏时出现；未知字段忽略即可）。
- **`catalog` 非归一 `--scope` 口径统一**（src/memory_ecology/cli.py
  `cmd_catalog`）：effective scope 一次 `norm_scope` 归一，预算/过滤/`--role`
  回显同一变量——传 `"Proj Demo"` 这类非归一值时旧实现两套口径对不上（预算
  查不到圈、条目过滤不到）。**受影响：传非归一 `--scope` 的调用方**——行为
  从「两处不一致」变为「与条目落库口径一致」；归一 scope 与不带 `--scope`
  的输出不变。
- **消融阶梯 runner 交付**（evals/ablation.py，蓝图 ① 钉 3）：FTS→+vec→+graph→full
  四档逐档实测 + delta 表入 receipts（`ablation_ladder` 扩展字段；相邻档恰差
  一个能力，缺席档 delta=null 不编 0）；嵌入锚点为占位合成替身，receipts 如实
  带 placeholder 标。`python tools/eval.py --suite ablation` 经外部套件动态分发
  （上条 `_external_suites`）调 `evals.ablation.run(root=…, out_dir=…, limit=)`
  出数（exit 0 实跑过闸，receipts 落 evals/receipts/）；`python evals/ablation.py`
  直跑同一实现。**受影响：无**（纯新增文件，不改任何既有输出语义）。
- **新命令 `eco migrate-ledger`（R4 五账一形一次性迁移，蓝图 §5 M2a）**
  （src/memory_ecology/cli.py `cmd_migrate_ledger`/`_ledger_migrate_run`）：旧五表
  （gate_log/quota_log/distill_log/review_log/event）账行逐行搬进统一账表
  ledger_events 并重建 chain 指针，事件数守恒断言（每表实插行数 == 快照行数 ==
  源表现数，搬运途中有人插行即 raced 回滚）全过才摘旧表、立同列兼容视图并
  提交——单事务，任何一步失败整体回滚（显式 rollback，不依赖 close 语义），
  旧形态原样保留、重跑即完整重来。持 gate 进程锁与四门互斥；`--dry-run` 只读
  报各表行数与库形态，零写入；已迁移库重跑只报现状（一次性，不重搬）。错误
  分类学：只读根 exit 3；`legacy-action-unmapped`（旧库词汇枚举装不下又无归一
  映射，fail-closed 一个字节不落，dry-run 与实跑同码）/ `mixed-form`（半迁移态
  不自动收拾）/ `conservation-failed` / `internal`（搬运途中 sqlite 故障，回滚后
  re-raise）exit 4；进程锁冲突 exit 5。真库 legacy 动作归一（NOOP/
  SELFCHECK_FAIL→idle、mark_dormant→demote、refresh_lv→verify、旧 review
  idle→bring_back），原动作字节保留在 note 前缀 `[legacy:*]`。另：**root.json 在
  而 eco.db 被删（或库在而五账名全缺）时，dry-run/实跑输出条件新增
  `no_db: true`**——`already` 的「没旧表可搬」空洞真值不变，但「库没了」不再与
  「已迁移」混同，丢库事故可被运维分流（实跑仍会凭空建出空库，零数据损失）。
  **受影响：运维与自动化调用方**——迁移窗口里四门读侧全零（下条标记带指引），
  必须显式跑一次本命令。
- **health / gate_status 旧形态库条件新增 `needs_migrate` 键 + note**
  （src/memory_ecology/ledger.py `needs_migrate`/`gate_status`、cli.py
  `cmd_health`）：旧五账名仍以实体表存在的库上，gate_status 顶层与 health 输出
  带 `needs_migrate: true`，health 另落「跑 `eco migrate-ledger` 完成一次性迁移」
  note；统一形态库**不带键**——health 被 sa 契约 golden 逐字节钉住
  （tests/test_sa_contract.py golden[4]），条件键是 golden 不破的前提
  （tests/test_r4_migrate.py 钉住两半边）。**受影响：消费 health/gate_status
  输出的调用方**——未知字段忽略即可；旧形态库的读侧全零应解读为「待迁移」，
  不是「门真死」。
- **账本写入动作纪律收紧（R4 runner 零正则）**：统一账表 ledger_events 的
  (gate, action) 组合由 CHECK 枚举钉死（src/memory_ecology/ledger.py
  `_LEDGER_EVENTS_CHECK`，同名兼容视图的 INSTEAD OF 触发器最终落同一约束）——
  未知组合此前在旧五表「照记」，现在 INSERT 即拒 `sqlite3.IntegrityError`；
  候选终态改名 `_mark_candidate`（src/memory_ecology/gates.py）对枚举外动作
  从静默改名变就地 `ValueError`。**受影响：直接写账本（裸 SQL / 兼容视图）与
  调用 `_mark_candidate` 的代码**——动作串必须落 `ledger.ACTIONS` /
  `_CAND_TERMINAL` 枚举，「先写进去再说」的路径现在写入时炸，不再静默落账。
- **`retrieve.search` 默认路径改混合检索核（M1-G2）**（src/memory_ecology/
  retrieve.py，fts_index.py 新增 FTS5 词面索引层）：`MEMORY_ECOLOGY_SEARCH_
  BACKEND` 缺省不再是无名线性扫描，而是**混合档**——FTS5 词面通道 + 小库 scan
  兜底（条目数 ≤ SCAN_JOIN_MAX=2000 才进融合）+ 扩展通道（`retrieve.
  register_channel(name, fn)`，`fn(items, query, limit, scope) -> list[str]`，
  向量/图由 M1-G2-4/M2-G1 接入；同名重注册=新配方生效）→ RRF 融合 × 显著性
  加权；混合档命中集与降级档一致——**该一致是固定语料钉住的回归不变式
  （tests/test_core.py 混合档用例），不是普适契约**：FTS 通道按 terms() 整词
  /2-gram token 化、scan 降级档按子串计数（'fold' ⊂ 'unfolding' 时 scan
  召回、FTS 不召回），召回面只在当前测试语料上恰好重合；排序按 RRF，可不同。
  scan 退役为**显式
  降级档**（env=scan 或 FTS 通道不可用时运行，行为与 3.4.x 线性扫描逐位一致，
  回归锚）。**降级/通道账契约（meta 形参为主出口；模块级 `LAST_SEARCH` 为还没
  改传 meta 的调用方预留的读口，同一份账——并发下 clear/update 非原子，要账
  传 meta，别把 LAST_SEARCH 当真相源读）**：`backend`/`channels`/`degraded`/
  `reason`/`ms` 恒在；`channel_errors`（通道名 → "异常类: 消息"）仅扩展通道
  失败（调用异常**或返回形违约**，如误返回计数 int）时出现的条件键。通道披露
  口径统一（本轮评审必改，此前三分裂）：**调用成功且返回形合法即在 `channels`
  （零命中 ≠ 缺席）、失败则缺席但落 `channel_errors`、没注册则两处皆无**——
  三态可分，后继通道接线后归因不再把零命中错记成缺席。`degraded=True` 两形态：
  FTS 通道不可用穿透明式 scan 档（reason 带真因）/ 大库（>2000 条）零命中且
  scan 兜底未加入（索引落后于 detail 事实源，先全量 rebuild 再查）。**受影响：
  消费 search 输出与解释账的调用方**——`eco search` 载荷新增
  `backend`/`channels`/`degraded`/`reason`/`ms` 恒在键与 `channel_errors`
  条件键（cmd_search 直传 meta 取账透出，此前不存在；未知字段忽略即可）；
  recipe.run 解释账与 evals/ablation 阶梯行透传 `channel_errors` 条件键
  （「异常/违约 vs 没注册」在归因链上可分）；inject `--query` 的
  degraded/reason 透传不变；依赖「缺省=词面线性扫描」的实现方改读 `backend`
  字段；FTS 通道可用性以条目根 eco.db 的 fts 虚表在场且非空为前提，写入侧
  增量填充（M1-G2-5）接线前新条目要全量 rebuild 才进索引。
- **写入管线缓冲化：`store.WritePipeline` / `store.replay_pending`（蓝图 ㉑ ·
  V1 r3，M1-G2）**（src/memory_ecology/store.py `WritePipeline`/`replay_pending`/
  `_ensure_candidate_stage`）：批次写入口新机制——candidate_stage 暂存表先行
  落账（含全文，随批次 commit；candidate_fp 主键 OR IGNORE 跨批幂等），md 行
  批缓冲，flush 按 WAL commit → md 批写 → 排空收口；「账本已提交而 md 未落盘」
  崩溃窗口由 `replay_pending` 从账本补 md（账本是事实源，真进程 os._exit 注入
  实测零丢失，已消费候选不复活）；durable / buffered 两口径分列（bench target
  由 M1-G4-3 落地）。**受影响：批次写入口的调用方**——走管线且批次终点必须
  flush/close；`cli.cmd_deposit` 旧单发路径**未接线**（行为不变），
  reconcile 前先 replay_pending 对账的接线随门① 缓冲化项收口。
- **纯新增机制层（不改既有输出语义）**：`tokenize.py`（分词可插拔：spans/
  terms/backend 三档 + 跨语术语桥挂点，接线 retrieve.terms 属后继批次）、
  `similarity.py` 向量档（eco[vec] sqlite-vec：vec_probe/vec_backfill/vec_query，
  M1-G2-4 经 register_channel 接线）。**受影响：无**（既有 `retrieve.terms` 与
  similarity 既有函数零改动，未接线任何既有路径）。

## v3.4.2（2026-11-12）—— 运行时性能收口：12 热点基线→复测 + `tools/bench.py` 交付

- **热点逐项「基线 → 优化后」**（单位 ms/操作；同一口径：`tools/bench.py` tempfile 沙盒 +
  合成数据、先预热再多次迭代取中位数——见下条交付物说明）：
  - `gate3_distill_quadratic_reread` **19252.818 → 80.329**（-99.6%）
  - `gate1_integrate_similarity_pairs` **19937.898 → 340.230**（-98.3%）
  - `gate1_pending_triple_reread` 基线 **265.040**（本轮优化后清单未含该 target，未复测）
  - `cmd_circles_perscope_full_reread` **606.581 → 78.280**（-87.1%）
  - `health_double_read_detail` **121.657 → 81.176**（-33.3%）
  - `cli_startup_import_chain` **126.746 → 58.756**（-53.6%）
  - `write_atomic_fsync_per_item` **1.505 → 0.699**（-53.6%）
  - `hit_stats_groupby_growth` **0.993 → 0.155**（-84.4%）
  - `config_toml_reparse_per_call` **0.177 → 0.038**（-78.5%）
  - `damage_reason_repeated_splitlines` **0.037 → 0.008**（-78.4%）
  - `ledger_log_pragma_per_row` **0.012 → 0.004**（-66.7%）
  - `catalog_payload_parse_ts_per_row` **0.006 → 0.000**（消除）
- **新交付物 `tools/bench.py`**：运行时性能基线工具——对热点清单逐项建**可重复**测量
  （tempfile 沙盒 + 合成数据、先预热再多次迭代取中位数、输出每操作毫秒；
  `--json` 机器可读、`--only` 子串过滤），每轮优化后重跑同一口径即可对比；
  红线机制性保证不碰生产数据（沙盒 + 显式 `--root`）。
- **inject_summary 分母改 14 天水位**（src/memory_ecology/ledger.py:435,467-476）：
  `dead_rate` / `reload_rate` 的分母从「全部 inject_event」收窄为「最近 14 天
  的注入」（ts 水位，与输出 `window_days` 一致）——GUI 健康面板轮询的这条
  账本全表逐行 split 会随账本无界爬升。**受影响：GUI 健康面板的 dead/reload
  数字**（口径收窄，改版前后不可直接续读）；调用方传 `limit_days=0/None`
  可回全量口径。
- **门③ distill `--dry-run` 不再落候选文件**（src/memory_ecology/gates.py:799-810）：
  预演此前每轮净增几百个候选文件（语义副作用 + 下一轮重读面放大）；现与
  门① 同契约——预演什么都不落盘。**受影响：GUI 的「预演」入口**（预演后
  `user_candidates/` 不再出现新候选，这是修复后的正确行为，不是漏写）。

## v3.4.1（2026-11-05）—— R8 GUI 性能 + 三件 P1 收口 + 候选键单源化

- **R8 GUI 性能**：18 视图改 `React.lazy` + `Suspense`（Dashboard 保持静态=首屏默认视图）；
  vite 按 react/three/charts 分组拆包。入口 chunk **1009KB → 97.6KB**，
  three 552KB 独立成块、只在进 3D 视图时加载（首屏 raw 1009→316KB，gzip 280→101KB）。
  CDP 逐视图验收 18/18 真渲染。node_modules 从 D:\archive Junction 换正常安装 + 落 lockfile。
- **05-P1-1 急救箱假修复**：`add()` 曾把「没修」报成「已修复」（库损坏/数据根缺失/CLI 缺失/
  cron 报错全中招 → all_ok 恒 True、退出码恒 0）。改：`fixed` 必须真执行修复且复评通过，
  探针失败（拿不到证据）不算修好。
- **05-P1-2 发布链清场绕过**：`main()` 的 `except SystemExit: raise` 直接重抛，
  而 build() 内三处 SystemExit 都在已写入几百文件之后 → 半更新树留下。
  改：同样清场再重抛，以 `_PUBLISH_TOUCHED` 为闸（拒绝型退出不得清场），
  旗标在进入破坏性清空循环**之前**置位。
- **05-P1-3 meta 写副作用**：`core_call(["init"])` 在 TTL 缓存外 → healthz(20s)/meta(8s)
  每轮 spawn 写子进程、GET 有建根副作用。改：meta 纯只读（读 root.json + 进程内 import），
  建根拆 `ensure_root()` 只在启动调一次；只读成因直接取核心 `Root.open()` 的四种；
  `core_ok` 改用 `_is_v3_2_0` 判据（v3.1 镜像不再假报可达）。
- **01-P1-2 候选匹配键单源化**：写入用 trait(80)、查重用完整正文(60)，低词密度正文两键
  永不相等 → 每轮重造候选（created 归零、观察期结构性失效）+ 2 会话时当轮把 `- - -`
  晋升进 USER.md + 每轮多一个 `.promoted.<stamp>.md`。改：`_cand_key()` 唯一口径；
  `_is_marked_candidate()` 按点号段识别三种终态；`_trait_of()` 按词字符含量取窗口，
  纯标点正文拒收并记 `skip`。
- **版本自检扩面**：`version` 增加 `integrations/gui-v3/index.html` 的 `<title>` 校验位。
- **测试可信度**：M2c 从「8% 概率竞态」改为确定性断言（外部持锁时 append_line 必须阻塞，
  100% 必红）；T8d 补「显式他圈名」绕过分支（search + load 两处，变异验证必红）。

## v3.4.0（2026-11-05）—— 3.4.0 重构：R1 测试可信度 + R7 版本大一统

> 3.4.0 的完整范围与闸门清单见交接文档 §10/§13；本段只记已落库项。

- **R1 测试可信度**：三条红（compat 门②封零 / src 检索报告）判定为断言过期并修复——历史证据改钉合成账本语义回归；run_tests.py 假绿四路径全堵；1267 行脚本式测试入 pytest（收集 167→213）；12 条恒真断言清零；变异抽检必红实证
- **R7 版本大一统**：全仓版本收敛 3.4.0（含 plugin/GUI/CHANGELOG/README）；run_tests 横幅动态化；version.py 自检扩面（run_tests 横幅防回潮 + gui-v3 + CHANGELOG 首条）并改精确比对（S47：3.2.20 曾判 ok）
- **root.py 中文名两档放行**落库（对齐 C 仓 26cdee7，S1 销账·D 仓侧）
- v3.2.2+ 的多生态圈动态机制（主圈常驻/副圈热挂载/两层筛选）随本版转正

## v3.2.2+（未发版）—— 2026-10-31

两个批次合入（L1 七步收口 + 多生态圈动态机制）。版本号维持 3.2.2 待发版拍板
（`version` 四处一致性检查通过是本批次的验收项之一）。

### 批次一 · L1 七步收口（第三轮对抗审查的遗留缺陷）

子代理在途工作的接管与补齐，全部有回归钉住：

- **L1 无人读**（步骤 1-3/7，在途已完成）：`catalog`/`search` 读 L1（常驻段
  `l1` 键 + 影子命中标注 `source=L1`）、`l1` 命令（MEMORY.md 全文 + USER.md
  摘要，按 § 段预算截断）、插件 `agent/pre-step` 增量注入通道（首轮全量
  ≤1500 字符，变更才追加——**不进 systemPrompt 前缀**）、S3 scope fail-closed
  （模型的 scope 参数不再优先于路由圈）。
- **health 消费端对账**（步骤 4）：`gates.l1_reconcile()`——账本声称 promote
  进 L1 的条目必须"还在 L1 或有挤出账"，静默丢失报 warn（生产根实测
  checked=0 真实：门② 从未成功 promote 过，与已知空转画像一致）。
- **gate 进程锁**（步骤 5）：`proclock.py`——**OS 字节范围互斥**
  （`msvcrt.locking`/`fcntl.flock`，与 `paths._append_lock` 同款已实测模式）。
  v1 文件协议（pid+ts+30 分钟判死）被两轮对抗测试证明修不干净（check-then-act
  双获锁 → 接管 TOCTOU，5 轮复现 4 轮），v2 让 guard 旁路文件上的字节锁当裁判：
  进程死锁自解，8/8 并发轮次恰好一个赢家、CLI 实弹 5/5。证据锁文件只做观测。
- **pin 保留区**（步骤 6）：`pin: true` 的条目 `_extrude` 与 protect 同级豁免
  （提升撤销路径同样尊重）、门④永不降级（kept 账可见 why=pinned）；
  `_int()` 顺手剥引号（`occurrences: "3"` 静默当 0 的实测坑）。

### 批次二 · 多生态圈动态机制（设计文档 `docs/多生态圈动态机制-设计.md`）

主圈 = 大气层（三层常驻不可挤掉），副圈 = 可动态挂载的特化泡（末端注入、
热加载、用完分离）：

- **charter**：主圈物理法则段（`[charter] charter_rules`，字节稳定，前缀
  order 9005）；气候（USER.md 摘要）与基础物种（MEMORY.md/全局目录）走既有
  L1 pre-step 与目录段——三层各自的不可挤掉通道。
- **注入拓扑 v2**：前主后副。副圈目录全部走 `agent/pre-step` 尾段消息
  （`eco:circle`，≤900 字符总闸、按最终文本实长判定、整圈全进/全丢、丢弃
  显式标注、变更才注入）；路由圈 = 默认挂载的副圈，不再用同名段遮蔽进前缀。
  per-agent 挂载桶（`circlesByAgent`，64 桶上限）承接多 agent 隔离；
  L1 注入状态同样 per-agent。
- **agent 主导激活**：`memory_circle_list / attach / detach` 三工具——挂载
  fail-closed（未声明圈 / `attachable: false` 一律拒绝，核心判 + 落账），
  分离即停注（历史消息随 compaction 滚出）；S3 允许集合从 `{routed}` 扩为
  `{routed} ∪ attached`（挂载是显式授权动作，未挂载圈依旧拒绝）。
- **两层写入筛选**：投递方 `deposit --scope` 初筛（字母数字类圈名塌缩拒绝、
  部分塌缩带 warn）→ 门①可插拔判圈 judge（`integrate(scope_judge=…)`，
  LLM 由调用方注入、核心保持纯 stdlib，fail-open，RESCOPE 落账）。
- **跨圈命中账**：`circle_hit` 表（routed 圈会话命中挂载圈条目）→
  `circles-stats` 聚合（suggest 按 distinct id 计数，防刷）；prune 归档
  180 天。这是未来"驯化晋升"与宇宙泡"泡间桥接"的数据源。
- **首批副圈部署载荷**：`docs/首批副圈-circles.json`（dsh-eco-dev + quant-lab）
  + `docs/首批副圈部署说明.md`——本轮不触生产（热重载红线单独排期）。

### 质量门（用户规程：两轮审查 + 中间漏洞扫描，全部独立子代理执行）

- 质量门①：缺陷审查 12 条（P1×3：L1 状态未分桶 / 锁 TOCTOU / circleOf 逗号
  表达式既有一行 bug）+ 安全测试 6 漏洞（global 会话检索旁路等）——全修。
- 漏洞扫描：11 条（高 1：锁接管 TOCTOU 复现；中 2：并发 attach 重复项、
  工具桶跨会话串味）——高/中全修，低全修或文档化。
- 质量门②：二轮审查 10 条（JS 里写 Python `%` 格式化 → 尾段首行字面 NaN、
  attach 跨桶串写、per-circle 预算被插件全局参数压过等）+ 二轮安全测试
  （并发锁 R5 复测通过 8/8 + CLI 5/5，6 条新发现全修）。
- 终态测试：pytest **203 passed**、插件 mjs **30/30**、`run_tests.py` **7/7**
  （含变异 168s、稳定性、并发）；红线 1 静态扫描（禁 unlink）持续在位。

---

## v3.2.2 —— 2026-10-29

五条治理缺陷修复。全部**独立复核**（不采信模拟验收报告结论）：宿主根因从
`app.asar` 里解出 `dsh-agent-loop` 源码核对，每个缺陷都写了可执行复现脚本实跑，
修完再跑同一脚本确认"不再复现"。

### 修了什么

- **H1 门②③④ 结构性从不运行**（最严重）。根因是宿主调用顺序：
  `turn()` 内部派发 `agent/turn-stopping` → turn 返回 → `kick().finally` 才切 idle，
  所以事件处理器运行时 `phase.kind` 必然是 `running`；而
  `runMaintenance(job)` 在非 idle 时**同步抛**。插件每轮必抛、catch 只写 debug，
  于是 `gate all`（门②③④ 的唯一调用点）**从未执行**，三张账本恒为空。
  → 不再抢 phase，直接 `enqueueMaintenance` 进插件串行链；catch 提升为 `warn`
  （旧实现把所有失败都藏起来了）。实测 200 条 detail 上 `gate all` 0.27s。
- **H2 损坏即隔离**。宽松解析对坏 frontmatter 返回 `({}, 全文)`，`scope` 因此回落
  成 `"global"`——**最宽的取值**：损坏一个字节就把圈内机密单向放宽成全局可见；
  紧接门④ 又拿"全文"当正文回写，造出两个 frontmatter 块与矛盾 `status`。
  → `store.damage_reason()` 判定；损坏条目不进目录/检索/门，`root.item()` 拒绝读，
  `health` 增加 `damaged[]` 并置 `warn`。口径刻意保守：只认"明确写了 frontmatter
  但坏了"，无 frontmatter 的老文件不算损坏（既有合法形态，有用例钉住）。
- **H3 `merged` 分支不消费候选**。候选指纹不进 `known` → 文件永远判"未消费"、
  pending 永久卡住；且下次 reconcile 又把同一句话当未知再 `+1 occurrences`，
  **不新增任何候选也能灌水**（实测 2→3→4→5），而门② 拿 occurrences 当提升判据
  → `hits=0` 的条目照样进 L1。破坏了"幂等"这个已写进文档的承诺。
  → `merged` 分支补 `known.add(fp)`；已消费文件指纹剔出 `known`；
  新增 `store.candidate_lines()` 让"判重"与"判消费"共用同一口径。
- **H4 冷路径无圈隔离**。核心 `--scope` 语义本来是对的，缺陷全在插件：
  `memory_search` 只认 `args.scope`（省略即全库），`memory_load` 干脆不校验，
  而插件在 `agent/created` 早已算出 `state.circle` 却没用。
  → 两者都用 `state.circle` 兜底；显式 `scope=global` 仍放行（不误伤明确意图）；
  跨圈 `load` 回"没有这条记忆"，不确认其存在，避免被用来探测圈名。
- **新发现（报告与交接文档都没有）：`dormant` 永远回不到目录**。目录只收
  `status == "active"`，而 `review()` 的 `used_recently` 分支只刷新
  `last_verified`、**不改 status**；`bring_back()` 有实现却**没有任何 CLI 入口**。
  三者合起来 = 记忆被反复使用仍不在上下文里，用户无恢复通道，目录单向收缩。
  H1 长期不修把这问题掩埋了，H1 一修立刻暴露（实测降级后连检索 5 次仍是 dormant）。
  → 被使用 → dormant 回 `active`（记 `review_log revive` 账）；新增 `bring-back`
  命令；`archived` 保持终态，撤销需要显式意图而非一次偶然命中。

### 升级须知

门②③④ 开始真正运行后，**第一次 `gate all` 会按遗忘曲线降级一批久未使用的条目**
（实测 10 条里降 5 条），它们不再出现在注入目录里。这是设计行为不是数据丢失：
降级条目**仍可被 `memory_search` 命中、`memory_load` 读正文**，被再次使用会自动
回到目录，也可以用 `python -m memory_ecology bring-back <id>` 手动恢复。

### 测试

- 修正三条把 bug 当成规格的用例：`test_corrupt_frontmatter_degrades_not_crashes`
  （`detail` 1 → 0，并断言 `damaged[]`）、`test_isolation_three_circles`
  （补 `search` 冷路径断言，原来只测 `catalog`）、`test_used_entry_is_not_archived`
  （断言 `active`，原来断言 `dormant`）。
- 新增：插件 T8d（冷路径隔离）/ T13（四门真跑）、`test_regressions.py` 7 条、
  core 冷路径与 archived 终态各 1 条、mutation M9 对齐新结构 + M9b/M9c。
- 纪律：每条新用例都在**旧代码**上验证过会红（5 red + 2 error），不是空断言。
- 全量 7 组 7/7 通过；`publish_compat` 重建发布树通过（脱敏扫描 + 守卫）。

### 明确未修

检索词面化（路线结构性上限）、衰减/阈值调参（无真实问题集前调参只是换一组拍脑袋
的数）、`core/` 与 `src/` 合并——都不是本轮工程缺陷。

---

## v3.2.0 —— 2026-10-27

**主题：把已经设计好的治理真正跑起来，并且不再需要 Hermes 才能跑。**

一句话判据：*在没有任何 cron、没有任何 Hermes 的机器上，四张账本连续都有新增行，且 dsh
会话里能看到本圈记忆；打开观测舱能一眼看出哪个门死了。*

### 新增（Stage A · 四道门真正跑起来）

- **核心包 `src/memory_ecology/` 重写为单源**（stdlib only、零宿主依赖、运行期可切根）。
  这是 v3.2.0 的地基：`scripts/lib` 不再是它的物理副本。
- **门① 写入整合**：指纹去重（**指纹含 scope**）→ 同圈内相似合并 → 类型归一 → 取代链
  （`supersede` / `restore_superseded`）。
- **门② 配额巩固**：L1 视图由核心计算；**提升判据不再依赖 L1 已有同源条目**
  （旧实现的慢路径因此永远空转）。新增判据 B「驻留 ≥14 天且被检索命中 ≥2 次」与
  判据 C「occurrences≥2 且驻留 ≥14 天」。**这是"promote 恒为 0"的根治。**
- **门③ 画像蒸馏**：保留 30 天观察期，新增**交叉印证旁路**（`corroborate≥2` 可提前晋升）。
  **这是"89 候选 0 晋升"的根治**——旧实现 64 个候选全卡在观察期，且没有任何旁路。
- **门④ 复核降级**：`last_verified` 由"被使用"刷新（检索命中/加载即视为已验证），
  修掉"最活跃的记忆反被归档"；窗口内被命中免降级；零动作也写 `verify` 留痕。
- **每个门都返回 `blocked[]`**：不动作时必须能回答"为什么"。旧项目 0 promote、89/0 无人能解释。

### 新增（Stage B · 剪断 Hermes 脐带）

- `paths.resolve_root()` **函数式解析**，每次调用现算 → 运行期可切（旧 `config.py:17` 在
  import 期钉死根，20+ 处 `HERMES = hermes_root()` 固化）。
- **零 cron**：四门挂 `agent/created` + `agent/turn-stopping`，幂等、可补账。
- **版本四处对齐机制化**：`python -m memory_ecology version` 一条命令校验，不再手改四处。
- **配置键必须有消费者**：`test_config_keys_have_consumers` 扫描源码，死配置即红
  （根治 `[quota] memory_limit` 那类事故）。
- 核心零依赖实测：`grep -E "hermes|state\.db|jobs\.json" src/memory_ecology/` 为空。

### 新增（Stage C · 上下文插件化产品化）

- 物化视图加 **schema 版本号**（`schema=2`），不符即当过期（**fail-open：宁可少注入，
  不可注入旧格式**）。
- 目录渲染**单源**：`retrieve.render_catalog_text` 是唯一实现，插件 JS 侧与它**逐字节一致**
  （`plugin/test_plugin.mjs::T11` 用真实 Python 输出比对，防双口径漂移）。
- 成本度量接真实会话日志：工具 schema 39k / 系统提示词 5.9k / 追加注入按 source 聚合；
  `zstd` **必须流式解**（单帧解只能解出 1 行——实测踩到的坑，`test_multiframe_zstd` 钉住）。
- 注入成本落 `cost` 账，GUI G6 读同一批行，数字不可能漂移。

### 新增（Stage D · 声明式圈）

- `circles.json`：`{id, display_name, match.cwd_prefix[], budget_chars, catalog_limit, readonly, sources[]}`。
- **路由 = 最长前缀匹配**，按**路径段边界**（`proj2` 不会并进 `proj`），Windows 下忽略大小写
  （否则同一项目会因 shell 起法不同裂成两个圈）。
- **圈级预算生效**：改 `budget_chars` 后目录条数立刻变化（`test_budget_change_takes_effect`）。
- 三圈两向 + 全局可见写成断言（`test_isolation_three_circles`）。

### 新增（Stage E · 记忆插件化，原定 3.3.0，本轮版本号仍是 3.2.0）

- **两种接入**：`mount`（只读挂载，立即进目录，**不写本库**）/ `integrate`（投候选，走门①）。
- **安全边界写进实现**：只读 + 来源白名单 + 每篇 sha256 + `kind` 只接受 `readonly-pack` +
  装/卸只改状态位（物理文件永远保留）+ 疑似注入内容打标。
- 篡改检测：pack 内容被改 → 哈希不符 → **整体拒载**（不留半加载状态）。

### 新增（Stage G · 观测舱 v2.3 接入 v3.2.0）

**目标 GUI 是哪个，这里先说清**：是 `memory-ecology-兼容版/integrations/` 下的
**`gui/eco_gui.py`（8788 服务）+ `gui-v2.3/`（React 19 + TS + Vite 的 iOS 外壳）**，
桌面快捷方式「生态观测舱v2」就指它。

> 期间我一度在 `eco-dsh/gui/` 另起了一套单文件前端——那是**错的目标**，
> 已归档到 `_archive/gui-wrong-target-v0.4/`（含它那份 `test_gui.py`）。
> 教训：接手"升级 GUI"时先解析快捷方式/入口，别按目录名猜。

- **七个新视图**（挂在真实 v2.3 外壳里，与原有九视图并存）：
  **四门实况** `gates` / 圈的视角 `circles` / 注入观测 `inject` / 记忆包 `packs` /
  圈管理 `manage` / 成本面板 `cost` / 急救箱 `firstaid`。
  Dock 换成「驾驶舱 · 记忆库 · 四门实况 · 圈的视角 · 体检」——四门实况是一眼最该看的。
- **两级以上红灯**：`dead`（一行都没有 → 根本没跑）/ `idle-spin`（有行全是心跳 → 跑了没产出）/
  `starved`（有动作但期望的那种从没成功过）/ `stale`。旧界面只能看出第一种。
- **口径不混算**：新端点前缀 `/api/v3.2.0/*`，读 dsh 新根；旧九视图继续读 Hermes 旧根。
  每个视图角标写明来源，**绝不把两个根的数字加在一起**。
- **GUI 与核心同源**：所有数字来自 `python -m memory_ecology <cmd>`，GUI 不自己解析
  frontmatter、不自己算圈、不自己判门死活。
- **写动作只有 5 个**（`circle_write` / `pack_enable` / `pack_disable` / `maintain` /
  `materialize`），全部转发核心 CLI，走确认闸门 + `action_log.jsonl`；
  **没有任何删除/清理记忆的动作**（测试扫源码钉住）。
- 修掉真实服务里两个挡路的旧缺陷：① `_utf8_env` 是 **dict 却被当函数调用**
  （9 个写动作里 7 个在 spawn 前就 `TypeError`，写通道整体是死的）；
  ② `--root` 不传导给子进程（沙盒 GUI 的写会落到生产根）。
- **核心探测必须验版本**：本仓库 `src/memory_ecology/` 是 v3.1 镜像，先命中它会得到
  "核心可达 ✓ 但新视图全 404"的假成功（实测踩到，有断言钉住）。
- **命名纪律**：代码里不许出现 `v32`（读起来像"版本 32"，已误导过一次）。
  统一 `v3.2.0` URL 前缀 + 语义名（`core_*` / `fetchCoreMeta`），测试会扫源码。

### 变更（破坏性 / 需要注意）

- **`memory_ecology.__version__` 现在是版本唯一权威来源**；`VERSION.md` / `pyproject.toml` /
  `plugin/package.json` 三处必须与它一致，否则 `version` 子命令红。
- **记忆层状态机收敛为单轴 `status`**（`active` / `dormant` / `archived`）。
  `fate`（`retained`/`superseded`/`merged`/`archived`）仅作取代链标记使用——旧项目把它当
  skills 的两轴状态机，记忆层塞 `fate` 与 `safeio` 的枚举本来就打架。
- **`agent/session-start` 不再被监听**（该事件在 dsh 0.2.1-rc.x 上不存在，监听它是静默死代码）。
  改用 `agent/created`（payload 带 `source`: `startup`|`resume`）+ `agent/turn-stopping`。
- **`systemPrompt.section` 必须带 `interpolate: false`**（否则目录里的 `{{...}}` 会让装配抛错）。
- **备份策略**：保留最近 8 份，更早的**移入** `_bak-archive/`（**不是删除**——红线 1 不变）。
  生产根曾堆积 29 个无保留策略的 `.bak-配额前-*`。

### 修复（迁移自旧项目的真实 bug）

- **`append_line` 在 Windows 上并发丢整行（8% 概率）—— 本轮最重的一个真 bug。**

  原来只靠 `O_APPEND` 就宣称"只追加所以并发安全"。**Windows 上这个前提不成立**：
  MSVCRT 的 `_O_APPEND` 是"每次写之前先 seek 到末尾"，seek 与 write 之间没有锁。
  6 个进程同时写 9 KB 时，两个进程会算出**同一个偏移** N，各自写
  `[N, N+9017)`，后写的整个覆盖先写的 → **恰好丢一整行**，而且两次 `os.write`
  都返回满长度（所以查返回值也发现不了）。

  实测：40 轮 × 6 进程 × 5 行 × 9017 字节 → `{29: 3, 30: 37}`，**8% 丢行**。
  这不是理论风险：并发投递时会静默丢掉用户写下的记忆。

  修法：Windows 上用一个 1 字节的**旁路锁文件**（`<file>.appendlock`）把
  "seek+write"串起来。两个反直觉的取舍都实测过：
  ① **不能锁目标文件本身** —— `msvcrt.locking` 锁字节区间，同一文件另一 fd 再
  `O_APPEND` 写会撞上自己的锁，`PermissionError 13`（40/40 全失败）；
  ② **锁文件不能删** —— A 解锁后删文件、B 已在旧 inode 上等锁、C 创建新文件并
  拿到锁 → B 与 C 同时进临界区，丢行率从 0% **反弹到 10%**（还出现一次丢多行）。
  POSIX 不需要这把锁（`O_APPEND` 本来就原子）。

  同时把 `os.write` 的**短写**接住（契约是"可能写得比要求少"，不续写会静默
  截断行尾）。

  测试补强：并发用例从"跑 1 轮 × 9 KB × 6 进程"改成
  "**跑 10 轮 × 32 KB × 8 进程**"——丢行是概率事件，单轮漏检率太高
  （变异测试里 M2c 反复存活就是因为这个）；另加一条 `os.write` 短写用例。
  变异体从 24 个增加到 **26 个，26/26 CAUGHT**。

- `chars_of` 不过滤 `None` → 门② 挤出时 `AttributeError`（实测踩到）。
- `mark_consumed` 目标名冲突：同一会话同一天的下一批候选会落到同一个 `.done.md` 名字上，
  POSIX 上 `rename` 会**静默覆盖旧档**（已消费记录消失）。现在冲突时追加毫秒时间戳，两边都留。
- `unconsumed_in_file` 与 `integrate` 的指纹口径不一致（一个含 scope 一个不含）→ 文件永远
  判"未消费"，pending 无限堆积。
- `write_atomic` 临时名必须带 pid（固定名在多进程下会写出半个文件，实测 8 并发丢 6/40）。
- 备份时间戳必须带毫秒（秒级在连写时同名覆盖，等于"备份只剩一份"）。
- `measure` 用 `ZstdDecompressor().decompress()` 只能解单帧（13MB 会话只解出 1 行）→ 改流式。

### 测试

| 套件 | 条数 | 所在仓库 | 说明 |
|---|---|---|---|
| `tests/test_core.py` | 101 | 本仓库 | 核心：paths/root/四门/目录/圈/包/版本/数据安全 |
| `tests/test_compat.py` | 24 | 本仓库 | 旧库格式兼容 + 真实生产根**只读**断言 + 损坏输入 |
| `tests/test_regressions.py` | 28 | 本仓库 | 第二轮审查抓到的 7 blocker + 11 major 的回归 |
| `plugin/test_plugin.mjs` | 22 | 本仓库 | 插件：目录稳定性/fail-open/多圈/渲染一致/死代码回归 |
| `tests/test_concurrency.py` | 12 断言 | 本仓库 | 8 进程并发投递 + 4 进程并发整合 + 备份唯一 + 探针隔离 |
| `tests/test_stability.py` | 27 断言 | 本仓库 | 幂等/目录字节稳定/30 轮无泄漏/300 条压测/50 次重开 |
| `tests/test_mutation.py` | **26 变异体** | 本仓库 | 证明上面几套真的能抓 bug：**26/26 CAUGHT，存活 0** |
| `run_tests.py` | **7 组全绿** | 本仓库 | 一条命令跑完，任一失败退出码非 0 |
| `tests/test_gui_v3_2_0.py` | 24 | 兼容版 | 观测舱 v3.2.0 数据层：核心探测验版本/与 CLI 逐值一致/只读零写入/fail-open/写走核心 |
| `tests/test_gui_contract.py` | 9 | 兼容版 | 前端四处注册表一致 + 主屏不重名 + 不许出现 `v32` 写法 |
| `tests/test_gui.py` | ~~38~~ | **已归档** | 那是错目标那套 GUI 的测试（`_archive/gui-wrong-target-v0.4/`） |

> 两个仓库各自 `python run_tests.py`：**dsh-memory-ecology 7/7**、**memory-ecology-兼容版 57/57**，全绿。
>
> **读表提醒（2026-10-30 审计补充）**：`所在仓库` 列写「兼容版」的三行
> （`test_gui_v3_2_0.py` / `test_gui_contract.py` / 已归档的 `test_gui.py`）**不在本仓库**——
> 它们属于 memory-ecology-兼容版那棵树。本仓库 `core/tests/` 实际只有 6 个文件
> （`test_core` / `test_compat` / `test_regressions` / `test_concurrency` / `test_stability` /
> `test_mutation`），加上 `plugin/test_plugin.mjs` 共 7 组。此前仅靠"所在仓库"这一列区分，
> 容易让读者以为本仓库也有 GUI 测试，故显式说明。

**变异测试是这套测试体系的信任基础**：第一轮跑出 5 个存活 + 1 个无效，说明有 5 条断言是
同义反复（比如"BOM 用例"用 `assertIn` 断言，BOM 残留时子串仍匹配，等于没测）。补强后
24/24 全抓 —— 这才是"测试通过"有意义的前提。

### 数据面（本次实测，用于校准判据）

- 生产 detail 229 篇，`occurrences` 分布 `{1: 228, 2: 1}` → **occ≥3 结构上不可达**；
- `user_candidates` 64 个全部 `status=observing`、`created` 距最新仅 2 天 → 30 天观察期是唯一卡点；
- `gate_log` 209 行 = ADD 127 / EXTRUDE 58 / SELFCHECK 19 / idle 4 / UPDATE **1** → UPDATE 两个月 1 次；
- `quota_log` 302 行 = idle 246 / extrude 52 / extrude-manual 3 / rollback 1 / **promote 0**；
- `review_log` 2 行（cron 月级，2 个周期）；
- `memories/quarantine/` 与 `archive/` **目录根本不存在** → 两个月零 CONFLICT/DISPUTE 移出。

### 第二轮对抗审查修掉的缺陷（详见 `docs/ARCHITECTURE.md` §11）

7 个 blocker + 11 个 major，全部动态复现过，全部有回归断言。最严重的三个：
1. **跨圈同名候选被静默吞掉**（`mark_consumed` 只按文件名匹配）→ 数据丢失；
2. **插件按目录名判圈**绕过 `circles.json` 路由 → 无关项目看到别的圈的机密；
3. **`circles-write --file` 读不到时静默清空全部圈配置** → 一条错命令抹掉路由。

以及两个"立项要修的病被自己复刻"：
- `session_count = max(现有, 1)` 恒为 1 → 门② 的 A 判据在自己的实现里结构性不可达；
- 配置键名读错（`GATE_STALE_DAYS` vs `_DEFAULT`）→ 配了不生效，正是"死配置"那个最贵的教训。

---

## v3.1.0 —— 2026-10-25

见旧仓库 `VERSION.md`（回原文 + 配置 Guard + 备份加密 + 手艺分圈证据）。

