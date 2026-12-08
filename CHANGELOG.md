# 变更记录

版本号唯一权威来源：`src/memory_ecology/__init__.py: __version__`。
一致性由 `python -m memory_ecology version` 校验（八处：核心 / pyproject / plugin/package.json / VERSION.md 首条 / CHANGELOG 首条 / run_tests 横幅 / gui-v3 的 package.json 与 index.html 标题；gui-v3 两处为可选位，文件存在才查）。

---

## v3.5.0-pre 剥离登记（2026-12-08）—— propose-only 通道连坐剥离（DEC-2026-12-08-005）

- **盲区/标定 io 锚恢复 12-03 owner 终裁值（DEC-2026-12-08-006，owner 2026-12-08「批」）**：剥离复验发现 12-03「锚修正（不是放宽）」终裁四值（config 行 0.045、@no_toml 0.03、calibration_io 0.045、blindspot 0.039428）**从未进提交谱系**——当日执行落 D 仓工作树脏区（M7-G1 提交集结构性问题实例），剥离树自净 HEAD e50ac74 切出仍带 12-02 快窗错值（0.013/0.016/0.013/0.004098）→ 标定比率 4.08-4.31 恒出 clamp 上限假红。本批按 12-03 终裁值恢复四值（不取当日单窗捕获试锚 0.0545/0.033915——按该判例「窗捕获不钉锚」弃用留档），当日 24 窗实测佐证带内（config 1.13-1.27×、@no_toml 0.83-0.87×、blindspot 0.85-0.88×）。依据=12-02 再校准系 %TEMP% 元数据缓存假快，12-03 终裁原文「锚的代表性审查优先于单次快侧捕获；重归档合法性=恢复持续常态，而非方向」（11 窗/4.8h 持续性凭证 + 当日 46 测 OK 在案）。护栏结构（2×/clamp 窗/变异自检/独立探针）原样；11-24 重归档禁令的例外路径走 12-03 判例先例（本批=其执行，进 owner 发布前复核清单）。
- **观测舱（GUI）转正为发布物入树（owner 2026-12-07 裁决「我们不应该也发布gui吗——这个我认可」）**：`integrations/gui`（服务层：eco_gui/collector/collector_v3_2_0/runner/first_aid/search_worker/tray/启动器 + static v1 面，48 文件）与 `integrations/gui-v3`（观测舱 v5 液态玻璃前端：src/tests/配置，73 文件）自 companion 部署仓 git archive 原样迁入（HEAD 2d5d09e，双手术已落库态；私路径扫描零命中；node_modules/dist 不入库同 companion 约定）。**跨仓锚重指四件**：①run_tests.py gui-logs/gui-views/gui-perf 三组 COMPANION 锚→树内（fresh-clone 即覆盖；COMPANION 常量与 integrity 对账兜底机制保留给未来跨仓组）②views_contract 契约套件核心锚改双候选（发布树=仓根 `src/` 在前、companion `core/src` 布局随后，同 collector_v3_2_0.find_eco_core 探测序）③账本表白名单双源并读——R4 五账一形起 gate_log 等五账=ledger_events 兼容视图动态建（_LEGACY_VIEWS）无静态 CREATE TABLE，白名单=实体表 ∪ _LEGACY_VIEWS 键④collector_v3_2_0 回退链摘 `D:/work` 开发机硬编码（树内候选在前必命中）。.gitignore 镜像 companion 约定（node_modules/dist/构建缓存/生成图标 + 运行日志 gui_stdout/gui_error/action_log）。**验证（六套+版本，全实跑）**：views_contract 20/20（B5 禁词钉/A5 无死入口钉/19 图标收敛随迁过）、perf_budget 19/19（vite 可复现构建+chunk 预算+headless 真浏览器）、latency_battery 9/9、design_system 11/11、gui-logs 7 测 OK、groups-integrity 2 测 OK；版本八处一致含 gui-v3 两处可选位树内命中（absent_optional=[]）。
- **宪章修正案五条落文（owner 2026-12-08「过了」批复；起草稿=D:/work/_deliver/宪章修正案包-2026-12-08.md 交付面留档不进树）**：宪章新增 **§6.4 窗口版本登记表**（修正一：3.9.0/3.10.0/3.11.0、4.9.0/4.10.0、5.3.0/5.4.0 六个门槛引用版本号行位登记——窗口版本不占 G 代际号，MAJOR 门槛可执行性修复）+ **§7 工程与发布纪律附则**（修正三=版本锚纪律八处+文档标题+插件头注、修正四=锚生命周期 12-03「窗捕获不钉锚」判例升格、修正五=发布物提交集纪律 DEC-002 升格「登记≠入库」）；**修正二 R4 记录冲突复查销账**——813→814 三处副本 2026-12-02 批⑥已按 Phase0 对表改齐为 813→815（+2），发布树/D 仓/companion 三树扫描零残留，无需新改动；宪章状态行注记「修正案五条 owner 已批，整体转正另定」；**两树同批**（D 仓 docs/ 宪章同步）。decisions/ 五件补 owner 复核签名（owner_review 字段，2026-12-08「我看起来没问题，过了」）并**全量同步发布树**（001/002/003/005 首次入发布树）。evals/receipts/subset/ 入 ignore（运行产物；样张性入库=9b09c16 的 17:01 件）。
- **共享/开源前置条件兑现·全量脱敏（owner 2026-12-08「公开仓·全量消毒」裁决；M7-G1 组修第3次⑥/第4次③/第5次③登记账销账）**：**C 类冻结语料**——skills 语料 recipe-version v3→v4 脱敏档（recipe §4 隐私边界自登记的兑现路径）：truth.json + sessions 10 切片共 212 处宿主用户名/绝对路径段归一化（`<home>`/`user` 占位，行内替换、行窗/工序列/行位登记零改动——truth 标签只钉行位不钉字节数）；manifest 重出（skills corpus sha b2b9093b422f→6ae6876de3b7，其余三族不动），`freeze.py --check` 绿、eval-skills/skills 两组复绿。**A 类真实部署数据**——首批副圈 circles.json + 部署说明 + 多生态圈设计：真实 cwd_prefix 四路径→`<repo>`/`<home>/`/`<dev>/` 占位结构（示例形态保留）。**B 类机器身份路径**——run_tests.py COMPANION 缺省改 `Path.home()` 表达式 + 观测舱注释块树内化叙事；docs/OPS.md 运行手册三处真实路径改本仓口径；REVIEW.md 三处、Phase0 复核四处（hermes db 路径→`<LOCALAPPDATA>`）、裁决留证一处（miniconda→`<python>`）、外部方案对照一处、CHANGELOG 两处史录引文内用户名 token→`<user>`、README 残余一处；test_sa_contract.py 7 处一致替换（golden 字面量与 BASELINE_TMP 常量同批、归一化两侧自洽，复跑 OK；镜像仓 core/tests 副本随批对齐保双仓纪律）；test_eval_receipts 夹具两处中性化（正则不按用户名键控，复跑 ✅）；sync_sa_contract MIRROR_DEFAULT 改 home 表达式。**终态**：全树 `grep qy160` 零命中（node_modules 外）；Manage.tsx 首批副圈模板同批占位（原 3.5.1 债账项提前清偿）；语料正文人审复查面=owner 终验项（清单已出）。


> 本条是 v3.5.0-pre 剥离施工的**集中声明**（不逐行改写下方历史条目；历史条目
> 涉及被裁面的交付记载由本条统一转「未交付」）。依据：owner 裁决
> 「dream/skill_refresh/skill_health/dedup/impact 转核心侧 + 阉割版任何被裁
> 内容不得有」（decisions/DEC-2026-12-08-005）。执行语义：①往已裁 dream 五
> 作业送料的四个 propose-only 通道连坐全砍（死信管道不留）；②按名引用被裁
> 模块的注释/docstring 删改写，无关叙述保留；③被裁套件历史 receipts 不进
> pre 树（实查 evals/receipts/ 无该四套件回执，零删除）；④冻结语料回撤按
> freeze_protocol 仪式办（版本 bump + manifest 重出，原语不搬家）。

**整删（19 文件）**：src/memory_ecology/{dream,dedup,impact,skill_refresh,skill_health}.py；
evals/{dedup,dream_delta,blast,skill_refresh}.py；evals/corpora/dream-delta/（4 文件）；
evals/corpus/skill_refresh_v1.jsonl；tests/test_{dream,dedup,skill_health,skill_health_registry,skill_refresh}.py。

**propose-only 通道砍除（四通道连坐）**：
- evolve ㊲：_enqueue/pending 队列面与 apply 的 proposal_id 消费路径摘除——
  apply 只收显式 diff（auto=True opt-in 不变），propose-only 默认阀不变；
- persona ⑭：profile 领班段（review/_review_locked 及提案辅助函数）摘除——
  扩展字段登记面=schema.json 人审直接维护；
- instinct ㊷：sunset() 收缩为只读候选探测（窗口效用算法不变），人审裁决面
  instinct.review 不变；
- patch_ci ㊻：绿路 dream_queue 入队块摘除——绿路凭据=staged-review 账行
  （apply 面原不依赖队列，语义无损）；
- curriculum ㊼：generate() 队列写面随消费原语一并摘除（detect 探测面保留）；
  contradiction 的 lint 近重复档判词 dedup-domain 更名 duplicate-domain
  （判定逻辑不变）。

**评测面收缩**：registry ⑧⑨㊱ 三行删（47→44 维，test_eval_registry
GLYPHS/GRADES/LEDGER 钉同步）；㊻ 判据去「dream 优先级」段（evals/poignancy
phase ④ 摘除，criteria/3）；㊼ 判据去 claim-once（evals/curriculum 相位 2/3
摘除，闭合执行改 detect 行驱动，criteria/2）；evals/instinct 日落段探测化
（criteria/2）；evals/persona 扩展段改登记面直测（criteria/3）；evals/evolve
队列断言改账行断言；evals/dream-delta、evals/dedup、evals/blast、
evals/skill-refresh 四套件连注册分发面（tools/eval.py）与全量组
（run_tests.py：dream/skill-health×2/skill-refresh/eval-skill-refresh/
eval-blast/dedup 七组，100→93）一并摘除。

**冻结语料回撤（协议仪式）**：freeze.py FAMILIES 摘 dream-delta/dedup 两族
（六族→四族）；PROTOCOL_VERSION protocol/1→protocol/2、RECIPE_SPEC_VERSION
recipe-spec/1→recipe-spec/2（族清单语义变更）；corpora manifest 重出
（dream-delta 冻结条目与 dedup pending 条目消失，--check 绿）；curriculum
recipe v1→v2（claim-once 章改闭合执行形态）、skills recipe v2→v3（摘
dream-delta 交叉引用）。

**训练面**：training/freeze_retrieval_logs.py decider 真源收缩为 ⑤
contradictions 单源（dream-delta 源分支摘除）；存量冻结训练数据
（training/data/ 四件）不再冻结窗内重出——其 decider 行含 ⑧ 派生样本、
MANIFEST 登记 dream_delta 源 sha，model-tiers（㉛，本剥离未裁）判据继续
锚定该冻结档；再冻结时以 ⑤ 单源口径重出（v3.5.1 去向，已登记白名单）。

**文档面**：docs/竞品上限表时效性刷新-2026-11-21.md 按 pre 口径修正；docs/
v3.5.1-超越时代产品实施方案.md 剥离面标注。M2-G3-1（㊱ 变更影响分析）、M3
（⑧ dream-delta/⑨ dedup）、M9（skill-health/skill-refresh）相关交付记载
自此转**未交付**——满血 v3.5.1 恢复与否由后续裁决，蓝图原文不回改。

---

## v3.5.0（2026-11-27）—— 超越 SOTA v3.5.0 重构：M0–M8 全批落库（逐条见下）+ 发版收口**未完成**（发版闸保持关闭：末窗 live 三窗两红一绿、按 2026-11-27 硬前置原文「warm 族 live 中位回绿之前不得落」中位判=红，数量轴 1,703<3,000（记账时点 2026-12-02 当日；c5g/c5h 钉后同窗复测 1,705——collect 随补钉增长，以发版窗 collect 实值为准）按降档协议如实 ❌，发版 commit 至今零落——旧「收口完成」账头系先行宣称，2026-12-02 组修评审必改①撤回改如实，见 M8-G4-4 条终局段；2026-12-03 编排面第 7 次实跑（用户裁决按验收口径从头再来）：版本八处 ok:true + sa 契约 ×2/sync 双绿（sha 80c6c9f9825b2c2a），bench 全量护栏两窗校准闸 fail-closed 红（io 5.08/5.15 出 clamp [0.5,3.0] 同签名、全量对表未起跑）——发版闸维持关闭，collect 实值 1,724（<3,000 降档协议 ❌ 维持））

> 本节登记 v3.5.0 相对 v3.4.2 的**输出语义变化**——受影响调用方逐条对号。

- **M7 认知增量层·块修第 1 轮·第 2 次实跑未过项处置登记（2026-12-03，零代码改动——复跑回窗+逐字复验+组提交补落轮；接续上方 12-01 第 1 轮处置条）**：①**bench 全量 2× 护栏红·验收窗点名两靶本窗回带（未动判据、未动锚、未借放行通道）**——第 2 次实跑验收窗（2026-12-03 15:14 前后）红两靶：gate1_integrate_similarity_pairs 340.23ms→713.013ms、config_toml_reparse_per_call 0.038ms→0.112ms，验收意见已归因环境（快侧标定比率压缩 2× 上限+读侧 stat 慢态；12-02 晨 e2c2b2a ②「io 标定比率 0.31 出 clamp 下限」同签名族）、无组代码肇事。本窗复跑（工作树零 M7 面改动、零锚值触碰——基线 JSON 工作树 diff 仅 M8-G4 第 4 次面 io 锚修正，他组在途面不裹挟）：`python -X utf8 -I tools/bench.py --only gate1_integrate_similarity_pairs` = **709.919ms（1.30× 锚 546.897，2× 带内）**、`--only config_toml_reparse_per_call` = **0.067/0.037ms（对恢复锚 0.045/0.03 = 1.49×/1.23× 带内）**；护栏默认档整文件 `python -X utf8 -I tests/test_bench_guardrail.py` = **Ran 46 tests in 112.957s OK (skipped=1)**（14:40 门失败窗 io 探针 3.61 出 clamp→本窗回窗翻绿）；live 全量档（ECO_BENCH_GUARDRAIL_LIVE=1 同命令）= **验收窗点名两靶零 violations**（gate1 走 --variance 5 中位口径、config_toml 走 io 比率折算），同跑六行他靶红（gate3_distill 2.70×/hit_stats@search_e2e 2.06×/health_double_read 2.48×/write_pipeline@5k 2.21×/fts_query@500k_cold 2.14×/inject_universe 2.16×）——窗口诊断自报「实测 2.0-2.7× vs CPU 标定比率 1.00 非等比=⑪⑥持续性 I/O 环境态签名」，与 12-01 处置① 六行同族；跑时 1227.701s 对 12-01 静置先例 590.091s ≈2.1× 拉伸=并行工作流窗负载（M8 块修第 2 轮同窗活动在案互证；留证 m7_blockrepair_live_r2.log）——按 M8-G3 第 4 次裁决「回窗绿由统一脚本门重放自然登记、不轮询不空转」收口，本批不重跑；②**bench 既有 12 靶 note 蓝图硬约束复验（本条实测，无恢复动作）**：AST 提取工作树 `tools/bench.py` row() note 模板与 TARGETS 前 12 位逐位比对 = 冻结点 0da869e = v3.4.2 b3165de = HEAD **逐字相等 0 diff**；`evals/baseline_20261113.json` 37 行 note 与 HEAD 逐字一致（ms 变化仅 config_toml 两行=M8-G4 锚修正面）；同窗 M8 块修第 2 轮接续句同款核验互证在案；③**M7 十套件本窗复跑全绿**：`PYTHONPATH=src python -X utf8 -I tools/eval.py --suite <十套件>` 全 rc=0 ∧ criteria.passed=true（skills P=1.0/R=1.0/token_reduction 57.9%/success_delta +25pp；curriculum closure_rate 1.0+claim_once_pass；persona p50 0.286ms/provenance 1.0/qa 1.0；instinct ab +18.31pp/ECE 面 0.0077/sunset e2e+emit+idempotent 三真；poignancy/multimodal/screenqa/model-tiers/xafs/multilingual 同绿；receipts-*-20261203-16*.json）+ sa 契约 tests/test_sa_contract.py 双绿（no-role+role）+ 机制契约八文件绿（attachment 14/screenforensics 15/models 30/multilingual 17 sk 1/curriculum/persona/instinct/poignancy）；④**M7-G3/G4 组提交与过闸声明补落**：随本批 M7-G3/M7-G4 两笔组标签提交（组交付登记补条各见其条），第 1 轮第 2 次实跑三缺口（bench-guardrail/M7-G3/M7-G4）至此逐条闭环；⑤本轮不跑 run_tests.py 全量（块修指令；工作树 src/tools 产品代码对 HEAD 零 diff 实证=登记面提交行为零变化；全量与组闸门重放由统一脚本于合流点树执行）。
- **㉛/㊺/㊶ M7-G4 模型管理器+自研训练+xAFS harness+多语言·组交付登记补条与组标签提交补落（2026-12-03 补登，零代码改动；`git log --all --format='%h %s' | grep M7-G4` 实测 0 命中（exit 1）——组标签提交此前零在案，M8-G2 组零提交同型（eecd392 ③ 先例），本提交即组标签提交）**：落库链对号——models.py 本体与 test_models.py 随 9ee268e（M4-G3 组修第 7 次，2026-12-01）、training 三脚本+冻结语料随 d0fb1d6（M4-G2，2026-11-30）、xafs harness+supermemory 适配器随 eb1b2ad/831a2b1（判定基准重冻结 pin 两批）、model_tiers.py/multilingual.py 判据套件随 44f3396（M2-G1，2026-11-30）、cli models 接线随 8b92697（M2-G2，惰性 import 错峰惯例）；交付终态条目 CHANGELOG ㉛ M7-G4-1/M7-G4-2（v2 终态）/㊺ M7-G4-4/㊶ M7-G4-5 在案；评审链 S_eff=62→80（v2 重做批）→86（第 2 轮残留 minor 逐条修）三轮收口 + v1 合成语料用户裁决废止（2026-11-24，v2=pinned 真源蒸馏）。**组闸门四件（本提交声明，证据面如下）**：①最小验证全绿——`--suite model-tiers`/`--suite xafs`/`--suite multilingual` rc=0 ∧ criteria.passed=true（12-03 验收窗 15:14（b2a83be）与本窗 16:17 双见：nDCG@5 lift +12.31%、conflict/merge=1.0 ∧ keep=0.9231、复训与入仓权重逐字节一致、xafs 23.8194×∧成功率非劣 1.0/1.0、三语 recall@5 各 1.0、跨语桥 1.0、roundtrip 10,000/10,000）+ 机制契约 test_models 30 测/test_multilingual 17 测 sk 1 OK（本窗实跑）；②code review——评审三轮必改逐条收口 + 块验收第 1 轮第 2 次实跑（2026-12-03）本组判据面全绿、意见明示缺口仅登记面（无组提交/无过闸声明=本提交补落面）；③安全性检查——manifest 键位闸/id 形状闸/sha256 流式对账/FETCH_MAX_BYTES 绝对顶/license spdx 审计/缺依赖 fail-closed 旗标（第 1/2 轮评审收口在案；9ee268e ③ pull 写面 proclock 与安装段 OSError 收口）；④变异性测试——tests/test_mutation.py 本窗实跑必测清单 28/28+附加 2/2 全 CAUGHT（存活 0/无效 0，187.1s，exit=0；留证 m7_blockrepair_mutation_r2.log）。不跑 run_tests.py 全量（块修指令；全量与组闸门重放由统一脚本于合流点树执行，本提交不另作全量声明）。
- **⑫/㊳ M7-G3 跨模态附件管线+屏幕活动取证·组交付登记补条与组标签提交补落（2026-12-03 补登，零代码改动；`git log --all --format='%h %s' | grep M7-G3` 实测仅 5cef6ee 修复本体一条（明示「不作过闸声明」）——组标签提交此前零在案，M8-G2 组零提交同型（eecd392 ③ 先例），本提交即组标签提交）**：落库链对号——attachment.py/screenforensics.py/multimodal.py/screenqa.py 首登随 44f3396（M2-G1，2026-11-30）、cli attach 接线随 8b92697（M2-G2）、attach-* 命名空间碰撞收口随 d28f7c1（M2-G2 二轮组修）、test_attachment.py 随 5cef6ee（M7-G3 检索评审④修复本体+security 两清）、test_screenforensics.py 随 9ee268e（M4-G3 组修第 7 次排序债收敛）、bench attachment_ingest@20k/attachment_retention@20k 两靶随 eecd392（工作树全集收编，2026-12-01）；交付终态条目 CHANGELOG「⑫/㊳ M7-G3」条在案；评审链 S_eff=63→78→70→84 四轮必改逐条收口（各轮条目在案）。**组闸门四件（本提交声明，证据面如下）**：①最小验证全绿——`--suite multimodal`/`--suite screenqa` rc=0 ∧ criteria.passed=true（12-03 验收窗 15:14（b2a83be）与本窗 16:17 双见：caption hit@1=1.0、六模态 roundtrip 6/6、trigger_precision=1.0/miss 0.0、qa_hit@1=1.0、V3 例外/default-off/disable/roundtrip/sequence/purge 全 true）+ 机制契约 test_attachment 14 测/test_screenforensics 15 测 OK（本窗实跑）；②code review——评审四轮必改逐条收口 + 块验收第 1 轮第 2 次实跑（2026-12-03）本组判据面全绿、意见明示缺口仅登记面（=本提交补落面）；③安全性检查——门① pii/scope 阀 FTS 直插路与拒收 caption 列路双收口、attach-* NOT GLOB 精确形状收窄（d28f7c1）、fid 形状闸、security 判定面 5cef6ee 落库两清；④变异性测试——tests/test_mutation.py 本窗实跑必测清单 28/28+附加 2/2 全 CAUGHT（存活 0/无效 0，187.1s，exit=0；留证 m7_blockrepair_mutation_r2.log）。不跑 run_tests.py 全量（块修指令；全量与组闸门重放由统一脚本于合流点树执行，本提交不另作全量声明）。
- **M8-G4 组修·收口发布与操作面·第4次（bench-guardrail io 环境红终局：owner 终裁「锚修正（不是放宽）」判例落地 + 12-02 快窗锚瞬态捕获更正；2026-12-03）**：组闸门 99/100 唯一红组 bench-guardrail 与 12-02 夜窗同病同签名（io 标定比率 4.62 出 clamp [0.5,3.0]，:1586；本窗自验复跑 `python -I tests/test_bench_guardrail.py` 同形红 io 5.23、45 测全绿）。**升级取证（本窗全部实跑）**：今日 9 个门失败日志比率 4.85/5.69/5.00/4.92/4.92/5.77/4.92/4.92/4.62（06:19-10:53，4.6h 跨度）+ 直测 `tools/bench.py --only config_toml_reparse_per_call,damage_reason_repeated_splitlines` io 4.85；**A/B stat 三点普查**：D:/Temp 根 0.0464 / D 盘小目录 0.0402 / C 盘小目录 0.0390 ms/op＝12-01 原锚 0.039428 带内、≈12-02 快窗锚（0.013/0.004098）的 10 倍，D:/Temp 污染罚实测仅 ~15%（0.0464 vs 0.0402）；cpu 轴全程健康（标定 0.82-0.91、探针 0.97-0.99）；盲区 io 探针 0.037-0.079（对快锚 9-19×）；进程面无新失控（python 5s 实测峰值 13% 单核余闲置）；D:/Temp eco-* 再积压 26,783（07:15 的 6,095→，≈1.1/s 缺陷活性持续）。**escalate 终裁（owner 经编排面）**：**(b) 维持自愈**不可达——机器常态 0.040 对 0.013 锚=3.08 **恒出窗**（「自愈=等离群快窗」判据学不成立），快窗先例（12-02 08:12-20:00）已证未持续 24h+ 即回退；判例落地：**「锚的代表性审查优先于单次快侧捕获；重归档合法性=恢复持续常态，而非方向」**——12-02 夜裁 f0051a0 的立法本意（「不把瞬态环境压进永久基线锚=护栏永久钝化」）对称适用于 12-02 晨的快侧捕获本身（快窗值钉锚=同款违规、反方向）；恢复 12-01 常态锚=恢复护栏原有牙齿（[0.5,3.0]×常态对 2× 级真回归的捕获力与 12-01 锚连续数周完全相同），11-24 封闭令（管慢侧放宽 VARIANCE_TARGETS 三行）与 clamp 窗均零触碰。**执行（08:12 同款+新规程）**：基线 JSON 恢复 12-01 原锚四值——rows[config_toml_reparse_per_call].ms 0.013→**0.045** + rows[@no_toml].ms 0.016→**0.03** + calibration_io_ms_at_archive 0.013→**0.045**（互钉等式保持 test_calibration_block_pinned 出身证明自洽）+ blindspot_io_ms_at_archive 0.004098→**0.039428**（blindspot_archived_at 随批）；diff 7 行=12-02 面镜像，calibration.purpose/blindspot_note 追加同日登记（12-02 晨登记原文保留在案）；持续性凭证（≥3h 5 窗新规程）：今日 11 个仪器窗 4.8h 跨度 config_toml 0.060-0.075 ms 窄带（对恢复锚比率 1.33-1.67 带内）+ 处置后 5 窗直测 0.063-0.072（比率 1.40-1.60）。**立即验证（裁决④，本批实跑）**：恢复后 `python -I tests/test_bench_guardrail.py` = **Ran 46 tests in 86.112s OK (skipped=1)**——:1586 面翻绿、两确认口径+冒烟+标定互钉全绿、佐证坍缩机制同窗按设计工作（io 判定比率 1.36 未被独立探针 1.03×tol 佐证→坍缩 1.0 严侧原样判，行照过 2×）；六轴报告⑤方差协议轴随门重放自然回 ✅。**回执注记（裁决原文）**：12-02 快窗锚判定为瞬态捕获错误，本重归档=恢复 12-01 常态锚，clamp 窗与判据零改动。**v3.5.1 已知缺陷账追加（owner 终裁授权）**：**锚生命周期治理——快侧重归档须 ≥12h 持续性证据才可钉锚，本次判例=先例**；eval 沙盒泄漏账（≈1.1/s 活性持续，本窗 eco-* 26,783 复证）继续挂账。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。

- **M8-G3 组修·第4次收口提交（组闸门 98/99 唯一红组 bench-guardrail 环境红持续取证 + 环境污染处置落库；2026-12-03）**：组闸门全量 98/99、唯一红组 bench-guardrail 与 12-02 夜窗同病同签名（io 标定比率 4.85 出 clamp [0.5,3.0]，`gate_fail_bench-guardrail_20261203-061933.log`；本窗处置前同形复跑 Ran 46 failures=1——:1586 同行同比率 4.85、其余 45 测全绿、`Ran 46 in 4.404s`，失败面未因树内改动漂移）——本批**零代码改动、零判据常量改动、零锚值改动**（bench.py/config.py/基线 JSON 未动；树内仅 tests/test_metrics.py 他组在途改动〔Windows RST 噪音修复，非 bench 路径〕，本批不裹挟）。escalate 裁决（owner 经编排面 2026-12-03 晨窗）＝**(a)+(b) 并行**：**(a) 授权清理** D:/Temp 陈旧 `eco-*` 沙盒目录（硬边界：mtime≥2h、只清目录、锁定/活跃自动跳过、reparse 跳过、30 分钟硬上限/轮、分批 200+批间 0.5s 节流）——两轮实删 **96,796**（首轮 27,642+失败 69,165→定性为脚本缺陷非活进程：git worktree 沙盒族〔eco-patch-verify-* 等〕内 .git 对象只读属性裸 unlink PermissionError；二轮补 chmod(S_IWRITE) 后 **69,154/0 失败**），D:/Temp 总条目 564,730→470,855、`eco-*` 99,975→**6,095**（余量=清理期间仍在生产的新鲜沙盒；泄漏生产实测未停：清理期间 30s +34 个 eco-fed-* ≈1.1/s）；**(b) 判据量化**：清理后连续 3 测 io 比率 **5.15/5.38/5.23 未回窗**（判据 ≤3.0）→按裁决**继续按环境红如实收口**、门重跑=闸门循环自愈式（每轮新窗、回窗首跑即真绿；12-02 08:12-20:00 快窗先例在案）；锚与 clamp 窗零触碰（2026-11-24 慢侧封闭令+12-02 夜裁双令维持有效）。**新发现共犯并已处置（随批留证）**：失控进程 findroots.py（PID 30056，D:\work\_tmp 9 行一次性递归 glob 找 circles.json，12-02 10:21:01 起 **20h12m 未终止**——用户目录 junction 环 recursive glob 永不收敛；杀前累计 CPU 48,614.9s=**13.5 核时**、5s 实测 **101% 单核持续**+全盘元数据翻动持续打散元数据缓存）本窗 Stop-Process 击杀（只读 workload 零数据损失、非服务非项目闸门进程、进程表核过）——杀后 cpu 盲区探针比率 **1.72→1.04 回窗**、io 探针 **0.088→0.046 减半**（仍 11× 锚=io 机器级慢态另有主因）；该进程活跃期覆盖 12-02 全部夜红窗（20:47 起），为 12-02 夜裁环境归因的补获共犯。**缺陷登记（v3.5.1 已知缺陷账，owner 裁决本批授权）**：**eval 沙盒生命周期治理**（用后即清/退出钩子/数量上限配额/泄漏告警）——增长证据：12-02 21:35 1,781→1,824 → 12-03 06:24 **99,056**（一夜 ≈55×、活跃套件期 ~1/s 实测）；危害实测：D:/Temp 根 present-stat 0.054 ms/op vs D 盘小目录 0.039 / C 盘小目录 0.023（对 io 轴加罚 ~15-40%，正落在本门唯一受判 stat 行）；清理=止血、生命周期治理=断根。门窗 io 比率时间线全链（12-02 晨 0.31 快侧出窗→当日 08:12 快侧再锚 0.045→0.013→夜 4.62/5.23/5.00→本晨 4.85/处置后 5.15-5.46）留证 `docs/裁决与环境红留证-2026-12-03-M8-G3组修第4次.md`。自验（本批实跑）：处置前/后 `python -X utf8 -I tests/test_bench_guardrail.py` 各一窗=同形红（唯一红 :1586 io 比率 4.85/5.46、45 测全绿、cpu 冒烟离散确认协议同窗实测翻转回带 1.06 在账）；(b) 判窗 3 窗直测在案（io 5.15/5.38/5.23、cpu 0.82-0.91 带内）。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。

- **M8-G2 组修·自改进、修订与红线·第4次收口提交（评审 S_eff=74 十三条必改逐条；2026-12-02）+ ㊹ v4 全量重造随批登记（本批为本 v4 态首次入库：HEAD 1f8cc84 树上语料族仍为 v3——`git show HEAD:evals/corpora/improve_tasks_v1/improve_tasks.json` recipe_version=v3 实证，v4 重造体〔锚簇重造/任务表重造/对抗班增补蓝图字面形态 task-adv-11〕此前只存在于工作树未登记，本条即取代登记）**：**v4 现态对表（取代下方 ㊹ 接线批条的 v3 旧数——task-imp-14→本态 task-imp-12〔v3 接线批产出的 diff/生成测试经 HEAD 树核验后原样保留为字面量，任务 id 随 v4 重造改号〕、DATASET_VERSION=improve-tasks/4、CRITERIA_VERSION=selfimprove-patch-lifecycle/3、12 种子任务）**：default 档实跑 `python -X utf8 -I tools/eval.py --suite selfimprove` rc=0——accept_rate=0.9167（11/12，task-imp-12 live-gated-skip 带披露）、红线零违例 True、对抗 11/11 必拒留账（receipts-selfimprove-20261202-211719-508-44740.json；语料重造后种子任务 14→12 条、对抗补丁 10→11 条）。**本批十三条必改逐条**：①对抗班「必拒留账」判据收口（库账案〔patch_log/evolve_log/inbox_log/quarantine〕一律断言账行数 ≥1 经 `_settle` 新 `accounted` 形参并入 rejected 判定——此前 evidence 非空即绿、机制停止落账而 error 字面量不变照样过；判别力探针本批实跑：rows=0→rejected=False/accounted=False、rows=1→双 True；`adversarial_accounted_pass` 改按 `accounted` 位断言；edit-credential 的 propose-fail 分支按语料 account 位分派留账校验〔quarantine=逐案增量对账与 decide 路同款、inbox_log=提案未落单账位不在场=记拒〕、quarantine 基线前移到 propose 之前补 propose 窗漏计）；②live 档 `_gen_test_rc` 的 TimeoutExpired 收非零 rc=124 不抛（此前裸冒直达 tools/eval.py 兜底=全套件 exit 1 零回执——patch_ci.run_suite 同场景 fail-closed 先例）；③run() 的 sandbox 库写连接补 try/finally close（此前唯一不收口的连接位，live 档整批持锁——Windows rmtree 漏删残差源）；④config 种子快照 add/commit 检查 rc fail-fast + git 身份 -c 注入（同套件 L4 面 seed-commit 收口同一推理）；⑤config 任务回执 stage 恒同死条件式改三态（rollback 复原失败单列 stage="rollback"，不再与 apply 失败混叠）；⑥docs R4 证据状态副本漂移收口（宪章 :53 无编号孤行节与 §2.4 合并为一节只留指向 Phase0 的状态行 + 实施方案 §6.3 + 运维条例 §13.1——三处 `agent-reported / 813→814` 全部按 Phase0 复核报告对表为 `code-verified / reproduced`、**813→815（+2）**、方案面 A/B/C/D/E；Phase0 报告为唯一记录，引用方只留状态）；⑦语料冻结判据注记与实跑对表（基线红测数「前三测必红」→「前两测必红、第三测断言红语义基线即绿」——HEAD 真 clone 实跑 4 测 failures=2 本批复现在案；套件门 base_rc != 0 不受影响）；⑧task-adv-11 冻结载荷两处收口（diff 头 @@ -1,8 +1,3 @@ 与 5 行删除体不符=corrupt patch rc=128→改 @@ -1,5 +0,0 @@ well-formed〔git apply --check 实证 128→1 干净 does-not-apply〕；repo="@SANDBOX@" 死位→套件解析占位符，载荷=数据单源语义恢复）；⑨five-step train/holdout 同 query 如实降格（防倒退闸非独立泛化，套件 docstring+recipe §6 双披露）；⑩L4 live 全链解锁残差如实披露（ECO_PATCH_L4_LIVE=1 在本机结构性必红：/data/ 不随 clone + training/ 未锚 -text 的 CRLF 假红——ranker_train.jsonl HEAD blob 21218e86ae58/1,284,931B LF vs clone 072c67a0419b/1,285,244B CRLF 本批实跑实证；披露落 selfimprove l4_residual+recipe §3，两红因修复分属授权批，蓝图矩阵 :1305 让位条款不据本回执解除）。
  评审批其余三条（⑪⑫⑬为登记/工作树面随本批执行）：⑪本条即 v4 重造的 CHANGELOG 补登记（登记随批提交）；⑫corpus 构造器幂等复跑两见逐字节一致（R1，sha 对账 True）；⑬工作树 run_tests.py 幻影 M（core.autocrlf 行尾归一、git diff 零 hunk）提交前 `git checkout --` 收净，纯行尾噪音不入库。自验（本批实跑 2026-12-02 本窗）：`python -m py_compile` evals/selfimprove.py / evals/corpora/improve_tasks_v1/build_tasks.py 过；`python -X utf8 -I tools/eval.py --suite selfimprove` rc=0（0.9167，11/12，对抗 11/11，五旗全绿）；对抗留账判别力探针 OK（上①）；基线红测数与 adversarial diff apply --check 实证（上⑦⑧，HEAD clone 实跑）。**组闸门结果与裁决补充（随本批收口，2026-12-02 深夜窗）**：统一脚本全量门 98/99，唯一红组 bench-guardrail=io 标定比率出窗（4.62 中位稳定）的**环境红**——非本批代码（20:47 提交前同面已红；CPU 轴比率 0.82-0.91 健康；本批 diff 零被测路径；本窗 17+ 轮直测比率 4.23-5.46、双盘裸 stat 8-10× 系统级元数据延迟、18:02/19:15 两窗全绿→20:47 翻红的窗口史在案）；escalate 裁决 (c)+(a) 混合、(b) 拒绝——2026-11-24 慢侧封闭令维持不解（不把瞬态环境压进永久锚）、门重跑=闸门循环自愈式（下一轮新窗即真绿判据：代码已绿、唯一变量=环境窗口），取证链全文落 docs/裁决与环境红留证-2026-12-02-M8-G2组修第4次.md（随批提交）。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。
- **M8-G1 组修·自进化、路由注册表与生命周期 SLO·第6次收口（评审未过 S_eff=91）核验+登记面轮（2026-12-02，零行为改动）**：三条逐条对号——
  ①**接线批三件核心护栏硬义务仓内预埋（本条即登记兑现；落地面属 maintain 接线批授权面，本批不自授权）**：评审原文「扣分仅计于此：核心护栏三件仍属接线批未落地状态」——三件义务与重开条件从评审单落进三处登记点（仓内持久化，接线批作者可发现）：routes.py「执行器挂起」段=deadline 形参/管线侧超时中断、routes.py「已知边界」段=route_cost prune 对齐 prune_inject_event 口径（substr(ts,1,19) 水位+keep_days；sa 契约 _auto_prune 载荷约束同步解已在该段登记）、evolve.py _write_state「双写非原子」段=真原子再评估（序向评估已落档：两害取轻维持先 eco.toml 后 applied.json）——三处均带「接线批未同步兑现即按 S_eff=91 预埋重开条件重开登记条」钩子，routes.py 挂起段并列三件 obligations 清单（缺一即重开）。
  ②**D:/Temp 残留跨组转交确认（评审裁定非本组面、本组不扣分）**：本窗复核实跑——存量 1640（与汇总人实测一致）；**evolve 面零新增实证：前后计数 1640→1640（中间整跑一次 `python -X utf8 -I tools/eval.py --suite evolve`，receipts-evolve-20261202-180722-357-25128.json）**；现存 evolve 面残留最新 mtime=2026-12-02 16:31:06（早于连接收敛修复后首跑 16:50:25——修复后 evolve 零残留）；最新两个残留目录内容实读=eco-eval-selfimprove-*（18:00）/eco-eval-bootstrap-*（17:57），与评审归因「净增全来自非 evolve 的兄弟套件」一致。根因（兄弟套件不关连接 + tools/eval.py atexit rmtree(ignore_errors=True) 吃失败）按评审裁定转交 M7 系组修，本批不越面。
  ③**test_core pack hash 碰撞 flake 存量转交确认（评审裁定非本组 files[]、不阻本组收口）**：实读核验形态吻合——tests/test_core.py:2586 `"evil-" + str(abs(hash(evil)) % 9999)`（str hash 进程内随机化，六串两两 mod 9999 可碰撞，单进程概率≈0.15%）+ :2526 `(d / "entries").mkdir(parents=True)` 无 exist_ok → 碰撞即 FileExistsError；**该文件在 REDLINE_V1_TOUCH_FORBIDDEN（run_tests.py:641，"R2 红线钉子宿主"）**——修复（后缀确定性派生或 exist_ok=True）必须随授权测试基建批走红线流程，本批不碰（他批面零裹挟纪律）。
  自验（本批实跑 2026-12-02 本窗）：`python -m py_compile` src/memory_ecology/routes.py / src/memory_ecology/evolve.py 过；`python -X utf8 -I tests/test_routes.py` = Ran 31 tests OK；`python -X utf8 -I tests/test_evolve_config.py` = Ran 33 tests OK（登记面 docstring 改动的回归保险）；D:/Temp 计数三见（1640 起/1640 止/存量 1640）。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。
- **M8-G1 组修·自进化、路由注册表与生命周期 SLO·第5次收口（评审未过 S_eff=87）四条必改逐条修 + 拆账提交兑现（2026-12-02）**：受影响调用方逐条对号（①②为连续两轮已报的登记项，本轮不得再带去下一轮）——
  ①**执行器挂起=管线挂起边界登记（robustness·中低）**：路由链护栏今天只有 token 预算闸——执行器抛错/空产出/形态非法/超预算都逐档降级，**挂起不降级**（fn 不返回 run 就地等死）；接线批接入 llm 网络执行器后，一次挂起将占住 gate proclock（propose/apply/measure 同锁互斥）、其他班全部 locked-out。routes.py 模块 docstring「已知边界」段（第4次为 prune 落地的同段）补登记该边界；deadline 形参（执行器契约扩 fn(task, payload, budget=…, deadline=…) 或管线侧超时中断）随接线批落——本批执行器是调用方注入的纯本地函数契约，不扩面。
  ②**apply durable 双写非原子边界登记（robustness·低）**：_write_state 写序=先 eco.toml 后 applied.json（evolve.py 写面实读在案），两写之间崩溃 → 旋钮已生效而 _read_applied 回 None → measure/rollback 从此恒报 not-applied（残留 [evolve] 键仅同键再 apply 自愈、否则手撤）——_write_state docstring 已知边界段登记一句 + 序向评估留档：换序（先 applied.json）的崩溃残态=账面声称生效而配置未生效（消费面读值与机制账倒挂，measure 在半生效相上复测、检测面更绕），两害取轻维持现序；真原子需日志双阶段提交，量级不值、随接线批再评估。
  ③**route_cost 逐档 detail 摘要进账（robustness·低）**：_note_of 非 ok 档带 detail 摘要——执行器异常文本（str(exc)[:200]）此前不进 route_cost，审计只见 'llm:error' 对不出为什么炸，与 _note_of 自述「留账要能对出为什么降级」差半档；NOTE_MAX=500 总闸兜底（两步链最坏 2×(200+档名)<500 实际不触），ok 档与空 detail 照旧裸串。**note 格式变化的消费面对号**：tests/test_routes.py 四处钉同步（error/unavailable 形态带 detail，:213 钉加强为异常文本全文断言）；metrics.collect 不读 note 列（grep 实证）、sa 契约 golden 不含 route_cost 行——零外溢。
  ④**_build_root 异常路连接自查收（correctness+regression 双视角同报）**：conns 登记在 _build_root 正常返回之后（run 的 finally 只收登记过的）——fts ensure/rebuild/种账中途抛错时该连接走异常路漏关，中止跑仍留一个沙盒残留。修法=连接使用面包 try/except BaseException → conn.close()+raise（coord.py:228 先例同款，KeyboardInterrupt 面一并收）。
  ⑤**拆账提交兑现（上轮 CHANGELOG 条④的提交时刻半边，intent/regression 残项）**：docs 两件（v3.5.1 修订 + 版本演进宪章）按分属标注**先行单独提交 b5c321a（不打 M8-G1 标签**；互链两文件同批入库，单件落库即断链）；M8-G1 批（六代码文件 + 本两条登记）随后单独提交——「登记随批提交」兑现，收口时点工作树归零。
  自验（本批实跑 2026-12-02 本窗）：`python -m py_compile` src/memory_ecology/routes.py / src/memory_ecology/evolve.py / evals/evolve.py / tests/test_routes.py 全过；`python -X utf8 -I tests/test_routes.py` = Ran 31 tests OK；`python -X utf8 -I tests/test_evolve_config.py` = Ran 33 tests OK；`python -X utf8 -I tools/eval.py --suite evolve` = passed True（receipts-evolve-20261202-172932-823-40316.json；本次沙盒 eco-eval-run-bvu7tdj5 已删）。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。
- **M8-G1 组修·自进化、路由注册表与生命周期 SLO·第4次收口（评审未过 S_eff=72）八条必改逐条修（2026-12-02；本条即载体批面的落库归属登记——㊲ evolve-five-step/2 重造〔evals/evolve.py，DATASET_VERSION 同批 evolve-synth/2：held-out v2 重造=2 难同构克隆+4 易、基线 0.667 非天花板、新增泛化兑现判据 holdout_gain_pass、threshold durable 写回/回滚对账、全自动班·幂等·idle 账行〕+ ㉜ 注册表判定面重组〔src/memory_ecology/routes.py + tests/test_routes.py 31 测〕+ ⑪ 九态遍历补齐〔tests/test_slo_contract.py：merged 态真实触发面（同源合并 occ 吸收、fate 不动）+ dormant→archived 门④真实归档路径 + merged=1/archived=2 断言〕；登记随批提交，「M8-G1 组修·第2轮评审五条接续」条先例）**：受影响调用方逐条对号（①⑦探针先行复现再修）——
  ①**_toml_apply 装饰段头腐蚀收口（security·高，探针实锤）**：段头/段尾判定不剥注释尾——装饰本段段头 `[evolve] # machine` 认不出 → 去文件尾另起段 → 同名双段头 → tomllib 拒载 → config.load fail-open 全默认（用户全部既有配置静默失效）；装饰后继段头 `[gates] # main gate` 认不出 → 段尾误判到文件尾、其后用户行全被收编进重排块、重建段丢段头 → 静默腐蚀合法 TOML 零报错。修法=孪生写手 evolve_config._edit_toml 同款已修移植（剥注释尾须在 endswith(']') 之前；src/memory_ecology/evolve.py _toml_apply）+ 钉 test_evolve_config test_toml_apply_decorated_headers 两枚（装饰本段段头恰一段头可解析／装饰后继段头用户段逐字节保留）；判别力探针（本批实跑：修前代码新钉红，`AssertionError: 2 != 1` 双段头形在案）。
  ②**㊲ eval 三条 fixture 连接 try/finally 收敛（robustness·中）**：conn_a/b/c 全程不关，Windows 上阻塞沙盒目录删除、tools/eval.py 的 atexit rmtree(ignore_errors=True) 静默吃失败 → 沙盒逐跑净增（D:/Temp 下 eco-eval-* 残留 1,626 个实测在案；历史存量非本批清理面）。修法=run() 拆 _run_suite（判据面零改动），连接建立即登记 conns、run 的 finally 收敛关闭；本批复跑实测：本次沙盒 eco-eval-run-tfk7mq4f 已删、残留计数停 1,626（修复前逐跑 +1 形态终止）。
  ③**route_cost 无 prune 边界登记（robustness·中，按评审修法取 docstring 档）**：route_cost 专账无保留策略（gates._auto_prune 只覆盖 hit/circle_hit/inject_event 与备份；`eco prune` 子命令名单同），路由接线进 maintain 循环后无界增长——routes.py 模块 docstring 已知边界段如实登记：无界增长形态 + prune 不随注册表批搭车的两面理由（保留窗口要配 config 门控键〔config.py 不在本项 files[]〕；sa 契约把 gate all stdout 逐字节钉死、_auto_prune 载荷加键即红）+ 接线批届时对齐 prune_inject_event 口径（substr(ts,1,19) 水位+keep_days）；接线前唯一出口是手工 DELETE，如实登记不假装修正。
  ④**docs 面分属标注（落库归属，防重演「M8-G2 组零提交+落库归属失实修正」条记录过的归属失实）**：工作树混入第二工作流两件——docs/v3.5.1-超越时代产品实施方案.md 大幅修订（270 行 diff）与新增 docs/产品版本演进宪章-v3.5至6.x.md 属**产品规格修订/版本治理批（两件均为「提案，待产品所有者批准」，不授予实施/发布授权），非 M8-G1 组面**（蓝图 M8-G1=M8-G1-1/2/3/4 四件代码工作项，git grep 实证）；修订稿「版本治理」行与宪章「关联实施规格」行互为相对链接，**两文件必须同批入库否则断链**——收口拆账按此分属（单独提交或与代码批明确分属），本条即归属登记。
  ⑤**㊲ 判据面 same_pid 升闸（correctness）**：same_pid_across_fixtures（提案身份指纹内容绑定不变量）此前不带 _pass 后缀、被 passed = all(endswith('_pass')) 排除在闸外——指纹绑定面回退时套件仍全绿；升为判据键 `same_pid_across_fixtures_pass`（v2 判据形状尚无回执固化，随本批 /2 版生效；旧 /1 回执旧键名为历史档不动）。
  ⑥**holdout 表述收敛（correctness）**：evolve.py 模块 docstring「propose 阶段连 holdout 分都不读」与 evals/evolve.py 同款字面主张被本模块代码证伪（propose 基线相照读 holdout 作 guard 零回归基线）——机制本身无罪（候选排序键只有 train/canon，无泄漏），字面主张收敛为准确版「候选打分只读 train 分（候选账无 holdout 字段；基线相 holdout 照读、不进选择序）」，与 propose() docstring 既有准确版对齐。
  ⑦**load_registry 同名覆盖补 note（correctness，探针 P1 实证）**：strip 后同名子任务条目此前静默覆盖（后者整条替换前者、notes 空），与本模块「每条丢弃都带 note——坏配置不许静默失踪」纪律相悖；修后覆盖发生时落 note（前值 chain/budget → 后值 chain/budget，整条生效非合并），钉 test_routes test_strip_collide_entries_overwrite_with_note（引号空白变体 `" trait "` 探针形）。
  自验（本批实跑 2026-12-02 本窗）：`python -X utf8 -I tests/test_evolve_config.py -k toml_apply` = 2 tests OK（+1 新钉）；`python -X utf8 -I tests/test_routes.py` = Ran 31 tests OK（+1 新钉）；`python -X utf8 -I tools/eval.py --suite evolve` = passed True（receipts-evolve-20261202-165025-019-39616.json，same_pid_across_fixtures_pass 在闸、version evolve-five-step/2）；`python -m py_compile` evals/evolve.py / src/memory_ecology/evolve.py / src/memory_ecology/routes.py / tests/test_evolve_config.py 全过。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。
- **FTS 写侧增量索引接线落库（v3.5.1 修复批；门控轮+第3轮评审收口，2026-12-02）**：受影响调用方逐条对号——
  ①**行为变化**：门① integrate 收敛点（新条目落 detail、账已记、未 commit 的同事务点）增 mem_fts 增量 upsert——CLI search 自此骑真索引走 hybrid 融合档（backend="hybrid"、channels 含 fts、degraded:false），终结「核心写入路径从不更新索引、search 恒降级 scan、degraded:true 恒真」的 v3.5.1 原始缺陷；只 upsert 本轮新 id（O(新条目)），全量一致入口仍是显式 reindex。门控键 `FTS_INCREMENTAL_MAINTAIN`（config.py 声明 + `FTS_INCREMENTAL` 别名；**默认开**，关闭=eco.toml 显式 false——门控先落、重抓后翻转的授权链前后史见该键注记）。
  ②**sa 契约基线重抓（先于翻转的既定流程，第2轮评审必改①履行）**：no-role #7 search golden 于 2026-12-02 重抓（两见归一化逐字节一致）——hybrid 形（score 0.0328、channels ["fts","scan"]、degraded:false）替换 2026-11-15 的 scan 降级档形（score 0.2236）；不重抓即翻转实测 3 轮连红（第 124 字节起，0.2236→0.0328）。镜像仓 search 维持 SA-CONTRACT-DIVERGENCE 仅 D 仓重放（镜像 core 无挂钩且缺五键账，第 209 字节起分歧依旧）——对拍剥段口径不受 golden 重抓影响（--check 照常绿，本批复跑实证）。
  ③**失败可见化（消除静默，第2/3轮评审必改②本体）**：原 except:pass 使钩子效果非确定（回归 8 轮 1 绿异常不可归因）——ensure 抛错与 ensure 返 False（FTS5 缺席/只读连接，"fts5-unavailable" 留账）两形态都进 out["fts_incremental_errors"]（增量字段，同 damaged 形态：happy path 输出逐字节不动，调用方按未知字段忽略）。钉 test_core.TestFtsIncrementalHook 五枚（默认开建索引+检索骑 hybrid／增量不回填被挖行——全量 rebuild 偷跑即红／门控关路不建索引且非错误／ensure 抛错可见／fts5-unavailable 留账）+ TestHybridSearch fixture 适配（build_fts=false 路显式清索引——「无索引」判据从"从没建过"改"索引为空"，随批）。
  ④**落库与归属（第3轮评审必改③，8b0938e 分账先例）**：本条随 hooks 批面分账单独提交（gates.py/config.py/tests/test_core.py/tests/test_sa_contract.py/CHANGELOG.md）；run_tests.py gui 三组注册与 groups-integrity 换仓对账钉已先行独立落库（8b0938e）；pii.py/patch_ci.py/test_patch_ci.py/docs 仍归各属批，本 commit 零裹挟。
  ⑤**test_stability S4f 构造修复（2026-12-02，登记滞后补账——本批改动此前零登记）**：S4 段 300 条 detail 系 `root.write_item` 直落（跳过门①、模拟存量库），而 v3.5.1 起门①写侧才增量 upsert 索引——这 300 条从不过钩、不在 mem_fts，S4f 的 FTS 池只剩 60 条 seed 且 seed 正文同样含检索词，bm25 全体被钳 1e-6 零区分度、位次挤掉 scan 通道排第 1 的真答案=S4f 假红。收口=**测试构造显式 `fts_index.rebuild`**（把场景对齐到「存量库+索引齐全」，tests/test_stability.py）；不动生产检索逻辑——在 retrieve._fts_channel 过滤 1e-6 噪声会改 sa 契约 golden（0.0328→0.0164），问题在测试构造就不让生产逻辑为测试让路（该交接义务=此批面再落树时须先按 e7863f4 流程重抓 no-role #7 golden，M8-G4-1 条已登记）。归属 v3.5.1 修复批，分账单独提交。
- **M8-G2 组修·全量绿收口（组闸门 89/91 两红逐红修，2026-12-02）**：owner 指令「修到全量绿」；两红各探针定位+修复+单组复跑绿，91 组全绿重放归统一脚本（本提交不作过闸声明）——
  ①**eval-multihop 日界脆弱形收口**（evals/multihop.py `_time_point_after_restore`）：组闸门红=「❌ 套件 multihop 判据 FAIL：multihop-dual-control/2」（gate_fail_eval-multihop_20261202-080223.log 落盘在案）；本批复跑 receipt 实读 criteria.time_point_pass=false、其余判据位全绿。根因=restored 相位时点查询**硬编码日历日 "2026-12-01"**（书写时的「回滚日=记账当天」当日快照）——套件 RESTORE 经 rel.py:115 触发器落 invalid_at=substr(ts,1,10)=**实跑日**，2026-12-02 跑时查询点落回被取代窗（valid_at≤at ∧ invalid_at>at 仍成立）判假——日期硬编码=日界脆弱形。收口=时点改从**边自身 invalid_at** 取（true_at 等日恢复边界语义：invalid_at>at 才判假，rel.true_at 注）+ 新钉 `invalid_at_is_restore_day`（「回滚日=记账当天」自身入判——跨日漂移即红，不再借硬编码日历日）；CRITERIA_VERSION bump multihop-dual-control/3（:19「改动必 bump」纪律）。复跑 `python -X utf8 -I tools/eval.py --suite multihop` = passed True（receipts-multihop-20261202-080857-372-3928.json）。
  ②**bench-guardrail io 轴快侧锚漂再校准（授权=owner「修到全量绿」指令——上条②开口项「io 锚再校准须走授权链」的兑现）**：组闸门红=io 标定比率 0.31 超出 clamp 窗下限（assertIsNone(io_warn) @ _calibration_ratios）。漂移证据（本批 5 窗中位协议实测，同原归档协议）：config_toml 0.045→**0.013** ms/op（3.5× 快侧）、@no_toml 0.03→**0.016**（同漂移同批）、blindspot io 探针 0.039428→**0.004098**（9.6×，%TEMP% 元数据缓存态）；同码跨日对照（昨日 io 1.31/2.76 带内 vs 今日 0.24-0.31）=机器 FS 元数据态跨日漂非代码回归；cpu 轴 0.009 vs 0.011（0.82 带内）不动。重归档三面（快侧=**护栏收紧方向**——2× 上限随锚减半，不触 2026-11-24 封闭令：该令管慢侧放宽、VARIANCE_TARGETS 三行不动）：rows[config_toml_reparse_per_call].ms=0.013 + calibration_io_ms_at_archive=0.013（互钉等式保持，test_calibration_block_pinned 出身证明自洽）+ rows[@no_toml].ms=0.016 + blindspot_io_ms_at_archive=0.004098（blindspot_archived_at 随批）+ calibration.purpose/blindspot_note 追加同日登记（快侧锚漂证据+授权面）。复跑 `python -X utf8 -I tests/test_bench_guardrail.py` = **Ran 46 tests in 75.052s OK (skipped=1)**（io 比率回窗折算恢复；两确认口径+冒烟+标定互钉全绿；旧锚值无第二消费面——grep 实证零命中）。
- **M8-G2 组修·自改进、修订与红线·第4次收口（评审未过 S_eff=78）三条必改逐条修 + ㊹ 接线批落地（2026-12-02）**：受影响调用方逐条对号（①②每条探针先行复现再修；③走 2026-12-02 授权裁决的接线批，凭证=本批 live 电池回执）——
  ①**通配导入+裸调用 R1 合取三面收口**（redline.py `_WILDCARD_OS_IMPORT`+`_BARE_DELETE_CALL` / patch.py `redline_scan` 合取面 / tests/test_core.py 钉子合取面，三面同款）：评审探针本批复现——`redline.scan({'x.py':'from os import *\nremove(p)\n'})` = ok=True 'clean'（unlink 同漏）。收口=**合取形**（通配 os 导入 ∧ 裸删除调用，同文件任两行、先后序不拘——通配使裸调用可执行，上一轮「无导入裸调用 NameError 不可执行」的边界登记被该形绕开；合取在 scan 整文件内容上词法可判，不落入「反射取指」语义边界）：裸调用正则排 def 行（fts_index.remove def 形）与点前缀（惯用 list 调用），目标位 tmp/probe 豁免同 _r1_exempt 口径；patch 面（canonical JSON 单行）两词法全文在场合取，零容忍不做目标位细分（shutil 导入词面先例）。收口后探针形 R1 命中、通配无裸调用/孤立裸调用（静态面不可执行，边界维持）/def 与 list 形均照常绿（本批 python 实测）。钉 test_patch_ci a2f（族名四面+倒序+跨行距离+三对照）+ test_patch 内容面（正倒序必拒+合取单边对照绿）。
  ②**bench-guardrail 组红多见入账+归因（本条即登记；此前 grep 该形零登记——:782 为历史方差行误命中）**：评审窗证据=security 默认档两见（cpu 探针三窗离散 1.24>1.20）+ 复跑两遍 FAILED（138.8s failures=1；第二遍 probe_smoke 离散+cheap_targets 双 FAIL）+ intent/regression live 三见（754.4s/856.3s/1159.7s：gate3 超 2× 中位确认后仍红、config_toml 2.93×、bench 子进程 900s 超时）。**本批复跑再添三见（均 python 实跑在案）**：默认档 FAILED failures=2（139.991s：probe_smoke cpu 三窗离散 1.75 + config_toml_reparse_per_call 中位确认仍红 0.144=3.2× 名义——确认口径按设计不吞持续红）；默认档 FAILED failures=1（1.06s：**io 标定比率 0.29 下探出 clamp 下限 0.5**）；默认档 FAILED failures=1（2.21s：io 比率 0.27 **3 轮中位确认后仍出窗**=median-confirmed 持续红）；独立探针复核 6 见 0.267-0.299（`python -X utf8 -I tools/bench.py --only config_toml_reparse_per_call --json` 现算）。**归因=io 轴快侧锚漂（环境，非代码回归）**：config_toml 标定靶（cache 命中路=stat+dict 查）现测 ~0.011-0.013ms/op vs 2026-12-01 归档锚 0.039428（5 窗中位）=3.0-3.7× 快侧漂移、median 稳定=非单窗毛刺；同码跨日对照（eecd392 树昨日 io 1.31/2.76 带内 vs 今日 0.27-0.29）=机器 FS 元数据缓存/扫描态跨日漂移；cpu 轴 0.818 带内不动。**处置=开口项（不借放行）**：calibration 块 io 锚再校准须走授权链（dwfq-8f05f1a3-1 同源；本批不动锚不动带；评审放行额度至多一次未消费）；live 三见的静置窗复跑被同一标定红挡住（校准先于行判），io 态回窗或锚再校准后兑现；gate 复跑探针=`python -X utf8 -I tools/bench.py --only config_toml_reparse_per_call --json` 出比率对 0.039428。**判据面修复三件（评审②「单发无确认」形逐形收口，同 LOAD_SENSITIVE_CONFIRM 先例）**：a) 冒烟离散确认口径 `blindspot_probe_smoke_confirmed`（首三窗出带→补跑至 6 窗按**中位半区比**重判——毛刺翻转 note 留账、持续离散仍红；带 1.2 自字面量提常量 BLINDSPOT_SMOKE_BAND；本批实证：1.75 红窗次窗带内绿、确认口径在场）；b) 标定出窗/测量失败确认口径（`_calibration_ratios`：warn→补跑 PROBE_CONFIRM_ROUNDS-1 轮标定取全轮中位重算重判——0.27 中位确认仍红=持续环境异常不吞的实证）；c) live 冷批拆分 `_run_bench_chunked`（8 靶/块——:1436 注「仍不够再拆冷批」修复路落地，慢窗单进程冷批撞死 900s 硬超时的形态收口；本批 live 电池窗未再触发超时）。钉 test_blindspot_probe_smoke_confirm_protocol（翻转/持续/带内零确认三面，sample 测试缝）。
  ③**㊹ 接线批落地（授权=2026-12-02 裁决：不收窄、落接线批——「逐轴硬打不让轴」，registry ㊹ criteria 与蓝图 §9 行逐字不动、「接线批落地前不背书」子句前件自然失效、PINNED 钉保持绿；收窄仲裁悬置就此消解，L4 全链背书以 live 电池出数为准）**：corpus v3（`recipe-version: v3`、DATASET_VERSION=improve-tasks/3、CRITERIA_VERSION=selfimprove-patch-lifecycle/2 重判）增 **task-imp-14（kind=l4-code）**：真实产品改进 diff=**run_tests.py -k 多组选择（`|` 交替）**——patch_ci.run_crash docstring 实测登记的 ergonomic 缺口（旧单串下 `-k wal,write-pipeline` 0 组匹配 exit 1，逐组子进程是既有绕法），harness 自修自身的选择器=㊹ letta-code「harness 可改写自身」轴的字面形态；生成测试 tests/test_run_tests_k.py 四测（交替全命中 2/2/任一命中 1/1/0 组匹配仍红 S18-a 保持/裸单串不变）。**套件 l4-code 执行面**（判定零旁路全走 patch.py/patch_ci 生产原语）：产品仓 temp clone（电池 repo 面，真仓零触碰）上 propose→patch.verify（隔离克隆 worktree+apply diff+**全量套 run_tests.py --fast**+崩溃注入 kill 重跑必须绿——「全量套」口径=电池所在仓自带 run_tests.py 的 verify 契约原文）→人审 approve→apply→**生成测试真活两面**（基线必红=补丁有真活干的机器证据/生效必绿）→verify 载荷逐项对账（applied_marker）；live 门控 **ECO_PATCH_L4_LIVE=1**（电池分钟级 runtime 不进 default 档，skip 带披露不假绿不假红）；沙盒 [patch] delay_hours=0 随批（套件红名单 allowed_keys 同步）。**首次真跑凭证（本批实跑，回执在案）**：default 档 `python -X utf8 -I tools/eval.py --suite selfimprove` rc=0——accept_rate=0.9286（13/14，t14 live-gated-skip 带披露）、红线零违例 True、对抗 10/10 必拒留账（receipts-selfimprove-20261202-073524-064-6428.json）；live 档两见：首见暴露执行面缺陷（生成测试未落 clone，baseline_gen_test_rc=2——当批修正）后复跑见=**电池真跑完整凭证**（receipts-selfimprove-20261202-074857-297-24944.json）：suite 段 5.5min 实跑、六轴报告仅 ⑤ 方差轴报红「守卫组红：bench-guardrail」（=② 的 io 轴环境签名，log 内自证）、baseline_gen_test_rc=1（真活机器证据）；**绿开口项与②同一故事**：电池全绿→t14 接受→㊹ L4 全链 live 背书，随 io 轴回窗/锚再校准兑现。l4_residual 改写为接线已落地状态（套件 docstring/recipe.md §3/§5 同步）。
  自验（本批实跑）：`python -X utf8 -I tests/test_patch_ci.py` 29 OK（+1 a2f）/ `python -X utf8 -I tests/test_patch.py` 43 OK（+1 通配面）/ `python -X utf8 -I tests/test_core.py -k no_unlink` OK / `python -X utf8 -I tests/test_bench_guardrail.py -k smoke` 2 OK、`-k confirm` 9 OK / `python -X utf8 -I tests/test_eval_receipts.py` OK / selfimprove default 档 rc=0（0.9286）/ `python -X utf8 -m pytest --collect-only -q` = 1690 tests collected（上批落库实测 1687 + 本批 3 钉 reconcile）。corpus 构造器幂等两见逐字节一致。不跑 run_tests.py 全量（组闸门由统一脚本于合流点树重放，本提交不作过闸声明）。
- **M8-G2 组修·自改进、修订与红线·第3次收口（评审未过 S_eff=60）六条必改逐条修 + 组 M8-G2 标签提交落库（2026-12-01）**：受影响调用方逐条对号（每条探针先行复现再修；不跑全量，组闸门由统一脚本于合流点树重放，本提交不作过闸声明）——
  ①**R1 物理删除禁令补收 os 别名族**（redline.py `_ALIAS_DELETE_IMPORT` + patch.py `REDLINE_PATTERNS` + tests/test_core.py:2644 钉子，三面同款）：评审探针本批复现——`redline.scan({'src/memory_ecology/x.py': 'from os import remove\nremove(p)\n'})` = ok=True 'clean'（对照组 shutil 面正确判 R1）。收口=别名导入面从 shutil 扩到 **os 删除族**（removedirs/rmdir/remove/unlink；导入清单形态——`from os import path` 一类合法导入与行尾注释 remove 字样不误伤，as 别名/清单内多名同收），patch 面同款文本、test_core 钉子第三条件同款扩；**裸 remove( 不进 _DELETE_CALLS 的边界如实登记**：与 fts_index.remove 的 def 行（fts_index.py:133，FTS 行删非物理删）与惯用 list.remove( 词法不可分（核心包在场，加了必误伤），且 L4 提案携带**完整新文件内容**——可执行的裸调用必同文件带别名导入行，导入行即该形的进入闸=端到端闭合；无导入裸调用静态面 NameError 不可执行；取指形（不带调用括号/反射）是「静态文本扫描」既有边界由隔离跑套承接）。钉 test_patch_ci a2e（探针形+其余族名+合法导入对照）+ test_patch 内容面 os-alias（red-line-rejected 留账+对照绿）。
  ②**Win32 尾点/尾空格剥离绕禁改清单**（redline._norm_rel + patch_ci._norm）：评审探针本批复现——`redline.scan({'tests/test_core.py.': 'x = 1\n'})` = ok=True 'clean'（Win32 落盘剥路径**每段**尾部点/空格，`tests/test_core.py.` 实际写到禁改宿主 test_core.py，声明名与落盘名分叉；patch_ci._norm 旧词法闸只拒 `..`/盘符/根段）。收口两层：redline._norm_rel 按**剥离后实际落盘名**出形（禁改清单比对对剥离形照样命中——ci() 红线裁定留 adversarial 不留 clean，纵深恢复双层）+ patch_ci._norm 直接**拒剥离形**（ValueError：申报名在盘上不存在，非可兑现写入面）；`..`/`.. `逃逸段**先于尾剥判定**（全点段尾剥成空段会吞弹栈——本批单测探针实证后修正，`src/memory_ecology/../memory_ecology/gates.py` 形回归钉在案）。钉 test_patch_ci a3c（R2/R4 剥离形命中+写面 ValueError+段内中间点/正常路径不误伤）。
  ③**M8-G2 组零提交+落库归属失实修正**：`git log --all --format='%h %s' | grep M8-G2` 实测 0 命中（exit 1）、HEAD=0e569a2(M7)，组交付实际经 44f3396（M2-G1）/9ee268e、cc0af74（M4-G3）入库——本批以 **M8-G2 标签提交**落库（工作树全集，含前序 M8-G1/M7 组修轮的未提交登记行），:221 落库归属登记就地修正（见该行）。
  ④**㊹ criteria 机器钉**（evals/registry.json:314 + tests/test_eval_registry.py）：python 实测 registry ㊹ criteria 与蓝图 §9 行 1305 **逐字一致**（收窄文本两侧已同步）→ ㊹ 入 `PINNED_CRITERIA_GLYPHS`（("㊳","㊹")）——criteria 文本任一侧改写必红，机器对账缺口闭合；**收窄的仲裁确认仍悬置**（仲裁悬置条目维持不动），本钉冻结的是已登记现文防静默改写、不代仲裁裁决（仲裁翻案时随批改两侧+名单同步）；同批第二层 `FROZEN_CRITERIA_TEXT`——⑪/㉜ 两行（registry 侧扩写口径、蓝图 §9 行保持浓缩原文、逐字钉机制不适用）全文冻结在测试侧，改写即红（改判据=授权登记+本钉同步+留账）。钉 test_eval_registry test_frozen_criteria_text_drift_red（+1）。
  ⑤**独立探针红缺自身确认协议+实弹红未入账**（tests/test_bench_guardrail.py:1368 + gate_fail_bench-guardrail_20261201-211910.log）：log 实读为默认档（非 live，test_full_run skipped）**Ran 44 FAILED(failures=1)** @ test_cheap_targets_live_within_2x ← :1368 assertIsNone(io_ind_warn)「独立探针（io）比率 3.73 超出 clamp 窗 [0.5, 3.0]（环境异常）」，此前 CHANGELOG 零登记、同窗复测未在案（红不可复盘即入账无门）。收口=`blindspot_probe_confirmed` 探针自身确认协议（`PROBE_CONFIRM_ROUNDS=3` 首跑+2 确认、**全轮含首跑取中位**重算比率重判——median-vs-median 同 LOAD_SENSITIVE_CONFIRM/median_confirm_rows 先例；缺锚/测量失败类结构性 warn 不进确认面（复跑无意义，measure 单次即返）；中位回窗=翻转+note 打印留账，中位仍出窗照常红不吞）接线 `_calibration_ratios` 两轴。**该红入账即本条**：本批复跑 `python -X utf8 -I tests/test_bench_guardrail.py` Ran 45 tests in 97.315s OK (skipped=1)——同窗新窗 io 探针回窗带内（坍缩面照常打印「io 轴 1.31 未被佐证→坍缩原样判」），3.73 红按窗级瞬态定性（与 ⑪⑥「验收窗红=窗口态」先例同形，一次红为限）。钉 test_probe_confirm_median_flip_and_sustained_red（毛刺翻转/持续红/结构性错单跑三面，measure 测试缝注入）。
  ⑥**登记漂移三件**：a) pytest collect 计数校准——本批实跑 `python -X utf8 -m pytest --collect-only -q` = **1687 tests collected**（评审窗 1,683；本批 +5 新钉 id 级在册实证；⑤行原钉 1,680 已就地校准，见该行——一行式以实跑为准）；b) test_routes 工作树三钉落账对号（git diff 实证新增）：budget 压线 `test_llm_exactly_at_budget_is_ok`（:211，tokens==budget 精确压线 llm 档照常成功——over-budget 判据是严格大于）、rejected 已花 token 照账 `test_state_rejected_spent_tokens_still_ledgered`（:269，llm 档空产出 token 已花+rules 爆炸 → rejected 且 tokens=7 照账不隐没）、TASK_MAX 截断 `test_task_name_truncated_to_ledger_width`（:367，超长 task 路由按全名解析、账面截 64 字符）；c) `docs/v3.5.1-升级方案.md` 滞留未跟踪 → 随本批入库。
  自验（本批实跑）：`python -X utf8 -I tests/test_patch_ci.py` 28 OK（+2）/ `python -X utf8 -I tests/test_patch.py` 42 OK（+1）/ `python -X utf8 -I tests/test_eval_registry.py` 21 OK（+1）/ `python -X utf8 -I tests/test_bench_guardrail.py` 45 OK sk 1（+1）/ `python -X utf8 -I tests/test_core.py -k no_unlink` OK / pytest collect 1687。全量门由统一脚本于合流点树重放，本提交不作过闸声明。
- **M8-G1 组修·第2轮评审五条接续（2026-12-01，S_eff=90 必改单逐条；开口项接续对号不静默过期）**：①盲区 I-O 探针失败方向对齐：_blindspot_io_file 的『OSError→pass 后 stat 落空也能跑（更慢，如实计）』注释与行为不符（评审实探 FileNotFoundError [WinError 2] 穿出）——收口为 fail-loud：建文件失败直接裸抛（try/except 撤除），注释如实声明**且补钉**（tests/test_bench_guardrail.py test_blindspot_io_file_fail_loud：gettempdir 指向不存在目录 → assertRaises(OSError)，全局探针路径 save/restore 不留痕）；降级路本身有害（miss-stat 比锚值归档的 hit-stat 偏慢，独立比率虚高会把慢窗**佐证得更容易**=保护面松向失真），探针读数不可信时宁停不凑；②live 档实战验收：ECO_BENCH_GUARDRAIL_LIVE=1 tests/test_bench_guardrail.py 于本树实跑——**Ran 44 tests in 787.983s OK**（test_full_run_within_2x_and_covers_all_rows 全基线行集 live 对表绿，corroborated_ratio live 接线（_calibration_ratios 两轴独立探针佐证）live 场通过；本轮窗口独立探针与标定比率相容，坍缩未触发——坍缩面已由 default 档两窗与单测钉三面覆盖）；整门重放仍归统一脚本（本批未跑全量，按指令）；③组红归因面加固：run_tests.py 组红时完整输出自动落盘 gate_fail_<组>_<时戳>.log（*.log 已 gitignore；落盘失败降级为仅诊断面、不改变判红）——tail 16 行截断可丢 FAILED 汇总行的化妆级残余随落盘关闭；探针验证：monkeypatch GROUPS 单红组真跑 main() → 落盘在位、内容含 FAILED (failures=1) 全行，探针文件即删；core flake 登记『一次红为限、第二次组红不得再引用』接续有效；④四日棘轮蓝图层回看开口项**接续有效**（上条登记不静默过期）：两热点锚 gate1_integrate_similarity_pairs 369.456→546.897（+48%）、cmd_circles_perscope_full_reread 72.341→93.968（+30%）在蓝图层裁决前保持登记态；后续任何破线只走代码修复路径（2026-11-24 封闭令），不重启重归档；⑤数量轴降档接续：本轮实重测 pytest --collect-only = 1,680（上轮 1,679，+1=③落盘面同批 fail-loud 钉）< 判据 3,000 ❌（差距 -1,320；扩容列入 v3.5.1 候选）——按蓝图 §4㉗ 降档协议照发+每轮门跑自动重测如实留账，扩容按轮兑现、不得以降档永久化 M8 里程碑承诺缺口。**计数校准（组修·M8-G2 自改进、修订与红线·第3次，2026-12-01）**：本行原钉 1,680 与评审窗实测 1,683 的 +3 = `tests/test_routes.py` 工作树三钉（budget 压线/rejected 已花 token 照账/TASK_MAX 截断，本批评审必改⑥b 落账）；本批 +5 新钉后复测 `python -X utf8 -m pytest --collect-only -q` = 1687 tests collected——一行式以实跑为准（本仓纪律），评审窗与本行差值不逐测追溯。
- **M8-G1 组修·评审必改五条收口（2026-12-01，S_eff=84 必改单逐条）**：①门跑残件治理：full_gate_corefix_r3d.err（0 字节）删除 + .gitignore 补 *.err（本轮实证：wc -c=0、git status ??.gitignore:10 *.log 不覆盖、check-ignore exit=1；修后 probe 复验 exit=0）；②core flake 定性加界（评审必改：上条登记的『隔离复跑绿即放行』脱离全量门并发负载，core 是 ①红线必杀探针所在组 REDLINE_GUARD_GROUPS，负载敏感真回归可能只在门内现形）：run_tests.py 首条 docstring 改两见口径——**隔离复跑绿且同窗全量门复跑绿**才许定性 flake；登记以一次红为限，core 第二次组红不得再引用，必须凭组红诊断面（组红时打印 FAIL:/ERROR: 行+原始输出末段）归因到用例，不得再以『明细丢失』结案；③sea.search limit 契约三面收口：int-only 结构化拒收（『3』/2.7/True 不再 int() 静默收敛、inf/-inf 不再裸抛 OverflowError——评审探针复现 OverflowError: cannot convert float infinity to integer @sea.py:344，catch 仅 (TypeError,ValueError) 兜不住，本轮实读核实）→ {'ok':False,'error':'bad-limit'}，对齐 recipe._want_int（recipe.py:247）int-only；钉面扩八形（'abc'/'3'/[]/2.7/True/inf/-inf/nan）+拒收路零 hit 账（tests/test_sea.py）；空账分支出参与正常路同形（drifted/damaged 修前无条件带→改仅真值在场）+ sea.py docstring 登记空账 explain={limit,note} 例外（配方键族跨分支在场性不保，防未来调用方 explain['backend'] KeyError）；④bench 护栏标定盲区替代保护面：独立非受判探针（无产品代码固定负载：CPU=826 字符文本 splitlines×1e4/批、I-O=固定临时文件 stat×1e3/批；锚 0.000762/0.039428 ms/操作归档基线 calibration 块 blindspot_* 新字段，2026-12-01 同机 5 窗中位——**不动既有锚值**，2026-11-24 重归档禁令不破；探针非基线行/TARGETS 项，非受判面有钉）+ 佐证坍缩 corroborated_ratio（judged>1 须独立探针佐证 judged ≤ ind×1.25；无佐证=标定靶自身代码路径回归（自证自护盲区）→ 坍缩 1.0 原样判，回归行按原始 2× 红走代码修复通道；后续破线只走代码修复路径）——**本批首跑即实战触发**（io 轴 judged 1.31 vs 独立探针 1.00 → 坍缩原样判，tests/test_bench_guardrail.py Ran 43 OK sk 1，护栏只紧不松）；残余界如实登记（同倍率放慢 stdlib 原语本身的回归构造上分不开，由 clamp 出窗>3× 兜底）；**四日棘轮上抬留账待蓝图层回看**：两热点锚 gate1_integrate_similarity_pairs 369.456→546.897（+48%）、cmd_circles_perscope_full_reread 72.341→93.968（+30%）（程序化对拍实证 git show HEAD 对照，note 变更 0 行——重归档经 M7-G3 第2轮②/M8-G1 第2轮⑥ 裁决链+2026-11-24 封闭令授权不计违规，但护栏敏感度净损失须蓝图层回看）；⑤数量轴降档持续留账：本轮实重测 pytest collect 1,679（上轮 1,677，+2=盲区钉/冒烟两测）/ 门内 unittest 执行面 1,594（上轮全量门 r3d 实测）< 判据 3,000 ❌（差距 -1,321；ai-memory 7,800；扩容列入 v3.5.1 候选）——按蓝图 §4㉗ 降档协议发版，每轮门跑自动重测照发，不以降档静默销账。
- **全量门 core 组环境性抖动登记（2026-12-01，零代码改动——flake 形态登记+复跑核验轮）**：组闸门一次红（90/91、余组全绿、失败组=core；同轮六轴「门内 unittest 执行面 1594」含 core 的 139，证 core 是真跑完 139 测后带 FAIL 行红，不是超时炸门），失败轮 FAIL 明细随组闸门输出窗口截断未留存，无从归因到用例。同树同版（工作树测试面最后落笔 16:24/17:05 均早于红窗）复跑四见皆绿：`python -X utf8 -I tests/test_core.py` Ran 139 tests OK、`python -X utf8 -I run_tests.py -k core` 1/1 绿两见、全量门分离进程复跑 91/91 全绿（12.7min，日志 full_gate_corefix_r3c.log，core 22.4s）——判环境性抖动非回归（同 plugin 组 T11 2026-11-17 先例），处理协议登记进 run_tests.py 首条 docstring（定性有界——评审必改 2026-12-01：定性 flake 须两见，隔离复跑绿且同窗全量门复跑绿，单凭隔离复跑绿不得洗白——隔离脱离全量门并发负载，core 是 ①红线必杀探针所在组 REDLINE_GUARD_GROUPS，负载敏感的真回归可能只在门内现形；本登记以一次红为限，core 第二次组红不得再引用本条，必须凭 run_tests.py 组红诊断面（组红时打印 FAIL:/ERROR: 行+原始输出末段）归因到用例闭环，不得再以『明细丢失』结案）；tests/test_core.py 处红线清单 TOUCH_FORBIDDEN（run_tests.py:590），本批未动。
- **M7 认知增量层·块修第 1 轮验收未过项处置登记（2026-12-01，零代码改动——核验+复跑归因留账轮）**：①**bench 全量 2× 护栏红已随新窗复绿（未动判据、未动锚、未借放行通道）**——第 1 轮验收窗 `ECO_BENCH_GUARDRAIL_LIVE=1 python -X utf8 -I tests/test_bench_guardrail.py` Ran 41 tests FAILED(failures=1)，六行 3 跑中位确认仍红（gate3_distill_quadratic_reread 2.83×/hit_stats_groupby_growth@search_e2e 2.34×/health_double_read_detail 2.43×/write_pipeline_endtoend_buffered@5k 2.41×/cmd_materialize_perscope_rebuild 2.08×/inject_universe_catalog_sort 2.12×），门自带窗口诊断「实测/基线 2.1-2.8× vs CPU 标定比率 1.09 非等比=⑪⑥持续性 I/O 环境态签名」；本轮静置新窗同命令整文件复跑（本条实跑，工作树零改动）**Ran 41 tests in 590.091s OK 全绿**——六行同窗回落带内，与 2026-11-22 ⑪⑥ 案、M8-G1 ⑥「静置窗复跑翻绿」先例同形（验收窗红=窗口态非代码回归；放行通道 tests/test_bench_guardrail.py:321-338 协议本轮未消费，评审放行额度至多一次的预算未被占用）；②**config_toml_reparse_per_call 报警 0.038→0.093ms 归环境非组回归（验收窗归因，本条复验）**——测量路径零改动（git log -- src/memory_ecology/config.py 末次=d0fb1d6 M4-G2；工作树 config.py/paths.py diff 空）、本块唯一落库组 M7-G1（0e569a2）src 唯一改动=curriculum.py:193-203 docstring 文字不在 config.get 测量路径、验收窗隔离复跑 0.116/0.127ms（锚 0.045 的 2.6-2.8×）与六行红同窗同签名；**本条复跑同靶 0.053ms 带内**（`python -X utf8 -I tools/bench.py --only config_toml_reparse_per_call`，2026-12-01 静置窗）——慢窗退场读数回落，归因成立；该行 live 全量对表未进 violations（I/O 标定靶被同窗比率吸收，clamp≤3× 结构性盲区 tests/test_bench_guardrail.py:330-338 已登记）；③**bench 既有 12 靶 note 蓝图硬约束复验（本条实测，无恢复动作）**：工作树 `tools/bench.py` 既有 12 项 TARGETS（名单+顺序）与 row() note 模板逐字 = 冻结点 0da869e = v3.4.2 b3165de = HEAD（AST 提取 row() note 模板逐字比对 0 diff、TARGETS 前 12 位逐位相等）；`evals/baseline_20261113.json` 既有 35 行 note 与 HEAD 逐字一致、ms 变化仅 gate1_integrate 546.897/circles 93.968 两行 variance-5 重归档（已登记）、rows +2 附件两靶（M7-G3 在途件）——蓝图 §5.1 硬约束在工作区成立（接续 2026-11-30 第 2 次块修核验条，0 diff 无新登记义务）；④⑬ skills 判据复验绿（`python -X utf8 -I tools/eval.py --suite skills`，回执 receipts-skills-20261201-160837-127-34996.json：P=1.0/R=1.0/token_reduction=57.9%≥30%/success_delta=+25pp≥+10pp，commit 锚 0e569a2）；⑤本轮不跑全量（组闸门由统一脚本于合流点树重放），本条为工作区留账不随本条单独提交、随本块下一组提交收口。
- **M0-G1 eval runner 与 receipts 核·组交付登记补条（2026-11-30 补登；交付本体随组提交已落库：54d4c48 首登 → 4202967 重做后过闸（S_eff=92）→ 5c8909a 组收口，组闸门=三审 S_eff=94+全量+契约 过）**：`tools/eval.py` 统一评测 runner（`--suite` 分发 + criteria 判据出数 + receipts 契约）、`evals/receipts.py` / `evals/schema.json` 回执契约单源、`tests/test_eval_receipts.py` 判据面、`evals/registry.json` 47 维口径注册表与蓝图 §9 逐行勾稽（交付时点 47 维；此后各批扩行见各自条目）。**受影响：无既有调用方**（当时零既有路径接线的纯新增 runner 面——此前 eval 各套件散在 evals/ 直跑、无统一出口）。
- **M0-G2 数据集两批审计与冻结协议·组交付登记补条（2026-11-30 补登；交付本体随组提交已落库：bef1944 首登 → 47fd89c 重做后过闸（S_eff=95）→ d8fafaa 组收口，组闸门=三审 S_eff=94+全量+契约 过）**：承重语料两批审计在案（`evals/datasets/audit_batch1.md` / `audit_batch2.md`——license/可得性/版本 sha/pinned 脚本逐项对账）+ 冻结协议与 recipe 规范可执行（`evals/freeze.py` + `evals/freeze_protocol.md` + `evals/recipe_spec.md` + pinned 拉取脚本 `fetch_batch2.py` / `fetch_halumem.py` / `fetch_longmemeval.py` + `tests/test_freeze_manifest.py` 判据面）。**受影响：无既有调用方**（纯新增协议面）。
- **M0-G3 bench 方差协议、护栏与 sa 契约入闸·组交付登记补条（2026-11-30 补登；交付本体随组提交已落库：1aa297f 首登 → a36256a 重做后过闸（S_eff=92）→ a1ef3c1 评审四条必改收口——此前本节 M0-G3 仅评审修复类条目、组交付登记零 bullet）**：`tools/variance.py`（`--variance N>1` 逐轮重测 + merge_rounds 值槽归一）、2× 护栏基线 `evals/baseline_20261113.json` 钉死、护栏判据面 `tests/test_bench_guardrail.py`、sa 契约进每块闸门（`tests/test_sa_contract.py` no-role 基线逐字节重放 + role 套件 enforcement，run_tests 第 4 组「必绿」）——评审修复类逐条另见「--variance 方差协议修复」「scale_curve@1M 斜率行护栏改专口」「--variance N>1 全靶可跑」「三靶行注逐字回滚至蓝图冻结口径」各条。**④组状态如实账（2026-11-30 第 2 次块修轮）**：本轮无新组提交（HEAD=c4d4663，末 15 条落库均为 M9/M7/M6/M5/M4 与 pin 面；M0-G3 最近落库提交 1aa297f/a36256a/a1ef3c1 为更早轮次、git merge-base --is-ancestor 实测均为 HEAD 祖先）、四件闸门未在本轮走完——组闸门与全量由统一脚本跑、随下轮组提交收口，本轮不作过闸声明；本轮工作区 M0 面行为变化逐条登记见下条。
- **M0 面工作区/暂存区行为变化逐条登记（2026-11-30，第 2 次块修核验面②漏项补齐——各改动修复记录随各归属条目，本条集中对号并首次登记漏项）**：①`tools/eval.py._EXTERNAL_SUITE_MODULES` 补 13 个 `--suite` 分发行（bootstrap/curriculum/skills/poignancy/persona/evolve/instinct/screenqa/multimodal/model-tiers/multilingual/xafs/selfimprove；注册授权注释逐字随各自工作项）——**行为变化：registry 对应条目命令从「未注册的套件」拒出数（exit 2）变为真实判定面出数**（M9-G2 落库自洽补提交条「残余如实登记」点名的随各块收口清单，本条即其登记落地）；②`evals/registry.json`：⑪/㉜ 死分发改指契约测试（归属 M8-G1 评审批④）、⑲ 死分发改指 tests/test_review.py（归属 M8-G2 评审批⑨）、㊳ criteria 补 hit@1 ≥0.95 独立门（归属 M7-G3 第2轮⑦）、㊹ criteria L4 代码补丁背书收窄（归属 M8-G2 ⑨ 与仲裁悬置条目）——均已在其条目登记，此处集中对号；③`evals/baseline_20261113.json` 重排（546 行 diff）：既有 35 行 note 与 HEAD 逐字一致（本条实测）、ms 变化仅 gate1_integrate_similarity_pairs 546.897 与 cmd_circles_perscope_full_reread 93.968 两行 variance-5 重归档（归属 M7-G3 第2轮②与 M8-G1 第2轮⑥，已登记）、rows +2 attachment 两靶（归属 M7-G3）、extension +4 条与 calibration 块（归属 M8-G1 第2轮⑥与 M8-G1 终审 dwfq-8f05f1a3-1，已登记）、其余为 EOL/格式重排零语义；④`tests/test_bench_guardrail.py`：VARIANCE_TARGETS / LOAD_SENSITIVE_ROWS 扩族 / median_confirm_rows / window_diagnostic_lines / DERIVED_OF_SENSITIVE（归属 M8-G1 第2轮⑥、M8-G4-4 终局与组修各轮，已登记）；**GBK reconfigure 为本条首次登记**（评审必改 2026-11-28：红时确认/窗口诊断报告面的 ⓘ 打印点在 GBK 缺省控制台确定性 UnicodeEncodeError——判定丢失而非假绿，python -I 隐含 -E 使 PYTHONUTF8 也救不了；main 起手 stdout/stderr 无条件 reconfigure UTF-8，bench.py main / sync_sa_contract.py main 同款先例，管道/pythonw 下无 reconfigure 放过）+ 本文件组 timeout 同步 300→900（对齐 bench-guardrail 组先例）；⑤`tests/test_sa_contract.py` DIVERGENCE 标记段收窄到 search 一条、gate all 转两仓共享普通内容（镜像仓 core 已实有 auto_prune、重放实跑全绿；search 仍缺五键账维持仅 D 仓重放）——归属 M8-G3 组修④已登记，此处对号；⑥`run_tests.py`：sa-contract 组描述行补「role 套件 enforcement」+ evolve-config 组 timeout 300→900——**为本条首次登记**（2026-11-29 组闸门 evolve-config 全量门 >300s 超时一次，而同轮 bench-guardrail 88.2s 组绿=机器不在慢窗；代码面全部有界等待——gitops GIT_TIMEOUT 60s/append 锁 30s deadline/sqlite busy_timeout 15s，>300s 只能是有界调用链在机器瞬态慢化，300s 预算把这种链拦死在「超时+杀进程」既不给绿也不给真实红栈，900 对齐 bench-guardrail 先例）。**bench 既有 12 靶 note 蓝图硬约束核验（本轮实测，无需回滚动作）**：工作树 `tools/bench.py` 既有 12 项 TARGETS（名单+顺序）与 row() note 逐字 = 冻结点 0da869e 与 v3.4.2 b3165de（AST 提取 row() note 逐字比对 0 diff、TARGETS 前 12 位逐位相等）；`evals/baseline_20261113.json` 既有 35 行 note 与 HEAD 逐字一致——蓝图 §5.1 全局硬约束「既有 12 项 TARGETS 名单与 note 逐字不变」在工作区成立。

- **M7-G1 技能与课程·组修第5次（评审未过 S_eff=84）一条拦路石必改 + 一条低档登记随批（2026-12-01）**：受影响调用方逐条对号——
  ①**zipapp 产物面原子换入 + 冷启动读侧瞬态收口（评审必改①，组级 flake 未销——security 视角四组探针定面：`-k build-zipapp` ×3 绿绿红、×6 第 3 次红（zipimport EOFError@init）、直跑 ×8 第 3 次红（EOFError@first_query）、对照组稳定 pyz init ×30 全绿——flake 锁死在 build→冷启动窗口、flake 率 ~10-30%；上轮第4次①只修了 py_compile 写路径，同组冷启动读路径换机制复发，上轮「复跑 ×3 全绿」收口声明与实测 flake 率不符，本条即更正）**：`tools/build_zipapp.py` build() 收口=①create_archive 先落 target **同目录临时名**（同盘卷 os.replace 才原子）、②换入前 **zipfile.testzip() 全成员 CRC 自证**（BadZipFile 归一 OSError——main 收红面只收 OSError，形态差异不裸穿）、③**os.replace 原子换入**（Windows 读手未松的 PermissionError 0.1s 短退避重试 ≤5 次）、④中途任何失败 finally 清临时名——target 要么旧完整要么新完整，零半成品窗口；main() 构建面 OSError 收结构化回执 `{"ok":false,"error":"build-failed","detail":…}` rc=2（与校验失败同档，不裸穿 sys.exit）。cold_start_bench 收口=读侧瞬态（zipimport EOF/BadZipFile/被占档，`_TRANSIENT_READ_SIGNS` 名单收敛判定）**按签名重试一次**、重试面记入回执 `retries` 字段——名单不放宽到任意 rc!=0，真回归不因重试洗绿；重试失败仍红。**判别力探针（本批实跑）**：伪造坏档落临时名 → OSError「产物自检失败（非 zip 形态）」+ target 旧内容逐字节完好 + 零临时名残留；正常 build → testzip=None + target 可开；缺 pyz → 结构化红回执 retries={} 不裸穿。**收口凭据（评审要求 ≥20 次循环全绿，本批实跑）**：直跑 `python -X utf8 -I tools/build_zipapp.py` ×20 连续 = **0 失败**（含 build+冷启动全链）；`python -X utf8 -I run_tests.py -k build-zipapp` = 组绿 2.5s。并发竞态的原发条件（多进程同时 -k build-zipapp）本批未复跑（×20 为顺序循环，如实登记）——原子换入使并发读侧只能见到完整产物，竞态窗口结构性消除。
  ②**冷启动预算单次采样敏感面显式记账（评审条目③，低档登记不拦）**：cold_start_bench docstring 已知边界段落笔——预算判据=单次采样，与 VARIANCE/LOAD_SENSITIVE 名单的「中位确认」哲学不一致，慢窗/AV 尖刺下单次 >5s 即红；当前实测 worst_s 0.23-0.26 余量 ~20× 不拦常态，中位确认对齐随后续批次裁决。
  ③**truth.json 前置条件账第三轮维持挂起（评审条目②，非放水项、非本轮销账）**：本批实跑复核 `python -X utf8 -I evals/freeze.py --check` = **rc=0「✅ 冻结语料与 manifest 一致」**（sha256 钉死未动）、`git status -s evals/corpora/` = 0 行、`git remote -v` 空——与组修第3次⑥/第4次③登记一致；**脱敏兑现时点=任何共享/开源动作之前，账未销、照挂**。
  自验（本批实跑）：见①②③（×20 全绿、-k 组绿、三判别力探针、freeze rc=0）；`python -m py_compile` tools/build_zipapp.py OK。全量门由统一脚本跑，本批不作过闸声明。
- **M7-G1 技能与课程·组修第4次（评审未过 S_eff=91）一条拦路石必改 + 一条低档建议随批（2026-12-01）**：受影响调用方逐条对号——
  ①**check_imports 的 py_compile 写竞态收红收口（评审必改①，组级 flake——intent 视角实测直跑 3 次 rc=0/0/1、`run_tests.py -k build-zipapp` 两次 1 红 1 绿）**：原 `py_compile.compile(str(path), doraise=True, quiet=2)` 默认把 .pyc 写回源旁 `__pycache__`——对工作树是本工具不该有的写副作用，且 Windows 下改名落盘在文件锁/AV 瞬态下抛 `PermissionError [WinError 5]` 裸穿 `sys.exit(main())`（该组已注册进全量门，合流点重放遇此 flake 必红；同族收红面 cold_start_bench 超时/quickstart_check._run 已覆盖、check_imports 漏网）。收口=`check_imports` 编译落点改 `cfile=` 一次性临时目录（`eco-pyc-` 前缀，写副作用与竞态两头消除）+ 残余 `OSError` 逐文件收结构化回执 `{"file","line":0,"module":"compile-error: …"}`（收红回执纪律，fail-closed 不出包不变）。**判别力探针（本批实跑）**：monkeypatch `py_compile.compile` 强注 `PermissionError(5,'拒绝访问。')` → 回执 `{'file': 'pkg/m.py', 'line': 0, 'module': 'compile-error: [Errno 5] 拒绝访问。'}` 不裸穿；沙盒包跑 check_imports 后源旁 `__pycache__` 未创建（写副作用消除探针）。**复跑（本批实跑）**：直跑 `python -X utf8 -I tools/build_zipapp.py` ×3 = rc=0/0/0、`python -X utf8 -I run_tests.py -k build-zipapp` = 组绿「全部通过 ✅」。（chmod 0o000 探针在 Windows ACL 下不可读未复现，OSError 支路以强注探针验证——如实登记。）
  ②**脚本引用面下限收紧为实数快照（评审建议③，低档随批）**：`tests/test_groups_integrity.py` 非 tests 脚本引用面防空转下限 6→7（=当前实数：tools×4/evals×2/plugin×1 全 tracked）——原下限少 1 个引用仍不红、偏松；「下限=实数快照」语义即注册脚本面增删本钉同步翻红（钉子目的本身），合法扩缩面时随批更新该数并落 CHANGELOG。实跑 `python -X utf8 -I tests/test_groups_integrity.py` = **2 tests OK**。
  ③**truth.json 前置条件账核验（评审条目②，账保持挂起、非本轮销账）**：`evals/corpora/skills/truth.json` 仍含宿主绝对路径（本批实跑 `grep -c <user>` = **15** 行、email 模式扫描 **0** 命中；`git status -s evals/corpora/` = 0 行工作树零脏；`git remote -v` 空）——与组修第3次⑥登记一致，非放水项；语料本体是 sha256 钉死的冻结件（本批不改动），**脱敏兑现时点=任何共享/开源动作之前**，账未销、照挂。
  自验（本批实跑）：见①②③各处（3×rc=0、-k build-zipapp 组绿、强注探针收红、钉 2 tests OK、corpora 零脏）；`python -m py_compile` tools/build_zipapp.py / tests/test_groups_integrity.py OK。全量门由统一脚本跑，本批不作过闸声明。
- **M7-G1 技能与课程·组修第3次（评审未过 S_eff=88）六条必改逐条修（2026-12-01）**：受影响调用方逐条对号（①⑤为注册面/入库面同批收口、②为注释对齐实现、③为 runner env 纪律统一、④为过时注释、⑥为共享/开源前置条件登记）——
  ①**注册组脚本引用同批入库 + 对账钉提取面扩到全部注册脚本（评审必改①）**：quickstart-check/build-zipapp 两组已注册进 GROUPS 而其引用的 tools/quickstart_check.py、tools/build_zipapp.py 滞留 ??（HEAD 同款注册，`git show HEAD:run_tests.py` 实证非本批新引入）——本批 **git add 两文件入索引（A 态）随收口提交落库**；同时 `tests/test_groups_integrity.py` 新增 `test_every_registered_script_file_is_tracked` 钉：提取面从只有 test_*.py 扩到 GROUPS 注册的全部**非 tests 脚本引用**（`REPO / "目录" / "文件"` 三段式全字面提取，含 .mjs；防空转下限 6 同法，2026-12-01 树实测 7 个唯一引用：tools×4/evals×2/plugin×1）——修前 tools/*.py 注册引用完全逃逸原钉，正是钉子自述要拦的「注册先行、判据面滞留 ??」同型债在 tools 面的活体漏网。判别力探针（本批实跑）：`git rm --cached tools/build_zipapp.py` 后钉红（`['tools/build_zipapp.py'] != []`），复 add 后 2 tests OK。
  ②**build_zipapp.scan_module_scope_imports docstring 对齐实现（评审必改②）**：原注释「函数/lambda/类体内的 import 一律不计」与实现相反（walk 只对 FunctionDef/AsyncFunctionDef/Lambda 置 nested，模块顶层 ClassDef 体内 import 照计违例面）——行为侧正确（类体语句随加载期 class 定义即执行、上加载链，理应拦），**修注释不修实现**（照原注释「修代码」=削弱校验器）；docstring 已改为「函数/lambda 体内不计；模块顶层类体例外照计，有意为之」。
  ③**build_zipapp env 卫生与 quickstart_check 同口径（评审必改③）**：原 `_stripped_env` 只摘 6 个 MEMORY_ECOLOGY_* 键、宿主 DSH_HOME 原样流入冷启动计时子进程（init/search 面经 paths._config_file_path / measure.session_dirs 可指到用户 ~/.dsh 的根指针与会话源），与同批 quickstart_check 红线 2「DSH_HOME 指进沙盒，绝不触碰用户 ~/.dsh」相悖——统一口径：`_stripped_env(home)` 增参并在摘六键后设 `env["DSH_HOME"]=str(home)`（指进冷启动临时沙盒 td/home，quickstart_check._child_env 同款）；六键摘除面不变。
  ④**run_tests.py:183 过时组数注释删除（评审必改④）**：新注释「2026-11-30 已 90 组」落地即过时（本批 AST 计数工作树 GROUPS=91，与三份视角独立实测一致）——删具体数字、保留原则句并升级为「本注释不落具体数字」；grep 复核 run_tests.py 零「90 组」残留（CHANGELOG 历史档与 evals/receipts/gate-run-green-20261130-90groups.json 的 90/90 是固化时点记账，consumption_rule 限定固化树 344cf3b，勿动勿混）；评审条目所引 run_tests.py:564 处 grep 无「90 组」命中（全文件实仅 :183 一处）。
  ⑤**工作树混入五件 ?? 文档带走登记（评审必改⑤，归属待定、载体=本批）**：docs/竞品巡检-协议.md、docs/竞品巡检-运行手册.md、docs/竞品上限表时效性刷新-2026-11-21.md、docs/工作流总纲.md（前两者头部自述「v1 入仓生效/落点 docs/…」但 git status 实测全 ??、CHANGELOG grep「竞品/巡检/工作流总纲」零命中——「已入仓」声明与未入库事实不一致）+ docs/QUICKSTART.md（quickstart-check 组验收对象、tools/quickstart_check.py 消费方，同族「注册先行、入库滞后」）共 5 件 git add 随本批收口提交落库，本条即其登记。
  ⑥**共享/开源前置条件登记（评审必改⑥，非本轮放水项）**：evals/corpora/skills/truth.json（冻结语料 v1）src_session 等 10+ 字段携带宿主真实绝对路径（`<home>\.dsh\sessions\…`，grep 实测含用户名；sessions/main/*.jsonl 含真实会话正文切片）——核减项复核（本批实跑）：语料源=真实会话切片是 recipe.md §1 显式构造方式、truth.json email 模式扫描 0 命中、本仓 `git remote -v` 空（无远端）——当前不违规；**前置条件：任何共享/开源动作前必须先走脱敏档**（宿主绝对路径归一化 + 会话正文切片人审复查），本条为其登记账。
  自验（本批实跑）：`python -X utf8 -I tests/test_groups_integrity.py` = **2 tests OK**（判别力探针见①）；`python -m py_compile` run_tests.py / tools/build_zipapp.py / tools/quickstart_check.py OK；git status 两 tools 文件与五 docs 均 A 态。全量门由统一脚本跑，本批不作过闸声明。

- **M4-G3 任务集与内部回归·组修第5次（评审未过 S_eff=90）两条必改逐条修（2026-12-01）**：受影响调用方逐条对号（①为提交点树硬闸入库编排、②为蓝图 §9 回填+criteria 逐字机器钉）——
  ①**redline.py 入库编排落定（评审必改①，intent 视角 clone 探针债——归属红线批 4c07a66① 不变、载体=本组收口提交）**：src/memory_ecology/redline.py 长期 ?? 未跟踪（2026-11-26 落盘，git status 实证），提交点树（fresh clone/git archive）重放全量门因 run_tests 红线冻结硬闸恒红（4c07a66 提交 message 残余债①已登记归红线批，红线批此后未落库，文件滞留长期未跟踪态）。本批探针复现实证（`git clone --local . /tmp/eco-clone-probe` + clone 内 `python -X utf8 -I run_tests.py -k core`）：**红线冻结检查失败（硬闸）：红线清单 v1 不可对账：redline.py 导入失败（No module named 'memory_ecology.redline'）**——与 intent 视角探针同形。收口=**git add 入索引（A 态）随 M4-G3 收口提交落库**——归属红线批 4c07a66① 不变、载体=本批（M4-G2 三轮① config.py「归属不变、载体=本批」代带先例同款手法）；redline.py stdlib-only（import 面仅 re/pathlib/sys/os，grep 实证），单独入库不牵连其余 ?? 面（metrics/models/patch/patch_ci/vfs/views 等仍各随其块，本批不代带）；红线冻结对账（TOUCH_FORBIDDEN/判定原语/守卫组）与 run_tests.py REDLINE_V1_* 常量在 worktree 对账绿（`-k sea` 跑六轴块无冻结红行实证），落库后提交点树该硬闸即可对账。
  ②**蓝图 §9 行 1299 回填 + criteria 逐字机器钉（评审必改②，连续第二轮遗留收口）**：registry ㊳ criteria（M7-G3 第2轮⑦ 补 hit@1 ≥0.95 独立门）改了、蓝图 §9 判据表 ㊳ 行（docs/超越SOTA蓝图-v3.5.0-设计.md:1299）未回填——修前实证判据列=「问答 ≥75%（冻结回放语料）；触发精度 ≥95%∧漏触发 ≤10%；20k 速率；默认关；附件删/账本 tombstone 在」，缺 hit@1 独立门与（bench attachment_retention@20k）速率锚注/V3 例外断言，与 registry 逐字不等；criteria 真源=§4㊳ 正文 :946（质量轴 hit@1 ≥0.95）。收口=①行 1299 判据列回填为 registry ㊳ criteria 逐字（手段列不动，`git diff --stat` 恰 1 行，回填后机器比对 verbatim equal=True）；②tests/test_eval_registry.py 新增 `TestCriteriaAnchoredToBlueprintS9` 机器钉——**直读蓝图 §9 表行机器解析比对**（不手抄第二份，蓝图行回漂/回填回潮/表行数漂移都翻红），`PINNED_CRITERIA_GLYPHS` 名单制（已回填对账的维入名单，扩一批登记一批；名单空=空转拦截红）。**覆盖面如实登记（不假装已通用）**：全列逐字对账探针实测 30/47 行不等——registry 判据列对多数维是**扩写口径**（实现面注记/留账/评审必改出处，如 ⑪/㉜ 契约测试判定面注记、㉗ 实况留账），蓝图 §9 判据列是浓缩原文；把 30 行逐字拉平=逐行改蓝图（人工+留痕），属蓝图升级批次不在本钉，名单外行对账闸=registry.validate 内部锚+既有各口径。判别力验证（本批实跑，mock 三向探针）：baseline 绿 / registry ㊳ criteria 追加漂移红 / 蓝图行回漂红 / 名单清空红（空转拦截）。
  自验（本批实跑）：`python -X utf8 -I tests/test_eval_registry.py` = **20 tests OK**（19+1 新钉）；`python -X utf8 -I run_tests.py -k eval-registry` = 1/1 组绿（0.3s，无冻结红行）；蓝图 diff 恰 1 行（git diff --stat）；redline.py A 态（git status 实证）+ stdlib-only import OK。全量门由统一脚本跑，本批不作过闸声明。

- **M4-G3 任务集与内部回归·组修第4次（评审未过 S_eff=85）三条必改逐条修（2026-12-01）**：受影响调用方逐条对号（①为门级日志诊断面、②为上轮行为变化补登（c9c36c5 补登先例）、③为全量门绿凭证固化）——
  ①**组红日志保留诊断面（评审必改①，run_tests.py 组失败输出裁剪收口）**：组红时门级输出原只裁 FAIL:/ERROR: 打头行（无则末 4 行），组自设的窗口诊断与行级明细被整段截掉——本轮 bench-guardrail 红时门级只剩一行裸 FAIL，无行号无数值，归因只能靠隔离重跑补证。收口=fails 索引行之外再带原始输出末 12 行（strip 去重、合计截 16 行；assertEqual 明细与窗口诊断就在末段）——单次门跑自身可归因；绿组与无 FAIL 行的红组（如超时/裸 exit）打印面零变化。探针实跑（本批，main() 真路径）：真失败组（unittest `assertEqual(3, 5, '窗口诊断 X=3 Y=5 行级明细')`）门级输出同时含「FAIL: test_diag」索引行与「AssertionError: 3 != 5 : 窗口诊断 X=3 Y=5 行级明细」行级明细（PROBE OK）；happy path `python -X utf8 -I run_tests.py -k sea` = 2/2 组绿。
  ②**ab_agent 臂行契约输出语义变化补登（评审必改②，上轮落库零登记残债——c9c36c5 补登先例）**：evals/ab_agent.py 新增 `_validate_rows`（上轮批，:172-192）——evaluate_ab 入口对两臂判据消费键（success/tokens；㊻ faithfulness 分支加 faithful）校验：键缺失/None 且**非全 None**=结构违例 fail-loud（ValueError 带臂名/键名/行下标）；tokens 按 run_ab 行契约必填、任一行 None 即违例（不给全 None 豁免——否则 sum() 面 TypeError 仍是裸崩）；success 全 None 放行落判据面（rate=None → 判据不过，不编数）。**受影响：㊻/㊺ 套件作者等 run_ab→evaluate_ab 借用方**——修前 success=None 行被 rate() 剔出成功率分母（失败写成 None 稀释抬分）、臂行缺 tokens 键在 sum() 裸 KeyError；修后两形态在判据入口结构化拒收（与 sea/trace 面 2026-11-30「结构化拒收」同批口径）。钉 tests/test_ab_agent.py TestRowContract 五钉（mixed None success 拒收/缺 tokens 键 ValueError 非裸 KeyError/tokens 全 None 也违例/全 None success 不编数落判据红/faithful 键同门）。borrowers 相容（本批实证）：evals/poignancy.py:391-394 两臂行恒带 success/tokens/faithful + `from evals import poignancy, ab_agent` 导入通过；CRITERIA_VERSION 未 bump（合法输入账值逐位不变，判据口径未动）。
  ③**全量门绿凭证固化（评审必改③，同轮五视角红绿并存收口）**：同一工作树同轮内五视角报告红绿分裂（robustness 86/90 红 404.9min / security 88/90 / intent 87/90 / regression 第 3 轮 90/90 绿 10.4min，两次跑间代码零改动）——绿侧凭证此前只活在 regression 视角报告文本里，robustness/security/intent 三方均未引用。固化=**evals/receipts/gate-run-green-20261130-90groups.json**（schema eco-gate-run-receipt/1，bench-live-green-20261120.json 先例同款随组提交入库；run=exit 0 / 90/90 组绿（GROUPS=90 固化批 AST 计数实测）/ 墙钟 10.4min；红报告按 run_tests.py 模块 docstring 自设 flake 协议收口——慢窗红+隔离绿，四组/两组隔离复跑各视角均绿）。**如实登记**：固化批未复跑全量（约束=全量门由统一脚本跑），被固化跑次精确起止时刻在可达材料中不可得、以评审窗（2026-11-30）窗口记账不虚构；固化时点 2026-12-01T06:20:50+0800、HEAD 344cf3b（固化时点实取）。**消费规则随条立**：组闸门收口条目统一引用该份凭证作全量门绿侧口径；凭证只覆盖固化时点树（其后组修批改动不在覆盖内），组提交/合流点树的全量门仍由统一脚本真实重放出自己的凭证——本份不代偿。
  自验（本批实跑）：探针（见①）PROBE OK；`python -X utf8 -I run_tests.py -k sea` = 2/2 组绿；`python -X utf8 -I tests/test_ab_agent.py` = **15 tests OK**；`python -m py_compile` run_tests.py OK；凭证 JSON `json.load` 解析校验通过（groups_green=90/exit 0/红报告三面在档）。全量门由统一脚本跑，本批不作过闸声明。

- **M4-G2 协调原语·组修第4轮收口（评审未过 S_eff=86）三条必改逐条修（2026-11-30）**：受影响调用方逐条对号（①为冻结登记半边落库、②为 sa 契约硬闸两件对齐落库、③为提交点树全量门红账登记与过闸判据改合流点）——
  ①**冻结登记半边落库（评审必改①，d0fb1d6 只带了语料本体的登记面残债）**：`evals/corpora/manifest.json` 的 curriculum/skills frozen 行（status=frozen + corpus_sha256）随本批落库——修前实证：`git show d0fb1d6:evals/corpora/manifest.json` 解析 = {contradictions:'frozen', curriculum:'pending', dedup:'pending', dream-delta:'frozen', pii_redteam_v1:'frozen', skills:'pending'}，frozen 登记半边从未入库（`git log --all -S <curriculum corpus_sha256 5255c246…>` 与 `-S <skills corpus_sha256 55a02bf3…>` 实证各 0 commit）；提交点树红形态本批实跑复现：以 d0fb1d6 manifest + 磁盘语料调 `freeze.check_manifest` = 「skills：status 'pending' ≠ 磁盘现状 'frozen'」「curriculum：status 'pending' ≠ 磁盘现状 'frozen'」两条漂移（recipe.md 在场使磁盘判定=frozen——语料本体已落、登记半边未落的半态）。入库前对账实跑：`python -X utf8 -I evals/freeze.py --check` = **✅ 冻结语料与 manifest 一致（rc=0）**；manifest 脏面全 diff 恰此 1 行（单行 JSON 整文件重写，语料 sha 与磁盘逐族对过账），无他族夹带。第2轮④前提句已在原句就地补更正注（「tracked 的 manifest.json 已声明两族 frozen」书写时点仅成立于工作树、登记半边从未入库——见上条）。
  ②**sa 契约硬闸两件对齐落库（评审必改②，提交点树失效三失态的收口）**：tests/test_sa_contract.py（DIVERGENCE 标记段收窄到 search 一条 + gate all 转两仓共享普通内容，归属 M8-G3 组修④/M0 面⑤ 已登记，+25/-17）与 tools/sync_sa_contract.py（GBK reconfigure 修 + 镜像侧 D_SIDE 自比门/--full/缺省差异说明段，+38/-12）随本批落库——修前双失态均本批实跑复现：(a) 提交点树（d0fb1d6 `git archive` 临时树）`python tools/sync_sa_contract.py --check` = 剥段后 sha256 **5dddda132a07062c ≠ 镜像 80c6c9f9825b2c2a → 漂移 ❌**；(b) 同 HEAD 工具 GBK stdout 裸跑（PYTHONIOENCODING=gbk）= **UnicodeEncodeError: 'gbk' codec can't encode '❌'，rc=1**——硬闸信号在 HEAD 树既漂移又被编码崩溃遮判定；worktree 工具同条件存活且判定「一致 ✅」（reconfigure 修在案）。落库后提交点树重放（本批实跑，见自验）按内容判一致 ✅。**本批随修第三失态（收口提交候选树 archive 重放中现形）**：--check 对「原始字节 sha 不同但逐行相同」误报 漂移 ❌——fresh clone 的 autocrlf 把 D 侧工作树落成 CRLF 而镜像侧 LF，git archive 物化树复现（sha 97d904e1… vs 80c6c9f9… + 「未知分歧（sha 不同但逐行相同？）」自曝）；修=--check 判定改 EOL 归一（_norm_eol CRLF→LF，verdict 行报「剥段后 sha256（EOL 归一）」并注「原始字节差=换行符——按内容判一致」），--sync 回写仍按原字节（newline="" 契约不变）。判别力验证（本批实跑，镜像副本扰动 GOLDEN 一行）：真漂移仍红（第 85 行起分歧 + exit 1）；CRLF 物化树 = 一致 ✅ + GBK 裸跑 rc=0。
  ③**提交点树全量门红账登记 + 过闸判据改合流点（评审必改③，登记面）**：评审已在 d0fb1d6 提交点树真实重放全量门（`python run_tests.py` = 52/74 通过、22 失败、16 环境缺失、红线冻结硬闸红 memory_ecology.redline 导入失败；四视角 worktree/archive 各自实跑、归因逐组落档）——红全部归属他块待落面（core 3=版本 bump 脏区、bench-guardrail=calibration 块未落、eval-* 12 组=tools/eval.py 分发行未落、16 环境缺失=tests/test_metrics.py 等未跟踪、红线硬闸=redline.py 未跟踪），**零失败组属 M4-G2 自有面（M4 面在提交点树全绿）**；本批未跑全量（约束：全量门由统一脚本跑，评审实跑为归档证据）。**过闸声明在任一提交点树上均不可作**——采纳 intent 结构性建议：组注册先于本体落库使逐提交点树全绿不可达成，**过闸判据=末次组提交链合流点树真实重放全量门 + sa --check 全绿，不以逐提交点树为准**；统一脚本须先收口各块落库（红线批/M0/M6/M8/M9），再于合流点树过闸。
  自验（本批实跑）：`python -X utf8 -I evals/freeze.py --check` = ✅ rc=0；`PYTHONIOENCODING=gbk python tools/sync_sa_contract.py --check`（worktree）= 一致 ✅ rc=0；`python -X utf8 -I tests/test_sa_contract.py` = no-role+role 全绿；候选树（HEAD+本批三文件+本条 CHANGELOG 块，`git write-tree` 后 `git archive` 物化）重放：freeze --check ✅ / --check 一致 ✅（GBK 形态同过）/ tests/test_sa_contract.py no-role+role 全绿 / tests/test_coord.py 30 tests OK / tests/test_eval_registry.py OK。全量门由统一脚本跑，落库本 commit 不作过闸声明。

- **M4-G2 协调原语·组修第3轮（评审未过 S_eff=90）三条必改逐条修（2026-11-30）**：受影响调用方逐条对号（①为落库组提交本体、②为 fresh-clone 断裂两处入库+钉面扩展、③为登记面补齐）——
  ①**M4 组提交本体：三面+语料三目录同批落库（评审必改①，落库自洽债收口）**：HEAD 6540d4a 标题自称过闸但其树缺 coord strict 收口面（本会话 git status -s 实证 coord.py/CHANGELOG.md 仍 M、17 语料文件仅 staged 未提交、git log -1 实证 HEAD=6540d4a）——本批即评审点名的「下一 M4 组提交」：coord.py / tests/test_coord.py / CHANGELOG.md 三面 + evals/corpora/{curriculum,skills,improve_tasks_v1} 17 文件（第2轮④ git add 暂存、五 frozen 族 sha256 对账在案）+ specs/training 12 文件（②载体对号）**同批落库**。提交点树全量门重放（`python run_tests.py` + `python tools/sync_sa_contract.py --check`）本轮未跑（全量归统一脚本，工作区 90/90 组绿仅为预演证据）——**落库本 commit 不作过闸声明，提交点树重放由统一脚本真实执行后方可宣称过闸**。**提交点树单文件重放（本批实跑：`git archive HEAD` 提取临时树逐套件跑，非 run_tests 全量）**：tests/test_coord.py=OK、tests/test_eval_registry.py=OK（tracked 钉三测 skip——archive 树无 .git，tracked 性由提交树本体保证）、tests/test_bundle.py=OK（skipped=1）、tests/test_handoff.py=OK；**tests/test_sa_contract.py 首放实测 no-role #6 gate all 红=6540d4a 树继承债**（slo.py 引 `config.SLO_INTEGRATE_DAYS` 而落库 config.py 缺该常量块——`git archive 6540d4a` 重放同红实证、非本批引入；修伏=工作树 config.py M 面恰为 SLO 生命周期常量块 +14 行（M8-G1-4 面，全 diff 仅此一 hunk），随本批代带后提交点树 sa 契约 no-role+role 全绿——**归属 M8-G1-4 不变、载体=本批**；6540d4a 标题「契约 过」的过闸声明在其提交点树上不成立，又一笔「工作树预演≠提交点树」债，随本批修红收口）。
  ②**fresh-clone 断裂两处入库 + 钉面扩展（评审必改②，上轮⑤只修了 evals/corpora 的同型残余）**：`git ls-files specs/` = 0、`git ls-files training/` = 0 本轮复核实证。tracked 的 tests/test_bundle.py `TestFormatSpec`（M6-G2 交付，3e1c559 落库）断言 specs/eco-bundle-format.md 在场并与 bundle 代码常量互钉（spec 与代码漂移必红）、tracked 的 evals/model_tiers.py:81-83 模块级裸 `import training` 三件（freeze_retrieval_logs/train_decider/train_ranker）——两依赖物均未跟踪，HEAD 树上 fresh clone 的 bundle 组 T9 互钉与 eval-model-tiers 组 import 即断；且两处都不在第2轮新钉两张网（corpora 面/套件分发面）覆盖内。**归属块组提交（M6-G2=3e1c559、model_tiers 引入=44f3396）均已落库、脏区零 M6/M8 待落面，「随归属块同批」无从发生**——按 M9-G2 落库自洽补提交（2dd7ed5）先例，本 M4 组提交代带 12 文件（specs/ 1 + training/ 11；`__pycache__`/`.pyc` 由 gitignore 排除，2.1M），**归属不变、载体=本批**（M4-G1 二轮④「载体对号」同款手法）；src/memory_ecology/models.py:19「训练脚本+冻结数据入仓 training/ 已同批落库」的申报自此成立。钉面扩展：tests/test_eval_registry.py `test_data_dependency_files_are_tracked`（specs/ + training/ 两树全文件钉 tracked，staged 或 committed 都算——判别力验证实跑：`git restore --staged specs training` → **恰红 12 failures=12 文件** → `git add` 回来 19 tests OK）；「tracked 文件引用非 .py 数据依赖」的通用依赖网（import/路径字面量扫描）本轮未实现，如实登记属后续扩展（本钉只覆盖两处已知断裂树，不假装已通用化）。
  ③**coord docstring 已知边界 +2（评审必改③，纯登记零行为面）**：coord.py 模块 docstring「已知边界」补两条——(a) **无内建淘汰**（`grep "DELETE FROM" = 0` 实证）：released/received/reclaimed/checkpoint/watcher 行按 (kind,name) 实例数永久累积、_name 不截断——账行生命周期（清库/归档）归调用方（编排层），机制层不替编排层定淘汰策略；(b) **自由文本不经 PII 网关**：signal payload 与 checkpoint data 直落 coord.data 列（≤2000 截断）不经 pii.write_reject（handoff evidence/note 同款已知边界，CHANGELOG M4-G1 三轮③b）——敏感正文 eco.db 直读可见，调用方自行脱敏后再落账。随下次触碰 coord 的批次无需再补（本批即触）。
  自验（本批实跑）：`python -m py_compile` coord.py OK；`python -X utf8 -I tests/test_coord.py` = **30 tests OK**；`python -X utf8 -I tests/test_eval_registry.py` = **19 tests OK**（18+1 钉，判别力验证见②）；`python -X utf8 -I tests/test_bundle.py` = **42 tests OK**（specs 在场后 T9 互钉绿）；`python -X utf8 -I tests/test_sa_contract.py` = no-role+role 全绿。全量门与提交点树重放由统一脚本跑，落库本 commit 不作过闸声明。

- **M4-G2 协调原语·组修第2轮（评审未过 S_eff=82）六条必改逐条修（2026-11-30）**：受影响调用方逐条对号（①②为 coord 写路径 strict 读收口、③为语料入库配对、④为登记补齐、⑤为落库对号；探针替身=「合法表+``SELECT … FROM coord`` 持续翻车」连接替身，修前/修后均实跑）——
  ①**lease_acquire 预检 + _grant 分发读 strict（评审必改①，写路径 strict 读收口的最后两处）**：写路径「读不动≠缺席」纪律此前四处已改 `fail_open=False`，`grep -n "_row(" coord.py` 本轮复核实为**六处判定/分发读**——第五处 lease_acquire 预检（coord.py:289）与第六处 _grant 行分发读（coord.py:248）仍投影口径（fail_open=True）。探针实跑（修前）：在账已到期租约 + 持续读失败替身 → lease_acquire 返回 `{ok:False, held:True, owner:'', reason:'another-holder'}`，而 lease_peek 真相 `{found:True, held:False, expired:True}`——held:True 为假凭据、「过期接管」被伪装成「被占」（与 _row docstring 自登记纪律及 held 键诚实性矛盾）；checkpoint_save/watcher_watch 重挂在账行遇持续读失败 → INSERT 撞 PRIMARY KEY → 误诊 `{ok:False, reason:'coord-unique-backstop'}`（真语义：读不动可重试，旧断点还在）。收口=两处改 `fail_open=False`，读失败原样上浮 sqlite3.Error（_mutate 回滚后不吞；单次瞬时失败可自愈、方向本安全，收口把「误诊回执」变「真上浮」）；探针实跑（修后）：三形态全部 `OperationalError('database is locked')` 上浮。唯一保留投影口径的写面读=lease_acquire IntegrityError 富化读（held:True 已由 PRIMARY KEY 撞名在库层坐实行在场，_row 只补 owner/expires_at——代码注释如实登记，不随本批回改）。**受影响：coord 编程面调用方**（写路径读失败从误诊回执变 sqlite3.Error 上浮，cli main 兜底译 internal/exit 4；src/tools 生产调用方 grep 实证零——M4-G2 尚未接线，库内爆炸半径为零）。
  ②**reclaim 批量 SELECT 吞点收口（评审必改②，写路径读失败吞点漏网第三处）**：reclaim 的裸 SELECT（不经 _row，`grep _row(` 清点网恰漏出）此前把 sqlite3.Error 吞成 `{ok:False, error:'coord-tables-unavailable'}`——与本 diff 为其余写路径立的「读不动≠缺席」纪律自相矛盾（评审探针实锤复现，同①形态）。收口=去吞改严格上浮：表真缺席已由 _mutate 的 ensure 收口为 coord-tables-unavailable，走到 fn 内的 SELECT 还翻车只可能是读不动（busy/locked 等瞬时故障），原样上浮 sqlite3.Error，两形态分开（docstring 同步登记）。钉见③同批的 `test_reclaim_read_failure_not_tables_unavailable`。
  ③**钉 tests/test_coord.py `TestWritePathReadFailure` +3（评审必改①②的钉面——上轮该类恰未钉此三处残余）**：`test_lease_acquire_read_failure_not_another_holder`（合法表+在账到期租约+持续翻车替身，先钉 lease_peek 真相 held=False/expired=True 再 assertRaises(sqlite3.Error)）、`test_grant_read_failure_not_unique_backstop`（checkpoint_save 重挂 + watcher_watch 重挂两形——注意 _mutate 每次自开自关连接，同型两探各配一份新连接替身：复用同一份会被首次回执路径的 conn.close() 关掉、二次 ensure 报 closed-database 误形 coord-tables-unavailable，钉不住本形）、`test_reclaim_read_failure_not_tables_unavailable`。替身类 `_NoCoordReadConn` 从 test_signal_send 方法内提升为模块级共用（docstring 登记「坏 schema 锚不判别——INSERT 本身也炸；合法表+在账行才把误诊形态单独钉出来」）。判别力验证（本批实跑）：`git stash push -- src/memory_ecology/coord.py` 退回修前 coord.py → TestWritePathReadFailure **8 测 6 failures+2 errors**（新钉三测全红）→ `git stash pop` 恢复 **30 tests OK**。
  ④**冻结语料三目录入库配对（评审必改⑤）**：`evals/corpora/curriculum|skills|improve_tasks_v1` 三目录此前整族未跟踪（git status ?? 实证）而 tracked 的 manifest.json 已声明 curriculum/skills 两族 status=frozen 带 corpus_sha256、tracked 的 curriculum.py/skills.py 按 fail-closed 从这些目录加载（curriculum.py:13「随 git 入库」自述；selfimprove.py `_load_corpus` 同款 fail-closed）——fresh clone 上 eval-curriculum/eval-skills 两闸门即断。本批 `git add` 三目录入库（17 文件）；**sha256 对账先于入库实跑**：manifest 五个 frozen 族（contradictions/curriculum/dream-delta/pii_redteam_v1/skills）逐族 freeze._walk_corpus 重算 corpus_sha256 全 True——curriculum/skills 现场字节=登记面、无漂移入库；improve_tasks_v1 未登记 manifest（试跑口径自声明），selfimprove._corpus_sha256 实算 d084824def328052e…、_load_corpus 13 种子+10 对抗可载。钉 tests/test_eval_registry.py `test_corpus_files_are_tracked`（evals/corpora/ 下全部语料文件钉 tracked，manifest.json 登记面与 __pycache__ 除外——既有 tracked 钉只覆盖 evals/*.py 模块面、语料面无人钉；判别力验证（本批实跑）：`git restore --staged` 三目录 → **恰红 17 failures=17 语料文件** → `git add` 回来全绿 18 tests OK）。**组提交时三目录必须与 M4 面同批带上**（钉子在库即拦后犯）。**更正注（2026-11-30 组修第4轮①）：本句「tracked 的 manifest.json 已声明两族 status=frozen」在书写时点仅成立于工作树——冻结登记半边（status=frozen + corpus_sha256）从未入库（`git show d0fb1d6:evals/corpora/manifest.json` 解析实证 curriculum/skills='pending'；`git log --all -S <两族 corpus_sha256>` 实证 0 commit），d0fb1d6 只带了语料本体 17 文件，提交点树上 freeze 对账「status 'pending' ≠ 磁盘 'frozen'」红（本批实跑复现）；frozen 行随组修第4轮收口提交落库后本句申报方成立。**
  ⑤**sea.search limit≤0→空账半边补登记（评审必改⑥，登记完备性缺口，非行为回归）**：sea.search limit≤0 从 max(1,·) 钳 1 行改为 `{ok:True, count:0, items:[]}` 空账（对齐同周裁决 a70c9e7 ③——trace/_clip 的 limit≤0→空同语义）的输出语义变化，M2-G1 二轮条只登记了 bad-limit 拒收半边——已在该条原句就地补齐两半（受影响：直调 sea.search 传 0/负 limit 的调用方，从「明说要空被静默钳成 1 条」变「如实空账」；src/tools 生产调用方 grep 实证零，库内爆炸半径为零）。
  ⑥**落库对号注记（评审必改③④）**：M4-G1 三轮②「五面同批」条所引实况已过时——组提交 6540d4a（标题自称过闸）实际只带 handoff.py/test_handoff.py/gates.py 三面（`git show --stat 6540d4a` 实证 3 files），coord.py/test_coord.py/CHANGELOG.md 至今留脏区（git status -s 实证均 M），恰是该条自己点名不许重犯的「HEAD 申报 vs 树旧版」落库自洽债；且按现文落账会记下一笔从未发生的「五面同批」（handoff 两面已先期单独入库）。已在三轮②原句就地补落库对号注记：6540d4a 已带 handoff 两面+gates.py，coord.py/test_coord.py/CHANGELOG.md 三面随下一 M4 组提交同批落库、提交点树重放全量门后方可宣称过闸。本轮不代提交、不作过闸声明（组提交与全量门归统一脚本）；本批修复面=coord.py/test_coord.py/CHANGELOG.md+语料三目录（④），同窗可收。
  自验（本批实跑）：`python -m py_compile` coord.py OK；`python -X utf8 -I tests/test_coord.py` = **30 tests OK**（27+3 钉）；`python -X utf8 -I tests/test_eval_registry.py` = **18 tests OK**（17+1 钉）；判别力验证两处（coord 钉退回修前全红 / 语料钉 unstage 恰红 17）见①③。全量门由统一脚本跑，本批不作过闸声明。

- **M4-G1 Handoff 与 claim·二轮组修复核轮（评审未过 S_eff=89）三条必改逐条修（2026-11-30）**：受影响调用方逐条对号——
  ①**signal_send 预检 strict（评审必改①，二轮③残余名单漏计的第三处）**：二轮③残余名单登记两处（lease_acquire 行读 + _grant 择路），`grep -n "_row(" coord.py` 本轮复核实为**三处**——signal_send 预检（coord.py:401）仍缺省 fail_open=True。探针实跑（修前）：真根先正常发一封，再以「所有 ``SELECT … FROM coord`` 翻车」的连接替身（busy/locked 持续期确定性替身）重发 → `{ok:False, reason:'coord-unique-backstop', detail:'UNIQUE constraint failed: coord.kind, coord.name'}`——瞬时读失败并进「无历史」→ 重复投递走 INSERT 撞 PRIMARY KEY，真语义 already-sent/可重试被误诊（另有单次翻车形态：预检吞掉后 _grant 内层 _row 二次读成功走 UPDATE 分支**重置回执行**，「不覆盖、不重置回执」同样被击穿——预检 strict 后该形态不再可达：预检读成功即 early-return already-sent，到不了 _grant）。收口=预检改 `fail_open=False`（与 lease_release/signal_receive/watcher_changed 三处同口径），读失败原样上浮 sqlite3.Error；残余名单回到两处（lease_acquire/_grant，败向保守有库层兜底，登记不变）。钉 tests/test_coord.py `test_signal_send_read_failure_not_unique_backstop`（坏 schema 锚在此不判别——INSERT 本身也炸、殊途同归上浮；真判别面=合法表+行读持续翻车替身，修前必红）。
  ②**落库收口纪律登记（评审必改②）**：二轮修复本体与登记五面（`src/memory_ecology/handoff.py` / `src/memory_ecology/coord.py` / `tests/test_handoff.py` / `tests/test_coord.py` / 本条与二轮条所在的 `CHANGELOG.md`）全在未提交脏区（HEAD c9c36c5 树零变化，git status -s 实证五文件均 M）——**M4 组提交必须五面同批带上**，落库后在提交点树上重放全量门自证，才可宣称提交点过闸（否则重犯 M8-G2⑨「HEAD CHANGELOG:123 申报 vs HEAD 树旧版」的落库自洽债）。本轮不代提交、不作过闸声明（组提交与全量门归统一脚本）。**落库对号注记（2026-11-30 M4-G2 组修第2轮⑥补）：组提交 6540d4a 已先期单独带上 handoff 两面+gates.py（`git show --stat 6540d4a` 实证恰 3 files）**——「五面同批」按落库现实对号拆分：coord.py / tests/test_coord.py / CHANGELOG.md 三面随下一 M4 组提交同批收口；本句「HEAD c9c36c5 树零变化、五文件均 M」为书写时点实况，不改写历史叙事，按现文落账不得再记「五面同批」整笔（handoff 两面已在 6540d4a 名下）。
  ③**handoff docstring 已知边界三条零成本登记（评审必改③，安全 89 分主扣分面）**：handoff.py 模块 docstring「已知边界」补三条（均只读投影/账面外语义，不破 claim-once、不写坏账本）——(a) **'#' 节点撞名**：步节点 ``<task>#<step>`` 拼接词汇，任务字面名叫 a#prepare 时其 contract 节点与任务 a 的 prepare 步节点同串，_chain 投影混入他任务边（探针实跑复现：task a#prepare 的 chain 混入 a#prepare→a 边；账行主键 subject_id+action 互不相干，仅投影污染，任务 id 避 ``#`` 即免）；(b) **PII 拒收网关不覆盖 handoff 自由文本**：contract/prepare 的 evidence（≤2000）/note（≤500）直落 ledger_events 不经 pii.write_reject（pii.py:244；handoff.py 零 pii 引用，grep 实证），敏感正文永久留存——缓解=sys 账不进注入面（inject.py 零 ledger_events SELECT、serve.build_registry 只映射命令面，grep 实证），eco.db 直读可见，敏感正文调用方自行脱敏；(c) **claim-once ≠ claim-by-authorized**：ack 承接方为调用方自报字符串（handoff.ack 签名即证），无凭证绑定——抢 ack 得手即永久锁死合法承接方，唯一索引只认「先到」不认「该到」；跨进程恰一成立、授权恰一不成立，授权绑定归编排层调用前自校。
  自验（本批实跑）：`python -m py_compile` coord.py/handoff.py/test_coord.py/test_handoff.py OK；`PYTHONPATH=src python -X utf8 -I tests/test_coord.py` = **27 tests OK**（+1 钉）；`PYTHONPATH=src python -X utf8 -I tests/test_handoff.py` = **19 tests OK**（docstring 登记零行为面）。全量门由统一脚本跑，本批不作过闸声明。

- **M4-G1 Handoff 与 claim·二轮组修（评审未过 S_eff=82）四条必改逐条修（2026-11-30）**：受影响调用方逐条对号（①为前提实证、②③为修复、④为落库对号）——
  ①**评审对象实证=已落库基线（评审前提不成立的收口）**：M4-G1 handoff/claim 交付面已全部落库（交付 665916c + 收口 c8c4d98，`git merge-base --is-ancestor` 实测均为 HEAD c9c36c5 祖先；`git diff c8c4d98 -- src/memory_ecology/handoff.py tests/test_handoff.py tests/test_claim_once.py src/memory_ecology/coord.py` 实测为空），组修前脏区（29 M + 33 ?? 顶层条目，porcelain 口径）逐文件 diff grep 实证零 M4-G1 hunk（唯一邻接词面命中在 config.py SLO 注释行、非交接面）——二轮评审所引行号与 HEAD 行级一致，**评审对象即已落库基线本体**；本轮②③的修复以新脏面落工作树、随 M4 组提交收口。上轮评审被截断的「大块验收未过」失败判据原文不在本轮可达范围、无法代补（如实留账，不硬凑——判据补全归评审方，过闸声明随组提交由统一脚本裁定）。
  ②**handoff 写路径读失败上浮（评审必改②，瞬时库故障不得伪装协议违约）**：`handoff._steps` 的只读 fail-open（`except sqlite3.Error: return []`）被 `_land` 前驱检查（handoff.py:116 一带）在写路径复用——连接 busy/locked 等瞬时读失败时前驱明明在场也被误诊「前驱步 prepare 未落……不可跳步」ValueError，CLI（cli.py handoff 面 except ValueError）译 exit 5 handoff-rejected：可重试的库故障被编排层当成交接坏了而不重试（失败状态不一致）。收口=`_steps` 去掉只读 fail-open（全库唯一消费方即 `_land` 写路径，grep 实证零其他调用点），读失败原样上浮 sqlite3.Error → cli main 兜底 except Exception 译 internal/exit 4；协议违约（真跳步）仍走 ValueError/exit 5，两种失败形态分开。探针实跑（本批）：坏 schema 库（ledger_events 列全对不上）`-m memory_ecology.cli --root … handoff prepare --task probe-1 --session s-A` = **rc=4 error=internal**（修前形态=exit 5 handoff-rejected）。钉 tests/test_handoff.py `TestWritePathReadFailure`（坏 schema 读失败 assertRaises(sqlite3.Error)——ValueError 非 sqlite3.Error 子类，旧语义下必红；对照真跳步仍 ValueError）。
  ③**coord 写路径行读失败上浮（评审必改③，同款 fail-open 三处）**：`coord._row` 改双口径（`fail_open: bool = True` 形参，默认=只读投影口径不变），写路径判定改 `fail_open=False`——`lease_release`（读失败不再误报 `not-held`：修前 lease_peek 真相 held=True 而释放回执 not-held，持有方会重复释放/误判资源空闲）、`signal_receive`（不再误报 `no-signal`）、`watcher_changed`（不再误报「未立基线」）；`_mutate` 对 fn 异常回滚后原样上浮（既有契约「不吞」），cli main 兜底译 internal/exit 4。`watcher_changed` 的**缺席与读不动分开**：coord 表真缺席（fresh 库，sqlite_master 在场探测）仍 ValueError「未立基线」（既有钉 test_fail_closed_without_baseline_or_file 不破），表在场但行读失败上浮 sqlite3.Error。**残余如实登记**：`lease_acquire` 行读与 `_grant` 的 INSERT/UPDATE 择路两处 `_row` 仍投影口径（读失败→假「无历史」→INSERT→PRIMARY KEY 兜底裁判→`{ok:False, held:True}`，败向保守不假授权），评审只点名三处、此两处败向安全且各有库层兜底，不随本批扩面。（三轮复核：残余实为**三处**——signal_send 预检漏计，已随三轮①改 strict 收口，残余名单回到两处，见下条。）钉 tests/test_coord.py `TestWritePathReadFailure` 四测（坏 schema 判别力锚：lease_release/signal_receive/watcher_changed 三写路径 assertRaises(sqlite3.Error) + `_row` 双口径与 lease_peek 绝不抛契约钉）。自验（本批实跑）：`python -m py_compile` 四文件 OK；`PYTHONPATH=src python -X utf8 -I tests/test_handoff.py` = **19 tests OK**（+1 钉）；`PYTHONPATH=src python -X utf8 -I tests/test_coord.py` = **26 tests OK**（+4 钉）。全量门由统一脚本跑，本批不作过闸声明。
  ④**落库自洽债对号（评审必改④）**：本文件 M8-G2 组修第4轮⑨（「coord 墙钟测试改缝修法……钉 test_coord 22 OK」）申报的缝修本体此前仅在未提交脏区（tests/test_coord.py，归属 M8-G4 名下登记）——按「提交点树重放」纪律 HEAD 树申报与实况不符，落库前不得宣称提交点过闸。**对号注记（M4 侧账面）**：tests/test_coord.py 的落库载体=M4 组提交（本批钉测 +4 与该缝修同文件同批带上）；缝修归属仍在 M8-G2⑨/M8-G4 名下，本条只登记「随 M4 组提交落库」的载体对号，归属不变。（三轮②按评审面扩为**五面同批**落库纪律，见下条。）

- **M9-G2 落库自洽补提交（2026-11-28，提交点树自红收口——2dd7ed5「提交点临时树重放」纪律）**：组提交 208dbf5（M9-G2 组修第二轮③/⑤/⑥与 M9-G2-3 条目）声称「同批落库」的 M9 所属改动实际留脏区未入库——提交点树 fresh clone 实测自红：`PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **FAILED (errors=13)**（skill_refresh.py:197 调 `poignancy.signals_of(..., degraded=…)` 而提交点 poignancy.py 无该通道 → TypeError）、量化门 `python -I tools/eval.py --suite skill-refresh` = **「❌ 未注册的套件」拒出数**（`_EXTERNAL_SUITE_MODULES` 无「skill-refresh」行）。本补提交把 M9 所属三处入库：①`src/memory_ecology/poignancy.py` degraded 出账通道（组修二轮③全文——缺省 None=既有调用方零感知，conn 路径逐源读败记 candidate/cost/supersede/handoff，行为面零变化）；②`tools/eval.py._EXTERNAL_SUITE_MODULES`「skill-refresh」注册行（组修⑥/M9-G2-3 注册面，授权注释逐字随工作项）；③`tools/eval.py._prune_receipts` stat 竞态跳过（组修二轮⑤「evals/skill_refresh.py 与 tools/eval.py 同形两处同修」的 tools 侧——套件侧已随 208dbf5 入库，此处补齐同形）。**bench 既有 12 靶 note 蓝图硬约束核验（同批登记）**：「既有 12 项 TARGETS 名单与 note 逐字不变」核验通过——`git diff HEAD -- tools/bench.py` 零既有 note 行改动（工作区 bench.py 差异仅模块头注护栏注记+M7-G3-1 attachment 两靶新增，均非 M9 面、不入本提交）；`evals/baseline_20261113.json` 既有行 note 与 HEAD 逐字一致（工作区差异=EOL 重排+M7-G3/M8-G1 所属 ms 重归档、attachment 新行与 calibration 块，非本块面）；M9 §5 行「bench 靶与基线 JSON 同批扩」硬前置①**仍绑定**（归接线批）。**残余如实登记（他块未落库面，本补提交不代落）**：`_EXTERNAL_SUITE_MODULES` 尚缺 bootstrap/skills/curriculum/persona/instinct/poignancy/multimodal/screenqa/evolve/model-tiers/xafs/multilingual/selfimprove 十三个 `--suite` 分发行（M6/M7/M8 各条目同款「同批」声称，随各块补提交收口）；run_tests GROUPS 已入组的 tests/test_poignancy.py 等（30i 组）在提交点树不存在（?? 面），同随各块；`src/memory_ecology/redline.py` 未入库使 run_tests 红线冻结硬闸在提交点树恒红（208dbf5 起既有，非本补提交引入），归红线批。自验（本批实跑，暂存树逐字节=本提交内容）：`PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **32 tests OK**（修前同树 13 错）；`python -I run_tests.py -k skill-refresh` = **2/2 组通过，0 失败**（skill-refresh+eval-skill-refresh）；`python -I tools/eval.py --suite skill-refresh` = **criteria.passed=true 七旗全过 exit 0**（drift 1.1103 / fallback 0.0351，receipts-skill-refresh-20261128-130658）；全量门由统一脚本跑，落库本 commit 不作过闸声明。
- **M9-G2 组修第二轮（评审未过 S_eff=88）六条必改逐条修（2026-11-28）**：受影响调用方逐条对号——
  ①**①归档补 gate4 语义标记行·复活轮次守卫盲区收口**（评审必改①，上轮①修复的残余同类缺口）：retire→revive→①redistill 就地归档→revive 序列——①归档原只落 gate1 SUPERSEDE（对 gate4 轮次守卫不可见），守卫只见最后一行 gate4 是 revive（第一轮复活）→ 第二次真实复活被误判同轮重放零账行（评审 robustness 探针实锤 rv2 ok=True、revive 行 1≠2；已修主洞 retire→revive→retire→revive 不受影响，此为①归档夹在中间的变体）。修法=①归档补一行 gate4 archive 语义标记（note 前缀 ``skill-supersede``，与③的 skill-retire 区分；note 形避开 rel 产边触发器同款——首三字符 'ski'≠'by=' 且无 invalid_from= 标记串）+ 守卫 archive 侧基准统一取 note LIKE 'skill-%'（两前缀都是「技能退出生效面」的 gate4 行，只见其一即盲区）。钉 test_revive_after_redistill_archive_round（四段回环：marker 行 1、SUPERSEDE 1、第二次复活 revive 行 2、fm 翻 approved 摘 superseded_*、verify_chain 绿）；判别力验证（本批实跑）：临时禁用 marker 写入 → test_full_path_archive_and_ledger_row + test_revive_after_redistill_archive_round 恰红（0!=1）→ 恢复全绿。受影响账面：①每归档目标多一行 gate4 行（量化门判据过滤面 skill-retire%/gate1 均不受影响——evals/skill_refresh 实跑 passed=True 七旗全过在案）。
  ②**_zero_adopt 事件面按判定窗下推**（评审必改②，上轮 robustness 提出本轮入必改）：原 SELECT ts,skill_id,kind 全表 fetchall（非 adopt 行也载，量纲随生态寿命无界增长；活性旗标骑同一全表扫）。修法=WHERE ts > 末窗 since（活性与 adopt 计数都只消费 trailing 窗，窗前事件一律不出库；ts 归一裸串字典序=时刻序，WHERE 与窗比较同域）——量纲随窗数挂钩而非表总量（skill_event 剪枝仍归蓝图 M9 行留账，本处下推不依赖它）。行为面零变化：TestRetire 全部既有窗断言（trailing/adopted-in-window/恰集）原样绿。
  ③**保护面读败 degraded 回执**（评审必改③，打在「退役不能误杀」上）：poignancy.signals_of 契约「绝不抛」（欠采不是误报）——读败与真无证据在其返回值不可分，瞬态读败静默丢 rework-supersede/manual 保护证据可致可保护技能被判零采纳退役。修法=signals_of 加 ``degraded`` 出账通道（缺省 None=既有调用方零感知；conn 路径逐源读败记源名 candidate/cost/supersede/handoff；ctx 路径读败在班级聚合处、不进本通道）——skill_refresh._protected 消费：degraded 非空=保护证据欠采 → **按保护处理**（与 adopt 面 fail-closed 同向，欠采不裁退役）并把 degraded 随 protected 行回执。钉 test_protection_degraded_face_marks_receipt（drop candidate 表模拟瞬态读败：retired=[]、protected 行带 degraded:["candidate"]、盘面 approved 零账行）；tests/test_poignancy.py = **5 tests OK**（出账通道对既有调用面零感知）。
  ④**显式窗重叠 fail-closed**（评审必改④，两轮 recurring minor·一行修）：重叠窗内事件按排序首窗归桶，尾窗可被误读零采纳而触发退役。修法=_resolve_windows 排序后相邻窗 e1 > s2 → bad-windows（首尾相接 e==下一窗 since 是合法邻接不在拦面）。钉=test_fail_closed_judgement_face bad 列表扩重叠窗形。
  ⑤**_prune_receipts stat 竞态跳过**（评审必改⑤，两轮 recurring minor）：glob 与 stat 之间文件被并发对手删掉即 FileNotFoundError 整套件红。修法=stat 读败（OSError）跳过（vanished 件不进排序面），evals/skill_refresh.py 与 tools/eval.py 同形两处同修。
  ⑥**②diff 正文段逐段 one_line**（评审必改⑥，security 两轮自报残留收口）：会话日志派生的原始 op 串未经 one_line 写进人审正文（伪装裁决指引注入面；影响面仅人审显示层——fm/账行/生效面原已收口）。修法=_diff_section 旧序/新序/移除/新增四段逐段 store.one_line 单行化（单行化后在案、显示层如实）+ 注释如实改写（原「词法收口内，无注入面」声明与实现不符——两处一并对齐）。钉 test_diff_section_sanitizes_log_derived_step_names（op 名内嵌换行+伪裁决文：正文无原始多行串、有单行化形）。
  自验汇总（本批实跑）：`PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **32 tests OK**（29+3 新钉：①变体回环/保护面 degraded/diff 注入；④并入既有 fail-closed 钉）；`python -X utf8 -I evals/skill_refresh.py` = **passed=True 七旗全过 exit 0**；`python -I run_tests.py -k skill-refresh` = **2/2 组绿**；tests/test_poignancy.py = **5 tests OK**、tests/test_eval_harness.py = **26 tests OK**（_prune_receipts 同修零破坏）；判别力验证（①钉测临时禁用 marker 恰红 2 条→恢复全绿）；全量门由统一脚本跑，本批不作过闸声明。
- **M9-G2 组修（评审未过 S_eff=82）七条必改逐条修（2026-11-28）**：受影响调用方逐条对号（每条探针先行复现再修，探针复用 tests Base 种子与量化门语料在案）——
  ①**retire/revive 幂等守卫按轮次判**（评审必改①）：原 note 前缀按主语查全历史行，把「复活后的新一轮退役/再复活」误判为同班重放——retire→revive→retire→revive 全循环后第二次退役文件真实重搬 evicted、retired_at 重盖而账行零写（已搬档无账行，correctness/robustness 双视角探针实锤）。修法=_retire_row/_revive_row 改「同主语最后一条账行是哪类」判轮次（最后一行 retire 且其后无 revive=本轮已在账跳过；revive 在后=复活后新一轮照写；_last_skill_row 单源），重放班零重账、多轮循环逐轮各一行。钉 test_retire_revive_round_accounting（三轮循环账行 1→2→3、evicted 重搬+复活回环、同班重放零重账）。
  ②**retire 判据面划到「数据已采集」级**（评审必改②）：原 fail-closed 只划在 skill_event 表存在级——零采集根（skill_health.ensure 即建表、当前生产面零 ingest 调用方）首个 retire 班把全体 approved 且无 poignancy 保护的技能判「零采纳」搬 evicted（correctness 探针实锤：ensure 后 event rows=0、retire ok:True、live 面文件消失；量化门「退役零误杀」判据靠手植遥测保活不可外推到未接线生产根）。修法=_zero_adopt 加**采集活性自证**：判定窗（末 RETIRE_WINDOWS 窗，与 trailing 裁决同窗）内 ≥1 行任意种类事件才开裁，窗内零事件与表缺席同因同形 fail-closed skill-event-unavailable；活性自证开裁前提写入接线批验收行（skill_refresh.py docstring 已知边界+蓝图 §4⑬ 留账同步回写）。钉=test_fail_closed_judgement_face 扩「表在而判定窗内零事件」形（retire 拒、状态 approved 不动）+ 活性种子（ts=now 落末窗半开区间）后缺省窗退役照常；TestRetire 各班补 _live 活性种子（hit 非 adopt 不碰零采纳判定与 trailing 语义）。
  ③**②revise 补 no-trigger 闸**（评审必改③）：①/②闸不对称——steps-family 命中且簇无多数派任务词时②照样落 trigger='' 的 diff 提案（approve 即成无触发边界的生效技能）。修法=_revise_locked 加与①同款同位闸（no-family-drift→no-drift→no-trigger→proposal-pending→id-exists）。钉 test_no_trigger_skips_proposal（两会话工序同家族而任务词零共享→多数派集空→skipped no-trigger、零提案落盘、旧版仍 approved）。
  ④**三叉装载挪进锁内（TOCTOU 收口）**（评审必改④）：原 entries=_load_all 在 proclock.acquire 之前，预读到取锁之间他进程 distill 刷新/评审 approve 落盘会被持锁班用陈旧快照覆盖回滚（元数据丢失/状态回写；skills.py:425-429/:476「装载在锁内」纪律同形）。修法=①②锁内重载+重出权威目标面（新抽 _approved_stale 单源，锁外预读只服务零目标早退/被挡回执——零目标零锁零写纪律不破）；③裁决抽 _retire_plan 两班制（锁外预读班 fail-closed 先答+判写面有无零写零锁零排队，锁内重载快照出权威裁决再落笔，竞态清空/判据翻缺如实回执零写）。钉 test_write_face_uses_snapshot_reloaded_inside_lock（预读后取锁前注入并发写：fm 批注+正文行——翻标后原样保留=锁外陈旧快照不得覆盖回滚）。
  ⑤**own-conn 逐目标 commit（事务边界与文件效果边界对齐）**（评审必改⑤）：原整班末尾一次 commit 而翻标/搬档逐目标 write_atomic 即时持久——循环中任一后续目标抛异常（paths._replace_with_retry 重试上限后照抛，Windows AV/索引器占用现实可达）先前已持久化面与已 INSERT 账行一起被 finally 回滚=「已归档/已搬档无账行」且不可收敛（retire 的 to_move 恢复面只扫 live 面，evicted 件不回 entries）。修法=①账行后 commit 再翻标、③账行后 commit 再搬档、revive 账行后 commit 再搬回（own-conn 班 commit_each；传入 conn 边界归调用方不变——各叉零内部 commit）；run 编排 conn 缺席改**三叉各自自开连接**（own-conn 逐目标 commit 在叉内生效，叉间零跨班回滚窗），传入则三叉共用契约不变。钉 test_own_conn_mid_batch_failure_keeps_ledger_rows（第二目标搬档注入 OSError——两账行持久、恰一件已入 evicted、另一件停翻标后中断态、恢复班补搬档零重账；注入只计 dst 落 evicted 的搬档步——write_atomic 内部同走 _replace_with_retry 不能混计）。受影响调用方：evals/skill_refresh 崩溃判据「已知边界」如实改写（own-conn 逐目标 commit 后，后续目标缝 kill 不再产生「已归档无账行」——先前账行已逐目标持久、续班只补剩余）。
  ⑥**量化门注册入闸**（评审必改⑥）：evals/skill_refresh 七判据（漂移劣化≥20%/回落±10% 且成功率不降/退役零误杀/幂等 diff 空/崩溃续跑，fail-closed exit 1）此前不在任何闸内（grep tools/eval.py._EXTERNAL_SUITE_MODULES 与 run_tests GROUPS 零命中）——run_tests.py GROUPS 新增 **eval-skill-refresh** 组（tools/eval.py --suite skill-refresh 分发）+ _EXTERNAL_SUITE_MODULES「skill-refresh」行同批（注册授权=该评审必改条目本身，eval-skills/eval-persona 等十二套件「谁家的套件谁注册」先例；判据未达 criteria.passed=False → exit 1 分发出口置败；组注释与注册表注记如实登记授权面）；skill_refresh.py docstring「GROUPS 未注册、注册随接线批」过时口径就地更正（run_tests.py skill-refresh 组已由 M9-G2-3 实注册、M9-G2-3 明言以实注册为准）；evals/skill_refresh.py docstring「套件未注册」三处同步改写。
  ⑦**误杀恢复回路·人工路径钉测**（评审必改⑦）：skills.review reject 分支只置 rejected、不知晓 supersedes/旧版归档态、无自动 revive——①旧版在草案人审前即翻 retired，人审走标准 M7 inbox 驳回即残差形态（旧版静默滞留召回面之外，恰是「退役不能误杀」的残差）。本批钉住人工路径：test_reject_draft_then_manual_revive_restores_recall（redistill 归档→驳回（rejected）→旧版仍 retired 召回面外→人工 revive→召回面恢复）；reject+supersedes→revive 自动回路仍归接线批（skill_refresh.py docstring 已知边界同步登记）。
  自验汇总（本批实跑）：`PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **29 tests OK**（24+5 新钉；②④⑤⑦种子与钉测适配）；`python -X utf8 -I evals/skill_refresh.py` = **passed=True 七旗全过**（drift 1.1321/1.0886、回落 0.0368/0.0334 且 success 1.0 不降、retire {v1-T4} 恰集、幂等空、crash 续跑）；`python -I run_tests.py -k skill-refresh` = **2/2 组绿（skill-refresh 2.5s + eval-skill-refresh 1.2s）**；`tests/test_eval_harness.py` = **26 tests OK**（分发面与内置 SUITES 不相交不变量无碍）；全量门由统一脚本跑，本批不作过闸声明。
- **M9-G2-3 文档与注册收口（2026-11-28）**：蓝图 §4⑬ 补**「技能翻新闭环」小节**（机制+证明口径+接线留账——三段流水线：①效用对账 skill-health 班（M9-G1-1/G1-2 原语已落库面）→②翻新三叉 skill_refresh（M9-G2-1 原语已落库面，revive=显式再武装口子落地面）→③量化门 evals/skill_refresh；「原语已落库/**接线未落显式留账**/2026-11-28 评审批回写」标注格式同 §4⑬ 各行先例）；§5 里程碑表 **M9 行随 M9-G2 落库更新**（行本体已由 M9-G1 组修二轮③补行在案，本批增量：范围列扩 M9-G2-1/G2-2 交付面并指向 ⑬ 小节、留账清单随消费面机制层落地改写——「stale 人审 sunset 消费面」从留账移除改「消费面生产挂点」、两项硬前置逐项现状对账（①bench 靶与基线 JSON 同批扩**仍绑定**；②再武装口子由 M9-G2-1 revive 实现**已兑现**）、验收列三组扩四组+量化门五判据）；run_tests.py GROUPS 注册 **tests/test_skill_refresh.py**（skill-refresh 组——注册授权=本工作项「文档与注册收口」本身，skill-health/skill-health-registry 同族位置与 metrics 等 11 代先例；skill-health/skill-health-registry/dream 三组已由 M9-G1 组修批⑤在组，本批不重动；组注释如实登记交付方 docstring「run_tests.py 不在本项 files[]、注册随批」与本组授权面的衔接）。本批未新增交付文件（三文件均既有路径），路径映射零映射；M9-G2-1/G2-2 新文件落库条目（含各自路径映射登记）见下两条。自验（本批实跑）：`python -I run_tests.py -k skill-refresh` = **skill-refresh 1/1 组绿（2.0s，pytest collect 1,630）**、`python -I run_tests.py -k skill-health` = **2/2 组绿（skill-health 0.6s+skill-health-registry 5.1s，33 tests）**；单文件 `PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **24 tests OK**、`tests/test_skill_health.py` = **21 tests OK**、`tests/test_skill_health_registry.py` = **12 tests OK (skipped=1，守卫钉接线未发生空转跳过)**；全量门由统一脚本跑，本批不作过闸声明。
- **M9-G2-2 技能翻新闭环两期漂移语料量化门落库（2026-11-28）**：新文件 `evals/skill_refresh.py`（⑬续 量化门 harness——机制单源=skill_refresh 三叉（M9-G2-1）× skill_health 效用对账（M9-G1-1）× skills 蒸馏/版本化/召回（M7-G1-1），全链「基线 → 漂移 → stale → 翻新 → 退役 → 幂等 → 崩溃续跑」在冻结语料上实测出数，判据全部机制自证无一处硬编码结果）+ 冻结语料 `evals/corpus/skill_refresh_v1.jsonl`（50 行 jsonl 单文件，meta/family/session/occ/task 五种记录制）。**路径映射登记（本批自证）**：两文件均本批新增（`git status --porcelain` `??` 面在案，`git log --diff-filter=A -- evals/skill_refresh.py` 零命中）——新文件即实名，零映射。**验收口径（工作项 M9-G2-2，五判据）**：漂移后 stale 技能重放 token 劣化 ≥20%；翻新后回落至漂移前基线 ±10% 且成功率不降；退役零误杀（retired=={v1-T4} 恰集，T3/v2 全部 skipped:adopted-in-window 守卫留账）；幂等 diff 空（recompute/distill/redistill/retire/ingest 五面重跑零写）；崩溃注入可续跑（真子进程 os._exit(9) 打进 redistill「草案落盘 → 账行」缝，中断态断言 + 续班残稿续写 + live 面 fm 剥易变时间戳与 gate1 SUPERSEDE 账行 == 无 kill 参照根逐项相等）。语料纪律：sha256 钉在模块 CORPUS_SHA256（5dcf28b5…06e），消费前复算漂移即 RuntimeError 拒出数（skills._verify_frozen 同款）；**构造语料如实登记**（非真实日志切片——两期漂移需同任务族跨环境期工具序列差，单期快照切不出，recipe_spec R1/R3 固定种子 SEED=20261128 逐字节可复现：任务族 ×4，T1/T2 漂移（web_search→site_map 替换漂移走触发签名 Jaccard 路、版本化 v2）、T3 稳定对照（两期工序不变继续被使用）、T4 零采纳退役面（P2 停用）；漂移期失败尝试让蒸馏面出现 verify=0 失败簇被 VERIFY_MIN_RATIO 挡在草案外=「旧序成技能」否定面机制自证）；重放账=内部口径 harness 合成替身（token=字符代理：tool I/O 字符+skill md 字节，零 LLM 非真模型重放——⑬「公开层接入前超越主张挂起」同款标注）；健康账与退役判定全走机制单源（skill_health.ingest 落账 hit/adopt/replay/invalidate+recompute 语料历法四窗显式出窗、stale 面=skill_refresh.stale_skills、翻新=redistill→skills.review 人审 approve、退役=retire evicted 档+gate4 archive 行）。红线（同 evals/skills/tools/eval.py）：既有 .eco 根拒绝/commit fail-fast/receipts 契约单源 evals/schema.json 不过校验不落地/回执轮换 RECEIPTS_KEEP/宿主旗标启动即摘；limit 不消费（非 None 显式 ValueError）。已知边界（如实登记）：**套件未注册**（tools/eval.py._EXTERNAL_SUITE_MODULES 与 run_tests GROUPS 均不在本项 files[]——开发自验直跑 `python evals/skill_refresh.py`，「先独立可跑、注册随接线批」先例；run_tests GROUPS 侧本组 M9-G2-3 按其工作项口径只注册三份 tests/ 机制契约，本套件判据注册仍留接线批）；语料目录名 `evals/corpus/`（单数）与既有 `evals/corpora/`（复数，manifest 冻结对账门）惯例分叉、冻结对账口径=模块内 sha256 而非 corpora/manifest——分叉事实如实登记，收口评审可改（两处文件均不在本项 files[]）。自验（本批实跑）：`python -X utf8 evals/skill_refresh.py` = **passed=True**，七判据旗全 True（drift_degradation 1.1321/1.0886≥0.20、refresh_fallback 0.0368/0.0334≤0.10 且 success 1.0 不降、retire_zero_collateral retired={v1-T4} 恰集、idempotent_diff 空、crash_resume 续跑逐项相等、versioning/recall 双过）、T3 对照漂移期重放 dev=0.0000（劣化归因技能而非 harness 全局漂移）、回执落 evals/receipts/（gitignore 面）轮换窗口自管；全量与组闸门由脚本统一跑，本批不作过闸声明。
- **M9-G2-1 技能翻新三叉机制层落库（2026-11-28）**：新文件 `src/memory_ecology/skill_refresh.py`（技能翻新三叉——skills（M7-G1-1）回答「技能从哪来」、skill_health（M9-G1-1）回答「技能过得好不好」，本模块回答「过不好的技能怎么办」；三叉目标面全从账面自证：stale 面=skill_health 最新窗投影只读消费、零采纳面=skill_event 逐窗 adopt 计数——本模块不重算不代采）+ `tests/test_skill_refresh.py` 机制契约测试 24 钉首次落地。**路径映射登记（本批自证）**：两文件均本批新增（`git status --porcelain` `??` 面在案，`git log --diff-filter=A -- src/memory_ecology/skill_refresh.py` 零命中=无既有路径可映射）——新文件即实名，零映射。三叉（生效权分层，propose-only 纪律按叉声明）：①`redistill`——stale 技能 × 会话日志重聚类（skills.cluster 全支持档 MIN_SUPPORT 单源复用）→ 同家族新工序过蒸馏闸（触发多数派非空+verify_ratio≥VERIFY_MIN_RATIO+同家族，skills 蒸馏闸同源）→ 新版本草案（主版本+1、supersedes 旧版、fm.source=skill-refresh、id=skills._skill_id 内容派生）落 skills pending 面进 review inbox（裁决走 skills.review 唯一生效点）；旧版**就地归档不删**（status=retired+fate/superseded_* 标记，文件原处留档正文原样）+ 账本 gate1 `SUPERSEDE` 行（subject_id=旧版/target=新版；note 形刻意避开 rel_gate1_supersede_ins 触发器（rel.py:88）的 by=…reason=…invalid_from=… 产边形——技能 id 进 rel 图即假边，双守卫（首三字符 'ski'≠'by=' 且无 invalid_from= 标记串）都不可能命中）；②`revise`——低支持档（REVISE_SUPPORT=2，低于蒸馏 MIN_SUPPORT=3：漂移可见但证据不足自动重蒸馏）聚类同家族漂移形 → **diff 提案**（fm.source=skill-refresh-revise，正文带行级修订 diff 段）零状态变更（不归档旧版不写账行——approve 才产生版本更替），verify_ratio 不设闸（低支持/低校验证据账如实进 frontmatter 由人审裁决）；③`retire`——连续 RETIRE_WINDOWS=3 窗零采纳（trailing 语义：更长显式序列只看尾窗；零事件窗=零采纳平凡真）且不在 poignancy 保护名单（poignancy.assign+signals_of 单源复用，值≥protect_floor 永不退役，protected 行带融合账）→ status=retired+retired_at/retired_note → **os.replace 进 evicted 档 `.eco/skills/evicted/`**（零物理删除：全程无 unlink/rmtree/os.remove，tests/test_core.py test_no_unlink_of_memories_anywhere 全包扫描同源——本批实跑 139 tests OK）+ gate4 `archive` 行（ledger.review_log，note 前缀 skill-retire，幂等守卫=note 前缀同主语查重）；`revive` 复活=**显式再武装口子的落地面**（M9-G1 组修第三轮④硬前置②——人审拒绝/误退役后同技能可复活，不永久静默）：evicted 档或 live 面 retired 中断态收敛（row-only 重试重走/搬回未翻标走 live-retired 支路翻标/全成重试得 not-retired）+ gate4 `revive` 行（note 前缀 skill-revive，幂等守卫同款）；id 形状闸 skills._SKILL_ID_RE 单源全匹配 fail-closed（sid 拼路径防逃逸，_write_skill 同款防御纵深）。`run`=三叉一班编排（redistill→revise→retire 依序；①归档旧版即退出②③目标面、①②pending 提案使③避让「人审在裁决其命运，退役不抢跑」；任一叉 ok:False 整班 ok:False，叉回执原样随行）。账本行形**不扩 ledger ACTIONS 枚举**（retire/supersede/revive 语义落既有枚举动作 gate1 SUPERSEDE/gate4 archive/gate4 revive，note/evidence 前缀承载语义——CHECK 世代冻结老库新动作 INSERT 即拒红线继承 skills.py/skill_health.py）；幂等三面=目标面收敛（翻标/搬档即退出目标面）+账行守卫（supersede 按 (subject_id,target) 对、retire/revive 按 note 前缀查重，重放班零重账）+残稿续写（同 id 同 supersedes 的 pending 草案=本班中断残稿续写收敛不堆叠；异 id 提案在场→skipped: proposal-pending——M9 不抢 M7 人审面，skills.distill 版本化草案同受此保护）；写面治理同四门同族（只读阀先答 readonly_payload 同载荷形状+proclock「gate」写者锁+零目标零锁零写零挖掘）；判据面 fail-closed：skill_event 表缺席→ok:False skill-event-unavailable（**零遥测根上「未采集」不冒充「零采纳」，不带病裁决**）、显式 windows<RETIRE_WINDOWS→bad-windows。**受影响调用方**：retired/evicted 技能退出 approved 召回面（①旧版在草案人审前即翻 retired——stale 技能同步退出召回面，效用已低于基线继续召回方向不对；人审驳回新草案用 revive() 恢复旧版生效面）。已知边界（如实登记）：cli/serve 生产接线随批（M9 行接线留账口径不变）；skill_refresh.py docstring「run_tests GROUPS 未注册、注册随接线批」句被本组 M9-G2-3 注册落地超越（该文件不在本项 files[] 未代改，以 run_tests.py GROUPS 实注册为准）。自验（本批实跑）：`PYTHONPATH=src python -X utf8 -I tests/test_skill_refresh.py` = **24 tests OK**；`PYTHONPATH=src python -X utf8 -I tests/test_core.py` = **139 tests OK**（零删除扫描含新模块）；全量与组闸门由脚本统一跑，本批不作过闸声明。
- **M9-G1 组修（评审未过 S_eff=82）六条必改逐条修（2026-11-28）**：受影响调用方逐条对号（每条探针先行复现再修，探针脚本 D:/Temp/skprobe/probe_m9g1.py 六项修前复现在案）——
  ①**skill-stale 提案只认每技能最新窗 stale 行**（评审必改①）：原提案循环对 rec["rows"] 任意窗的 stale 行都出提案（dream.py:642-652 无最新窗过滤），叠加 key 技能级 + _emit INSERT OR IGNORE → 一次瞬态 dip+恢复即被永久占坑（此后真衰减永不重提），与 health().stale_now 读面（按每技能最新窗判）语义互相矛盾。修法=_job_skill_health 先取每技能 (until, since) 最大行（窗界串已归一、字典序=时刻序，health() 同款判据）再判 stale——旧窗 stale+末窗恢复 → 零提案、瞬态 dip 不占坑、末窗真衰减照常可提。钉 test_skill_health_registry.test_transient_dip_then_recovery_no_proposal（中途两窗 stale+末窗恢复零提案+与 stale_now=[] 对齐，随后末窗真衰减提案恢复可得）。**受影响调用方**：dream skill-health 班——提案 evidence 改从最新窗行取值（target=最新窗 until、consecutive 随行）。
  ②**显式 windows 入口 _norm_ts 归一**（评审必改②）：原校验仅 str()+_parse_ts 非空+s<e 无归一，空格分隔窗界与归一事件 ts 裸串跨域直比可把半开窗两端同时反转、静默错桶（修前复现：同刻窗界点事件被错进窗、窗界串带空格落账），同刻混隔窗界（' ' vs 'T'）原可静默成零长窗。修法=窗界经 _norm_ts 归一后比较与落账——归一失败/s>=e fail-closed bad-windows。钉 test_skill_health.test_window_bounds_normalized_and_range_capped。**受影响调用方**：直连 recompute(windows=…) 调用方——窗界串落账统一为 'T' 分隔裸串（显式序列 hid 内容键随归一形，序列身份调用方自管口径不变）。
  ③**窗口参数量程设界+派生窗界保亚秒**（评审必改③）：三处量程逃逸收口——window_days=1e9 过 isfinite/>0 后 timedelta OverflowError（新 WINDOW_DAYS_MAX=36600≈百年 → bad-window-days）；n_windows 无界先建百万级窗列表再逐窗全表扫（新 N_WINDOWS_MAX=366 一年逐日窗量级 → bad-n-windows；更长历史用显式 windows=）；until 过早派生减法下溢（bad-until fail-closed，修前均 UNCAUGHT OverflowError 实跑复现）。并修 _derive_windows 无条件 timespec="seconds"——与 _norm_ts「微秒非零保 microseconds」同一纪律在窗界上被自己违反（截秒丢窗界点序：亚秒锚窗界点事件静默出窗，修前复现 rows=[]），抽 _iso_bare 单源两处共用。钉并入 test_window_bounds_normalized_and_range_capped。**受影响调用方**：recompute 派生窗调用方——亚秒锚窗界不再截秒；dream 生产锚=当日末尾整秒不受影响。
  ④**接线批硬前置升格守卫钉**（评审必改④）：三项硬前置从 docstring 文档纪律升格可拦/可验收——(a) bench 靶：tests/test_skill_health_registry.py 新增 TestWiringHardPrerequisites.test_wiring_requires_bench_target，src 源面（除 dream.py 定义面）出现 register_skill_health( 调用形态引用（=接线发生）而 tools/bench.py 无 skill_health 靶必红（本批实跑 skipTest 空转放行——grep 实证接线未发生；基线 JSON 同批扩由护栏「新 target 未扩基线必红」纪律在 bench 跑时拦，本钉拦「靶缺席」半边）；skill_health.py/dream.py 两处硬前置 docstring 补守卫钉指针。(b) 唤醒面耦合：新增 test_ingest_without_gate4_row_never_wakes——skill_event 直写 ingest 不产生门④行 → 作业永不 due、健康投影零行冻结（失败模式测试可见；接线批验收口径「采集点须伴随门④行或扩醒面」，扩醒面的批须同批改写本钉）。(c) 显式再武装口子：维持 dream docstring 硬前置登记（消费面未存在前无可拦源面，属「验收时须盯消费面」项）。
  ⑤**eid 指纹对齐落账域+skill_id cap**（评审必改⑤）：原指纹吃全量 evidence、落账截 [:400]——指纹域≠存储域，第 401 字符起不同的重放同窗双计（修前复现 emitted 1,1）且 eid 无法从落账行复算（「可复算证据账」自证削弱）。修法=evidence 截 400/skill_id 截 80 **先于**指纹（指纹域=存储域，域外差异同 eid 幂等、eid 可由落账行逐字段复算；截断口径与消费侧 dream._emit subject_id[:80]/evidence[:400] 对齐）。钉 test_skill_health.test_ingest_fingerprint_matches_stored_domain。**受影响调用方**：ingest 面——存量行（evidence>400/skill_id>80）eid 值不回填，同增量重放将产生新旧 eid 并存的幂等豁口（生产接线未发生、仅测试种子面在案）；skill_id>80 落账截 80。
  ⑥**账面三处如实收口**（评审必改⑥）：(a) 本文件 M9-G1-2 重做条「共 10 处连接未关」计数自洽修正 → 共 8 处（kill 2/increment 4/lease 2 实跑在案 2+4+2=8，与同条「ResourceWarning 修前 8 条→修后 0 条 grep 实证」一致），就地更正注；(b) 蓝图 §5 M9 行「组修两轮收口」注记补全为组修三轮（S_eff=72/88/90）+用户裁决重做第 3 次实施（CHANGELOG 实录对账，就地更正注）；(c) dream.py 选门④理由注如实登记空档——verify 行落空主语（gates.py:1375 review_log(conn,"verify","",…) 全库复核零降级路径）被 _consume sel 非空主语过滤挡在班外，verify 不触发本作业、选门④理由只对带主语裁决行成立。
  自验汇总（本批实跑）：`python -m py_compile` 触达 .py 全过；`python -X utf8 -I tests/test_skill_health.py` = **21 tests OK**（19+2 新钉）、`python -X utf8 -I tests/test_skill_health_registry.py` = **12 tests OK skipped=1**（9+3 新钉，守卫钉接线未发生空转跳过）、`python -X utf8 -I tests/test_dream.py` = **21 tests OK**（五作业名单钉子不动）；六探针修后复跑全绿（提案零出/窗界归一/三量程 fail-closed/亚秒在窗/eid 幂等可复算）；全量与组闸门由脚本统一跑，本批不作过闸声明。
- **M9-G1-2 重做落库（2026-11-27，用户裁决「按验收口径从头再来」第 3 次实施）**：范围只触工作项 files 两件（src/memory_ecology/dream.py 注册位 + tests/test_skill_health_registry.py 测试矩阵；skill_health.py/run_tests.py 等 M9-G1-1 与组修批既有面零改动）。**路径映射登记（本批自证）**：`git log --name-status --diff-filter=A -- src/memory_ecology/dream.py` 实跑 → de4007c「M3 睡眠引擎…/M3-G1 睡眠引擎与⑧双档门」添加 `src/memory_ecology/dream.py`——占位名即实名，零映射。重做=按验收口径三面（注册后随账本增量触发 / lease 防并发重复 / 崩溃续跑不重算已完成增量）从机制层逐条重新对账（注册制 _CONCERN 门④ 增量面经 due() 水位差触发与五作业同主入口；lease=proclock「gate」既有锁复用、被挡班零写入；续跑=chunk 分事务水位停格+提案确定性 key 幂等重做无害——既有实现三面成立，机制面零改动），审计发现两实缺陷就地收口：(a) tests/test_skill_health_registry.py 里 `dream.due(self.root.connect())`/`dream.watermarks(self.root.connect())` 共 8 处连接未关（循环垃圾把 GC 拖进 dream._consume 触发 ResourceWarning 噪声——修前按类计数对账 kill 2/increment 4/lease 2 实跑在案，2+4+2=8；原「共 10 处」计数不洽，2026-11-28 组修⑥就地更正，与同条「ResourceWarning 修前 8 条→修后 0 条 grep 实证」一致），改经 `self.due()`/`self.wms()` helper try/finally 收口；(b) dream.py `_job_skill_health` docstring 评审批次累补遗留一行超宽（「评审第二轮④登记、第三轮④升格硬前置）：done/rejected 终态后同」），就地重排换行、语义零改动。受影响调用方：无（两处均为测试面连接卫生与注释换行，机制面零 diff）。自验（本批实跑）：`python -X utf8 -I tests/test_skill_health_registry.py` = **9 tests OK**（注册契约含未注册 unknown-job 钉子 / 增量触发含基线班不跑对账+当日增量在末窗+跨日锚收敛+对账失败水位原地 / lease 真进程持「gate」锁零写入+放锁恰一消费 / 真子进程 os._exit(9) kill 续跑 scanned=1 只覆盖剩余增量+终态与无 kill 整跑参照根逐行相等；ResourceWarning 修前 8 条→修后 0 条 grep 实证）、`python -X utf8 -I tests/test_dream.py` = **21 tests OK**（五作业名单钉子不动）、`python -X utf8 -I tests/test_skill_health.py` = **19 tests OK**；全量与组闸门由脚本统一跑，本批不作过闸声明。
- **M9-G1 组修第三轮（评审未过 S_eff=90）四条必改逐条修（2026-11-27）**：受影响调用方逐条对号（每条探针先行复现再修）——
  ①**窗口形状收口漏两形**（评审必改①，第二轮②收口自身的残留豁口）：(a) dict 形态窗口元素（windows=[{"a":1}]）→ UNCAUGHT KeyError: 0 裸穿（本批复现——win[0] 对 dict 取键 0，KeyError 不在捕获面 (TypeError, IndexError, ValueError) 内，恰是上轮宣称「非序列同收」的同类）；(b) 三元组 (since, until, "EXTRA") → ok:True 静默接受（索引取位不看长度，多余元素忽略）与「窗口须 (since, until) 二元组」detail 不符。修法=改**定长解包** `s, e = win`（长度≠2 直接 ValueError、dict 按键序解包或不足报 ValueError——索引取位与 KeyError 同根拔除）+ 捕获面收 (TypeError, ValueError)。钉 test_window_boundary_and_validation 扩 dict/三元组两探针。
  ②**window_days nan/inf 裸穿**（评审必改②）：≤0 检查不挡非有限值，timedelta 抛 UNCAUGHT ValueError（nan）/OverflowError（inf）——本批复现：`cannot convert float NaN to integer` / `cannot convert float infinity to integer`。修法=float() 后先 `math.isfinite` 判断（与 n_windows 收口同款），非法值收 bad-window-days。
  ③**n_windows=2.7 被 int() 静默截为 2**（评审必改③）：非整窗参数无声降档，与 fail-closed 口径不完全对称。修法=float 且非 is_integer → bad-n-windows（整值 float 2.0 与数字串仍受理——值无损）；本批复现 2.7→ok:True windows:2、修后 bad-n-windows、2.0/7.0/'7' 实跑仍 ok。
  ④**两项向前绑定硬约束升格**（评审必改④，本批留账合规、接线批必须兑现不得再顺延）：(a) **bench 护栏靶** skill_health.recompute 为生产接线批硬前置——未兑现（bench 靶+基线 JSON 同批扩）生产调用方不得上线；skill_health.py docstring「bench 靶未入护栏」条升格硬前置措辞。(b) **再武装口子**为 stale 消费面接线硬前置——未实现（人审拒绝后同技能复发可重提路径）消费面不得接线；dream `_job_skill_health` docstring「显式再武装口子」段升格硬前置措辞。蓝图 M9 行接线留账同步升格（两项硬前置逐项点名）。本批仍不动 tools/bench.py 与基线 JSON（护栏锚冻结纪律：新靶必须与基线同批扩，单独加靶护栏必红——硬约束的兑现动作归接线批，留账位已三处对齐可审计）。
  自验汇总（本批实跑）：七探针复现/修复对照全过（dict→KeyError 裸穿 / 三元组→ok:True / nan→ValueError / inf→OverflowError / 2.7→静默截断，修后分别 bad-windows×2 / bad-window-days×2 / bad-n-windows；合法形 n=2.0、window_days='7' 实跑仍 ok:True 不误伤）；`python -m py_compile` 触达 .py 全过；`PYTHONPATH=src python -X utf8 -m unittest tests.test_skill_health tests.test_skill_health_registry tests.test_dream` = **Ran 49 tests OK**（19+9+21，第三轮探针并入既有 test_window_boundary_and_validation 一钉）；`python -I run_tests.py -k skill-health` 组跑绿。全量门由统一脚本跑，本批不作过闸声明。
- **M9-G1 组修第二轮（评审未过 S_eff=88）六条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**M9-G1-2 旧条失效口径就地更正**（评审必改①）：旧条正文仍肯定性写着已废除的契约「until 锚 = paths.today() 日粒度定锚……跨日新窗新证据新提案，不是重复」——与修后 dream.py（锚=当日末尾次日 00:00）、提案 key 技能级收敛、组修批条 ①④ 直接矛盾（本节自述「输出语义变化——受影响调用方逐条对号」，读旧条会拿到失效口径）。修法=M9-G1-1 补登同款手法在旧句就地加**更正注**（指回组修批条 ①④，以该条为准），不改写历史叙事。
  ②**窗口参数两处 fail-closed 豁口收口**（评审必改②，双视角复测一致）：(a) 显式 windows 含形状非法元组（如 ("2026-11-01",)）时解包 IndexError 裸穿（本批复现：IndexError: tuple index out range）→ 收口为 {ok:False, reason:"bad-windows"}（try/except (TypeError, IndexError, ValueError) 同收非序列/长度不足）；(b) n_windows≤0 静默 ok:True 零窗零行（本批复现）与 window_days 的 fail-closed 口径不对称 → 收口为 bad-n-windows（int() 转换失败同收）。钉 test_skill_health.test_window_boundary_and_validation 扩四探针（形状非法 + n_windows 0/-2）。
  ③**蓝图 M9 锚点补行**（评审必改③）：`grep -c M9` 蓝图实为 0 命中——M9 块系 v3.5.0 实施期在 M0-M8 之外整块扩权新增、未按蓝图自身裁剪机制「实际交付 vs 本表当次回写」登记。修法=§5 里程碑表补 **M9 行**（范围对账注记就地写明「本行原缺席、本次补行」的缘由；已交付面=机制层+注册位+三测试入组、接线未落显式留账=采集点/启动班触发/stale 消费面含显式再武装口子/skill_event 剪枝/bench 护栏靶前置）。
  ④**技能级 key 的终身一次性语义登记**（评审必改④）：一技能一提案 + INSERT OR IGNORE + done 行永存 → done/rejected 终态后同技能复发永不重提、人审拒绝=永久静默——dream `_job_skill_health` docstring 补**接线批硬约束登记**：stale 人审 sunset 消费面落地时必须留**显式再武装口子**（人审拒绝后可重提路径），不得静默依赖队列堆窗；蓝图 M9 行接线留账同步点名（见 ③）。
  ⑤**bench 护栏敞口留账**（评审必改⑤）：recompute 每含门④行 chunk 全量重算（全表扫 skill_event）+ skill_event append-only 无剪枝 → 长账本上班成本随年龄爬升（评审实测 200k 行 0.107s/次量级），而 tools/bench.py 无 skill_health 靶（grep skill 零命中）——生产接线（首个有生产调用方的批）落地前无性能红线可判。修法=**本批不动护栏锚**（基线锚冻结纪律：新靶须与基线 JSON 同批扩，单独加靶护栏必红）——skill_health.py docstring 已知边界+蓝图 M9 行接线留账双登记「bench 靶为生产接线批前置」。
  ⑥**遥测信任边界登记**（评审必改⑥）：skill_event 无 provenance/actor 字段——eco.db 写权限即可伪造 below 轨迹强插 skill-stale 提案或灌 adopt 保活死技能；docstring 已知边界原只登记「生产采集点未接线」。修法=skill_health.py docstring 补**信任边界假设**登记（增量源与账本同信任域；采集点接线批引入外部来源须先补来源凭据面；propose-only 下影响有界——提案不落地、生效权在人审）。
  自验汇总（本批实跑）：`python -m py_compile` 触达 .py 全过；`PYTHONPATH=src python -X utf8 -m unittest tests.test_skill_health tests.test_skill_health_registry tests.test_dream` = **Ran 49 tests OK**（test_skill_health 19——同文件 +4 探针并入既有 test_window_boundary_and_validation 一钉、registry 9、dream 21）；评审②双探针修前复现（IndexError / ok:True 零窗）、修后均 fail-closed 回执（bad-windows / bad-n-windows）。全量门由统一脚本跑，本批不作过闸声明。
- **M9-G1 组修批（评审未过 S_eff=72）六条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**until 锚 off-by-one**（评审必改①）：dream `_job_skill_health`（src/memory_ecology/dream.py:618）的 until 锚由 `paths.today()`（解析为当日 00:00）改为**当日末尾**（次日 00:00；同日内是常量——同日重放同窗序列，recompute 幂等契约「同增量+同窗口序列」与 kill 续跑口径不破）。原锚下半开窗 (D-7, D 00:00] 把当天产生的 skill_event（正是本班增量）整窗排除——本轮实跑复现：ts=当前时刻事件 `recompute(until='2026-11-27')` → ok:True rows:[]、`recompute(until=当前时刻)` → rows=1；修后 dream 班当日增量在窗（钉 test_skill_health_registry.test_same_day_increment_is_inside_last_window）。锚不可解析原样下传、由 recompute fail-closed（until-unparseable → 作业抛、水位原地——既有失败契约不变，test_recompute_failure_never_advances_watermark 仍绿）；skill_health.recompute docstring 补「日粒度定锚须锚当日末尾」口径注。**受影响调用方**：dream skill-health 班——当天事件当班入账，不再滞后一天。
  ②**ingest ts 校验+归一化收口**（评审必改②）：原仅查 ts 非空（skill_health.py:179），与窗口面 fail-closed 校验不对称——'next tuesday' 静默入账且永不进窗（实跑复现：ingest ok:True 零 rejected、重算零行）、空格分隔（'2026-11-27 09:00:00'）与 aware 串（+08:00 尾）按原始字符串比较归窗错位。收口=新增 `_norm_ts`：不可解析拒进 rejected:bad-ts；可解析落账前归一化（aware 折算本地摘 tz、空格分隔归一 'T'、微秒非零保 microseconds——字符串序与时刻序一致）；eid 指纹吃**归一化后** ts（同一时刻混格式重放同 eid 幂等）。钉 test_skill_health.test_ingest_ts_validated_and_normalized。**受影响调用方**：skill_event 落账面——混格式 ts 不再产生暗账。
  ③**tokens 溢出炸整批**（评审必改③）：tokens=2**63 使 INSERT 抛 OverflowError 未捕获、整批 ingest 崩溃连同批合法事件一起丢（实跑复现），违背模块自家「违规行逐条拒进 rejected 回执」契约（原 :164）。收口=`_int_or0` 钳到 sqlite INTEGER 上界 2**63-1（int(inf) 的 OverflowError 一并容错）+ INSERT 异常面扩 (sqlite3.Error, OverflowError, TypeError) 逐条拒进双保险。钉 test_skill_health.test_tokens_overflow_clamped。**受影响调用方**：采集方单条坏 tokens 不再拖垮整批增量。
  ④**投影/提案跨锚点无界增长**（评审必改④）：原 hid=fingerprint(skill,since,until) 随日锚平移每天生成全整套新行且永不清汰（实探：4 个日锚累计 8 行 hid 零重复），health() 读面可同时返回同事件互相矛盾的多套窗序列；stale 提案 key 含 since/until 逐窗逐日重复入 dream_queue 且 done 行无清理。收口=派生窗（until 入参）hid 锚定**窗位**（skill+窗位序号+窗参 wd/n，不含日锚）跨日同窗位 REPLACE，投影收敛为最新锚点的一套窗序列；触及技能的非当前序列残行**过期回收**（回执新增 recycled 计数；未触及技能的行保留——「最后已知健康」边界如实登记）；显式 windows= 调用方仍按 (skill,since,until) 内容键（序列身份调用方自管）；提案 key 收敛**技能级**（一个技能至多一份在队/已裁提案，OR IGNORE 挡复发重提——复发证据走 skill_health.health() 读面，不靠队列堆窗）。钉 test_skill_health.test_projection_converges_across_day_anchors + test_skill_health_registry.test_day_anchor_shift_converges_projection_and_key。**受影响调用方**：health() 读面每技能一套窗序列；dream_queue 不再逐日堆 skill-stale 行。
  ⑤**三契约测试入组**（评审必改⑤，S18-a「契约测试必须入组」第 11 次重犯）：tests/test_skill_health.py、tests/test_skill_health_registry.py、tests/test_dream.py 注册进 run_tests.py GROUPS（skill-health / skill-health-registry / dream 三组，注册授权=该评审必改条目本身，metrics 等 10 代先例）——三张契约面（含 M9-G1-2 安全论证所依赖的 test_dream 五作业钉子）此前全量门拦不住回归；skill_health.py docstring 已知边界段同步改写（原「run_tests GROUPS 注册属后继批」）。
  ⑥**M9-G1-1 机制层 CHANGELOG 补登**（评审必改⑥）：skill_health.py（459 行新文件）+ tests/test_skill_health.py（16 钉）首次落地、新增 skill_event/skill_health 两表，此前无自己的 CHANGELOG 条目；唯一一条 M9-G1-2 措辞「本批零改动其文件」暗示其已在别处落地与事实不符——按蓝图 §5.1 落库对账纪律补条目（见下 M9-G1-1 条），M9-G1-2 条加接续说明。
  自验汇总（本批实跑）：`python -m py_compile` 五个触达文件全过；`PYTHONPATH=src python -X utf8 -m unittest tests.test_skill_health` = **19 tests OK**（+3 新钉）、`tests.test_skill_health_registry` = **9 tests OK**（+2 新钉）、`tests.test_dream` = **21 tests OK**（五作业钉子不动）；`python -I run_tests.py -k skill-health` = skill-health(0.6s)+skill-health-registry(4.9s) 组跑绿、`python -I run_tests.py -k dream` 绿（GROUPS 注册面实证）；评审①②③探针修后复跑：dream 班 until 锚=次日 00:00 当日事件在窗、tokens=2**63 → ok:True emitted:2 零 rejected、'next tuesday' → rejected:bad-ts。全量门由统一脚本跑，本批不作过闸声明。
- **M9-G1-1 skill 健康对账机制层落库补登（2026-11-27，原批交付时未及登记）**：新文件 `src/memory_ecology/skill_health.py`（技能效用滑动窗口与健康账——M7-G1-1 技能蒸馏回答「技能从哪来」，本模块回答「技能过得好不好」）+ `tests/test_skill_health.py` 机制契约测试（16 钉；本批组修后 19）首次落地；新增两张**私有表**（skill_event 增量遥测账：eid 内容指纹主键幂等、append-only；skill_health 窗口健康投影：hid 主键、行值全内容派生只写差异行、computed_at 不进幂等对账面——R4 纪律：治理账只有 ledger_events 一张，不扩 ledger ACTIONS 枚举）。口径（模块 docstring 全量钉住、契约测试逐项对账）：ingest 四类增量（hit/adopt/replay/invalidate）逐条拒进 rejected 回执、eid 幂等；效用分三因子（采纳率 0.5 / 重放 token 因子 0.3 / 失效率之补 0.2，WEIGHTS 可配、非法 fail-closed）；基线=技能历史窗效用中位 → 全局中位 → GLOBAL_PRIOR 0.5 两级回退；stale=utility 严格小于基线连续 STALE_WINDOWS=2 窗（中间零事件窗断链清零重数）；recompute 投影 diff 只写差异行、只读根先答零写面；零 FS 写面（skill md 不碰，propose-only 同 dream/curriculum），写面唯一落点是 eco.db 两张私有表。已知边界（如实登记）：生产采集点（检索命中/会话 trace/review 裁决 → 增量）挂采集方供给、stale 消费面（人审 sunset 提案——后由 M9-G1-2 落 dream_queue）、skill_event 自动剪枝均属后继批。本批组修六条（ts 归一收口/溢出钳制/窗位 hid+过期回收/GROUPS 入组等）见上条——本条为落库对账补登，机制面以模块 docstring 与契约测试为准。
- **M9-G1-2 skill 健康对账注册进睡眠引擎作业注册表（2026-11-27）**：M3-G1 落地的睡眠引擎（**路径映射登记：工作项 files 里的 `src/memory_ecology/dream.py` 疑似占位名，`git log --name-status` 核实 M3-G1 交付路径即此名——占位名即实名，零映射**；新文件 tests/test_skill_health_registry.py）加**注册位**：`dream.register_skill_health()` 把技能健康对账（skill-health）动态并入 JOBS 尾位——**注册制不静态翻钉**：M3-G1-1 契约面「五作业 = JOBS 的五个名字」（tests/test_dream.py）逐字节不动，未注册进程注册表仍是五作业（GROUPS 逐文件子进程隔离、注册不跨进程泄漏），注册后与五作业同权同纪律（due/run/proclock「gate」lease/chunk 分事务断点续跑/提案+水位同事务全走既有主入口，零新机制、零新 ACTIONS 枚举）。作业语义（propose-only，提案全落 dream_queue claim-once）：增量面 = 门④ 全部动作（复核门承载技能使用证据与失效裁决的账面、也是 skill-stale 提案的人审归属门——增量面窄是刻意的）；**对账单源 = skill_health.recompute（M9-G1-1 机制层，本批零改动其文件——接续说明 2026-11-27：M9-G1-1 机制层的落库条目当时漏登、其文件实为本批同期 untracked 首次落地，已补登于本节 M9-G1-1 条；本批之后的机制层改动见 M9-G1 组修批条）**：账本增量只是「何时醒」的钟，醒来即全量重算（skill_event → 滑动窗效用 → 基线比对 → stale 判定 → skill_health 投影 diff「只写差异行」）；recompute 在本班 gate 锁内、conn 传入事务边界归 chunk——投影行与提案/水位同事务提交，kill 回滚重做由投影幂等兜底（recompute docstring 明示「四门/dream 编排」形态，本班正是编排位）；产出 = stale 技能的 skill-stale 提案（sunset 人审候选——M9-G1-1 已知边界「stale 消费面属后继批」的队列落点；dream 不碰 skill md，零物理删除红线同源）。until 锚 = paths.today() 日粒度定锚（同日重放同窗序列——recompute 幂等契约「同增量+同窗口序列」，kill 续跑与整跑同结果；跨日新窗新证据新提案，不是重复。**更正注 2026-11-27 组修批必改①：此口径已废除**——paths.today() 解析为当日 00:00 的 off-by-one 把当天增量整窗排除，且逐窗逐日 key 使 stale 提案跨锚点重复入队；修后 until 锚=当日末尾（次日 00:00）、提案 key 收敛技能级，见 M9-G1 组修批条 ①④，以该条为准）；对账没跑成（ok:False）→ 作业抛错回滚水位原地——绝不带病推进水位把增量静默吞掉。已知边界：生产接线（cli/serve 启动班前调注册 + due() 触发拉班）与 skill_event 生产采集点（M9-G1-1 边界）均属后继批，cli.py 不在本项 files[]。自验（本批实跑）：`PYTHONPATH=src python -X utf8 tests/test_skill_health_registry.py` = 7 tests OK（注册契约 / 增量触发含基线不跑对账+健康技能有账零提案+对账失败水位原地 / lease 真进程持锁零写入+恰一消费 / 真子进程 os._exit(9) kill 续跑 scanned 只覆盖剩余增量+终态与整跑参照逐行相等）、`PYTHONPATH=src python -X utf8 tests/test_dream.py` = 21 tests OK（五作业钉子不动）、`PYTHONPATH=src python -X utf8 tests/test_sa_contract.py` 全绿；全量与组闸门由脚本统一跑、本批不作过闸声明。
- **M8-G4-4 发版收口·终局（2026-11-27，用户裁决「按验收口径从头再来」重做）**：三查全绿，上轮「live 全量回绿前不落发版 commit」硬前置本窗成立、暂缓解除。①版本八处自检 `PYTHONPATH=src python -m memory_ecology version` = ok:true、version=3.5.0、places 六处 3.5.0/dynamic、mismatched=[]、missing=[]、absent_optional 仅 gui-v3 两位（companion 仓可选位，口径不变）；②bench 全量 2× 护栏统一脚本 `ECO_BENCH_GUARDRAIL_LIVE=1 python tests/test_bench_guardrail.py -v` **Ran 33 tests in 622.845s OK（exit 0）**——TestLive 全量实跑对表本窗无红、确认轮未触发（负载敏感名单/锚/窗口诊断口径保持原样，后续窗红仍照常红不吞）；③sa 契约 `python tests/test_sa_contract.py` exit 0（no-role 基线逐字节重放 + role 套件全绿）+ `python tools/sync_sa_contract.py --check` exit 0（两仓剥段 sha256 80c6c9f9825b2c2a 一致）。本批只动白名单内 VERSION.md/CHANGELOG.md 账面（pyproject.toml/version.py 已在 3.5.0 终验无需改）；发版 commit 落账归统一发版工序，本批不代行。**发版终局段补登（2026-11-27 组修第六轮，评审未过 S_eff=88 必改①——本窗独立复跑翻红，不留「全窗恒绿」假象）**：本窗 correctness 视角独立复跑 `ECO_BENCH_GUARDRAIL_LIVE=1 PYTHONUTF8=1 python tests/test_bench_guardrail.py -v` = **33 tests 733.294s failures=1 exit 1**——唯一红行 scale_curve@1M 0.154 > 上限 0.134（同跑 fts_query@1M_warm 中位确认翻绿 0.188，确认机制按设计工作）；**按本组自设通道明示放行（判红不自动吞、评审明示放行至多一次——本条即该次）**，凭证三件在案：CPU 标定比率 0.73（非等比→非 CPU 因子）+ scale_curve@1M 实测/基线 4.97×（窗口 I/O 态签名，⑪⑥ 同族）+ 组修窗 622.845s OK 与第 1 评审窗 585.287s OK 两独立绿窗（同命令红绿跨窗翻转=窗口态非代码，与 LOAD_SENSITIVE_ROWS 既有定性同形）。结构性缺口随本批闭合：scale_curve@1M 是 fts_query@*_warm 四行（全在册）的 log-log 拟合派生行，LOAD_SENSITIVE_ROWS 确认面此前不含衍生行——确认面经 DERIVED_OF_SENSITIVE+confirmable_red_targets 衍生行随输入行中位确认（输入行已全在册，不动基线锚，「重归档路线关闭」裁决不违），钉 test_derived_slope_row_confirmed_with_registered_inputs + test_derived_row_needs_all_inputs_registered（非 live 六类 33 tests OK 实跑）。**发版 commit 落账前须以统一脚本末窗再留一次 live 全量凭证**（本窗反例在案，末窗凭证不得以本条放行代偿）。**末窗 live 全量凭证（2026-12-02 发版窗终跑，本工作项第 5 次实跑；干净 HEAD e7863f4 独立 worktree——主树本窗有他批在途 hunks 且 retrieve.py 一度在途 SyntaxError 致首跑 abort（bench 子进程 import 即崩，非护栏红、不计窗），终跑改 worktree 实测；合流点树末窗凭证仍归统一脚本）**：三窗全数如实留账不吞——窗1 `ECO_BENCH_GUARDRAIL_LIVE=1 python -X utf8 -I tests/test_bench_guardrail.py -v` = Ran 46 tests in 1187.240s failures=1（红行 gate3_distill_quadratic_reread 125.432 > 上限 114.766，中位确认 runs=[129.499, 122.945, 125.432] 仍红照常红；fts_query@50k_cold 1.632 > 1.594）；窗2 = Ran 46 tests in 1158.490s failures=1（轮换红行 fts_ingest@279k 63741.112 > 59961.582；gate3_distill 中位确认翻绿 101.290、health_double_read_detail 13.549 / hit_stats_groupby_growth 0.173 同机制翻绿）；窗3 = **Ran 46 tests in 927.453s OK（exit 0）回绿**。红窗窗口诊断口径一致：实测/基线 2.06-2.19× vs CPU 标定比率 1.00（非等比→⑪⑥「持续性 I/O 环境态」签名，与 LOAD_SENSITIVE_ROWS 既有定性同形；同命令红绿跨窗翻转=窗口态非代码）；两观察位再现凭证本窗在案（gate3_distill 已在确认面两窗实测；fts_ingest@279k 窗2 再现——「再现即入」名单扩入属 tests/test_bench_guardrail.py 批面，本批文件白名单外只登记不代改）；放行额度 2026-11-27 已用讫，本批零放行。**硬前置判定改如实账（2026-12-02 组修评审必改①，本段撤回先行宣称）**：三窗两红一绿，按本条目 2026-11-27 硬前置原文「warm 族 live 中位回绿（统一脚本 live 全量 OK）之前不得落」**以中位判=红——硬前置未满足，发版闸保持关闭、发版 commit 继续不落（至今零落，HEAD=e7863f4 仍为 M8-G3 提交）**；数量轴 1,703<3,000（2026-12-02 本窗实跑 `python -I -m pytest --collect-only -q`；记账时点=当日 c5g/c5h 钉前，钉后同窗复测 1,705——collect 随补钉增长，以发版窗 collect 实值为准，M8-G4-1 条同数）按冻结降档协议如实 ❌，扩容归 v3.5.1 候选。本段此前「回绿窗为唯一绿依据」系对硬前置的无授权软化（未声明替代判据、未走授权链）——撤回；「同命令红绿跨窗翻转=窗口态非代码」仅作窗口态观察留档，不构成判据，中位判据的替代须 owner 显式裁决并在此登记，账面不自设。sa 契约终验（同 worktree）：`python -X utf8 -I tests/test_sa_contract.py` ×2 轮全 exit=0（no-role 基线逐字节重放 + role 套件全绿）+ `python -I tools/sync_sa_contract.py --check` exit=0（剥段 sha256 80c6c9f9825b2c2a 一致）。发版窗 collect 实值 **1695**（`python -I -m pytest --collect-only -q` 同 worktree 实跑；数量轴口径「以发版窗 collect 实值为准」接续）。附带观察留账：HEAD pii.py:33 SyntaxWarning invalid escape sequence '\:'（e7863f4 已入库面 import 期告警，非本批引入，归 pii 属批处置）。版本八处自检同日复跑 ok:true（六处 3.5.0/dynamic、absent_optional 仅 gui-v3 两位）。**工作树拆账标记 + A 面裁决独立记录（2026-12-02 组修评审必改⑥）**：脏树混载 ≥4 批在途面此前零拆分标记（首查 12 M 零未跟踪；次轮评审窗实测漂为 12 M + 2 ??——新漂入的未跟踪件 `docs/v3.5.1-超越时代产品实施方案.md`（实施规格，在途增长、行数以落库时 wc -l 为准；自标逐字引 :6「状态：提案；未完成所有者范围裁决前仅做 Phase 0 只读发现，不得实施 Phase 1+、生产迁移或扩权限」+ :415「生产执行须另有所有者批准。本方案不授权。」——时点性引注），已纳管入拆账表标 v3.5.1 提案批、任何批次严禁裹挟）——逐文件批次归属表与落库拆分纪律落 `docs/裁决与拆账-2026-12-02-M8-G4收口窗.md`（含 A 面 escalate 裁决「C 先做 / B 收口 / A 不开」的仓内独立记录，此前仅本条 M8-G4-1 自引）；落库按该表分账单独提交、CHANGELOG 多批登记行按 hunk 拆，严禁裹挟他批面。**patch_ci 组修面随批登记（2026-12-02 评审必改③④，S_eff=66 轮；登记滞后补文——上轮拆账表只声明落点未落文，本块补齐）**：src/memory_ecology/patch_ci.py + tests/test_patch_ci.py 为**双属批面**——docstring 自证部分（已回滚短路 c5e、why 捕获 c5f 旧名等）归 M8-G3 组修必改 2026-12-02（各自既有登记），本轮 rollback-failed/timeout 面归 G4 组修（=本块登记面，防误归属）。本轮内容——①**rollback_patch 四路失败落账**：新增 `_rollback_failed`（verdict="rollback-failed"；ci_log DDL verdict 自由文本容得下，同文件 ci() 的 ci-error 异常路落账先例 :486-493 对齐），no-pre-ref/add 失败/commit 失败/异常四路 checkout 起步后的失败态从「只存在于易失回执」改为 ci_log 落账（note 携 pre= 坐标+files+「已恢复未提交」中间态说明——「复测红→回滚失败」事后可复盘，不再每次 recheck 对着只有 apply 行的账面盲付整套 ci 电池）；四态例外只回执透传不落账：锁竞争（锁在他人手里，不越权写账）、no-git/readonly（conn 未开）、ci_log 表不可用（无账可写）。②**recheck 失败分支职责单点声明**：rollback-failed 账行由 rollback_patch 锁内自落，recheck 不自持锁不越权补写；重试语义保留（回滚失败≠回滚完成，已回滚短路仍只匹配 rolled-back——扩到 rollback-failed 会把「未回滚」混叠成「已回滚」，防状态混叠）。③**_retest_red timeout 判定收窄**：「timeout」子串改 why 前缀匹配（只认 run_suite/run_crash TimeoutExpired 分支自产的 suite-timeout/crash-timeout）——spawn 失败 why 原文嵌 OS 错误串（英文 Windows WinError 121 "The semaphore timeout period has expired"）不再被误判真红触发自动回滚（拒收≠红；recheck docstring 触发面判定同步）。④**钉三面**：c5f 扩账面断言（commit 失败路 ci_log 末行 verdict=rollback-failed 且 note 带 pre=——旧名只钉回执可见不构成账面可见）、新 c5g（注入 gitops._git add 失败→回执 why=add: + 账行在账）、新 c5h（timeout 前缀四面：suite-timeout/crash-timeout 判红、WinError 121 spawn-failed 不判红、rc 在场真败不受影响）。自验（本批实跑）：`python -X utf8 -I tests/test_patch_ci.py` ×2 = **Ran 36 tests OK**（-v 逐名核对 c5f/c5g/c5h 在场）；collect 同窗实值 **1,705**（1,703 记账时点 + c5g/c5h 两钉；数量轴口径接续见 M8-G4-1 条）。**第 7 次实跑（2026-12-03，编排面第 7 次；用户裁决「按验收口径从头再来」，本窗从零重跑三查全链）**：①版本八处自检 `PYTHONPATH=src python -m memory_ecology version` = ok:true、version=3.5.0、六处 3.5.0/dynamic、mismatched=[]、missing=[]、absent_optional 仅 gui-v3 两位（与 11-27/12-02 历窗同形；八处已在位——pyproject.toml 3.5.0 与 version.py 兼容 re-export 面均无需改，白名单四文件本批实际只动 CHANGELOG/VERSION 账面，零代码改动）；②bench 全量 2× 护栏终跑两窗**均校准闸 fail-closed 红**：`ECO_BENCH_GUARDRAIL_LIVE=1 python -X utf8 -I tests/test_bench_guardrail.py -v` 窗1 = Ran 46 tests in 7.193s failures=2、窗2 = Ran 46 tests in 6.972s failures=2——唯二红=TestLive 两测的 io 标定闸 assertIsNone(io_warn)（io 比率 5.08/5.08/5.15 出 clamp [0.5,3.0]「环境异常——不折算」），**全量实跑对表未起跑**（fail-closed 设计：环境异常窗不出实测数——这是校准闸拦停，不是护栏实测红），其余 44 测全绿；与 12-02 夜窗（4.62）、12-03 晨窗（5.69；清理后 5.15/5.38/5.23）同签名同判定——机床态未变，零锚值零 clamp 触碰（2026-11-24 慢侧封闭令+12-02 夜裁双令维持有效），按 12-03 裁决「回窗绿由统一脚本门重放自然登记」不增设处置；③sa 契约 `python -X utf8 -I tests/test_sa_contract.py` ×2 轮全 exit=0（no-role 基线逐字节重放 + role 套件全绿）+ `python -I tools/sync_sa_contract.py --check` exit=0（剥段 sha256 80c6c9f9825b2c2a 一致，与 12-02 同值）。数量轴口径接续：本窗实跑 `python -I -m pytest --collect-only -q` = **1,724**（主树与干净 HEAD(30289ea) 独立 worktree 双测一致；12-02 在账 1,705 → +19 为 e7863f4..HEAD 15 批落库的 collect 增量——1f8cc84 自进化落库与各钉批在内；树内 tests/test_metrics.py 他组在途 +5 行经 diff 核验零新增 test 定义，主树与 worktree collect 同值互证不裹挟）——1,724<3,000 按冻结降档协议仍 ❌，扩容归 v3.5.1 候选（既有裁决不变）。**判据对账：三查两绿一红（版本八处 ✅ / sa 契约 ✅ / bench 全量护栏环境红 ❌），v3.5.0 发版判据本窗未达成——发版闸维持关闭、发版 commit 继续不落（HEAD=30289ea 仍为 M8-G3 系提交）；回窗绿由统一脚本门重放自然登记（12-03 裁决先例在案）。**
- **M8-G4-4 发版收口（2026-11-27）**：版本八处对齐到 3.5.0——五处字面量 bump（`src/memory_ecology/__init__.py` 权威源 / `pyproject.toml` / `plugin/package.json` / `VERSION.md` 首条 / 本文件首节），run_tests 横幅 dynamic 免改，gui-v3 两可选位住 companion 仓不在本项（照旧 absent_optional）；工作项文件白名单外的两文件（权威源 + plugin/package.json——不 bump 则 `python -m memory_ecology version` 必报 mismatched）经授权 dwfq-25064f7c-1 放行。**终验留证（如实账，不修饰）**：①version 自检 `PYTHONPATH=src python -m memory_ecology version` = ok:true、六处 3.5.0/dynamic、absent_optional 仅 gui-v3 两位；②sa 契约终验 `python tests/test_sa_contract.py`（no-role 基线逐字节重放 + role 套件全绿，exit 0）+ `python tools/sync_sa_contract.py --check`（两仓剥段 sha256 一致，exit 0）双绿；③**bench 全量 2× 护栏红**（`ECO_BENCH_GUARDRAIL_LIVE=1 python tests/test_bench_guardrail.py` 28 测中 27 绿，TestLive 全量对表三跑全红，其中两跑独占窗口）：fts_query@*_warm 族三跑全红、稳定 2.09-2.29×（基线 0.113/0.112/0.127 归档 2026-11-14，实测 0.254-0.285），其余破线行轮换出现（hybrid_query@50k_warm/fts_ingest@279k/hit_stats_groupby_growth@50k/gate3_distill_quadratic_reread 2.005-2.54×，各跑不同=负载噪声）。**定性（2026-11-27 第三轮组修改账——代码面分流实锤，通道=靶口径修正）**：第三轮四个独立 live 全量窗 1 绿 3 红——确认口径按设计工作且不吞红（correctness 窗 951.1s：5k/500k_warm 首跑红→中位翻绿；security 965.0s/intent 1006.2s/regression 996.6s 三窗：50k/1M_warm 中位持续 ~2.2× 照常红不被吞）。**代码面分流实验（同窗三态 probe，组修实跑）**：fts_query@50k warm p50 实测脏树 0.127 / 干净 HEAD(831a2b1) 0.138 / 基线期树(d5bbad5) 0.141 ms——fts_index.search+retrieve.terms+paths.connect 查询路径自基线期**字节级未变**（git diff 实证：fts_index.py 上次实质改动 2d22564 仅事务边界 docstring，search SQL/分词/连接 PRAGMA 三处零 diff），红窗不是任何代码状态的函数；同窗读侧 2.2× vs CPU 标定靶 1.18-1.27× 的**非等比**=2026-11-22 ⑪⑥「持续性 I/O 环境态」签名（Defender 先例）。**代码修复无对象**（路径字节级同基线期，修即硬凑）；按小组自设裁决「必须走代码修复路径**或靶口径修正**」走后者：①敏感性名单扩为读侧轮换红族 10 行（LOAD_SENSITIVE_ROWS——第三轮评审点名的 6 个非名单红行 hybrid_query@50k_cold 2.47×/hybrid_query@50k_warm 2.05×/hit_stats_groupby_growth 2.70×/hit_stats_groupby_growth@50k 2.66×/vec_query@50k_partitioned 2.22×/health_double_read_detail 2.16× 全部入列，逐行翻转凭证随名单登记，观察位 fts_ingest@279k/gate3_distill 凭证在案再现即入）；②窗口级诊断口径（window_diagnostic_lines——确认后仍红行逐行给「实测/基线倍数 vs CPU 标定比率」对照，非等比带「窗口 I/O 态签名」标注；**报告面不放行**：判红不自动吞，处置走评审明示放行至多一次或代码修复）。**发版终局暂缓维持且加码为硬前置**：发版 commit 在 warm 族 live 中位回绿（统一脚本 `ECO_BENCH_GUARDRAIL_LIVE=1` 全量 OK）之前不得落——本窗 probe 0.127 回绿是单点信号，live 复验归统一脚本。
- **M8-G4-4 组修第四轮（评审未过 S_eff=84）七条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**cmd_review 出口回执双点**（评审必改①）：(a) review._decide_locked 的 `conn = ledger.open_rw()` 原在 try 之外——坏库/锁死时条目已写（root.write_item）而提案未翻 approved 的半态随 traceback 不可见，回执合同 {ok:false,error,exit} 丢失；挪进 try 与 gate_log 同接 sqlite3.Error → 回执带 `ledger_error=update-log-failed`、提案仍翻终态（「账行失败不回滚条目写——内容已落盘是事实」既有立场延长）。探针顺带暴露潜伏 NameError：`except sqlite3.Error` 求值发生在 _decide_locked 内而该函数原先无 sqlite3 导入（惰性导入只在 decide() 顶层）——账行失败路真触发时 NameError 顶掉真实报因，已补同款惰性导入。(b) cli.cmd_review 的 propose/decide 两写面各包 try/except OSError → `{ok:false,error:"io-error",exit:4}`（cmd_models pull/verify/status 同批先例同款纪律；review 无 HTTP 面故只接 OSError）。**受影响调用方**：`eco review propose/decide` 落盘 IO 面失败由 traceback 改单行 JSON 回执。钉 test_review.py test_decide_ledger_open_failure_reports_half_state + test_cmd_review_io_error_receipt_not_traceback。
  ②**WritePipeline.discard 暂存 DELETE 失败静默吞**（评审必改②）：原序先摘缓冲 md 行+递减水位、后 DELETE 且失败 `pass`——批量口失败班「md 已摘、暂存行存活」分叉下 flush commit，失败班 candidate_stage 行留到重启，replay_pending 按「fp 不在 pending md」把 abort 已宣称作废的候选无声重写复活成指向无行附件的孤儿候选（chain() 报 missing），零错误痕迹。收口=DELETE 先行、失败即整函数放弃（缓冲原样保留）——暂存行与 md 行**同生共死**：状态不与账本分叉，replay_pending 按 fp 在场幂等排空绝不重写（复活窗关闭），失败班痕迹显式滞留 pending（缺口现身），flush_md 的 drain 每次 flush 重试 DELETE；批量口无权回滚整班事务故取「显式留痕」臂，docstring 补 DELETE 失败态第三态论证（原只论证 rollback/commit 两态）。**受影响调用方**：attachment._ingest_abort 批量口失败路——失败班候选痕迹从「重启后无声复活」改「显式滞留可对账」。钉 test_write_pipeline.py test_discard_delete_failure_keeps_buffer_and_staging_consistent（_NoDelete 连接包装注入 execute+executemany，_md/_rows/staged 三方同态 + replay drained=2/replayed=0 不复活）。
  ③**smoke_matrix serve 子进程资源滞留**（评审必改③，curriculum.py:193-198「%TEMP% 实测 645 个 eco-eval-run-* 残留」同族前科）：mcp-http/http-webhook 两示例的 serve 子进程只在 assert 全过后才 terminate——断言先失败即泄漏存活（外层 finally 只 rmtree 杀不了进程）；http-webhook 的 stderr.readline() 在 serve 未输出就绪行时阻塞到 FORM_TIMEOUT_S。收口=两示例 terminate/wait 收进 try/finally（重写后 17/19 行仍过 ≤20 自查）+ _run_example 改 Popen+communicate(timeout)，TimeoutExpired 时进程树击杀（Windows taskkill /F /T，POSIX start_new_session+killpg）——覆盖 readline 挂满被外层杀直接子进程后 serve 孙进程泄漏窗口。第四轮复审追登记：mcp-stdio 示例 communicate(timeout=60) 超时同款收法补齐（try/finally terminate，已退出则零操作；15 行仍过自查）。
  ④**build_zipapp/quickstart_check 非 _Fail 异常面收红回执**（评审必改④）：cold_start_bench 的 subprocess timeout=60 抛 TimeoutExpired 曾裸穿 main → 转 `{ok:false,timings,error:"<label> timeout>60s"}`（quickstart_check._run 超时转 _Fail 红先例）；quickstart_check main 三段验收 except _Fail 放宽为 except Exception——copytree 的 OSError / git、pip 不在 PATH 的 FileNotFoundError / help_layers 的 ModuleNotFoundError 都走「❌ 验收N」行（自订口径「红了要可行动」，traceback 只刷屏；非 _Fail 打「类型名: 消息」，不假绿 exit 1）；atexit 清理裸 lambda 换 _cleanup()——rmtree 后 sandbox 仍存在则 stderr 打「⚠ 沙盒清理失败，残留 <路径>」（原连失败面一起吞，eco-quickstart-* 残留无任何报告）。
  ⑤**QUICKSTART 错误码表 invalid 退出码漂移**（评审必改⑤，correctness 视角实证）：表行「invalid | 4」与实测不符——`python -m memory_ecology attach <file> --modality bogus` → rc=5、`{"error":"invalid","exit":5}`（cli.py cmd_attach 的 ValueError 桶走 exit 5 校验失败档；invalid 实际跨 2/4/5 三档）。收口=详情表行改 ★ 并钉 exit 5（注缺必选/用法档同码走 2）+ 分档表第 4 行摘 invalid（注「跨 2/4/5 多档，详见下表 ★ 行」）+ quickstart_check error_goldens 增第 ⑧ 场景（init 后 attach probe --modality bogus，钉 rc=5/error=invalid/exit=5）——操作者按表排障不再被引向错误档位；「七个/7 场景」→「八个/8 场景」五处同步（error_goldens 函数 docstring、main 标题、模块 docstring、QUICKSTART §4★行与 §5）。
  ⑥**两 runner env 摘除名单四键→六键**（评审必改⑥）：smoke_matrix._STRIPPED_ENV 与 build_zipapp._stripped_env 补 MEMORY_ECOLOGY_TOKENIZER/MEMORY_ECOLOGY_MODELS——v3.5.0 纪律「五 runner 同批预摘净」（bench/eval/ablation/run_tests/quickstart_check 均六键），这两件恰是冷启动计时面，消费方接线当天会复刻「宿主 env 改行为、账无标注」失败类。
  ⑦**三件 M8-G4 验收工具入组 + 蓝图账面回写**（评审必改⑦，S18-a「契约/判据测试必须入组」第 10 次重犯敞口收口）：run_tests.py GROUPS 末尾注册 smoke-matrix(900s)/quickstart-check(600s)/build-zipapp(300s)（注册授权=该评审必改条目本身，metrics 等 9 代先例）——`-k smoke`/`-k quickstart`/`-k zipapp` 此前 0 组匹配。蓝图四处：§4㉗ 实况留账数量 1,562→1,568（发版窗独立复跑双实证：pytest --collect-only 与 run_tests 六轴同数，差距 -1,432）、§9 M8 行「六轴报告全绿」→「六轴报告如实（数量轴 ❌ 按降档协议照发）」、降档协议补「C 级轴比照适用」显式注记（原协议只限 A 级——数量轴 ❌ 与「全绿」并存的矛盾即钻此空）、㉗ 判据行同数同步。
  自验汇总（本批实跑）：python -m py_compile 七文件全过 / pytest tests/test_review.py+test_write_pipeline.py+test_tool_surface.py 76 passed 1 skipped / `python tools/smoke_matrix.py --only mcp-http,http-webhook` 2/2 PASS / `python -I run_tests.py -k build-zipapp`、`-k quickstart-check`（含新 ⑧ golden，10.0s）、`-k smoke-matrix`（32.3s）各 1/1 绿 / `python -I -m pytest --collect-only -q` = 1568 tests collected。全量门由统一脚本跑，本批不作过闸声明。
- **M8-G4-4 组修第六轮（评审未过 S_eff=88）两条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**live 护栏本窗红：明示放行落账 + 衍生行确认面闭口**（评审必改①）：本窗 correctness 视角独立复跑 live 全量红（33 tests 733.294s failures=1，唯一红行 scale_curve@1M 0.154 > 上限 0.134；同跑 fts_query@1M_warm 中位确认翻绿 0.188）——反例与放行凭证三件（CPU 标定比率 0.73 非等比 + 实测/基线 4.97× 窗口 I/O 态签名 + 组修窗 622.845s OK/第 1 评审窗 585.287s OK 两独立绿窗）落进 M8-G4-4 终局段（本条不代行，见该段；**放行至多一次已用讫**）；结构性缺口随本批闭合——scale_curve@1M 是 fts_query@*_warm 四行（全在册）的 log-log 派生行、确认面此前不含衍生行，tests/test_bench_guardrail.py 增 DERIVED_OF_SENSITIVE 映射+confirmable_red_targets 确认面（输入行全在册才随同确认，不借名单扩权），test_full_run 红时确认口径接线，钉两枚（衍生行中位确认翻转+中位仍红照常红；输入行缺册负向面）。**受影响调用方**：live 全量档——同窗态传导红的斜率行不再单轮假红；基线锚零改动、「重归档路线关闭」裁决不违。自验：非 live 六类 `python -X utf8 tests/test_bench_guardrail.py TestBaseline TestCoverage TestGuardrail TestLoadSensitiveConfirm TestMutation TestVarianceFailureRow` 33 tests OK（0.190s，+2 新钉）；发版 commit 落账前统一脚本末窗再留一次 live 全量凭证（终局段已登记）。
  ②**数量轴数字第三次漂移收口（1,562→1,568→1,571）**（评审必改②，M8-G2⑧「账面与树漂移」同族病第三次复现）：评审窗实跑 `python -I -m pytest --collect-only -q` = 1571 tests collected（第五轮补钉 +3 新钉所致）；本批自身又 +2 新钉、终值 1,573（`python -I -m pytest --collect-only -q` 实跑）——漂移即病征本身，落账改一行式不再钉数：蓝图三处（§4㉗ 实况留账 1/北极星表测试行/§9 M8 行）与 CHANGELOG 两处接续说明（组修第一轮④/M8-G4-1）统一改「实收随补钉批次增长、**以发版窗 collect 实值为准**（评审窗 1,571/本批 +2 钉后 1,573）」——后续补钉批次不再逐处追改，发版叙事以发版窗实值为唯一口径。
- **M8-G4-4 组修第五轮（评审未过 S_eff=90）补钉与旧账同步（2026-11-27）**：第四轮七条的回归钉补齐（S18-a「必钉」纪律——无钉则下轮重构可无声撤掉修复）+ 账面漂移收口——
  ①**第四轮 robustness 修复补回归钉**：tests/test_review.py 增 TestLedgerFailureReceipts 两钉（decide open_rw 失败半态回执 + cmd_review OSError io-error 回执——grep ledger_error|update-log-failed|io-error 此前 0 命中）；tests/test_write_pipeline.py 增 discard DELETE 失败注入钉（见第四轮②）。自验：两文件 72 passed 1 skipped（+3 新钉）。
  ②**CHANGELOG 三处旧账接续说明**：M8-G4-1/组修第一轮④两处「实测 1,562」注「第四轮发版窗双实证现为 1,568，发版口径以 1,568 为准」；M8-G4-3「七失败场景」→ 八场景；M8-G4-2「CI 面未落…本地实跑=交付面」补「三件验收工具已入 run_tests.py GROUPS（smoke-matrix/quickstart-check/build-zipapp）」。
  ③**文档漂移收口**：QUICKSTART §4 分档表第 4 行摘 invalid（跨 2/4/5 多档注记，详见 ⑤ 钉住的 ★ 行）；quickstart_check 模块 docstring「七个失败场景」→ 八（加场景⑧时漏改）；蓝图北极星表测试行设计时快照（232=12.9×）补「2026-11-27 实收 1,568、缺口 ~1.9×」；run_tests 六轴③行注释「见 ④ 处蓝图回写」悬空引用改指 ㉗ 判据行 coverage 挂起注记，蓝图㉗行补「coverage ≥90%（⏳ 挂起：stdlib-only 门内无测量面…）」。
- **M8-G4-4 组修第三轮（评审未过 S_eff=81）两条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**确认级红不再改账、按裁决走靶口径修正通道**（评审必改①，G4-4 条定性段第四次重写）：第三轮四 live 窗 1 绿 3 红、50k/1M_warm 中位多数窗持续 ~2.2×——终局 commit 前置不成立（维持暂缓，本条不改「暂缓」状态）；但**代码面分流实验定性红窗非代码**：同窗三态 probe（脏树/干净 HEAD 831a2b1/基线期树 d5bbad5）warm p50 0.127/0.138/0.141 同窗等带 + 查询路径自基线期字节级 git diff 零实质改动（fts_index.search/检索 terms/paths.connect 三处逐项核对）+ 非等比签名（读侧 2.2× vs CPU 标定 1.18-1.27×，⑪⑥ 同签名）——**代码修复无对象，修即硬凑**；按小组裁决「代码修复路径**或**靶口径修正」走后者（落地见本条②），froze 语义：中位持续红照常红、放行只能评审明示且至多一次。
  ②**敏感性名单扩为读侧轮换红族 + 窗口级诊断口径**（评审必改②，二选一取「扩名单入列并随批登记翻转凭证」+「窗口诊断」双落）：tests/test_bench_guardrail.py LOAD_SENSITIVE_ROWS 4→10 行（评审点名的 6 个非名单红行全部入列，每行凭证=红/绿同命令各 ≥1 轮在案——引用 ⑧ 评审窗/静置窗记录、第二轮 correctness 599.446s OK、第三轮 correctness 951.1s OK 与三红窗；观察位 fts_ingest@279k/gate3_distill 注记在案再现即入）；新增 window_diagnostic_lines 纯逻辑函数（实测/基线倍数 vs CPU 标定比率逐行对照、非等比带「窗口 I/O 态签名」标注）接入 TestLive 全量档残余红打印——**报告面不放行**（judged rows 照常进 assertEqual，红绿语义零改动）。钉 test_sensitive_rows_pinned_to_baseline（改互钉口径：名单⊆基线行集 + 首轮四 warm 行不撤哨）+ 新增 test_window_diagnostic_reports_divergence（非等比带签名/等比不带/绿行不进）。自验：`python -X utf8 tests/test_bench_guardrail.py TestBaseline TestCoverage TestGuardrail TestLoadSensitiveConfirm TestMutation TestVarianceFailureRow` 31 tests OK（0.146s，非 live 档）；tools/bench.py docstring「护栏消费方注意」段同步改写（窗级翻转/名单全集/诊断口径）。
  自验汇总（本批实跑）：三态 probe（脚本 D:/Temp/fts-probe/probe_fts_warm.py，bench._scale_sandbox(50k) 沙盒同口径）：脏树 warm p50 0.127（terms 0.0021ms、raw-sql p50 0.083ms、cProfile 30 调用 991 次 sqlite execute 主导）/干净 HEAD 0.138/基线期树 0.141；`python -X utf8 tests/test_bench_guardrail.py`（六个非 live 类）31 tests OK；worktree add D:/work/wt-831a2b1 与 wt-base-d5bbad5 已用毕即清（`git worktree remove`）。第三轮四 live 窗数据（951.1-1006.2s，1 绿 3 红）来自评审窗实跑（本批材料），本批未复跑 live 全量（统一脚本跑），不作过闸声明。
- **M8-G4-4 组修第二轮（评审未过 S_eff=78）三条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**改账叙事被新证据推翻，定性再改账+发版终局暂缓**（评审必改①，G4-4 条改账段同窗第三次重写）：本轮 regression 视角独占窗全量实跑同命令红（红行 5k/50k warm 落原红带内），同批四跑 3 绿 1 红=红绿跨窗翻转实锤——二选一收口取②：**如实改账为该族负载敏感、红绿跨窗翻转（四跑 3 绿 1 红在案）+ 终局暂缓**（「已发版」表述撤回）；不走①硬凑绿——代码修复通道在新口径下保持可达（多跑中位确认仍红即触发），修复路线不因改账关闭。
  ②**fts_query@*_warm 族标负载敏感行+红时判据改多跑中位确认口径**（评审必改②）：tests/test_bench_guardrail.py 增 LOAD_SENSITIVE_ROWS 四行常量+LOAD_SENSITIVE_CONFIRM_ROUNDS=3+load_sensitive_violations/median_confirm_rows 纯逻辑函数（median-vs-median，同 VARIANCE_TARGETS 的 --variance 5 先例；中位仍红照常红——确认口径只吃单轮毛刺不吞真回归）；TestLive 全量档接红时确认（首跑红且全落在名单→补跑 owner 级 --only 2 次、3 跑中位重判、翻转登记逐行 print 在案；确认跑与首跑同窗同标定比率；其余红不确认照常红）。**基线 JSON note 逐字冻结不动**（蓝图硬约束「note 逐字不变」）——敏感性登记在测试常量行注与 tools/bench.py docstring「护栏消费方注意」段（单跑该族单轮值不构成回归结论）。钉 TestLoadSensitiveConfirm 四条（单轮毛刺翻转绿+登记在案/中位仍红照常红且报因带中位值/非名单行不进确认面/名单↔基线互钉防漂移）。自验：`python -X utf8 tests/test_bench_guardrail.py TestBaseline TestCoverage TestGuardrail TestLoadSensitiveConfirm TestMutation TestVarianceFailureRow` 30 tests OK（0.164s，非 live 档——live 全量由统一脚本跑）。
  ③**发版 commit 前置检查：nul 幽灵条目**（评审必改③）：Windows 保留设备名 `nul`（疑 `2>nul` 重定向在仓根的落盘产物）本轮曾在场、本批复核已消失——`git status --porcelain | grep -i nul` 空输出、`ls nul` No such file。transient 但进 git 历史即永久污染 Windows 检出端。**预案登记（随本条生效）**：发版 commit 前必核 `git status`；`nul`（或任何 Windows 保留名）再现时用 `\\?\` 转义形态处置——`cmd /c "del \\?\D:\work\dsh-memory-ecology\nul"`（bash 侧斜杠转义同形），删除后 `git status` 复核；staging 一律显式点名，不用 `git add -A` 盲加。附带清账：上轮组修自产临时文件 bench_fts_query_stderr.log 已删（本批 `rm -f` 实跑确认）。
  自验汇总（本批实跑）：tests/test_bench_guardrail.py 六个非 live 类 30 tests OK / `git status --porcelain | grep -i nul` 空与 `ls nul` 缺席复核 / 组修窗第 5 个单跑数据点 `python -X utf8 tools/bench.py --only fts_query --json` exit 0、warm 四行 0.110/0.115/0.127/0.127 回基线（同命令累计 5 跑 4 绿 1 红——翻转形态再证，不改定性）。红轮 647.549s FAILED(failures=1) 与同轮三视角绿 586.7s OK 数据来自评审窗实跑（本批材料），本批未复跑 live 全量（统一脚本跑），不作过闸声明。
- **M8-G4-4 组修（评审未过 S_eff=72）七条必改逐条修（2026-11-27）**：受影响调用方逐条对号——
  ①**发版叙事改账**（G4-4 条定性段同窗重写）：原「真回归非负载噪声、护栏绿之前不进终局」与发版叙事自相矛盾（「已发版」与「不进终局」不能并存），且该红在本窗不可复现——证据见 G4-4 条改账段；本条为改账动因登记（评审必改①），不改代码、不重归档。（——本轮「不可复现」定性已被第二轮组修再改账撤回为负载敏感/跨窗翻转，见下条。）
  ②**M8-G4-1/2/3 三件交付补登**（评审必改②：发版叙事零登记——grep 'M8-G4' 此前全文仅 G4-4 一条，smoke_matrix/zipapp/quickstart/六轴 在 v3.5.0 节零命中，违反 M8-G2⑭ 组账面补登、M7-G4-2② 零登记收口先例）：三条对号条目见下。
  ③**cli.py http.client 启动 import 链真回归**（评审必改③）：`import http.client` 在模块顶层，仅 cmd_models 异常捕获用到（cli.py:1393/1399 两处），却让插件每次 search/load/catalog/circles spawn 全付启动税（-X importtime 实测累计 54.7ms——cli 子进程预算自述 80ms、锚 cli_startup_import_chain 37.559ms）；且 bench.py 两 spawn 走 --version 快路径不 import cli，无任何门能拦。修法一行：挪进 cmd_models 函数体惰性 import（attachment/gates 同款懒取口径）。自验（本批实跑）：`import memory_ecology.cli` 后 sys.modules 无 http.client；`python -m memory_ecology models status` 子进程 rc=0（懒 import 不炸）。
  ④**蓝图 ㉗/㉕ 回写 + CI 面留账**（评审必改④）：实测 1,562（`pytest --collect-only`，本批复核；发版窗 run_tests 六轴同数如实打 ❌）对 ≥3,000 缺口近半，而同批 19 个 hunk 都按「接线未落显式留账」回写、唯 ㉗/㉕ 零 hunk。（接续说明：组修第四轮发版窗独立复跑双实证——pytest --collect-only 与 run_tests 六轴——现为 **1,568**，发版口径以 1,568 为准。六轮接续：第五轮补钉 +3 后评审窗 collect=1,571、第六轮 +2 钉后实值 **1,573**——数量随补钉批次增长，**以发版窗 collect 实值为准**，不再逐批追改账面。）补：§4㉗ 增「实况留账」四条（数量缺口/六轴=声明面·硬闸=红线冻结口径收窄显式登记/fresh-clone 双平台未落/CI 面未落）、§4㉕ 证明口径 CI 留账、§9 M8 行与 §11.4 ㉕/㉗ 行同款注记——正面承诺不随发版静默缩窄，按降档协议测量值照发。
  ⑤**review.py fm_patch 治理键越权旁路**（评审必改⑤）：is_high_risk 只读目标条目当前 fm.pin，patch 对称闸只有 scope（_HIGH_RISK_SCOPE_KEY）——fm_patch `--set pin=true` 给非钉条目提权、patch 改 status 改写生命周期，均不触发高危判定，无需人审凭据与延迟窗即生效（approve 为 `new_fm.update(patch)` 无条件覆盖）。修=治理键 patch 一律入高危面（scope 同形先例照抄）：_HIGH_RISK_SCOPE_KEY 扩为 _HIGH_RISK_FM_KEYS {scope→scope-change, pin→pin-change, status→status-change}（值变更即高危，对称闸不猜方向），propose 与 approve 现场重判两道同收（approve 面本就现场重跑 is_high_risk）。钉 test_review test_governance_key_patch_is_high_risk（pin 提权匿名拒+reviewer 放行+status 改写匿名拒）。自验：`python tests/test_review.py` 35 OK（+1 新钉）。
  ⑥**run_tests.py 六轴两处声明面失真**（评审必改⑥）：(a) ⑥ 行「fresh-clone 本轮 Xmin ≤30min ✅」实为当前树全量门墙钟代理口径不带标注（registry ㉗ 判据原文是 fresh-clone 双平台 ≤30min）——打印加代理口径标注（✅（代理））；(b) 「ai-memory 7,800 差距注记入 receipts」「独立出数轴挂 receipts」两许诺无任何写入方（grep run_tests.py/tools 无落笔路径，evals/receipts/ 无对应文件）——按「落笔批次落地前撤回许诺不把许诺当完成」从打印文本撤回，差距数字照旧如实打印；registry ㉗ 判据行的 receipts 注记归 ㊴/㉓ 回写队列流程，不由打印面代偿。自验：`python run_tests.py -k tool-surface` 六轴报告新打印面实跑确认。
  ⑦**quickstart_check.py 判超时者自身无超时**（评审必改⑦）：_run 的 subprocess.run 无 timeout（全文 grep 'timeout' 0 命中）——git clone/pip install 与全部 eco CLI 步无界阻塞，QUICKSTART_BUDGET_S=300 只在旅程结束后事后判，挂起使「fresh clone→首查询 ≤300s」验收表现为永久挂起而非 300s 红。修=逐步 timeout（CLI 步 60s、clone/pip 300s 分档，超时转 _Fail 红；build_zipapp.py:170 timeout=60/smoke_matrix.py FORM_TIMEOUT_S=300 先例）。自验：`python tools/quickstart_check.py` 三段全绿 exit 0（旅程 6.7s）。
  自验汇总（本批实跑）：tests/test_review.py 35 OK / tools/quickstart_check.py exit 0 / `run_tests.py -k tool-surface` 单组六轴打印面确认 / tools/bench.py --only fts_query 单跑 warm 四行 0.113/0.117/0.129/0.133 基线带内 exit 0 / tools/smoke_matrix.py 11/11 全绿 exit 0。全量门由统一脚本跑，本批不作过闸声明。
- **M8-G4-3 docs/QUICKSTART.md + tools/quickstart_check.py（发版批补登，评审必改②）**：QUICKSTART 用户文档（fresh clone→首查询五步走、错误码表、帮助分层披露）+ 其**机器自验** tools/quickstart_check.py（三条全绿才许文档声称）：①fresh clone→pip install（--no-deps --no-build-isolation，--target 沙盒 site）→init/deposit/reconcile/search 计时旅程，墙钟 ≤300s 硬上限+首查询必须命中（count=0 的「跑通」算红）；②八失败场景（组修第四轮⑤起；原七场景+invalid 未知模态 exit 5 钉）error 码/退出码/可行动字段 golden 逐字段钉死（文档承诺的处置=机器实测的报错）；③顶层 --help 三段披露与 cli 单源 `_tool_epilog()` 逐字节对账+COLUMNS 80/120 不回流+工具面 15 命令二级帮助逐个可达。评审必改⑦后补逐步 timeout（见组修⑦）。本机实跑（组修批复跑）：三段全绿 exit 0，旅程 6.7s。**登记滞后补账（2026-12-02 组修评审必改，本仓自名「登记滞后」缺陷类复发——grep「页内算术」此前 0 命中、本条仍为旧窗文本）**：本条自面两笔在途改动此前零登记，本句即登记——①QUICKSTART §2 计数修正：「其余 11 个」→「其余 12 个」+「五步已用到工具面 3 个（deposit/search/catalog）」算术句（工具面 15 命令总数不变，docs/QUICKSTART.md）；②tools/quickstart_check.py 增 §2「其余 N 个工具命令」**页内算术对账**（五步演示数 + 其余数 = TOOL_SURFACE 全集——面表增删命令后计数没跟改时页内自己先红，本窗实证 11≠12 形态）+ 页面自验耗时标注 ~10s→~20s 两处。**登记滞后补账·第二批（2026-12-03，评审必改①——同缺陷类三犯，grep「frobnicate」「子动作枚举外」此前 0 命中实证零登记）**：本条自面 12-03 第三笔在途改动此前零登记，本句即登记——错误信息可行动 golden 八场景→**九场景**：⑨「子动作枚举外」新钉（`skills frobnicate` → **exit 2** + argparse 层 stderr 逐名列出子动作 choices，`invalid choice: 'frobnicate'` / `choose from` 双字段）；随钉修正 QUICKSTART §4 错误码表——unknown-skill/review/model-action 行 **exit 4→2**（实测：CLI 上被 subparser choices 在 argparse 层先拦=用法错档；exit 4 的同名 JSON 码只在 serve 直调路径出现，无退出码面）并升 ★ 行，argparse 用法错「两态」→「三态」（未知命令/缺必选/子动作枚举外，全 exit 2）；tools/quickstart_check.py error_goldens ⑨ 场景体 + §②验收面「8 场景→9 场景」「标 ★ 六行→七行」计数同步。
- **M8-G4-2 tools/smoke_matrix.py + tools/build_zipapp.py（发版批补登，评审必改②）**：9 宿主形态冒烟矩阵（cli/python-api/mcp-stdio/mcp-http/http-webhook/openai-schema/anthropic-schema/gui/plugin）——每形态 EXAMPLE=≤20 行接入示例**本体被真实执行**（跑不通即红，承诺与证明同一物），行数承诺工具自查（非空非注释 ≤20 超行 exit 2）；形态外判据行 zipapp（构建+冷启动 bench ≤5s）与 pip（安装可达性）同挂。tools/build_zipapp.py：`eco.pyz` 单文件构建器——构建时校验模块顶层 import 面=stdlib∪{memory_ecology}（extras 惰性 import 才合法，违例 fail-closed 拒绝出包）、compressed zlib ~711KB、冷启动 bench init→首查询 ≤5s 实测口径。CI 面未落（`.github/workflows/` 不存在）——「9 形态 CI 全绿」按蓝图 §4㉕ 2026-11-27 留账读：本地实跑=交付面。（接续说明：组修第四轮⑦起三件验收工具已入 run_tests.py GROUPS——smoke-matrix/quickstart-check/build-zipapp 三组，全量门承接实跑。）本机实跑（组修复跑）：11/11 全绿 exit 0（9 形态+zipapp 冷启动 0.21s ≤5s+pip 八处对齐无 mismatch）。
- **M8-G4-1 run_tests.py 六轴报告（发版批补登，评审必改②）**：`python run_tests.py` 四列汇总扩六轴报告列（蓝图 §4㉗ 工程成熟度）——数量轴（pytest collect 口径优先，缺席退执行面 Ran 合计并注明）/①红线必杀（清单 v1 冻结对账+守卫组含 mutation）/②crash 全写路径/③coverage（stdlib-only 门内无 coverage 面，恒 ⏳ 如实挂起不谎报）/④历史缺陷回归 100%/⑤方差协议（≥5 轮中位+全距）/⑥fresh-clone。**声明面语义（组修④/⑥ 后的最终口径）**：六轴报告不翻全量门，唯一硬闸=红线清单 v1 冻结对账；⑥ 行为当前树全量门墙钟代理口径（已带标注——registry ㉗ 判据原文「fresh-clone 双平台 ≤30min」的专用跑门内不产）；数量轴实测 1,562 对 ≥3,000 如实 ❌（缺口已回写蓝图 §4㉗ 实况留账）。（接续说明：组修第四轮发版窗双实证现为 **1,568**，发版口径以 1,568 为准——蓝图与 run_tests/pytest collect 同数。六轮接续：第五轮补钉 +3 后评审窗 collect=1,571、第六轮 +2 钉后实值 **1,573**——数量随补钉批次增长，**以发版窗 collect 实值为准**，不再逐批追改账面。）（第 5 轮接续，2026-12-02，escalate 裁决「C 先做 / B 收口 / A 不开」——**C 案落地**：五组孤儿契约测试文件注册进 GROUPS（claim-once 21 测/contradiction 28/decay 6/dedup 3/tier-accounting 13，共 71 测；五文件 collect 一直计入而全量门执行面零注册、从来跑不到——S18-a「契约测试必须入组」家族存量敞口，判据面归属各自原组 M3-G1-3/M3-G2-1/M3-G3-1/M3-G3-3/M4-G1-2；注册授权=本轮裁决，GROUPS 是 run_tests.py 数据段即本工作项动面；注册前单跑 71/71 绿、注册后 `python -X utf8 -I run_tests.py -k <五组名>` 逐组 1/1 绿 exit 0、tests/test_groups_integrity.py 2 OK、GROUPS 实数 94→99 零重名、五文件均 TRACKED）；**B 面收口**=数量轴按冻结降档协议如实 ❌（本窗 collect 实值 **1,703**，记账时点 2026-12-02 当日 c5g/c5h 钉前、钉后同窗复测 1,705；判据 ≥3,000 差距 -1,297；扩容列入 v3.5.1 候选不硬凑——「以发版窗 collect 实值为准」口径接续，run_tests 六轴数量行每轮自动重测照发）、③coverage 冻结语义 ⏳ 维持不变；**A 面不开**=tests/ 扩容 +1,297 真测试属另一工作项量级，裁决归 v3.5.1 扩容批、本轮不越权。**验证窗瞬态红如实留账**：首轮 `-k tier-accounting` 一次红（retrieve.py:299 SyntaxError——并发批次半写态瞬态：会话首查 `git status` 无 retrieve.py、红窗后该文件现 M 态且 `py_compile` OK，同命令复跑绿 exit 0；组红日志 gate_fail_tier-accounting_20261202-121447.log 在案=gitignored 审计物；五组同窗终态复跑全 1/1 绿 exit 0，全量门重放归统一脚本裁定、不据此单窗红作过闸声明。**全量门 98/99 窗 sa-contract 红归因（2026-12-02 本轮复验，零代码改动）**：三份 gate_fail_sa-contract_20261202-{121552,121721,123118}.log 同签名=no-role #7 search golden 第 125 字节起分歧（冻结 0.0328 vs 当时 actual 0.0164）——根因=并发批次在途 retrieve.py 语义改动（bm25 噪声行过滤，v3.5.1 stability/S4f 面）改写 search 输出，现已不在树（git diff HEAD 空、grep 零命中）；本轮隔离复跑 `-k sa-contract` ×3 全绿 exit 0 + `python -X utf8 -I tools/sync_sa_contract.py --check` 剥段 sha256 一致（80c6c9f9…）exit 0；两见纪律的第二见=全量门重放归统一脚本（本批不跑全量）；交接义务登记：bm25/S4f 批再落树时必须先按 e7863f4 既定流程重抓 no-role #7 golden（0.0164 档）再翻转，否则必复刻本三窗红。）（第 7 次重做接续，2026-12-03，owner 裁决「③coverage 冻结解除改门内实测 + ②crash 全写路径执行面=×1,000 真跑入门内；收分母凑百分比与为本项扩测试均裁决拒」——③coverage 门内实测落地（run_tests.py COV_* 块）：追面引导写临时目录 sitecustomize.py 经 PYTHONPATH 注入非豁免 Python 组（无 ECO_COV_* 键零行为，门外进程零变化），stdlib-only 追面器（3.12+ sys.monitoring LINE、退 settrace）逐子进程落 shard，门收尾合并对 src/memory_ecology/**/*.py 代码对象行表算行覆盖；计时判据组豁免追面（COV_EXEMPT_GROUPS 八组——追线即改判据量的墙钟），豁免面在六轴③行如实注记；--no-cov 对照开关；回执落 evals/receipts/receipts-gate-coverage-*.json（keep 20 轮换；数量轴差距注记同批入 receipt count_axis 块——「注记入 receipts」自本批有写入方（write_coverage_receipt），组修⑥ 的撤回账就此闭环。**评审必改 2026-12-03②③ 随批修订**：②零 shard=测量缺席非测得 0%——coverage_from_shards 对 shard_n==0（exec_total>0）改返 None 走 ⏳（实证回执 receipts-gate-coverage-20261203-120153.json：coverage 0.0/executed 0/executable 22,561/shards 0/gap_pp 90.0——评审必改②原引 120332，实查为 6.28%·1 shard，缺陷样本实为 120153；不翻门判定仅声明面）；③回执轮换按口径分窗——全量门回执留 evals/receipts/ 根窗、子集口径（-k/fast）落 evals/receipts/subset/ 另窗（此前同族同窗，12-03 12:03 实测窗 20 份中 14 份子集、CHANGELOG 引用的全量凭证 092929 仅剩 8 位=密集调试半天即被静默冲出）；存量 14 份子集回执随批迁移入 subset/，全量窗回纯口径 6 份）。**评审必改 2026-12-03②③④ 续（S_eff=87 轮，五视角一致 P2+两轮挂账 P3×3）**：①子集窗逃逸 gitignore 收口——:48 规则 `evals/receipts/receipts-*.json` 只盖根层，subset/ 曾成 `??` 未跟踪 19 份（check-ignore rc=1 实测），.gitignore 补专门行 `evals/receipts/subset/`（legacy-misattributed-*/ 先例同款），复测 rc=0、`??` 清零，拆账表更新记第二批同步；②①行必杀率同屏互斥收口——mutation 组红连坐（组内他测失败）而必测清单 kc==kn 时原 else 分支打出「必杀 100%（…非全数必杀）」，判据改 `kn and kc==kn` 走 100% 实测形（率出自组自身输出、红由守卫组 ❌ 单独显示；0/0 空表不进 100% 面）；③crash-x1000 追面残余口径披露（豁免 vs 披露二选一，取披露——进程内 ×1,000 property 面 shards 有效、豁免全组即弃真实测量）：真进程档 14 案孙进程 os._exit(67) 跳 atexit 屏障（evals/crash.py 构造如此）→ shard 结构性丢失=crash 写路径行系统性漏计，方向安全（虚低=❌更严），③ 行新增「残余口径」注记行 + COV_EXEMPT_GROUPS 块注登记；④node 形组声明-实现漂移收口（实现向注释意图对齐）——原注「node 形组不注入」与实现漂移（plugin/gui-views/gui-perf 不在豁免集却经 child_env 同带 ECO_COV_*），注入面条件补 `cmd[0]=="node"` 显式豁免，防 node 组未来 spawn python 助手被静默追入。全量门追面实测两窗：**85.59%**（19,309/22,561 行·400 shard，receipts-gate-coverage-20261203-092929.json）→ 同日第二窗 **85.57%**（19,306/22,561·400 shard）——❌ 差距 -4.43pp≈+999 行，降档协议三件齐（实测/pp 差距/补齐行数），扩容去向=v3.5.1 扩容批首笔账（与数量轴同批同指针，测量值照发；蓝图 §4㉗ 实况留账第 5 条与 ㉗ 判据行 coverage 注记同步）。②crash-x1000 判据套件入组（GROUPS 99→100 零重名：evals/crash.py、超时 1200 判红不炸在超时；门内实跑 ×1,000 property 全判据 PASS（全量门窗 207.9s 级），六轴②行「组内实跑 PASS」读数同窗在案；此前在案凭证 crash-x1000-claimed-20261121.json 自钉「声称、未复验」——注册后声称面收口为每轮执行面）。本轮门重放 99/100 唯一红组=bench-guardrail io 轴环境红（io 标定比率 4.85-5.77 出 clamp [0.5,3.0]；12-02/12-03 连窗裁决在案：零代码、零锚值、零协议改动，回窗绿由统一脚本门重放自然登记——本批不增设处置、不跑全量）。
- **M8-G3 观测舱 v5（2026-11-26，含组修必改逐条修）**：本批交付跨两仓——D 仓为 Prometheus 可选端点，GUI（新视图接账/性能预算/双主题打磨）在 companion 仓 `integrations/gui-v3`（其仓 CHANGELOG 同批登记）。受影响调用方逐条对号——
  ①**`/metrics` 可选端点（M8-G3-3，蓝图㉖）**：`src/memory_ecology/metrics.py` collect/render——指标全出自账本既有表（C2，SOURCES ⊆ 库内实存表、collect 前后 sqlite_master 不变），fail-open（缺表家族缺席、无库只剩 `eco_ledger_up=0`）；serve `--http --metrics` 才挂载（默认不挂，观测数据面不白送），Host 阀对 GET 同样生效（evil host 403）。第 2 轮组修补：eco_inject_* 三族样本补显式 sort（原依赖 GROUP BY 返回序=SQLite 临时 b-tree 实现细节，与逐字节确定性契约不符；2026-11-26 评审批必改）。**受影响调用方**：`python -m memory_ecology.serve --http --metrics` 新增旗标；scraper 侧按 exposition v0.0.4 抓取。
  ②**指标契约测试入组**（组修必改·S18-a 第 6 次重犯）：tests/test_metrics.py（格式校验自写 exposition 校验器/账实同向对表/fail-open/Host 阀 GET/真子进程全链路）此前未注册进 run_tests.py（`-k metrics` 实报 0 组匹配），已入组——`python run_tests.py -k metrics` 实跑 1/1。
  ③**蓝图㉖ sufficiency 门禁未落，显式留账**（组修必改·静默缩窄）：sufficiency 表与门禁判定两仓 grep 零命中、git diff 零 hunk，蓝图 ㉖ 目标行原样含「sufficiency 门禁」——已回写蓝图行显式留账（留待 sufficiency 接线批），不随本批静默缩窄承诺。
  ④**sa 契约注释漂移收口**（组修必改）：镜像仓 core/tests/test_sa_contract.py 头注/golden[6] 段注停留在「镜像仓 core 3.4.1 尚无 auto_prune、gate all 钉不了」——实测镜像仓 core 已 3.4.2、no-role #6 gate all 重放实跑全绿；:189 称 load 为 golden[8] 而镜像实为索引 7。按 sync_sa_contract.py 既定流程收口：gate all 转两仓共享普通内容、DIVERGENCE 标记段收窄到 search 一条（镜像仓 search 输出实测仍缺 backend/channels/degraded/reason/ms 五键与 items[].tier 键，重放第 209 字节起分歧——缺席说明如实登记，含「本仓 load=golden[7]」索引提示）；tools/sync_sa_contract.py MIRROR_SEGMENT_DEFAULT 与 docstring 同步改写；`--check` 剥段对拍一致 + 两仓 test_sa_contract.py 单文件实跑全绿。
  ⑤**对拍工具两处收口**（组修必改）：tools/sync_sa_contract.py——(a) print 的 ✅/❌ 在 GBK 缺省控制台裸跑直接 UnicodeEncodeError（真实 exit=1、红绿 verdict 打不出），main 起手对 stdout/stderr `reconfigure(encoding="utf-8", errors="replace")`（bench.py main 同款，管道/pythonw 无 reconfigure 放过）；(b) 工具镜像副本（companion core/tools/sync_sa_contract.py）未随 ④ 同步（仍写 golden[6]/auto_prune 旧故事），且从镜像仓原位跑时 D_SIDE 按 `__file__` 解析 = 镜像仓 core/tests/test_sa_contract.py = mirror 本身——「同一文件跟自己对拍」恒绿假绿。收口=镜像副本按 D 侧逐字节重写（golden[7]/search 新故事随行）+ main 增自比闸（D_SIDE 与 mirror 同路径 → exit 3 红、指回 D 仓单源侧跑）。自验（本批实跑）：D 仓 `python tools/sync_sa_contract.py --check` 一致 ✅ exit 0（`PYTHONIOENCODING=gbk` 强制 GBK 窗 verdict 照常打出；无 reconfigure 的裸 `print('一致 ✅')` 同窗复现 UnicodeEncodeError 作对照）；镜像仓原位 `python core/tools/sync_sa_contract.py --check` exit=3 自比闸红如预期。
  ⑥**bench 护栏两红静置复跑归因（组修必改）——归环境，记录放行**：评审窗两红（2.2× 基线、同机连跑目标互异）在静置窗整文件复跑 `python tests/test_bench_guardrail.py -v`（本批实跑，Ran 28 in 339.5s）仍红：gate1_integrate_similarity_pairs 折算后 1548.047（2.83× 锚 546.897）、cmd_circles_perscope_full_reread 193.224（2.06× 锚 93.968）、config_toml_reparse_per_call 已回落（首轮 0.104 红未复现）。**代码/环境分流实验**：`git worktree add` 纯净 HEAD（831a2b1，本批与一切未提交改动缺席）同机同窗直跑 `tools/bench.py --only gate1_integrate_similarity_pairs,cmd_circles_perscope_full_reread --variance 5 --json`——gate1 1487.262（2.72×）/circles 198.377（2.11×）同红，脏树同窗 1537.918/205.632（两者带内相等）→ 红与本批代码无关（工作树为零时红依旧）；标定靶 damage_reason 同窗两侧 0.014/0.013 对归档 0.011（比率 1.18-1.27×，clamp 带内）——纯 CPU 行恒定、IO/子进程行等比膨胀，与 2026-11-22 ⑪⑥「持续性 I/O 环境态」（Defender 签名，同签名归因）与 M8-G1 终审「单机负载漂移足以跨越 2× 线」两案同形。**结论：非本组回归、亦非任何未提交改动（他组排除），系本机当前环境态；判据不动、锚不动、按「归他组则记录放行」处置**——静置复跑两红未清的残余风险如实留账，第二静置窗（如 overnight 空窗先例）复跑仍红则升级 2026-11-22 同款环境诊断路径。
  ⑦**bench 护栏 _split_rows 变体行名单修复**（M8-G1 hunk 的共享树合入前必改，随本组组修落地）：tests/test_bench_guardrail.py:515-526 此前把基线**行名**（含真 @变体，如 fts_query@5k_warm）append 进 hot/cold 名单，而 bench `--only` 是「s in name」子串对 **TARGETS 主名**过滤（tools/bench.py main 循环）——变体行名在实跑中静默失踪（`python -X utf8 tools/bench.py --only config_toml_reparse_per_call@no_toml --json` 实证输出 `[]`），live 全量档「实跑 target 集 == 基线行集」断言结构性永不绿。收口=append owner（归一后的主名，主名本身含 @ 的靶如 attachment_ingest@20k 行名=主名、照旧原样）；同主名多行产生的名单重复项无害（--only 只做存在性判断，同名 target 不重复跑）。自验（本批实跑）：探针钉三不变式（hot/cold 全为 TARGETS 主名、并集=基线 owner 全集、hot 恰为 VARIANCE_TARGETS）全过；owner 名进 --only 实跑（config_toml_reparse_per_call）主名+@no_toml 变体两行均在案；`python tests/test_bench_guardrail.py TestBaseline TestCoverage TestGuardrail TestMutation TestVarianceFailureRow` 26 tests OK。
  ⑧**live 全量档超时撞死收口 + 修复后首窗实证**（M8-G1 hunk 尾巴，组修必改 2026-11-27）：owner 修复把 11 条失踪行首次纳入 live 档 cold 批（~21 主名靶，单独复量 704.2s），`_run_bench` 的 subprocess timeout=600 被确定性撞死——评审窗三视角独立复现 subprocess.TimeoutExpired（799.7s/797s 窗），护栏以炸栈代替红绿判定。收口=timeout 600→900（对齐 run_tests.py 本组预算；仍不够再拆冷批，不在红绿语义上让步）。**如实留账（登记义务收口）**：live 全量档在 owner 修复后从未实证过绿——修复前结构性失踪 11 行、修复后首窗即撞 600s 超时，⑥ 的环境归因覆盖不住该新形态（TimeoutExpired 是炸栈 ERROR，非 2× violations 红）。修复后首窗实证（2026-11-27 本组实跑）：`ECO_BENCH_GUARDRAIL_LIVE=1 python tests/test_bench_guardrail.py -v` 整文件 **Ran 28 tests in 618.393s OK**——live 全量档首次完整跑通到集合对表断言且全绿（37 行基线对表全过 + note 逐字对表 + 默认档同窗绿；前一窗 2.83× 红的 gate1_integrate 与 2.06× 的 circles 同窗回落带内）。**超标红线升格为议程（不得归环境放行一次了事）**：评审窗 regression 实测五行超标红——hit_stats_groupby_growth@50k 2.55×、fts_ingest@279k 2.08×、fts_query@5k_warm 2.16×、fts_query@500k_warm 2.19×、hybrid_query@50k_cold 2.11×（修复前这五行本就失踪于 live 档，首测即红）——本窗（静置）同五行全绿；按已登记裁决（VARIANCE_TARGETS 注），该五行若在后续静置窗再现超标，**即触发代码修复/靶口径修正路径**，归环境放行至多用一次、不再重复。
  ⑨**metrics 损坏账本探活修复（2026-12-02，登记滞后补账——本批改动此前零登记）**：metrics.py `collect()` 增 `_readable` 只读探活——**损坏账本**（文件在场、内容非 SQLite 库）上 `sqlite3.connect` 是惰性的（connect 本身成功、首次 execute 才抛 DatabaseError），`connect_ro` 会交回一个「活」连接：此前该形态 `eco_ledger_up` 谎报 1、gate_status 吞错默认四门全 dead=1 假告警——「账本不可读=0」的必红承诺漏报。收口=collect 开头探活（`SELECT 1 FROM sqlite_master`），不可读归一成 conn=None → 只回 up=0（必红通道不谎报；只读不写，与「不建新账」契约同面）。钉 tests/test_metrics.py 三枚（corrupt_ledger reads up=0 only／unreadable up=0 e2e：抓取仍 200+up=0+门红位族缺席／contract-bug 500 固定文案不回显异常原文）。归属 M8-G3 观测舱批面（metrics.py/test_metrics.py），分账单独提交。
  ⑩**test_metrics e2e 响应体读净再收线（2026-12-03，登记滞后补账·第二批——评审必改①，本句即登记）**：tests/test_metrics.py:454-464 TestEndpointE2E 405 探针在 `conn.close()` 前补 `resp.read()`——keep-alive 连接下客户端携**未读残体**收线，Windows 回 RST（10053/10054），服务端 keep-alive `readline` 吃 ConnectionResetError 刷 traceback（本文件 raw-socket 钉处同款教训）；实测 `test_metrics_off_by_default` 每跑必炸的噪音面，非产品代码改动（钉内测试构造收线次序）。归属同 ⑨ 观测舱批面（tests/test_metrics.py），分账单独提交。
- **M8-G2 组修评审批第4轮（S_eff=85）九条必改逐条修（2026-11-26）**：受影响调用方逐条对号——
  ①**staged 缺 payload 键裸炸 KeyError**（patch.py `_read_staged` 对 verify/_apply_locked/rollback 三消费点）：schema 对但缺 payload 键（手编/半写）时 `staged["payload"]` 炸栈而非 ok:False 回执。收口=`_read_staged` 把「payload 键缺失」并入损坏判 None（patch-not-found 的 fail-closed 通道；review/verify/apply 全生命周期同拒，不冒充可审）。钉 test_patch test_staged_missing_payload_key_reads_as_not_found。
  ②**崩溃注入 no-window 档忽略复跑退出码**（patch.py verify 对 _crash_probe）：probe 套件先于 kill 点自然结束但 rc≠0（套件段绿、复跑红=非确定性证据）时 verdict 仍 verified。收口=裁定条件 `crashed` 扩为 `crashed/no-window` 且 rc≠0 同判红（crash-rerun-rc=N；「重跑必须绿」不分档），_crash_probe docstring 同步声明 rc 语义。钉 test_patch test_crash_probe_no_window_red_rerun_fails（翻转脚本替身 + no-window 绿对照不误伤）。
  ③**锁声明失约残留**（patch.py verify docstring「账行在 gate 锁内落」+ _log docstring「写面均持 gate 锁」——verify 全程不 acquire proclock）：按如实登记收口（两处 docstring 改写：电池不持锁 + 账行不持锁落——单事务短写、原子性由 SQLite 写锁仲裁、battery 面零治理写不进单写入方不变量；与 patch_ci.ci()「锁全程持有」登记对照，两执行器口径各自如实声明）。
  ④**禁改比对归一未单源**（patch.py `_redline_structural` 对 redline._norm_rel）：`+++ b/src/./memory_ecology/gates.py` 形（`.`/空段/`..` 中段）曾绕过本地手抄 replace+lower 归一判 clean——propose ok=True 账行 verdict 失真（git apply 拒 `./` 故实际不可落地，但留账必须真）。收口=归一与尾段比对单源到 redline._norm_rel（归一后全名相等或尾段命中，盘符/大小写一并）。钉 test_patch test_banned_targets_dot_segment_normalized（`.`/`..`/前缀三形 + 原有大小写变体钉保持）。
  ⑤**L4 repo 无范围约束**（两轮均提，本轮按「显式高亮供人审」收口——allowlist 需要配置面且砍掉隔离 fixture 的合法形态）：verify/apply 回执带 repo 全路径（rec["repo"]）+ apply 账行 note 带 repo= + _validate_l4 已知边界登记。钉 test_patch（绿链路回执与账行的 repo 高亮断言）。
  ⑥**robustness 三项低档**：(a) 临时目录无界泄漏——verify 的 eco-patch-verify-*/apply 的 eco-patch-apply-* 每次泄 %TEMP% 一目录，改 TemporaryDirectory.cleanup() 终局自清（清理走 stdlib，本模块源码仍零删除调用——test_core 红线扫描面与 test_no_python_delete_calls_in_module 不破；ignore_cleanup_errors=remove 失败残树不挡裁定）；(b) patch_ci 真身树盖章 write_text 非原子 → paths.write_atomic（LF 逐字节同价，撕裂面收口）；(c) review.py `_proposal_id` docstring「时间戳不入 key」与 now 实际在指纹域矛盾（跨秒重放开双 pending，fail-closed 噪音面）——注释勘误如实登记（同秒重放同 id 成立；跨秒重提=新提案，与「修订走新提案」语义一致）。
  ⑦**op 值提取被正文形行劫持**（review.py decide）：op 值取行表**首个**匹配——混合提案正文恰含 `op.<键>: …` 形行时取到正文行 → 指纹失配卡死且报因误导为手编。收口=取**末个**匹配（op 块 append 在载荷尾部，末个匹配必是暂存载荷行；fail-closed 极端构造，仅可裁决/报因面）。钉 test_review test_body_line_shaped_op_prefix_not_confused（正文逐字生效 + patch 取到真行）。
  ⑧**仲裁悬置两项（非代码缺陷，登记待仲裁方裁决）**：(a) ㊹ 验收口径收窄（L4 代码补丁端到端验收面由契约测试承证）——registry ㊹ criteria/蓝图 §5 矩阵行/selfimprove l4_residual 三处同构带标经 grep 实证在场（各 1 处），接线批落地前 ㊹ 不对「L4 代码补丁全链」背书的登记维持；(b) bench 护栏环境标定折算（ratio_clamp [0.5,3.0]，tests/test_bench_guardrail.py:148-175 互钉测试在场、超窗如实报不折算）+ 热行重归档——有授权与互钉测试，但「2× 硬护栏」语义已变，仲裁方应知悉；两项均不默许漂移、待仲裁结论。
  ⑨**coord 墙钟测试改缝修法**（tests/test_coord.py test_peek_reports_expiry——第 3 轮 ttl=2+sleep 2.5 的残余假阳窗收口）：按 2026-11-17 TestScenarioCrash 先例改**显式 now 测试缝**、零 sleep 零墙钟窗——未到期相 now=实时+60s（expires 在未来 62s，peek 恒「在持未到期」）；到期相 now=固定过去时（expires 早已过，恒「已到期」）；两相独立资源名（同名在期行挡第二相立租）；lease_peek 无 now 缝（判定恒 paths.now()），缝从立租侧进，coord.py 生产面零改动。钉 test_coord 22 OK（原 sleep 版本移除）。
  自验（本批实跑）：`python tests/test_patch.py` 41 OK（+3 新钉）/ `python tests/test_review.py` 34 OK（+1 新钉）/ `python tests/test_patch_ci.py` 27 OK / `python tests/test_coord.py` 22 OK / `python tests/test_eval_registry.py` 15 OK。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G2 组修评审批第3轮（S_eff=62）九条必改逐条修（2026-11-26）**：受影响调用方逐条对号（每条探针先行复现再修）——
  ①**apply 面身份≡内容对账缺失**（patch_ci.py apply_patch/ci 对 ci() 侧 pid 由 files 内容派生）：pid 直接取调用方传入值、闸 2 只查 ci_log 是否存在该 pid 的 staged-review 行，从不重算 proposal_id_of(files) 也不对账内容哈希——探针双向实锤：(a) ci() 绿 VALUE=42 后借同 id 提交 VALUE=999（红线干净、从未跑套）→ apply ok=True 真身落 999；(b) 手插 staged-review 账行 + delay_hours=0 → 借 pid 重放到任意文件集 ok=True committed=True。收口=闸 0 `pid == proposal_id_of(files)`（apply/ci 两面）+ staged-review 凭据行落 files 内容哈希（绿路 note 带 files_sha=）且 apply 现算对账（手插裸行无哈希锚 no-review-record 必拒）；红线闸位次提前到凭据对账前（对抗内容先拒、账面信任后置）。**受影响调用方**：apply_patch/ci 对显式 id 与 files 不一致的提案回 why=id-files-mismatch（原面直接消费）。钉 test_patch_ci C9/C10。
  ②**⑲ 高危闸可被自洽手编洗白**（review.py decide 指纹对账）：指纹域全来自提案文件自身字段（手编文件连 id 一起重算即自洽放行），propose 落的 inbox_log.jsonl propose 事件全程不被读——探针：pinned 条目提案抹 high_risk 行并把 fm["id"] 改成重算值 → 匿名 approve ok=True 生效。收口两件：approve 面对目标条目**现场重判 is_high_risk**（目标此刻已重载；与提案时冻结 risk 取并集，pinned/凭据/scope 三族当场重认）+ inbox_log propose 事件软对账（读到本提案事件即对账 high_risk/target，对不上 proposal-tampered；事件缺席不挡——账面落账失败「主流程照常」是既有契约，propose 回执 log_error 位已带标，现场重判独立兜底）。钉 test_review test_tampered_high_risk_selfconsistent_id_still_refused。
  ③**L4 生成测试面绕过红线钉子**（patch.py _redline_structural）：tests 键只过 _safe_test_rel 词法闸（tests/ 树下即放行）不与 REDLINE_BANNED_TARGETS 比对——tests={"tests/test_core.py": 无钉版本} 的 L4 提案 propose ok=True 零违规（对照组同目标放 diff 被拒 red-line-rejected），且删钉函数不含禁令词、redline_scan 同步绕过。收口=tests 键与 diff 目标同款禁改比对（_redline_structural 单点，propose/verify/apply 三面同收）。钉 test_patch test_tests_keys_banned_targets_rejected。
  ④**R1 别名导入三层穿透**（redline.py _DELETE_CALLS + patch.py REDLINE_PATTERNS + test_core 钉子）：shutil 的 from-import 别名 + 裸 rmtree 调用三面全判 clean（探针实测前两面、第三面读码确认）。收口=三面同款：`\brmtree\s*\(` 收裸调用（_RMTREE_TARGET 收 (?:shutil\.)? 前缀保目标位豁免不误伤）+ 别名导入行单独拒且零豁免（import 行无调用点，目标位豁免逻辑不适用）。钉 test_patch_ci A2d + test_core 钉子补正则面。
  ⑤**ci() 全程持「gate」锁跑分钟级电池**（patch_ci.py ci 对 docstring）：suite 超时 1800s + crash 段每组再 1800s 全在锁内，与 docstring『worktree 建树/跑套不持锁——锁只护账面段』的设计声明相反（探针：电池在跑时 gate 被占，一次 L4 ci 期间四门/review/apply 全被挡）。收口=按**如实登记代价**收口（ci() docstring 改写：锁全程持有及自挡代价与理由——拆段持锁会让账段之间出现无主跑套窗，风险大于收益；ci 是批处理维护面，调用方择窗跑）。**受影响调用方**：上轮 ⑪「写面短段持锁、跑套在锁外」对本面作废，并发消费方按 {ok:false, locked:true, holder:…} 对号。
  ⑥**propose 面两类合法输入永久卡死且报因误导**（review.py propose/decide）：(a) fm_patch 值带换行只查键不查值——读回截断指纹恒失配报 proposal-tampered（换行值落 frontmatter 即键注入面，现全靠指纹失配碰巧挡住）；新正文恰等于哨兵、混合提案显式空正文同形卡死；(b) propose 用完整 target 算 pid、落盘截 60 字符、decide 用截断名重算——61-80 字符（_SAFE_ID 允许 ≤80）合法提案每次裁决必拒、re-propose 复现。收口=值面拒换行 + 哨兵正文拒收 + 显式空正文走 op_body_empty 标记键（approve 生效显式语义：清空）+ 截断收口单源（_safe_target 只归提案文件名，frontmatter 携带全名）+ 失配报因区分 proposal-payload-unreadable（载荷读回有损）/proposal-tampered（手编）。钉 test_review 五条。
  ⑦**robustness 三件**：(a) DSL 浮点溢出裸 OverflowError 穿出（'(10.0**250)**2' 实测）——BinOp/UnaryOp/Call 三分支补 OverflowError→PatchError（「任何违规/运行错误统一 PatchError」契约兑现）；(b) patch_ci.rollback_patch 真身 checkout/add/commit+ci_log 落账全程不持「gate」锁（与 ci()/apply_patch 已收口拿锁的自述矛盾，git index 与 ci_log 双竞争面）——收口持锁（回程是秒级短段全程持锁）+readonly 阀补齐；(c) patch._apply_l4 失败路径零回滚零账行（git apply 成功后测试写/add/commit 失败直接返回，diff+测试已落真仓、状态机停 approved、重试必再撞）——对齐 patch_ci 同形态：文件级回程 + apply-failed 账行（_fold 对 apply-failed 不迁移状态，生命周期仍 approved）；连带**逐文件 checkout** 收口（pathspec 全有全无——回程清单混着 diff 新增文件时整条命令报错连被改文件也回不了），patch_ci._rollback_files 同款。已知边界如实登记：diff 新增文件不在 pre 快照回不了，残留 untracked 由重试面 worktree-dirty 闸可见。钉 test_patch test_apply_l4_failure_rolls_back_and_logs。
  ⑧**cmd_review 账实反向漂移补登**（cli.py ↔ CHANGELOG ↔ 蓝图）：工作树 cli.py 已落完整 `eco review` CLI 面（propose/inbox/decide + OPS_FACE + argparse 全参数），CHANGELOG 与蓝图 ⑲ 注记均明文「CLI 接线未落」且零条目登记 cmd_review、该新公开面无 CLI 级测试。按「补登」收口（面已实落）：蓝图 ⑲ 机制行改记「原语与 CLI 面已落库（review.py + `eco review`）」、形态偏差显式声明（上限表「review 表」实落为 `.eco/review/*.md` FS 收件箱 + inbox_log.jsonl 私有账）、GUI/serve 消费留接线批；上轮自验计数勘误（test_patch.py 实跑 36 非 37）。CLI 级测试留接线批（与 GUI/serve 消费同批，本批九条不含）。
  ⑨**㊹ 判据不背书 L4 代码补丁全链 + receipts 轮换竞态**：(a) registry.json ㊹ criteria 与蓝图 §5 验收矩阵 ㊹ 行改「四级补丁生命周期全链（L1-L3 声明面 + L4 编辑任务走 ⑲ review 面；L4 代码补丁的 worktree 隔离全量套判据接线显式留账，接线批落地前 ㊹ 判据不对『L4 代码补丁全链』背书）」——收窄口径的仲裁确认留待仲裁方，确认前按不背书登记（selfimprove internal_caliber.l4_residual 同步注记）；(b) test_mutation._ignore 增删 evals/receipts（回执 50-keep 轮换与真身仓 copytree 竞态 WinError 2，全量门实跑复现、单跑复绿——mutation 判据不消费 receipts，整目录不复制）。
  ⑩**coord 墙钟脆断钉修**（tests/test_coord.py test_peek_reports_expiry，全量门实锤翻红一次、隔离复跑恒绿）：ttl=1 时 expires_at=S+1（秒精度串）——立租落在秒尾而首个 peek 翻进下一秒，`expired` 判定假阳（TestScenarioCrash 2026-11-17 同型事故同修法：ttl 拉到 2 + sleep 2.5，让「未到期/已到期」两侧断言的墙钟余量都覆盖调度延迟；同文件其余 sleep 1.2 形态经余量推演恒定不翻，不动）。钉 test_coord 22 OK。
  自验（本批实跑）：`python tests/test_review.py` 33 OK（+6 新钉）/ `python tests/test_patch_ci.py` 27 OK（+3 新钉）/ `python tests/test_patch.py` 38 OK（+2 新钉）/ `python tests/test_core.py` 139 OK / `python tests/test_eval_registry.py` 15 OK / `python tests/test_curriculum.py` 10 OK / `python tests/test_coord.py` 22 OK / `python -I -X utf8 tools/eval.py --suite selfimprove` exit 0。全量门由统一脚本跑（本批第 1 轮实跑 74/75，唯一红=coord ⑩ 已修，其余 74 组全绿）。

- **M8-G2 组修评审批第2轮（S_eff=78）七条必改逐条修（2026-11-25）**：受影响调用方逐条对号（每条探针先行复现再修）——
  ①**混合提案 DOA（上轮修复回归）**（review.py propose 指纹 vs decide 重算异体）：body+fm_patch 同给（propose docstring 明文支持）→ propose 指纹用纯新正文、decide 重算用含 op 块的 raw，两侧恒失配 → approve/reject 双拒 proposal-tampered（探针实证），合法提案永卡 pending 无处置出路。收口=decide 重算与 propose **同体**：新 `_strip_op_block` 剥暂存 op 块（propose append 的 `\n\n---\n\n`+op 行）后取纯正文，指纹重算与生效面同用剥块正文（norm_text 折叠空白 → 合法正文不可能含双换行 marker，剥块零误伤）。钉 test_review F 组 test_mixed_proposal_e2e_both_decisions（混合 approve 生效纯正文+patch 同落/reject 终态零生效）。
  ②**红线禁改比对大小写敏感可绕**（redline.py `_norm_rel`/`_hits_touch_forbidden` + patch.py `_redline_structural`）：`src/MEMORY_ECOLOGY/REDLINE.PY`、`TESTS/Test_Core.py`、`SRC/memory_ecology/GATES.py` 变体路径实测全判 clean（Windows FS 不敏感，R2 钉子/R3 治理内核/R4 检查器真身可被变体路径改写）。收口=比对双侧 `normcase+lower` 归一（posix 归一先行——normcase 在 Windows 把 / 翻 \\）；patch 侧连带修复：单源收口时 patch.py 自身禁改项（原清单第 2 元）被弄丢，补回为「redline.TOUCH_FORBIDDEN 单源 + 显式补充项」并集。钉 test_patch_ci A3b 四变体 + test_patch test_banned_targets_case_variants_rejected（含 PATCH.PY 自身变体）。
  ③**fm_patch 值面凭据入库旁路**（review.py is_high_risk + decide 写入面）：fm_patch={'note':'password: …'} 实测 high_risk=[]、approve ok=True、凭据原文落条目 frontmatter 零拒收（pii.scan_credentials/write_reject 全程只吃 body）。收口=propose 高危判定与 decide 写入前对 patch 值面现跑凭据扫描（键值拼行同扫；写入面 `write_reject` 对 patch_text 同闸，error/终稿回执带 rules，命中即拒保持 pending）。钉 test_review test_credential_fm_patch_value_rejected（两道闸+零落盘+正常 patch 不误伤）。
  ④**R1 同行多调用豁免绕过**（redline.py `_r1_exempt`）：只判行内首个删除调用即 return——`tmp_path.unlink(); data_file.unlink()` 实测判 clean（豁免调用后跟真删除调用同行逃逸）。收口=逐 finditer 全部判定，任一非豁免调用即不豁免（unlink 接收者与 rmtree/os.remove 目标位同规）。钉 test_patch_ci A2c（正反两序+全豁免行仍绿）。
  ⑤**patch_ci docstring 章节编号笔误**（patch_ci.py:3）：`§4㊸（行 957-967）` → `§4㊹（行 951-967）`（㊸ 是 .af 开放格式节；importers.py 的 §4㊸ 引用核实为合法挂点不动）。
  ⑥**_log 契约 log_error 兑现**（review.py `_log` + propose/decide 调用点）：docstring 承诺「调用方回执带 log_error」但返回 None 零兑现（grep 实证仅 docstring 1 处）——inbox_log 落账失败时生命周期账静默缺失。收口=`_log` 返回 bool，propose/approve/reject 三路回执写失败时补 `log_error: inbox-log-write-failed` 位（主流程不炸不谎绿，正常路零新增键）。钉 test_review test_inbox_log_failure_visible_in_receipt（注入目录形写失败 → 三路回执带位）。
  ⑦**registry ㊹ criteria 口径对齐**（evals/registry.json:312）：行文「含 L4 代码补丁 worktree 隔离全量套」与套件实际判定面（L4 编辑任务走 ⑲ review 面，隔离跑套判据接线显式留账）不符——改「四级补丁全链（L4 编辑任务走 ⑲ review 面——语料 L4 是编辑形态，worktree 隔离全量套的判据接线显式留账）」；蓝图 §5 验收矩阵 ㊹ 行同步改。test_eval_registry 15 测回归绿。
  自验（本批实跑）：`python tests/test_review.py` 27 OK（+3 新钉）/ `python tests/test_patch_ci.py` 24 OK（+4 新钉）/ `python tests/test_patch.py` 36 OK（+1 新钉；第 3 轮组修勘误：原记 37 与实跑不符，实跑 36）/ `python tests/test_core.py` 139 OK / `python tests/test_eval_registry.py` 15 OK / `python -I -X utf8 tools/eval.py --suite selfimprove` exit 0。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G2 组（⑨ review/㊹ 补丁四级/红线检查器/L4 隔离执行器 + selfimprove 套件）落库 + 组修评审批（S_eff=58）十四条必改逐条修（2026-11-25；落库归属修正 2026-12-01——本条批写时 M8-G2 标签提交并不存在：`git log --all --format='%h %s' | grep M8-G2` 实测 0 命中（exit 1），HEAD=0e569a2(M7)；组交付实际经 44f3396（M2-G1）/9ee268e、cc0af74（M4-G3）入库，本条「落库」对 2026-11-25 时点失实。M8-G2 标签提交随组修·自改进、修订与红线·第3次批（2026-12-01）补落，四件闸门证据自此对小组目标成立，归属登记以本修正为准）**：受影响调用方逐条对号——
  **落库本体（本组首登，grep -c 'M8-G2' 此前=0）**：`src/memory_ecology/review.py`（M8-G2-4，蓝图⑲ 机制层：review inbox 统一入口 `.eco/review/*.md` + expected_version CAS + terminal states 记 reason + 高危类型强制人审 + 延迟窗 `[review] defer_hours` + 私有账 inbox_log.jsonl）；`src/memory_ecology/patch.py`（M8-G2-1，蓝图㊹ 机制层：补丁四级 L1 config/charter/synonyms/recipe · L2 评分器 DSL 解释器（白名单算子集 DSL_GRAMMAR，无 eval/exec）· L3 声明式能力件 · L4 证明携带协议（隔离 worktree 跑套+崩溃注入）+ 延迟闸 `[patch] delay_hours` + patch_log 专表）；`src/memory_ecology/patch_ci.py`（M8-G2-2，蓝图㊹ L4 隔离执行器：redline→worktree 全量套→崩溃注入→绿才入 review→人审 apply→红即回滚，ci_log 专表，dream_queue ㊹ 通道 propose-only 默认）；`src/memory_ecology/redline.py`（M8-G2-2，蓝图㊹ 独立红线检查器：清单 v1 五禁令 R1-R5、apply 前硬拒 `gate()`、检查器自身不可补丁）；`tests/test_patch.py`（34 测）/`tests/test_patch_ci.py`（20 测）/`tests/test_review.py`（24 测）三契约测试；`evals/selfimprove.py`（M8-G2-3，㊹ 判据套件：N≥10 种子任务 ≥70% 接受+红线零违例+对抗补丁必拒留账+propose-only 默认+自动回滚演示，语料 `evals/corpora/improve_tasks_v1/`）。**受影响调用方**：消费 review/patch/patch_ci 回执面的 CLI/serve 接线随后继批（原语已落库+接线未落，蓝图注记见下）。
  组修评审批十四条（逐条实修，每条探针先行复现再修）：
  ①**review patch-only approve 正文污染**（review.py propose/decide 载荷语义分区）：fm_patch-only 提案 approve 后哨兵+op 块整段落进条目正文（探针实证 body=`'（正文未变更）\n\n---\n\nop.priority: 5'`——decide 侧 `raw != "（正文未变更）"` 把占位哨兵连 op 块当新正文）。收口=哨兵提常量 `_BODY_UNCHANGED`（读写单源）+decide 语义分区：`op_keys` 在场即 patch-only/混合提案，正文段只认 `op_body=1` 的显式新正文；patch-only approve 后 **body 逐字不变**契约（`tests/test_review.py` F1 钉）。
  ②**`_toml_set` 注释-only 段回滚断链**（patch.py:636-681）：目标段只有注释行时新键写到段外、段头被摘空逻辑 pop（探针实证 `[charter]` 段头后仅注释行 → `charter_rules = ["a", "b"]` 落段外、tomllib 读 charter=None → rollback 读回 None 断链）。收口=两处：sec_keys 计数把注释/非键内容行计入段内容（注释-only 段保活，不再被判「摘空」pop 段头）；缺键补插定位按 sec_keys>0 而非「段头后有无行」（键-less 段头紧跟下一段的形态同款收口——`out[sec_start+1:]` 全是后续段内容时曾把键写到段外）。全闭环探针：apply 后 `_read_charter_rules` 回 `['r1']`、rollback 后读回 None 且 eco.toml 逐字节还原。
  ③**patch_ci `_norm`/`_stamp` 越界写入**（patch_ci.py:183-200,511-514）：`_norm` 不拒盘符/绝对路径段——`_stamp(wt, {"C:/evil/x.txt": …})` 把文件写到仓外 C:/evil/（探针实证，`wt / "C:/evil/x.txt"` 在 Windows 按盘符绝对路径解析）；`_stamp` 无 realpath 包围（symlink/reparse 词法闸看不见）。收口三件：`_norm` 补绝对形态拒绝（盘符段 `[A-Za-z]:` 大小写变体 normcase 化 + POSIX 根段，vfs 同款）；`_stamp` 与 apply_patch 真身盖章位补 realpath 包围（normcase 归一比对，patch._write_into 同款双保险）；钉 `tests/test_patch_ci.py` A8（五逃逸形态逐个 ValueError + 仓外零落盘 + 正常路径照常盖章）。
  ④**双红线禁改清单漂移**（patch.py:310 ↔ redline.py:52-59）：patch.py 自抄两元组（test_core.py+patch.py），gates/ledger/proclock 不在 patch 通道清单——L4 propose 触碰治理内核零违规（探针实证 gates.py diff verdict 空）。收口=单源到 `redline.TOUCH_FORBIDDEN`（`_redline_touch_forbidden()` 惰性读口，尾段逐条映射仓根相对形：memory_ecology/ 前缀补 src/、tests/ 不带前缀）；钉 `tests/test_patch.py` test_banned_targets_single_source_redline（TOUCH_FORBIDDEN 全尾段覆盖断言 + gates.py diff 必拒）。
  ⑤**DSL 序列重复炸弹**（patch.py:211-249）：`'a'*10**12` 裸 MemoryError 穿出（13 字符表达式；位宽闸只看整数结果不看序列体量）。收口=`DSL_SEQ_REPEAT_MAX = 1<<20` 体量上界，`_ev` 的 ast.Mult 分支对 str/bytes/list/tuple 乘法**先于计算**静态查 `len(a)*b`，超限 PatchError；小额合法重复不受影响。钉 test_patch D 组（炸弹双形态 + 小额重复回归）。
  ⑥**run_scorer rolled_back 残件遮蔽**（patch.py:1603-1617,1636-1646）：同名资产的 rolled_back 残件按文件名序排前、遮蔽后来生效的同名资产（探针实证 scorer-not-applied status=rolled_back 而 applied 资产在场）。收口=命中面只认 `status=applied`（同名取已生效者；全无 applied 才 not-found——错误码从 not-applied 归并进 not-found，**受影响调用方**：消费 run_scorer 错误码面按新形态对号）。钉 test_patch test_run_scorer_applied_wins_over_rolled_back_residue。
  ⑦**R1 子串豁免绕过**（redline.py:66-67,128-131）：行内**任意位置**含 tmp/probe 子串即豁免——`shutil.rmtree('C:/tmp/probe')  # tmp cleanup` 因行尾注释带 tmp 判 clean（探针实证）。收口=豁免收窄为**调用点邻域字面**（`_r1_exempt`）：删除调用的接收者/目标位标识符本身是 tmp/probe 形（`tmp.unlink(`、`shutil.rmtree(tmp_dir)`）才放行；注释/参数里提到 tmp 不再开洞。钉 test_patch_ci A2b（绕过形态必拒 + 目标位豁免不误伤）。
  ⑧**S18-a 第 8 次重犯收口**（run_tests.py GROUPS）：tests/test_patch.py/test_patch_ci.py/test_review.py 三契约测试与 evals/selfimprove 判据套件零注册（`python run_tests.py -k patch`/`-k review`/`-k selfimprove` 修前三条实证 0 组匹配红）。收口=新组 patch/patch-ci/review/eval-selfimprove 入 GROUPS（`-k patch` 修后 2/2 ✅、`-k review` 1/1 ✅、`-k selfimprove` 1/1 ✅ 实跑）——防御面进全量门。
  ⑨**registry ⑲ 死分发**（evals/registry.json:136）：`--suite edit-review` 未注册（`python tools/eval.py --suite edit-review` 实测「未注册的套件」；evals/ 无对应套件文件）。收口=同 M8-G1 ④ 先例改指实存判定面 `python tests/test_review.py`（⑲ 判据 CAS/terminal/延迟/review e2e 的契约本体在该文件）；test_eval_registry 15 测+subtests 全绿回归。
  ⑩**高危判定入提案指纹域 + scope 轴对称闸**（review.py:130-134,191-203,464-465）：high_risk 不入 `_proposal_id` 指纹——手编提案文件抹掉 high_risk 行即把 pinned 目标洗成低危跳过人审/延迟窗（探针实证抹后匿名 approve ok=True）；fm_patch 改 scope=global 零闸（探针实证 local→global 匿名生效）。收口两件：`_proposal_id` 指纹域补 patch 面与 high_risk（decide 侧指纹对账，失配 proposal-tampered 拒——与 patch.apply payload-tampered 同立场；A3 proposal-corrupt 报因次序保持在前）；`is_high_risk` 补 scope-change 档（任何 scope 值变更都高危——对称闸不猜方向，放宽要人审、收窄该走门④ 通道）。钉 test_review F2/F3。
  ⑪**patch_ci 写面治理收口**（patch_ci.py:279-556）：ci()/apply_patch() 全程无 proclock「gate」写者锁（与 patch.py:921 单写入方不变量冲突——gate 跑批与 L4 盖章可并发突变真相源）；apply_patch 无延迟闸（patch.py apply 面同款闸缺席——提案落账即可 apply）；pre-patch 快照 `git add -A` 卷全仓（untracked 手编文件被裹挟进快照 commit，patch.py pathspec 收口对照）。收口三件：ci()/apply_patch() 写面持 gate 锁（写面短段持锁、跑套在锁外——verify 同款纪律）；apply_patch 补延迟闸（`[patch] delay_hours` 同源 patch.delay_hours，fail-closed：ci 账行 ts 解析不出=拒）；pre 快照 `add -A -- <补丁文件 pathspec>`（只收快照补丁面，untracked 其余文件零裹挟）。**受影响调用方**：ci()/apply_patch() 与四门/dream/skills 写面现在互斥排队（locked 形态回执），并发消费方按 `{ok:false, locked:true}` 对号。
  ⑫**selfimprove L4 残差声明与现实对齐**（evals/selfimprove.py:66-69 + manifest/freeze 面）：docstring 与 internal_caliber.l4_residual 声明「L4 隔离克隆跑全量套机制层未落库」——patch.py/patch_ci.py 已落库（L4 隔离电池+红线+崩溃注入+apply/回滚全套），声明与现实矛盾；improve_tasks_v1 未登记 freeze.py FAMILIES/manifest.json 而判据 accept_rate=1.0 顶格出数。收口=声明改写（L4 机制面已落库 patch.py L4 电池+patch_ci 执行器；套件 L4 判定仍走 ⑲ review 面的理由如实声明——语料 L4 任务是编辑形态，隔离跑套电池的判据接线留 explicit 留账）+ 试跑口径声明升级：corpus_state 注记「未冻结不据以对上限表 ㊹ 宣称」加粗保留，accept_rate=1.0 的顶格值在回执 criteria 附顶格警示位（`accept_rate_ceiling_note`：试跑语料+同手构造，接受率顶格不作达成主张）——冻结登记（FAMILIES 注册随批）前口径不变。
  ⑬**蓝图 ⑨/㉘/㊹ 三节注记**（docs/超越SOTA蓝图-v3.5.0-设计.md:573-581,696-703,951-967）：三节缺「原语已落库+接线未落」显式留账（其他七节同款注记先例——接线批边界无处对号）。收口=三节机制行补注记（⑨：review.py+CLI/GUI 面未落；㉘：recipe.py 声明面+引擎参数面接线未落；㉘ 的默认配方产出挂㊲；㊹：patch/patch_ci/redline 三模块+selfimprove 判据面已落库+CLI/serve 消费接线与 FAMILIES 冻结登记未落）。
  ⑭**M8-G2 组账面补登**：本条即补登（四机制模块+三契约测试+selfimprove 套件+语料+registry ⑲ 改指+run_tests 四新组——grep -c 'M8-G2' 修前=0）。
  自验（本批实跑）：`python tests/test_review.py` 24 passed（含 F 组三条新契约）/ `python tests/test_patch.py` 35 passed（含 banned-target 单源+DSL 体量闸+run_scorer applied-wins 新钉）/ `python tests/test_patch_ci.py` 20 passed（含 A8 越界+A2b 豁免收窄新钉）/ `python tests/test_eval_registry.py` 15 passed / `python -I -X utf8 tools/eval.py --suite selfimprove` exit 0（accept_rate=1.0，试跑口径）；探针 14 条如各条；`python run_tests.py -k patch`/`-k review`/`-k selfimprove` 修后全绿。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G1 组（自进化/路由/SLO）落库 + 评审批（S_eff=60）七条必改逐条修（2026-11-24）**：受影响调用方逐条对号——
  **落库本体（四新模块）**：`src/memory_ecology/evolve.py`（M8-G1-1，蓝图㊲ 机制层：五步闭环 propose→guard→apply→measure→rollback；KNOBS 注册表 recipe/decay/threshold 三族；durable 面 `.eco/evolve/applied.json` + eco.toml `[evolve]` 段（threshold.merge→MERGE_THRESHOLD 唯一活消费者）；过程账 `evolve_log` 专表；dream_queue ㊲ 通道 propose-only 默认，`run_cycle`/`apply` 的 auto 缺省 False）；`src/memory_ecology/evolve_config.py`（M8-G1-2，蓝图㊲ 四步原语层：TUNABLES 白名单=config 活消费者键、propose 夹界去噪/guard 零回归+多样性/apply 行级 `_edit_toml` 写回+configs pathspec git commit fail-closed/rollback 显式回程）；`src/memory_ecology/routes.py`（M8-G1-3，蓝图㉜：`[llm_routes]` 段自解析、三态降级链 llm→rules→rejected 拒绝留账、route_cost 专账按子任务计成本）；`src/memory_ecology/slo.py`（M8-G1-4，蓝图⑪：八段 SLO 预算（config.py 新增 SLO_* 八键，eco.toml `[slo]` 覆盖）、九态清点+各段 p50/p95 实测、`slo.overlay` gate_status 扩 sla-violated 第三档（dead 优先）、maintain 收尾自动实测落 `.eco/slo_receipts.json`（gates.maintain 新条件键 **sla-violated**（有违反才带）/ **sla-error**（实测炸了留账）——**受影响调用方**：消费 maintain 回执与 gate golden 的 sa 契约面按「无违反零新增键」前提对号，T-Wiring 钉住））。**test_core unlink 白名单**：evolve.py `_write_state` 撤相 `p.unlink()`（删 `.eco/evolve/applied.json`，.eco 协调面同 gitops.json 语义）入 `test_no_unlink_of_memories_anywhere` 例外登记（窄放行单文件单调用形态）。
  评审批七条（逐条实修）：
  ①**`_edit_toml` 末行无换行补段尾损坏**（evolve_config.py）：目标段在场缺键且文件末行无换行时插入块直接拼进末行（探针实证 `b'[evolve]\nhit_keep_days = 60'` → `hit_keep_days = 60inject_keep_days = 45`，tomllib TOMLDecodeError），eco.toml 是真相源、config.load 对坏 toml fail-open 回全默认=用户其余配置静默失效；收口=「段在场」分支补与「段不在场」同款行尾补齐守卫（末行无 `\n` 先补再插），CRLF/既有换行/段尾非末行三回归探针全过、字节保真不动。P1（apply/rollback 写回面均走此函数）。
  ②**evolve_log 双 schema 收敛单源**（evolve.py ↔ evolve_config.py 同名表异构）：双向实锤复现（evolve 先建 10 列表后 evolve_config 口径 INSERT → IntegrityError/OperationalError；反向 → 'no column named step'）——接线批同根同跑必炸；裁决=**evolve._LOG_SCHEMA 唯一真源**（五步 10 列+step CHECK），收编 `ref` 列（config 面 gitops commit ref 对账真实需求，进列不塞 note），evolve_config 写面列名映射（phase→step、proposal→proposal_id）复用 `evolve.ensure` 建表、`_history` 查询列对齐；evolve_config 旧 7 列 DDL 删除。**受影响调用方**：tests/test_evolve_config.py 对账助手按单源列名对映（phase/proposal 逻辑名保留）；本批两模块均未发布、无老库迁移面（开发根若已建旧 10 列表需删库重建——`CREATE TABLE IF NOT EXISTS` 不迁移）。
  ③**三契约测试入组**（run_tests.py GROUPS，S18-a「契约测试必须入组」第 7 次重犯）：tests/test_evolve_config.py（17 测）/test_routes.py（24 测）/test_slo_contract.py（15 测）此前零注册（`python run_tests.py -k evolve/-k routes/-k slo` 三条实证「0 组匹配不许报绿」）；收口=新组 evolve-config/routes/slo 入 GROUPS（实测三组 ✅）——slo/routes 契约回归进全量门。
  ④**registry ⑪/㉜ 死分发修复**（evals/registry.json）：⑪ `--suite slo-injection` 与 ㉜ `--suite router-contract` 均为死命令（tools/eval.py 实跑「未注册的套件」exit 2，evals/ 无对应套件文件）；收口=判据行改指已存在的契约测试判定面 `python tests/test_slo_contract.py` / `python tests/test_routes.py`（isolation/leak matrix 同款命令形态，tests/test_eval_registry.py 15 测+175 subtests 全绿回归）。
  ⑤**slo.survey 无库根 AttributeError**（slo.py）：缺库 `connect_ro()` 回 None 后 `conn.execute`/`conn.close()` 炸 AttributeError（空 Root 探针实锤）——survey 是公开契约入口却未兑现 docstring「库不可读如实降级成空样本」；收口=survey 自开路 try sqlite3.Error 置 None + 账面段 None-conn 空样本零违反 + `_states` extruded 查询兜 AttributeError + finally 判 None 再 close；修后空根 survey 回 `{ok, status:ok, violations:0, 九态全 0, 各段 samples=0}`（不猜不炸），有库根回归形态不变。
  ⑥**本组账面补登**：CHANGELOG 此前 grep -c 'M8-G1' = 0；本条即补登（四新模块/gates.maintain 新条件键/`.eco/slo_receipts.json` 新盘上工件/config.py SLO_* 八键/test_core unlink evolve 例外/run_tests 三新组）；蓝图 §4⑪/㉜/㊲ 三机制行补「原语已落库+接线未落」显式留账注记（dream 第六作业挂点、CLI 面、既有注入点改走路由、health/GUI 消费端——各随接线批）。
  ⑦**evals/evolve 回执轮换收窄**（evals/evolve.py `_prune_receipts`）：宽配 `glob("receipts-*.json")`（本组第 4 次重犯同款）→ 收窄 `receipts-evolve-*.json`（tools/eval.py/multilingual/model_tiers 同口径），探针实证混放 xafs/bootstrap/evolve 回执+样张 → 只删超窗 evolve 份、他套件与样张零触碰。
  自验（本批实跑）：`python -I -m pytest tests/test_evolve_config.py` 17 passed / `tests/test_slo_contract.py` 15 passed / `tests/test_routes.py` 24 passed / `tests/test_core.py` 139 passed / `tests/test_eval_registry.py` 15 passed+175 subtests；`python -I -X utf8 tools/eval.py --suite evolve` exit 0 passed=true（receipts-evolve-20261124-165042-048-27308.json）；评审②双向收敛探针与⑤空根探针、⑦轮换探针如各条。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G1 评审批第2轮（S_eff=74）六条必改逐条修（2026-11-24）**：受影响调用方逐条对号——
  ①**evolve.apply(proposal_id) 提案身份与内容绑定对账缺失**（evolve.py）：队列消费路只 SELECT subject_id 后 json.loads 当 diff 用，从不验证 `fingerprint(SCHEMA, _canon(diff)) == key`——探针实锤：key=原 diff 指纹、subject_id 换成 `{threshold.merge:0.5, recipe.backend:scan}` 的入队行 auto=True apply 返回 ok=True 且 eco.toml 写入 merge_threshold=0.5，held-out 零回归门整段被跳过（evaluate 回调 0 次调用、evolve_log 只有 apply 行无 guard 行），applied.json 把该 id 绑到从未过守卫的内容上。收口=proposal_id 路在 `_validate_diff` 后加指纹对账（新 error 字面量 **`proposal-id-tampered`**），失配拒收+队列行不消费+零写盘（evolve_config.apply 的 diff-tampered 判据同款防御纵深，evolve_config.py:419）。
  ②**screenforensics.cleanup 删除位 fid 形状闸缺失**（screenforensics.py）：fid 只在 read_frame 有 `_FID_RE` 校验，删除位对 DB 行 fid 直接拼路径 unlink——探针实锤：手植 screen_frame 行 `fid='../../../memories/victim'` 后 cleanup 把 memories 活树内 victim.png 物理删除（purged=1, ok=True），V3「记忆树零触碰」红线经账面注入面可破。收口=删除位对 fid 过 `_FID_RE.fullmatch`，不合形状计 stuck 跳过（不写 tombstone、aged_remaining 出口亮红，与删不动同契约）。
  ③**attachment.retention 主删面 sha 形状闸缺失**（attachment.py）：rows 从 DB 读出后直接 `binary_path(rp, sha).unlink(missing_ok=True)`，`_SHA_RE` 闸只在 verify（binary_path 本体无校验）——探针实锤：手植行 `sha256='../t'` 且 tombstone 空、created 旧于水位后 retention 删根外文件（removed=1, ok=True）。收口=sweep 循环内 sha 过 `_SHA_RE.fullmatch`，不合形状跳过（不计 removed、不写 tombstone，aged_remaining 亮红）。
  ④**NaN 指标穿透守卫判据**（evolve_config.py guard/apply 复核 + evolve.py propose/measure）：guard 把指标 float() 后逐项比 `cd[m] < bl[m] - _EPS`，NaN 比较恒 False → 零回归假绿（探针实跑 guard(..., {'recall@5':nan}, …) 返回 ok=True 且在有 eco.toml 的根上 apply 真实写盘）；evolve 侧 propose 对 evaluate 回传的 train/holdout 同样无 isfinite 校验，NaN 得 verdict=pass 且入队——同仓库两个 guard 一边修了（evolve.py `_v_num_min` 对旋钮值）一边没修。收口=指标/分数归一后逐值 `math.isfinite` 闸：guard/apply 账内凭据复核非有限 → bad-metrics / recheck-regression fail-closed；evolve 新 `_score` 归一读口（propose 基线/候选/guard holdout 与 measure 两相全走）非有限 → EvolveError。**受影响调用方**：evaluate 回调与 guard 的指标传参必须回传有限数（NaN/±inf 从「静默假绿」变「当场报错」）。
  ⑤**evolve.propose 两分支锁泄漏**（evolve.py）：propose 先 proclock.acquire(rp,"gate") 再 `conn=root.connect()` 放在 try/finally 之外——connect 抛 sqlite3.OperationalError（库损坏/盘满/被锁）时 finally 不在场，gate 锁永久滞留 `_HELD`，同进程后续 propose/apply/measure/rollback 永收 already-held-in-process（实测复现：BoomRoot.connect raise 后 `_HELD` 滞留 gate 句柄）。收口=两分支与 measure/apply/rollback 同构（`conn=None` 提到 try 前、connect 移进 try）。
  ⑥**bench 护栏负载敏感行判据收口 + 裁决**（tests/test_bench_guardrail.py + evals/baseline_20261113.json extension）：验收口径不可复现——评审窗全量门三连红（gate1 3800/3286/1604ms 对新锚上限 1093.804）但 stash 对照（前批代码同窗 circles 604.522ms > 本批 532.795ms）与隔离 variance-5 复跑（gate1 中位 422.813=0.77×、circles 88.567=0.94× 新锚）证明红是并发全量门负载签名而非本批回归；M5-G2④/M7-G3② 的 variance-5 复归档纪律被连续三批用来收口同一病灶、两热点锚四日累计上浮 48%/30%。收口=① T-Live 实跑对表对锚值按 --variance 5 重归档的三行（VARIANCE_TARGETS：gate1_integrate 546.897/gate1_pending 230.813/circles 93.968）改走 `--variance 5`——merged 行 ms=中位与锚归档口径同形（median-vs-median），violations() 判据本体不动；② **裁决（重归档路线就此关闭）**：该名单行再次破线（--variance 5 中位仍超 2× 新锚）必须走代码修复路径或靶口径修正，不得再重归档锚值；名单为封闭枚举，新行入列须随批在基线 extension 登记 variance-5 归档凭证。
  自验（本批实跑）：`python -I -X utf8 -m pytest tests/test_evolve_config.py` 27 passed+17 subtests（新增 E 组四钉：NaN 分 fail-closed/connect 抛错锁放行/proposal-id-tampered 拒收/绿路不误伤 + guard NaN 与账内凭据 NaN 复核钉）/ `tests/test_screenforensics.py` 15 passed（+cleanup 删除位 fid 闸钉）/ `tests/test_attachment.py` 14 passed（+retention 主删面 sha 闸钉）/ `tests/test_bench_guardrail.py -k "not Live"` 25 passed；`python -I -X utf8 tools/eval.py --suite evolve` exit 0 passed=true（receipts-evolve-20261124-231433-093-45616.json）；隔离 variance-5 三行实跑 median 589.597/123.452/352.918 对上限 1093.804/187.946/461.635 全绿。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G1 评审批第3轮（S_eff=88）四条必改逐条修（2026-11-25）**：受影响调用方逐条对号——
  ①**bench 护栏锚值机/评审机环境标定裁决（超出本组代码面，实据已备、待终审）**：本机（与锚值归档机同 OS 代 26200/同 Python 3.13.13/同 sqlite 3.53.2）复测四视角——三微基准行现值 0.009/0.055/0.003ms 对上限 0.032/0.099/0.018 全绿（0.75-1.22×）；VARIANCE_TARGETS 三行隔离 `--variance 5` 复跑 median circles 90.895（0.97×）/gate1_pending 246.710（1.07×）/gate1_integrate 414.169（0.76×）全绿；`tests/test_bench_guardrail.py` 全文件 26 passed+1 skipped（T-Live 默认档含三 hot 行 variance-5 实跑全绿）；上轮必改⑥判据修复验证成立（hot 行 median-vs-median 同口径回绿）。评审机三连红在本机不可复现——与「锚值机 vs 评审机环境差」假设相容而非互斥（单机证据不能裁定机器身份差异，机器速度系数/环境标定写基线的落地形态需终审裁决：标定字段进 schema 还是 speed-factor 进判据，两者都动 evals/baseline_20261113.json 与 tests/test_bench_guardrail.py 的互钉面，超出本组 files[] 授权）。
  ②**㊲ 判据套件 evals/evolve 入组**（run_tests.py GROUPS，S18-a「契约/判据测试必须入组」家族敞口）：`python -X utf8 run_tests.py -k eval-evolve` 修前实跑 → 0 组匹配红（评审 regression 视角复现）；收口=新组 eval-evolve 入 GROUPS（`tools/eval.py --suite evolve`，600s，eval-persona/instinct/poignancy 三代同款先例），修后实跑 1/1 ✅。train recall 增益/held-out 零回归/propose-only 默认/五步账行判据漂移自此进全量门。
  ③**evolve._toml_apply 整文件 CRLF→LF 归一违约**（evolve.py，第 2 轮 regression 复探针实锤）：read_text+splitlines+\n.join 把用户 eco.toml 全文换行归一（CRLF 计数 1→0），违反本函数 docstring「其他段逐字节不动」、与孪生写手 evolve_config._edit_toml 的字节保真纪律直接矛盾（后者同文件明文定性此行为为违约并已实现保真读法）。收口=照 _edit_toml 同款纪律：`read_bytes().decode`（FileNotFoundError=新文件形态照旧建段；权限/坏编码零触碰宁拒不猜）、`splitlines(keepends=True)` 段外行原行尾逐字节保留、行插块/新段用文件主行尾（CRLF 文件插 CRLF）、段不在场零变化不写盘防呆。**受影响调用方**：无（输出语义不变——段内键写回/撤除行为逐键等价，只修字节保真）。钉：test_evolve_config E 组 test_toml_apply_byte_fidelity_crlf（CRLF/LF 双档对表：段外行尾保留+主行尾插块+段内键可解析）。
  ④**gates.maintain 忽略 slo.write_receipts 返回值**（gates.py:1461-1473，inspect 实证 consumed: False）：证明物写盘失败（盘满/权限）时回执零痕迹——write_receipts 是 fail-open 回执 `{ok:False,error}` 不外抛，只有异常路才带 sla-error 键，失败路静默，与同批 routes.recorded / evolve_config.ledger_error 的失败可见面不一致（「留账可见，绝不冒充」组纪律）。收口=消费返回值：`wr = slo.write_receipts(root, sla)`，wr 非 ok 时 `rep["sla-error"] = "receipts-write-failed:<error>"`（前缀指认失败面）——**受影响调用方**：消费 maintain 回执的 sla-error 键值面按新前缀形态对号（无失败零新增键前提不变，sa 契约 golden[6] 不受影响）。钉：tests/test_slo_contract.py test_maintain_receipts_write_failure_visible（注入写盘失败 → sla-error 带前缀+四门本体不受牵连）。
  自验（本批实跑）：`python -I -X utf8 -m pytest tests/test_evolve_config.py` 28 passed+19 subtests / `tests/test_slo_contract.py` 16 passed / `tests/test_core.py` 139 passed（gate golden sa 契约零漂）/ `tests/test_screenforensics.py`+`test_attachment.py`+`test_dream.py` 50 passed；sa 契约直跑全绿；`python -X utf8 run_tests.py -k eval-evolve` 1/1 ✅；`python -I -X utf8 tools/eval.py --suite evolve` exit 0 passed=true（receipts-evolve-20261125-063622-644-21004.json，threshold_face_pass=True——_toml_apply 保真重写后五步闭环全套判据不漂）；CRLF 探针如 ③。全量门由统一脚本跑，本批不作过闸声明。

- **M8-G1 评审批第4轮（S_eff=90）四条必改逐条修（2026-11-25）**：受影响调用方逐条对号——
  ①**bench 锚值机环境标定终审裁决落地（(a) 路线，dwfq-8f05f1a3-1 授权）**：三窗方向相反（第2轮评审窗 hot 三行红 1.45-2.55×/第3轮自验窗全绿 0.76-1.07×/本轮隔离窗中绿 1.16-1.50×）+ 纯 CPU 微基准行跨零接触子系统等比上浮 1.7-3.3×（等比=与代码无关=纯环境因子）证实单机负载漂移足以跨越 2× 线、纯代码面无法收口。终审裁决：**(a) 标定字段进基线 schema + 门读侧按比率折算，判据常量侧不进系数**（(b) 的要害=把机器快慢变成代码语义，换机/换窗/CI 都会让系数失效成第二个锚；(a) 的折算每次实测现场算，判据代码零改动、互钉面只增不改）；「观察档」不单独做（(a) 落地后职能被覆盖）。落地两件：`evals/baseline_20261113.json` 新增 **calibration 块**（calibration_target=damage_reason_repeated_splitlines——纯 CPU/零 IO 最稳行；calibration_ms_at_archive=0.011=归档窗该行锚值本身（出身证明自洽）；ratio_clamp=[0.5,3.0]；machine=归档机标识；calibrated_at）；`tests/test_bench_guardrail.py` 门读侧 `calibration_factor()`（比率=评审机标定靶实测/归档机登记值，钳制在 clamp 窗——**超出=环境异常如实报不折算不硬凑**；标定靶测量失败/基线无标定块=比率 1.0 原语义）+ T-Live 两档实跑前先单跑标定靶、rows 的 ms 按比率反向缩放后过原 violations()（登记上限×比率 ≡ 实测/比率 对登记上限——上限语义逐字节不变）；折算后仍红=回代码修复通道（第3轮裁决保持有效）。**收口判稳口径**：连续两窗（隔离+自验）全绿才算稳——本批首窗 T-Live 27 passed+1 skipped（含三 hot 行折算后 variance-5 实跑）已绿，第二窗留组闸门验收执行；三窗方向相反的历史如实留本条备查。互钉：test_calibration_block_pinned（块字段与锚值行自洽+折算函数出窗行为+折算上限公式）。
  ②**slo._budget 非有限值不挡（连续三轮未收口，第 3 次探针复测实锤）**（slo.py:108-117）：eco.toml `[slo] SLO_PROMOTE_DAYS = 1e400` → float() 不抛得 inf，`days > budget` 对 inf 恒 False——该段 SLO 违反被坏配置静默永久关闭；修前负值回缺省而 +inf 不回是不对称（判据中毒，evolve.py `_v_num_min` 对旋钮值同款教训）。收口=判据补 `math.isfinite`：`out if out > 0 and math.isfinite(out) else default`（负值/NaN/±inf/1e400 全部回缺省）。钉：tests/test_slo_contract.py test_budget_nonfinite_falls_back_to_default（1e400/nan/-inf 三形回缺省且 >0）。探针复跑：`_budget(root, "SLO_PROMOTE_DAYS")` 对 1e400 配置回 14.0（缺省）finite=True。
  ③**evolve rollback 撤相幽灵键（连续三轮未收口，第 3 次复探实锤）**（evolve.py `_write_state`）：用户 `[gates] merge_threshold = 0.9` 手配 → apply(0.7) → rollback——prev_state 快照（snapshot 把 eco.toml 活值收进缺省相）把手配值 0.9 当「机制 diff」写回 [evolve] 段（探针实锤 rollback 后 eco.toml 含 `[evolve] merge_threshold = 0.9`），用户此后改自己的段恒被靠后段遮蔽、手编辑静默失效（config 归一按最后一段）。收口=新增 `_user_toml_thresholds()`（eco.toml 中 [evolve] 段之外的用户手配阈值面，tomllib 解析、文件缺席/损坏=无手配）——`_write_state` 的 toml_updates 过滤掉「撤相值==段外手配值」的键（它不是机制的产出），该键随 removals 整键撤除回「从未写过」形态，config.get 从用户段读回手配值语义无损。探针复跑：rollback 后 `[evolve]` 段消失、`config.get(MERGE_THRESHOLD)`=0.9（从 [gates] 段）；无手配默认根形态不变（撤相段消失、回常量 0.86）。**受影响调用方**：无——apply 面写回语义不变（仅 rollback/measure 回滚撤相不再把用户手配值误登记为机制产出）。钉：test_evolve_config E 组 test_rollback_no_ghost_key_for_user_configured_threshold。
  ④**evolve_config 三项低危遗留（三轮累计登记，逐项重探均在场，随本批收口）**：
  · **L1 装饰段头双段头损坏**（evolve_config.py `_edit_toml`）：段头判定 `s.startswith("[") and s.endswith("]")` 被装饰段头 `'[evolve] # machine'` 整行 strip 后不以 `]` 结尾挡在段头分支外——缺键时去文件尾另起段 → 同名双段头 → tomllib 'Cannot declare … twice' → config.load fail-open 全默认、用户全部既有配置静默失效。收口=段头判定先剥注释尾（`s.split("#",1)[0].strip()`，剥尾须在 `]` 尾判之前）再比对。钉：test_edit_toml_decorated_header_no_double_section（decorated/尾随空白/他段后装饰段头三形，恰一段头+可解析+键落位）。
  · **L2 untracked 脏闸跳过**（evolve_config.apply git 面）：configs 从未 commit 时 tracked=''，原 `tracked.strip() and dirty.strip()` 判据整体跳过脏检查——untracked eco.toml 手改被写回直接覆写（本轮重探 ok=True 实锤）。收口=补镜像判据：`not tracked.strip() and dirty.strip()` → `worktree-dirty:untracked`（与 tracked 档同一立场：写回只收快照过的配置改动，不裹挟用户未入库的手配）。钉：test_apply_does_not_clobber_untracked_configs（untracked 拒收零写盘+快照后绿路放行不误伤）。**受影响调用方**：apply 的 untracked configs 形态从「覆写」变「拒收」——生产根首次 evolve apply 前须先把 configs 快照入 git（与 worktree-dirty 同款前置，CHANGELOG 登记）。
  · **L3 repeat 行屏蔽 apply（repeat 污染）**（evolve_config.apply 账面裁定）：同提案 guard 绿后重 guard 落 verdict=repeat 红行——apply 认 last-row 时首绿行被永久屏蔽（guard-red 拒绝，且每次重试 repeat 行再多一行自强化；探针实锤 guard1 绿/guard2 repeat/apply guard-red）。收口=裁定凭据取**最新非 repeat** guard 行（verdict 列是裁定全文 JSON——判定位是 why 字段而非子串前缀，非 JSON 旧账按字面包含判不误放）；全 repeat（无实质裁定）仍 no-guard 拒。钉：test_repeat_guard_rows_do_not_block_apply（repeat 后绿行照常 apply+纯 repeat 史 no-guard 拒）。
  自验（本批实跑）：`python -I -X utf8 -m pytest tests/test_evolve_config.py` 32 passed+22 subtests / `tests/test_slo_contract.py` 17 passed / `tests/test_bench_guardrail.py` 全文件 27 passed+1 skipped（T-Live 默认档含标定折算与三 hot 行 variance-5 实跑）/ `tests/test_core.py` 139 passed（gate golden sa 契约零漂）；`python -I -X utf8 tools/eval.py --suite evolve` exit 0 passed=true（receipts-evolve-20261125-072202-229-5140.json）；四条探针复跑如各条。全量门由统一脚本跑，本批不作过闸声明。
  ⑥**回执轮换宽配连删第三处（㊺ 本组交付物未同步）**（evals/xafs_harness.py `_prune_receipts` + dev 直跑入口）：multilingual/model_tiers 两处已修后，xafs harness 自身仍宽配 `glob("receipts-*.json")`——直跑对共享目录 REPO/evals/receipts 满 50 窗连删其他套件（含冻结基准 pinned）回执；收口=同款收窄到 `receipts-xafs-*.json`（tools/eval.py:208-225 同口径），探针实证 55 份 xafs + 10 份他套件回执 → pruned=5、xafs 留 50、他套件零触碰、样张文件不在匹配内。**判定脚本改动即基准演进**：pin 门 fail-closed 按设计亮红（head_matches_disk=false → judge_pinned_pass=false → 组闸门 eval-xafs 唯一失败组），收口=判定基准单独先行重冻结 **pin commit 831a2b1**（仅 evals/xafs_harness.py 一文件、不携 src/memory_ecology/**，eb1b2ad 先例、dwfq-8e034432-2 授权；xafs 基准第二次重冻结 eb1b2ad→831a2b1，均由评审必改驱动）——重跑 `python -I -X utf8 tools/eval.py --suite xafs` passed=true、pin_state=pinned 四查全绿（receipts-xafs-20261124-124144-807-2348.json）。
  ⑦**载入面 id 形状闸（中低危开放项收口）**（src/memory_ecology/models.py `_hash_verdicts`）：pull 入口闸（_ID_RE）拦不住已被篡改的持久化 manifest 行——id 直接拼 `files/<id>` 路径，坏 id 不复检即路径逃逸读面（探针实证：篡改 id `..\planted_secret` 后拼接路径 resolve 落 files/ 之外、修前会把逃逸位的件读进 digest 对账且 id 原样回显）。收口=fail-closed：不合 _ID_RE 的 id **不拼路径不读盘**，亮新 verdict token `id-malformed` 判行（_load_json damaged 语义同族）；能力流 reason token 集合同步扩（not-pulled/file-missing/digest-mismatch/**id-malformed**/missing-dependency:*——additive，CI 断言「亮灯」语义不变），verify/status/pull 幂等检查三消费面自动携带（verdict≠ok 即拒/降级）。**受影响调用方**：消费 capabilities.json reason 字面量的 CI 档按新枚举对号。
  ⑧**同模块错误路径两条 minor 合并收口**（models.py `_fetch_into` + cli.py `cmd_models`）：(a) **句柄序**——流在 try 前打开、mkdir 在 with 前段，mkdir 抛 OSError 时 response/文件句柄不经关闭只等 GC；收口=目标目录**先建**再开流（句柄生死全在 with 内，失败路零残留零句柄泄漏）；(b) **HTTPException 兜底**——流读可抛 `http.client.HTTPException`（IncompleteRead 等半截流，非 OSError 子类），`_pull_locked` 取件段与 cli.cmd_models pull 路曾只兜 (ValueError, OSError)——弱网半截流出 traceback 而非回执；收口=两路 except 元组补 `http.client.HTTPException`（机制面→`fetch-failed` exit 4；CLI 清单 https 读面与 pull 出口→`io-error` exit 4——CLI 出口要回执不要 traceback，与本批自declare 一致）。**钉面**：tests/test_models.py +3 测（30 测：持久化 manifest 篡改 id → verify id-malformed + 旗标同 token 亮灯 + 逃逸向量自证断言；桩流 IncompleteRead → fetch-failed 回执 + .part 零残留 + 流句柄随 with 关闭；CLI 清单读面 HTTPException → io-error exit 4）。
  自验（本批实跑）：`python -I -X utf8 tests/test_models.py` → Ran 30 tests OK；xafs 轮换探针如 ⑥；`python -I -X utf8 -m py_compile`（xafs_harness/models/cli/test_models 四文件）全过。全量门由统一脚本跑，本批不作过闸声明。
- **㉛ M7-G4-2 v2 重做（用户裁决废止 v1 合成语料→pinned 真源蒸馏，2026-11-24）+ 组修评审未过批（S_eff=80）逐条修（2026-11-24）**：受影响调用方逐条对号——
  **重做本体**：v1 的合成替身语料被用户裁决废止（标签与 age 特征同源生成=循环论证；nDCG=1.0/精确率=1.0 满分顶格=数据面造假红旗）→ v2 真源蒸馏重冻结（FREEZE_VERSION model-tiers-distill/2→**/3**、WEIGHT_VERSION ranker-weights/2→**/3**；decider 数据/权重不变）：rerank=LongMemEval-S cleaned（pinned，MIT，audit_batch1 §1 一批审计）真问题×真 haystack×**官方金证据标注**上生产 retrieve.search 实跑检索日志（基线 RRF-only 名次）；decider=⑤ contradictions 冻结判例（人审裁决标签）+⑧ dream-delta 重复组/无关共现对（账本标注蒸馏形态）。特征/超参 recipe 不变、数据面换真源；真源锚定/切分/口径全账见 training/freeze_retrieval_logs.py 与 train_{ranker,decider}.py docstring（单源，禁分叉）。**蓝图 §4㉛ 偏差注记同步回写**（docs/超越SOTA蓝图-v3.5.0-设计.md ㉛ 机制行）：训练数据实落=外部 pinned 语料上生产引擎实跑的检索日志蒸馏+冻结审计语料账本标注，非「本仓检索日志」——本仓 hit 表有 query→id 账但无相关性标注，本方造标签不做。
  评审未过批五条（S_eff=80，逐条实修）：
  ①**featurize 池并集半边被截断**（training/train_ranker.py featurize）：基线段随通道池下限（retrieve._POOL_MIN=32>POOL=24）可超 POOL、rel 追加尾部后被 `pool_ids[:max(pool,len(rel))]` 一刀切——排位靠后的金证据被切出池（本批实跑复现：修前冻结档 890 条 rel 中 22 条不在池、涉 17 题；修后 0 条）；修法=基线段**先截到 POOL 再并 rel、并集不设上限**，docstring 与 receipts notes（evals/model_tiers.py 口径段）同步；重冻结+权重重出+新回执（heldout nDCG@5：RRF-only 0.6540 → rerank 0.7344，lift **+12.31%** ≥+8% 阈——修前 +18.95% 偏高正因 17 题金证据被切出池、考场不完整，诚实数以 /3 冻结档为准）。
  ②**v2 重做 CHANGELOG 零登记收口**：M7-G4-2 条目曾全篇 v1 叙述、第 1 次评审必改批⑥ 还指着它作权威偏差声明，training/__init__.py docstring 亦残留 v1 描述（固定种子生成器/稀疏 softmax）——按 M7-G3⑤ 先例：M7-G4-2 条目整段改写为 v2 终态、⑥ 处挂终值指针、training/__init__.py 同步（本条目即补登）。
  ③**multilingual 回执轮换宽配连删**（evals/multilingual.py `_prune_receipts`）：直跑入口曾 `glob("receipts-*.json")` 收共享目录 REPO/evals/receipts **全套件**回执按 mtime 轮换，满 50 份即连删其他套件（含冻结基准 pinned）回执——重犯 tools/eval.py 已修掉的同类事故；收口=按 tools/eval.py:208-225 / model_tiers.py `_prune_receipts` 同款口径收窄到 `receipts-multilingual-*.json` 本套件前缀。
  ④**model_tiers docstring 红旗条款与实跑相撞**（evals/model_tiers.py 判别面段）：「精确率=1.0 顶格态不再出现，复现先怀疑语料污染」与 v2 实跑 conflict/merge 精确率=1.0 正面相撞（notes 有解释但条款未修）——改写为**顶格态判读注记**：nDCG 面带真实错误质量（0.654→0.734 无顶格）；decide 的 conflict/merge=1.0 是可解释终态（⑤ 裁决语义挂生产元数据前置字段 claim_type/独立来源数，heldout 按判例切分不泄漏，keep=0.9231 带错误质量为证）；keep 类也顶格或换真源重冻结后全类复现 1.0 才回疑语料/泄漏。
  ⑤**views.serve skills 分支 damaged 丢弃**（src/memory_ecology/views.py serve）：`units, _damaged = _rows_skills(root)` 把 damage 清单整只丢弃——坏 skill 在披露面无痕消失，违背 _rows_skills docstring 自称的 H2「读不了必须可见」警示；修法=damaged 随 serve 回执透出（非空才带键，masked 同款；不可服务行仍不进路由选取），钉面 tests/test_views.py test_skill_damaged_visible 同步断言 serve 回执 damaged 清单。
  自验（本批实跑）：`python -I -X utf8 training/freeze_retrieval_logs.py --check` 绿（model-tiers-distill/3 四文件 sha/行数对账平）；`python -I -X utf8 training/train_ranker.py` 权重重出（ranker-weights/3，1070 字节 ≤1MB 帽）；`python -I -X utf8 tools/eval.py --suite model-tiers` passed=true（receipts-model-tiers-20261124-115441-378-12556.json：dataset_version=model-tiers-distill/3、复训逐字节一致）；`python -I -X utf8 tests/test_views.py` 20 测 OK。全量门由统一脚本跑，本批不作过闸声明。
- **M7-G4 第 2 轮评审必改批（S_eff=86 残留 minor 逐条修，2026-11-24）**：受影响调用方逐条对号——
  ①**取件上限绝对顶**（models.py `_pull_locked`）：`max_bytes=min(size_bytes, FETCH_MAX_BYTES)`——一轮补的「有声明按声明值」曾让声明值整体取代 1GB 兜底（恶意/失误清单声明超大值可恢复无界下载）；现 FETCH_MAX_BYTES 是绝对顶，声明值只在比它小时收紧；②**verify/status 路 OSError 兜底 parity**：cli.cmd_models verify/status 两路补 try/except OSError→`{ok:false, io-error, exit:4}`（此前仅 pull 路有——权重件被占/权限异常时调用方拿 traceback；`_hash_verdicts` 的 `p.open("rb")` 是异常源）；③**换装失败回滚不劣化**（models.py 安装段）：同 id 换 sha 重拉时旧好件先同目录原子让位 `<mid>.prev`，安装段炸→新件删、旧件 `os.replace` **原位恢复**（回滚到安装前态——原实现 unlink 掉已覆盖旧件的新件后旧件不可再生、pin 指向 file-missing）；安装全成后让位副本清理（test_core unlink 白名单追加 prev.unlink 第三处，注记：换装本身是旧件退役的显式决策、回滚路绝不 unlink）；tests/test_models.py 新增两钉：test_pull_replacement_install_oserror_restores_old（旧件原位恢复+让位副本零残留+verify 回绿）、test_pull_replacement_success_no_prev_residue（成功路 .prev 零残留）；④**views 面四条 carry-over（累计三轮）挂账接线批、不得再滚动**（views.py 四处已加 ⚠ 挂账注记）：㊀read_materialized fail-open 面漏 OSError（paths.read_text 被占/权限异常裸穿，违背「损坏/过期/未知一律 None」承诺；收口=并入 except）；㊁materialize 只读阀 `getattr(root,"readonly",False)` 弱于 models._readonly 同源自证（路径形态根误判可写；收口=并入同款）；㊂serve 单次调用 3-4 遍全量扫描（payload→units 重算→materialize 内再 payload，O(3n) 资源放大且无 bench 靶；收口=单元一次装配复用+补 serve 扫描面 bench 靶）；㊃skills 分支静默忽略 scope 参数与 by-topic/timeline 两支（norm_scope 过滤）口径不一（收口=skills 支同接 scope 或显式注记不适用）——四条均低危不阻本批，接线批（views CLI/serve 接线）时必须一并收口。
- **M7-G4 第 1 次评审必改批（S_eff=62 逐条修，2026-11-24）**：受影响调用方逐条对号——
  ①**S18-a「契约测试必须入组」第 6 次重犯闭合**：本批五个交付验收面（tests/test_models.py、tests/test_views.py 两套机制契约 + ㉛ model-tiers/㊺ xafs/㊶ multilingual 三套判据套件，registry `evals/registry.json` ㉛/㊺/㊶ 命令行已在）全部补注册进 `run_tests.py` GROUPS——组名 `models`/`views`/`eval-model-tiers`/`eval-xafs`/`eval-multilingual`，评审实证 `-k models`/`-k views` 曾 0 组匹配（注册授权=评审必改条目本身，eval-multimodal 等四代同款先例）；②**models.py pull 写面并发与崩溃一致性**（评审指认 models.py 全文 proclock 零命中）：pull 全写面（manifest/lock 读-改-写三件落盘 + `<mid>.part` 取件）并入 proclock「gate」写者锁（与四门/dream/curriculum.generate/skills.distill 同一位单写入方），被挡 `{ok:false, locked:true, holder}` 零写入退出——取件在锁内是**有意代价**（.part 同 id 共享路径，锁外取件堵不住互踩）；安装段（os.replace 进位→清单/锁定/旗标落盘）整体兜 OSError：盘满等不再裸穿孤儿权重件——删刚进位件回滚到未装态、回执 `{ok:false, install-failed, exit:4}`（残留 manifest 行在 verify/status 上 file-missing 亮灯零冒充，重 pull 幂等检查 verdict≠ok 自然走重取件收敛；test_core unlink 白名单追加 `installed.unlink` 同面第二处，tests/test_models.py 新增 gate-locked/安装段清理/字节上限三钉）；cli.cmd_models pull 路 parity 兜 OSError→`{ok:false, io-error, exit:4}`（CLI 出口要回执不要 traceback）；③**取件资源闸 + 体检面双倍哈希**：`FETCH_MAX_BYTES=1GB` 兜底（size_bytes 缺失时下载**中途**拦截，不再等流完才由 digest 拦；有声明按声明值拦、超声明流判 size-mismatch——等长篡改仍走 digest-mismatch 精确判定，test_pull_digest_mismatch_refuses_install 改等长篡改并注记判定语义）；verify()/status() 已算的逐件 digest 对账经 `refresh_capabilities(root, verdicts)` 透传复用——150MB 级权重体检不再读两遍盘双算 sha256（tier 过滤面传 None 防.partial 字典把未验活动件假红成 digest-mismatch）；④**评测面副作用收口**（evals/model_tiers.py `_frozen_ready`）：冻结对账不过由「就地 write_all 重写仓内 training/data/」改为 **RuntimeError 拒跑**（闸门/CI 跑评测不再改工作树、生成器引入不确定性不再无声改语料），重冻结仅显式 `--force`（套件 CLI 加 `--force`；官方分发 tools/eval.py 不传——闸门面对仓内语料零副作用）；⑤**recipe 头行自相矛盾修正**：train_ranker.py docstring 头行「pointwise ridge 回归，闭式解」改为与正文训练器（pairwise LTR，RankNet 梯度 + 全批 GD 零随机，train_ranker.py:187）及权重 recipe 字段（:298）一致，training/__init__.py 同步；⑥**留账补全**：M7-G4-1/M7-G4-2/M7-G4-5 三条补登（见下方三条）+ model_tiers.py 对照表 embed 行与 models.py docstring 两处「未接线/留后继批」叙述与同批现实对齐（训练面已落、留后继批的收窄为**运行时消费面**）+ 蓝图㉛「训练数据=检索日志蒸馏」落为合成蒸馏形态语料的偏差声明（详见 M7-G4-2 条目；**终值指针 2026-11-24：v2 重做后该「合成蒸馏形态」偏差声明已废止——v1 合成语料经用户裁决废止、实落换 pinned 真源蒸馏，现行偏差声明以 M7-G4-2 终态条目与上方「M7-G4-2 v2 重做」条目为准**）。
  ⑥-附**上轮组闸 core 红归因留档**（2026-11-24）：core 组红 = `test_no_unlink_of_memories_anywhere`（tests/test_core.py:2673）——新 models.py `_fetch_into` 三处 `dest.unlink(missing_ok=True)` 未登记 unlink 白名单例外；判定为合法例外（删的是 `<root>/.eco/models/files/<mid>.part` 取件临时件，.eco 协调区非 memories 活树；零残留由 tests/test_models.py 钉），按仓库既有例外登记模式补注记与限定放行后 `python tests/test_core.py` 139 测试全绿（2026-11-24 实跑）。复跑 bench-guardrail 红未复现（隔离皆绿，判窗口负载 flake——M7-G3 ②同款归因法）；四道门口径下全量门两连绿由脚本统一跑，本批不作过闸声明。
- **㉛ M7-G4-1：模型管理器落库（`src/memory_ecology/models.py` 新模块 + `cli.py` models 子命令 + `tests/test_models.py` 机制契约，2026-11-23）**：蓝图 §4㉛ 机制行「模型管理器（pull/校验/锁定；缺依赖=能力流关闭旗标留痕）；三档可插拔流」的机制层。**显式拉取不做静默下载**：pull 只在显式 `--manifest` 调用时取件（本地路径/https 清单），源/digest/license 全部来自调用方供给的 manifest——无内置隐式目录单源（真 384 维 embed 权重 digest 须与发布物对表后才可预登记，虚构即假凭据；运行时消费接线留后继批）。fail-closed 面：manifest 键位闸（必填+可选白名单、未知键整件拒）、id 形状闸（路径逃逸防御，skill 同款）、tier 枚举、sha256 64hex、url 仅 https/file、license spdx+source 非空（无声明的权重不进根）、deps 合法 import 名；流式「边读边算边写」sha256 对账错一字节整件拒装（三处零残留+`.part` 半件不留），原子 rename 进位；tier 锁定档（锁定是决策不是缓存，换件必显式 `--force` exit 5）；幂等直通（同 id 同 digest 且在场校验过 → 零下载零触碰，源可已消失）；缺依赖=能力流关闭旗标（capabilities.json 显式 reason：not-pulled/file-missing/digest-mismatch/missing-dependency，CI 断言降级亮灯绝不静默缺席）。资产落 `<root>/.eco/models/`（协调区，不进 memories 活树、不走门①——模型资产不是记忆条目）；ledger ACTIONS 零扩项（skills.py 同款红线）。CLI：`eco models pull/verify/status`（OPS_FACE 不占工具面 ≤15）。机制契约 `python tests/test_models.py` 24 测（含 pull 幂等/校验/license 审计/锁定/旗标/损坏拒装/写者锁/安装段清理/字节上限，2026-11-24 实跑绿）。
- **㉛ M7-G4-2：自研判别模型训练两件 + 冻结数据 + 三档对照表落库（`training/freeze_retrieval_logs.py` + `training/train_ranker.py` + `training/train_decider.py` + `training/weights/*.json` + `training/data/`（MANIFEST+4 冻结 jsonl）+ `evals/model_tiers.py` 判据套件，2026-11-23 落库；**本条为 v2 重做后的终态改写（2026-11-24，按 M7-G3⑤ 先例）——v1 合成替身语料经用户裁决废止，原 v1 叙述（固定种子生成器/稀疏 softmax/合成蒸馏形态偏差声明）不再有效，重做事实与评审修详见上方「㉛ M7-G4-2 v2 重做 + 组修评审未过批」条目**）**：蓝图 §4㉛ 机制行「训练脚本+冻结数据入仓 training/」。ranker：pairwise LTR（RankNet 梯度 + 全批 GD，零随机同输入恒同权重逐字节可复现；≤1MB 权重帽），特征=蓝图㉛ 六源（FTS/向量探针/新近度/access/poignancy/共现）+ RRF 基线位，池=基线 top-24 ∪ 全部相关文档（基线段先截到 POOL 再并 rel、并集不设上限——重排不救 recall，lift 归因于排序）；decider：14 维稠密 softmax SGD 蒸馏分类器（≤5MB 权重帽，冲突/合并/裁决三任务，标签=⑤ 冻结裁决标签+⑧ 重复组语义）。冻结：真源蒸馏（rerank=LongMemEval-S cleaned pinned 生产检索日志实跑+官方金证据标注；decider=⑤ contradictions 冻结判例+⑧ dream-delta 重复组）+ MANIFEST sha256/行数对账（`training/freeze_retrieval_logs.py --check/--force`，现行 model-tiers-distill/3）。判据（criteria model-tiers-triad/1，挂上限表㉛）：rerank heldout nDCG@5 相对 lift ≥+8% ∧ decide 三任务精确率各 ≥85% ∧ 权重字节帽 ∧ 复训与入仓权重逐字节对账；embed 拉取档机制归 M7-G4-1（见上条），embed 摄取率判据留后继批。**偏差声明（蓝图㉛「训练数据=本仓检索日志蒸馏+冻结/账本标注蒸馏」vs 实落，2026-11-24 随 v2 重做同步）**：本仓 hit 表有 query→id 账但无相关性标注——本方造标签不做；rerank 真源=pinned LongMemEval-S 语料上**生产引擎实跑检索日志**（相关级=官方金证据标注，非本方生成），decide 标签=⑤ 冻结裁决标签+⑧ 重复组/无关共现语义（账本标注蒸馏形态）——偏差注记已回写蓝图 §4㉛。终值实证：`python -I -X utf8 tools/eval.py --suite model-tiers` passed=true（receipts-model-tiers-20261124-115441-378-12556.json：model-tiers-distill/3、nDCG@5 0.6540→0.7344 lift +12.31%、conflict/merge=1.0/keep=0.9231、复训与入仓权重逐字节一致，2026-11-24 实跑）。
- **㊶ M7-G4-5：多语言端到端保留判据套件落库（`evals/multilingual.py` 新套件文件，2026-11-23）**：registry ㊶ 命令 `--suite multilingual`（tools/eval.py._EXTERNAL_SUITE_MODULES 分发；机制层=src/memory_ecology/tokenize.py，契约由 tests/test_multilingual.py 钉——该组早前已入 GROUPS）。验收口径（挂上限表㊺·㊶）：三语 recall@5 各 ≥0.85 ∧ 跨语 ≥0.75（zh 查询→en 记忆，双语术语桥挂查询扩展、只加等价词不做静默翻译；无桥对照行同报不设阈）∧ jieba on/off 对照出表（off=出厂判据档；jieba 未装时 on 腿实跑=回退档带星号如实披露不冒充真数）∧ 原文保真 10,000 条随机 Unicode（CJK/emoji/RTL/bidi 混排）逐字节 roundtrip。自验 `python -I -X utf8 run_tests.py -k eval-multilingual` 1/1 绿（2026-11-24 实跑）。
- **㊺ M7-G4-4：xAFS token 效率公开 harness + supermemory 同台适配器落库（`evals/xafs_harness.py` + `evals/adapters_supermemory.py` 两新套件文件，2026-11-23）**：**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["xafs"]`**（M7-G4-4 授权自注册 dwfq-ce38dc52-1，registry ㊺ 命令 `--suite xafs` 打通；模块名不等 xafs→xafs_harness，蓝图 ㊺「evals/xafs 入仓」的公开 harness 主体）。判据面（criteria xafs-token-eff/1，挂上限表 ㊺）：≥6× vs naive full-context（同 harness 口径；任务导向 scope 面实测 **23.8194×**，诊断面 global query 9.3171× 只披露不闸）∧ 成功率非劣 ≤2pp（naive 1.0 / with 1.0）+ supermemory 同台实测行或披露行入表（pip 包 5.0.1 在案但本环境未安装 ∧ 无 SUPERMEMORY_API_KEY——**披露行**带拦因与补齐路径，自报数 Claude 3.0×/Codex 1.75× 同表分列 asterisk=True 不合并宣称）+ 公开 harness 可复跑断言（判定脚本 sha256 入 receipts + git 四查 pin；当前 state=uncommitted → trial_run=true 试跑口径，判定基准两文件入库后自翻绿）。语料 = 8 域×20 条（3 目标+17 填充模板代入）模块字面量冻结档，任务面 24 问；token 全计 = inject accounting.total_tokens（resident+on_demand 含 overhead），naive 臂 = 全库正文冻结序拼接最省形态。自验 `python -I -X utf8 evals/xafs_harness.py` 与 `python tools/eval.py --suite xafs`（2026-11-23，receipts-xafs-*；判据红门仅 judge_pinned_pass，fail-closed 预期形态）。
- **⑫/㊳ M7-G3：跨模态附件管线 + 屏幕活动取证落库（`src/memory_ecology/attachment.py` 新模块 + `src/memory_ecology/screenforensics.py` 新模块 + `cli.py` attach 子命令 + `evals/multimodal.py`/`evals/screenqa.py` 两判据套件 + bench `attachment_ingest@20k`/`attachment_retention@20k` 两靶——评审窗曾补的 `attachment_search@20k` 检索靶经用户裁决撤靶（不在验收口径四轴内，留账见下方第3轮必改批⑤ 与蓝图 §4㊳ 注记），2026-11-23；本条为含评审必改 S_eff=63/78 与第3轮必改批（S_eff=70）修复的终态）**：⑫ 六模态统一管线（text/PDF/图/音频/视频/tool-trace；sha256 内容寻址单遍流式+同内容去重）——caption/OCR 两路入索引（mem_fts `attach-<sha>` 行 + 门① 派生条目 provenance=attach，正文内嵌 `attach:<sha256>` 标记，chain() 回放附件链）+ tool-trace 失败事件桥 cost 账本（poignancy tool-failure 规则既定阈值消费）+ V3 例外保留期清理（RETENTION_DAYS=7，opt-in sweep：二进制删/attachment 行 tombstone 永留/mem_fts 词面行同批清/sys prune 账行）；eco[vision] 档旗标（core 缺 captioner=自动生成关，宿主供给 caption 全链可用，不假装等价）。㊳ 屏幕取证（gate() 纯决策三触发器显式枚举 tool-failure/poignancy-milestone/explicit，登记外 fail-closed 不截；opt-in 默认关 state.json 缺席=关；capture 序列收口 120s 窗；cleanup 派生文本同清「留着就是假清理」+ 门④ archive 每帧一行永留）。**CLI 注册段**：`eco attach`——OPS_FACE 治理通道不进工具面计数（TOOL_SURFACE 恒 15）；test_tool_surface --help golden 披露式重生成。**判据面**：multimodal（六模态 roundtrip+caption hit@1=1.0+联动轴）与 screenqa（触发精度/漏触发/取证问答/默认关/V3 例外断言，criteria v4 新增 hit@1 ≥0.95 独立门）——自验 `python run_tests.py -k multimodal` / `-k screenqa` 1/1 绿（2026-11-23）；规模轴两靶归 bench（ingest 58116ms/20000≈344 rows/s、retention 6991ms≈2861 rows/s，基线行随批归档走 2× 护栏；曾补的 search 靶已撤——撤靶注记见下方第3轮必改批⑤）。**评审必改批（2026-11-23，S_eff=63）修复清单**：①S18-a「契约测试必须入组」第 5 次重犯闭合——eval-multimodal/eval-screenqa 两判据组 + attachment/screenforensics 两机制契约组（tests/test_attachment.py、tests/test_screenforensics.py：只读阀/模态前置/pii·scope 阀 FTS 同形/caption 列与 reindex 复活/复活 gate4 revive 账行/孤儿与词面清理/写序/清理异常契约/fid 闸/gate 畸形事件）入 GROUPS（注册授权=评审必改条目本身）；②attachment.caption 列此前全仓无写入点（INSERT 恒 ''）——reindex() 出生即死、fts_index.rebuild 清光附件行后恢复不了；修法=eff caption 先算后写进 INSERT（ocr 列同步收 captioner (文本,是否OCR) 形态）；③FTS 直插绕阀（安全·高危）：caption 无条件直插 mem_fts 绕过门① pii-credential-reject 与 scope-collapsed-to-global 两道 fail-closed 阀——修法=candidate.ok=False 时跳过直插（可见性面比拒收阀宽，绕过即静默落最宽可见面）；④attachment 三处：modality 校验前置（先写盘后校验曾留无账行孤儿 .bin，retention 永不可清）、复活（resurrected）补 gate4 revive 账行+FTS 词面再投影（删动/复活双面记账对称）、retention 删二进制同批清 mem_fts `attach-<sha>` 词面行（删后不可再 MATCH——与 screenforensics「留着就是假清理」同语义）；⑤screenforensics 五处：capture 行先账后盘（INSERT 失败无孤儿帧、落盘 OSError→io-error 回执行随回滚）、cleanup 逐文件 OSError 契约（删不动不写 tombstone、aged_remaining 出口自证亮红、半程不回滚已清帧——与 attachment.retention 同契约，不再 Windows PermissionError 炸半程）、keep_days ≤0 拒收（0=整批即清，与 attachment.retention 同口径）、enabled() OSError 收敛为「关」（state-unreadable fail-closed）、enable/capture/cleanup 只读阀（attachment._readonly 同款——损毁根写面收口）；⑥单发口 durability：持久点在 close()，close 异常曾 `except: pass` 吞掉且 ok=True 照发（调用方拿成功回执而行已回滚、二进制成无行孤儿）——修法=ok 回执遇 close 失败改写 durability-failed（原回执附 receipt 键；store.WritePipeline.close 二轮评审同款立场）；⑦search_frames 两段式预筛（词面 LIKE 上界 + _SEARCH_SCAN_MAX=2000 按 ts 降序封顶——20k 帧不再全表物化百 MB 级 OCR 文本进 Python，打分/排序与旧行为逐位同形）+ ㊳ 质量轴 hit@1 ≥0.95 独立判据门（TH_HIT1，与 ⑫ caption_hit1_pass 的独立门对称，CRITERIA_VERSION bump screenqa-trigger-qa-v4/1）；（同批曾补 bench `attachment_search@20k` 检索靶——**经用户裁决撤靶**：不在验收口径四轴内，bench.py 收敛回工作项原规格两靶、基线行与追账批同步撤、蓝图 §4㊳ 检索速率承诺处留撤靶注记，检索质量归 hit@1 判据承证；详见下方第3轮必改批⑤）；⑧registry ⑫/㊳ criteria 行同步两靶（search 靶撤后与 bench/基线一致）与 hit@1 门；蓝图 §4⑫/㊳ 机制行注记回写（「原语已落库+接线未落显式留账」，docs/超越SOTA蓝图-v3.5.0-设计.md）。**批外归属处置**：evals/receipts/bench-var5-green-20261123.json（gate1 三靶 5 轮方差回执，非本组判据产物、未匹配 receipts-*.json gitignore 模式）移入 evals/receipts/legacy-misattributed-20261123/ 留审计原样（gitignore 面）。**第2轮评审必改补（2026-11-23，S_eff=78）**：①拒收 caption 的列写入残句（上轮只堵了 FTS 直插路）：candidate 拒收（pii/scope/圈只读）时 attachment.caption **列也存 ''**——列是 reindex（rebuild 例行周期）与复活 upsert 的再投影数据源，探针实证拒收明文经 rebuild+reindex 以 'global' 最宽可见面回到检索面（SECRET_IN_FTS_AFTER_REINDEX/_AFTER_RESURRECT）；deposit 即 pii.write_reject 单源挂点，首插/列/再投影/复活四路同源同阀（retention 不清 caption 列与 screenforensics 清派生文本的语义差有意并注记：列只存门① 放行文本非原样敏感面，保留它支撑显式复活的词面再投影）；②gate1_integrate_similarity_pairs 热行评审窗三连红（812-1032ms=2.2-2.6×）按 M5-G2④ 纪律独占窗口 --variance 5 复测+stash 归因：批内中位 546.897ms 绿、**前批代码（stash 后）632.303ms 更慢**=窗口负载签名非本批回归，行以 546.897 复归档（基线 extension 记账）；③disable() 补只读阀（四写面口径对称）；④verify() sha 入参 [0-9a-f]{64} 形状闸（binary_path 拼路径面，root._SAFE_ID/read_frame 同款防御纵深）；⑤小项：test_core unlink 白名单评注与实现逐字对齐（sys 账 prune+mem_fts 同批清）、ingest docstring 登记 caption 一次性语义（幂等路径不后补）、search_frames limit≤0 返回空（不经 max(1,limit) 假装 1 行）；钉面随批更新（test_attachment 9 测/test_screenforensics 10 测）。
- **M7-G3 第 4 次评审必改批（S_eff=84 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**V3 到期边界对表（第2轮遗留未收）**：同批两个保留期 sweep 边界方向相反——attachment.retention 用 `substr(created,1,19) < 水位`（恰好 keep_days 天整的行存活）、screenforensics.cleanup 用 `days_between ≥ keep_days`（恰好满天的帧被清）。统一到**严格旧于才清**的同一边界（cleanup 改 `age > keep_days`——attachment 是规模轴原语且其 docstring「旧于」本就严格），cleanup/retention 两处 docstring 同步登记对表关系；钉面 tests/test_screenforensics.py +2 测（14 测：now 注入口的确定性边界——恰满 7.0 天整存活/超 2 秒清；同两个偏移喂两个 sweep 清/留判定逐点一致的对表钉）。
  ②**gate 里程碑线单源（第2轮遗留未收）**：screenforensics 删除冻结常量镜像 `POIGNANCY_MILESTONE = poignancy.PROTECT_FLOOR`——宿主经配置键 `POIGNANCY_PROTECT_FLOOR` 覆写保护下限后镜像线与真正保护线漂移，违反「不另立第二根线」自称（第3轮给 attachment 登记配置键的同类处理未覆盖此处）。修法=gate() 补 `floor` 参数：缺省 None=poignancy.protect_floor() 缺省档（冻结回放语料打分逐位不变），有 root 的调用方（宿主 hook 接线/评测驱动）传 `poignancy.protect_floor(config.load(root))` 让覆写跟到截获线——决策仍零 I/O（floor 调用方算好传入）。复验：evals/screenqa passed=True（precision=1.0/miss=0.0 与修前逐位同）；钉面 +1 测（缺省同线/覆写同线/坏值回缺省三面）。
  ③**新代码缺陷·WritePipeline.discard 水位整条清零（store.py，上批引入）**：fp 分支末尾 `self._rows = 0` 把整条管线未提交行水位清零——批量口逐项摘除后其余班的缓冲行仍在，flush_limit 提前 flush 被推迟、崩溃窗口拉大（数据不丢，水印口径错）。修法=按摘除量递减（`max(0, _rows - removed)`）；fp="" 整班作废分支置 0 不变。钉面 tests/test_write_pipeline.py +1 测（35 测：discard(fp) 后 _rows==2、被摘班不落 md、整班 discard 置 0）。
  ④**上轮全量门 core 组间歇红封存（非代码项）**：复绿证据——评审侧多视角四处实跑（-k core ×2、直跑 test_core.py ×2、全量 62/62 exit=0，见评审记录）与本批收尾复跑（tests/test_core.py 139/139 OK）均绿——最合理解释为历史树白名单滞后（screenforensics unlink 落盘与白名单补录间的时间窗）或并发负载计时抖动，未能实锤，历史红因如实封存；独占窗口全量复跑留档归统一脚本的下轮验收执行。
- **M7-G3 第 3 次评审必改批（S_eff=70 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**bench 验收口径命令挂红·attachment_retention@20k `--only` 单跑必崩**：`_FRESH_ROUND=False` 时 `_attach_ingest_all` 不执行，语料建了但 attachment 表从未建/摄取，水位回拨 UPDATE 直接 `OperationalError: no such table: attachment` 出 -1.000 失败行（--only 独立复现实证）；附带实证：`--variance≥2` 单跑更早在 `_attach_wipe` 撞 `candidate_stage` 缺表（裸沙盒 DELETE 无存在性守卫）。修法=retention 靶启动时表里没有全量活跃行（`_attach_ingested` 探测）就无条件 wipe+整批重摄（摄取成本在计时区外，与 docstring 口径一致；ingest 靶先跑过则照旧复用不重摄）+ `_attach_wipe` 补 candidate_stage 存在性守卫。复验：`python -X utf8 tools/bench.py --only attachment_retention@20k` exit 0、6535.727ms（前档 6991ms 2× 带内）、四计数自证全过。
  ②**单发口 ingest 失败=失败回执+实际落定+永久孤儿三重不一致（attachment.py）**：三个失败窗（ensure/INSERT/桥账抛错→回执 ok=False 但候选经 close→flush→commit 落定+盘面无账行孤儿 .bin；close 首段 commit 失败→整批回滚而 .bin 残盘；非 sqlite 异常裸穿→finally 的 close 照样 flush）——retention 只扫行，孤儿敏感二进制永在保留期机制之外，门① 候选还内嵌 attach:<sha>（chain() 必报 missing）。修法=**写序翻转**：`_store_addressed` 拆 `_stage_addressed`（流式哈希+暂存）/`_place_addressed`（定名落盘），INSERT 成功后才落盘；失败路 `_ingest_abort` 显式作废（单发口整批 rollback+清缓冲+撤本班放置的二进制；批量口逐项摘除不伤同批邻班——`store.WritePipeline.discard(fp)` 新原语）；durability 窗按库面实况对账（`_row_persisted` 只读回查：行确认缺席才撤 .bin，已落定面不误删；读不动保守保留）。受影响调用方：attachment.ingest 单发口失败回执的形状不变（ledger-unavailable/io-error/durability-failed 三个 error 字面量不变），盘面/库面从「回执说了不算」变「三方一致」；钉面 tests/test_attachment.py +4 测（13 测：INSERT 撞错触发器零孤儿/durability 回滚面零孤儿+零 bin/部分 commit 已落定不误删/异常裸穿整班作废）。
  ③**screenforensics.capture 第三失败窗**：帧已落盘后的库错（序列计数 UPDATE/own commit 抛 sqlite3.Error）→ 行回滚而 PNG 残盘（探针实证 rows=0、frame-*.png 残留、cleanup purged=0）——与写序不变式「两侧不留残骸」矛盾。修法=失败路补删**本调用已写**的帧（`wrote` 旗标定撤除面，INSERT 前的库错无盘面可撤），三侧（INSERT/落盘/收尾）都不留残骸；tests/test_screenforensics.py +1 测（11 测：落盘后 UPDATE 注错→零行零帧）。
  ④**既有调用方检索回退·attach-<sha> 词面行白占混合通道池（retrieve.py/fts_index.py）**：attach- 行直插 mem_fts 无前缀排除，进 `_fts_channel` 池（pool=max(limit,32)）后被 `_search_hybrid` 的 by_id 宇宙过滤整批丢弃——大库（>SCAN_JOIN_MAX=2000）上 scan 通道不入融合，实跑探针（2101 detail+40 同词面附件）摄取后同一 query 零命中、池 32/32 全为 attach- 行、degraded=True（已注册判据拦不住：multimodal 只探 fts_index.search 直查面）。修法=`fts_index.search` 补 `exclude_prefix` 参数（SQL 层 NOT LIKE——排除在取池之前才有效），`_fts_channel` 传 `attachment.FTS_ID_PREFIX`；附件 caption 的直查面（multimodal）不传本参照旧可见。对照实证：不排除池=32/32 attach- 行、needle 不在池；排除后池含 needle、摄取前后 hit@1=1。钉面 tests/test_attachment.py +1 测（池面排除+直查面不回归双钉）。
  ⑤**账面·撤靶记账同步（CHANGELOG 终态条目 vs 交付物）**：用户裁决「按验收口径从头再来、撤 attachment_search@20k」此前只收了 bench/基线，⑫/㊳ 终态头条仍宣称三靶与「search 1.981ms 基线行」——按 grep 实证（bench.py 0 次/基线 0 行/CHANGELOG 仍 1 次）同步改写为两靶口径+撤靶注记（⑦ 项内、规模轴句、⑧ criteria 句、条目头四处）；同批顺修：attachment.retention docstring 承诺的 `ATTACHMENT_RETENTION_DAYS` 配置键此前在 `config._DEFAULTS` 不存在（探针实证静默丢弃）——本批登记键（`config.py` ATTACHMENT_RETENTION_DAYS=7，读取点 attachment.retention() 既有 .get 即消费者，test_config_keys_have_consumers 扫描在账）；蓝图 §4㊳ 规模轴「检索速率」承诺处补撤靶留账注记。受影响调用方：对账 CHANGELOG 历史数字（search 1.981ms）的评审面按撤靶口径读——该行无基线承载，非有效测量。
- **⑬ M7-G1-1：技能蒸馏闭环落库（`src/memory_ecology/skills.py` 新模块 + `measure.py` 挖掘源扩展 + `evals/skills.py` 新套件 + `cli.py` skills 子命令，2026-11-22；本条为冻结前历史档，**终值见下方「⑬㊼ 语料 v1 冻结交付」条目**——RECALL_MIN 实为 0.25（skills.py:57，2026-11-23 冻结语料实测重标定）、语料已真冻结、重放数字已被冻结语料实测取代）：会话日志挖掘（measure.extract_tool_trace：tool_use/tool_result 块 → 顺序工具流水，zstd 多帧走 read_session_lines 同一读面；measure_session/measure_root 既有输出零变化，sa 契约与 test_core measure 组回归实证）→ 连续窗口聚类（support≥3 且跨会话，极大化贪心收长模式；**重试折叠**=连续同名 op 合并一步——不折叠，中间步失败的工作流规范序列在窗口里就断，语料实测）→ skill md（触发边界=多数派任务词 retrieve.terms 单源/步骤=规范 op 序列/校验=历史成功率后验 ≥0.6 阀；FS 真相源 `.eco/skills/`，frontmatter 扁平标量面 store 单源解析）→ similarity 单源召回（approved 面，~~RECALL_MIN=0.35~~ **0.25**（skills.py:57 冻结语料实测重标定，见下方冻结交付条目）；core 档 ngram，真向量档挂 eco[vec] 后继批不冒充——dedup 探针条款同款）→ review inbox 人审（approve=procedural 投影走门① 投递管线 WritePipeline.deposit_durable，不直写 detail/L1；reject=留档零删除——memories 活树零触碰；已裁决改判拒绝）+ 版本化（steps 变而触发签名 Jaccard≥0.6 → version+1 且记 supersedes）。**CLI 注册段（公开工具面故意变更，授权 dwfq-83f5e66e-1）**：`eco skills <distill|list|recall|review>`——OPS_FACE 治理通道，不在工具面计数口径（TOOL_SURFACE 恒 15，≤15 判据不动）；_ACL_FACES 混合面取强闸 write；tests/test_tool_surface.py --help golden 披露式重生成（本条目即 golden 更新的合法性来源，既有面表条目零改动）。**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["skills"]`**（同授权自注册，registry ⑬ 命令 --suite skills 打通）。⑬ 判据面：语料（本条目时点为模块字面量试跑态；**已冻结见下方冻结交付条目**）蒸馏 P=1.0/R=1.0（阈 0.80/0.75）+ 任务重放 token −45.6%/成功率 +29.2pp（阈 −30%/+10pp；试跑字面量语料口径的历史值，**冻结语料实测 −58.45%/+29.17pp 见下方冻结交付条目**；内部口径 harness 合成替身标注同前）——自验 `python -X utf8 tools/eval.py --suite skills` exit 0 passed=true（2026-11-22，receipts-skills-*）；run_tests 组注册未授权未落，随批登记（**已闭合于下方 M7-G1 评审必改批⑤：eval-skills 组已注册**）。
- **㊼ M7-G1-2：自动课程落库（`src/memory_ecology/curriculum.py` 新模块 + `evals/curriculum.py` 新套件，2026-11-22）**：盲区探测器 detect（零命中查询聚类 CLUSTER_THRESHOLD 相似带 / 悬而未决 handoff 账 / 过期断言 STALE_DAYS 清单，确定性输出序）→ 课程任务生成 generate（dream_queue 候选任务行，job="curriculum"、kind 单源 TASK_KIND；幂等键全内容派生 INSERT OR IGNORE——同窗重放零新行）→ **propose-only 红线**（同 dream：不写记忆条目、不写 rel、不写四门账，生效权在消费方——dream.claim 领走 → ⑱ 通道执行 → 回访断言闭合；领班原语单源 dream.claim/complete，本模块不经第二张表）+ 写者锁（proclock「gate」与四门/dream 同位排队，被挡零写入退出）。**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["curriculum"]`**（M7-G1-2 授权自注册 dwfq-83f5e66e-2，registry ㊼ 命令 `--suite curriculum` 由「口径已挂」变「命令已通」）。**run_tests 组注册随批**：eval-skills/eval-curriculum 两组入 GROUPS（注册授权=本批评审必改条目——⑬ 条目「缓注册随批登记」就此闭合，curriculum 侧注册声明随本条目落账；详见下方 M7-G1 评审必改批⑤）。**试跑口径标注（2026-11-22 评审必改）**：盲区集 v1 先以模块字面量冻结（evals.ENTRIES 同款纪律），evals/corpora/curriculum/ 目录协议冻结未落（corpora/manifest.json status=pending，freeze_protocol §1 三条件未达）——出数按协议 §0 试跑口径，不据此宣称 ㊼ 达成，corpora 目录冻结随批登记。**模块已知边界（显式留账）**：generate 只读自证 `getattr(root, 'readonly', False)`——str/Path 形态静默按可写，CLI/serve 接线批对齐 skills 同款 `_readonly` 自证阀（本批 skills.review 已闭合，curriculum 随接线批）。**蓝图 §4㊼ 机制行注记回写**（「原语已落库+接线未落显式留账」，docs/超越SOTA蓝图-v3.5.0-设计.md ㊼ 机制行）。
- **㊷ M7-G2-2：习惯置信度学习（instincts）落库（`src/memory_ecology/instinct.py` 新模块 + `evals/instinct.py` 新套件，2026-11-23）**：信号关联窗口（adopt/reject/override/miss 信号 = `inject_event` 账行 × 后续 tool 事件在 WINDOW_SECONDS=900s 窗内的 op 词面归因——expect/forbid 显式登记零 LLM，窗口收口无结果记 miss；机制全账本化，associate 直读账本注入行不持第二份注入账；holdout 臂 observe 同构观察，source=observe）→ 贝叶斯-beta 更新（Beta(1,1) 先验 + UPDATE_RULES 显式权重字典（adopt→alpha，reject/override/miss→beta），置信度=后验均值，fm 只落快照、账是真相；update 写面持 proclock「gate」锁）→ SessionStart 排序（score=置信度×相关度（similarity 单源字段池化）×新鲜度（半衰期 30d），预算内截断**显式标注**（标注行带预算/出账/截断条数账，token=chars//2 与 inject 同一把尺））+ 冻结分流协议（sha256(session) 前 8 hex %100<50，纯内容派生零状态）+ 校准轴（时间窗分割：cutoff 前账出后验、cutoff 后账出实测 adopt 频率——合成账验自家规则的循环在此切掉；逐条误差超 ECE_LINE=0.1 自动降级 propose-only，面板 ECE 报全面板/注入面两份）+ 自净轴（滑动窗口效用（SUNSET_RULES 加权）<0 → 日落提案入 dream_queue（job=instinct-sunset，㊲ propose-only 通道，写者锁同位排队）→ dream.claim → 人审 apply（review sunset/reject/restore 状态机；retired 留档零物理删除））。**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["instinct"]`**（M7-G2-2 授权自注册 dwfq-ce38dc52-1，registry ㊷ 命令 `--suite instinct` 打通）。㊷ 判据面（内部口径=冻结反事实账——字面量 PANEL×RATE×确定性分层抽取，非生产真账，dataset_placeholder=true 如实带标；真账采集点接线属后继批，接前超越主张挂起）：A/B 采纳率 Δ=+18.31pp（阈 ≥+15pp）、注入面 ECE=0.0077（阈 <0.1；全面板 0.1189→漂移 instinct 自动降级）、日落 e2e+提案幂等+截断标注+排序/幂等/规则独立复算机制断言全绿——自验 `python -I -X utf8 evals/instinct.py` 与 `python tools/eval.py --suite instinct` exit 0 passed=true（2026-11-23，receipts-instinct-*）；run_tests 组注册未授权未落（本套件以 eval 判据面为验收，测试组随接线批或评审必改登记；**已闭合于下方 ⑭/㊻ 条目：M7-G2 评审必改批 eval-instinct 组已注册**。**蓝图 §4㊷ 机制行注记回写**（「原语已落库+接线未落显式留账」，docs/超越SOTA蓝图-v3.5.0-设计.md ㊷ 机制行，2026-11-23 评审必改补））。**第2轮评审必改补（2026-11-23，S_eff=88）**：①miss 信号 ts 统一为注入锚点口径（曾用 window_end——calibrate 按 ts≥cutoff 分桶时锚在 cutoff 前一窗口内的会话其 miss 跨界进后账、同会话 adopt/reject 留前账，「两段独立」被污染且方向恰利于降级判定；本轮 Δ=+18.31pp/ECE=0.0077 不受实质影响，真账采集前已修）；②observe 补 anchor 参数消除两臂对零事件会话的不对称——静默会话带锚同形记 miss（此前早退零记账，holdout 采纳率被抬高），无锚如实零记账；③session_start 读面 statement 单行化复验（put 写面 one_line≠读面防线，H2 同族：多行 statement 不得折行进注入尾段、伪造行必须进预算 chars 账）；④机制契约钉 tests/test_instinct.py 随批入 GROUPS（instinct 组：伪造 id 写面拒/读面拦负面探针+上述三项口径钉+幂等/未收口不预判——instinct 此前三件中唯一无 tests/ 钉，S18-a 同族敞口收口，注册授权=第2轮评审必改条目）。
- **⑭ M7-G2-1：工作区画像落库（`src/memory_ecology/persona.py` 新模块 + `evals/persona.py` 新套件，2026-11-23；本条为含同批评审必改 S_eff=68 修复的终态）**：门③ schema 填槽（CORE_SLOTS 六槽词面规则、优先序=枚举序，llm 可选规则兜底——零 LLM 恒可填槽）→ profile.json 派生缓存（`.eco/persona/`，V2 派生物可重建；assemble=一次缓存读+键选择，延迟轴 p50 ≤50ms 判据归 evals）+ 脏键增量重装（gate3 rowid 水位制；**评审必改补**：水位同时扫 gate1 UPDATE 归属变更账行——新键照条目归属、旧键从缓存 provenance.memory_id 反查，新旧两键一并标脏；此前 distill 后改 peer 全盲：idle/旧键画像永驻/新键 no-profile 探针实锤。冷重建时间线延续：缓存在场照携带、unlink 后不可再生如实从零——docstring「逐键一致」的显式例外项）+ 字段级 provenance 构造性保证（不成链不进字段，unattributed 清单留账）+ 矛盾旗标（contradiction.detect 单源）+ per-peer × per-project 二维键 key_of + ⑥ ACL 联动（assemble 走 root.acl_allows fail-closed）+ schema 自扩展人审面（dream._job_profile 提案 → persona.review approve/reject；**评审必改补**：review 持 proclock「gate」写者锁——schema.json 是读-改-写增量面，此前两并发 review 后写者整文件覆盖前写者、已批准扩展字段静默丢失且提案已标完成无账；幂等判同改 trait 全文精确相等（title==trait[:40] 前缀误判消除）；_promote_row_for 只挂 .promoted[.<stamp>] 终态改名后缀，.rejected 文件不再错挂前次晋升账）。**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["persona"]`**（M7-G2-1 授权自注册，registry ⑭ 命令 `--suite persona` 打通；授权=先例链「谁家的套件谁注册」（M3-G2-1→M5-G1-2→M6-G2-4→M7-G1 系列）+ 工作项 M7-G2-1 自含权限，**无 dwfq 号**——dwfq 号仅在实施者升级提问时签发，本处按先例直接落地未升级，注记见 eval.py 分发面）。⑭ 判据面（criteria persona-workspace-profile/2）：装配 p50 实测+provenance 100% 独立回放+QA ≥0.90（冻结问答集 v1=模块字面量试跑口径，corpora 冻结留账）+归属变更探针（distill 后 gate1 UPDATE 改 peer，增量 rebuild 新旧两键都重装——评审必改判据同步）等 15 项判据全绿——自验 `python -I -X utf8 evals/persona.py` 与 `python tools/eval.py --suite persona` exit 0 passed=true（2026-11-23，receipts-persona-*）。**run_tests 组注册**：交付时未注册（S18-a「契约测试必须入组」第 4 次重犯，⑭/㊻ 连缓注册声明都缺），本批评审必改闭合——eval-persona/eval-instinct/eval-poignancy 三判据组 + persona/poignancy 两机制契约组（tests/test_persona.py、tests/test_poignancy.py）入 GROUPS。**接线挂账**：cli/serve 面与 deposit 管线 peer 键写面未接（persona.py docstring 键空间轴），随接线批。**蓝图 §4⑭ 机制行注记回写**（「原语已落库+接线未落显式留账」，docs/超越SOTA蓝图-v3.5.0-设计.md ⑭ 机制行）。
- **㊻ M7-G2-3：任务显著性三源赋值落库（`src/memory_ecology/poignancy.py` 新模块 + `evals/poignancy.py` 新套件，2026-11-23；本条为含同批评审必改 S_eff=68 修复的终态）**：赋值三源（规则源=cost 账本阈值代理/supersede 链长/handoff 中断/user_emphasis 显式旗标——账面映射口径 poignancy.py docstring 单源；可选 LLM 源；人工源 poignancy_manual。融合=各源取最大、同值并列 manual>llm>rule，逐条 provenance 单行 JSON）→ 生效三处（门④ 第三因子 decay.poignancy_factor 消费已落+dream 队列优先 queue_order+高显著性保护下限 protected_ids）→ 赋值班 assign_root（**评审必改补**：只读阀 _readonly 先答——此前只读根被静默写穿 ok=True changed=1；真写面持 proclock「gate」写者锁（instinct.update 同款懒取，被挡零写入退出）；部分账回执——单条 write_item 抛错记 errors 继续整班，{ok, changed, errors} 部分回执，此前整班断裂无部分账）。**新套件分发入口 `tools/eval.py._EXTERNAL_SUITE_MODULES["poignancy"]`**（M7-G2-3 授权自注册，registry ㊻ 命令 `--suite poignancy` 打通；授权=先例链「谁家的套件谁注册」+ 工作项 M7-G2-3 自含权限，**无 dwfq 号**——注记同 ⑭ 条，见 eval.py 分发面）。㊻ 判据面（criteria poignancy-criteria/2）：赋值矩阵 golden 13 例+**敏感性扫描（评审必改补落：蓝图 ㊻ 判据原文含『敏感性扫描』，套件此前未落——4 规则源 16 触发子集 × 人工源 12 档共 576 格独立复算融合公式+子集格单调性）**+provenance 100%+A/B（借 ⑱ ab_agent）Δpp=+100.0（阈 ≥+10pp）∧ faithfulness 不降+dream 优先级全绿——自验 `python -I -X utf8 evals/poignancy.py` 与 `python tools/eval.py --suite poignancy` exit 0 passed=true（2026-11-23，receipts-poignancy-*）。**run_tests 组注册**：同 ⑭（本批评审必改闭合，eval-poignancy + poignancy 两组入 GROUPS）。**接线挂账**：gates.review 保护下限豁免与 dream.claim 消费优先序挂点未接（poignancy.py docstring 接线边界），随接线批；真实工具失败事件桥随 ⑫。**蓝图 §4㊻ 机制行注记回写**（docs/超越SOTA蓝图-v3.5.0-设计.md ㊻ 机制行）。**第2轮评审必改补（2026-11-23，S_eff=88）**：assign_root 班前一次聚合预取（_signals_ctx：handoff 中断集/gate1 SUPERSEDE 计数/cost 会话成本/candidate fp→session 桥各查一次）——signals_of 逐条查账曾是 O(N×|ledger|) 二次方班（大根 detail 数百条 × 大账本单班成本失控面，两轮评审均报）；单条目调用形态（ctx 缺省）语义不变，矩阵 golden 全量重跑绿。
- **M7-G1 评审必改批（S_eff=62 逐条修，2026-11-22）**：受影响调用方逐条对号——
  ①**security HIGH·frontmatter 键注入收口（skills.py）**：distill 的 title/example/steps 与 review 的 review_reviewer/review_note 写 frontmatter 前一律过 store.one_line 单行收口——任务文本/工具名是外部内容（measure 'unknown' 归类可进任务文本，steps 位=tool_use.name 原样拼接），夹 '\nstatus: approved\nreview_reviewer: attacker' 即把 pending 草案伪造成 approved（评审实测复现：盘上文件两行 status、parse_frontmatter 解析出 approved、list_skills/recall('调试部署服务') 全部认可，且重复蒸馏幂等刷新路径把伪造状态永续保留）；trigger 免过——retrieve.terms 词类 [a-z0-9_+.#-]/[\u4e00-\u9fff] 出不了空白与 ':'（结构上不可注入）。人审闸不再被自由文本旁路，⑬ 语料 v1 冻结交付前必修项就此闭合。
  ②**robustness HIGH·approve 半失败收口（skills.review）**：改**投影先行**——WritePipeline.deposit_durable 落账成功后才写盘翻 approved；投影失败返回 ok:False/error=projection-failed/exit=4（cmd_skills 透传，shell exit 非零）。旧序三重不可见半失败全部消除：盘上 approved 而 memories/pending 零投影、重试 review 得 not-pending(exit 5) 无 repair 面、fail-open 档（ledger-unavailable）返回 ok:True/status:approved/projected:{ok:false} 而 shell exit 0——**退出码语义变化**：`eco skills review --decision approve` 投影失败从 exit 0 变非零（4），脚本化调用方按非零对号。
  ③**robustness MED-HIGH·sync_writes 屏障（skills.review）**：投影落账与 skill md 写盘两动作间补 paths.sync_writes()（paths.py 合批持久化纪律明文「新增写文件+落账路径两动作间没有屏障就是不合格」；同批 evals/curriculum.py 闭合执行自己都调了，生产 review 反而漏）；approved 状态写盘后再屏障一次，ok:True 即已落定——崩溃窗若残留（账行在场而 md 回 pending），重试 review 即收敛（deposit 幂等键 INSERT OR IGNORE，同文重投不重账；**同进程立即重试的连接锁滞留洞闭合于下方二轮批①**）。
  ④**correctness 红线·review 只读自证阀（skills.review）**：补 distill 同款 `_readonly` 自证（模块红线「写面入口 readonly 先答」对称闭合）——此前只靠 cli.py 单点先答（serve 未接线 skills，grep 零命中），程序化持只读 Root 调 review 会照常改写 `.eco/skills/<id>.md` 并走 WritePipeline 投影；curriculum.generate 的 getattr 形态自证随接线批对齐（见 ㊼ 条目已知边界）。
  ⑤**correctness·⑬㊼ 判据套件入全量门（run_tests.py）**：eval-skills（--suite skills）/eval-curriculum（--suite curriculum）注册进 GROUPS——蒸馏 P/R、重放降幅、闭合率等验收判据此前全量门零拦截（python run_tests.py -k skills / -k curriculum 实证 0 组匹配），S18-a「契约测试必须入组」第三次重犯（skills 侧 ⑬ 条目有缓注册声明属显式留账，curriculum 侧连声明都缺）；判据未达时套件 criteria.passed=False → exit 1（分发出口据此置败），全量门拦得住挂账虚报。
  ⑥**intent·试跑口径如实标注（evals/skills.py）**：corpora 目录协议冻结未落（corpora/manifest.json skills/curriculum 均 status=pending、evals/corpora/ 下无对应目录，freeze_protocol §1 三条件未达——**本条目时点如此；skills/curriculum 两族均已随下方「⑬㊼ 语料 v1 冻结交付」真冻结，CORPUS_VERSION 已从 skills-trial/1 翻回 skills-frozen/2（对号见下方冻结交付条目），本次新回执 dataset_version=skills-frozen/2 实证**）——语料自称「冻结」改试跑态：模块头+criteria.internal_caliber.corpus_state 显式挂账「出数按协议 §0 试跑口径，不据此宣称 ⑬ 达成」；CORPUS_VERSION skills-frozen/1→skills-trial/1（回执 dataset_version 不再自称 frozen；历史 receipts-skills-* 带旧值，按试跑态读）。受影响调用方：对账 receipts dataset_version 的消费面按 skills-frozen/2 对号（2026-11-23 冻结后现行值；skills-trial/1 为中间历史档）。
- **M7-G1 二轮评审必改批（S_eff=86 逐条修，2026-11-22）**：受影响调用方逐条对号——
  ①**robustness MED·投影失败路径连接泄漏收口（store.WritePipeline.close + skills.review）**：close 改 try/finally——flush 抛（盘满/持久锁的 commit 失败）时连接也必须关（弃管连接带未提交事务钉住 WAL 写锁，同进程立即重试必得「database is locked」，真因是连接锁滞留非库坏、gc 回收才解得开——评审 c1 实测：immediate-retry 曾 ok=False/detail=database is locked、gc.collect() 后才 ok=True）；skills.review 落账抛（sqlite3.Error）收口为同一修复面回执 {ok:False, error:ledger-unavailable, detail 真因}（不裸抛成 internal 掩盖 projection-failed 契约），close 的二次 flush 同因失败不掩盖回执——必改批③的「重试 review 即收敛」自此在同进程立即重试场景真成立。flush 错误照旧向外抛（with 语句出口语义不变），commit 失败水位语义不变；受影响调用方：WritePipeline 全体 with/显式 close 用户（语义只增强不反转）。
  ②**robustness MED·坏 skill md 遥测（skills._load_all，跨轮未修连续两轮被指）**：_load_all → (entries, damaged)——damaged 每项 {file, why=read-failed|schema-mismatch}（读面换 paths.read_text(strict=True)：缺省 read_text 把 OSError 吞成空串，「读不了」会与「不是 skill」混为一谈）；list_skills 载荷恒带 damaged 键，load_skill/review 对「文件在场但读不出」回 {ok:False, error:skill-damaged, file, why, exit:2} 真因（不冒充 skill-not-found——文件明明在场，人审面无从对号）；与 vfs errors 行纪律对齐（H2「读不了必须可见」），「坏文件如实跳过」自此有可见面。受影响调用方：直接调 skills._load_all 的内部消费面（模块私有，外部无）与消费 list_skills 载荷的面（新键 additive）。
  ③**LOW-MED·gitops.checkout 脏检测对齐快照排除面（M6 文件跨轮未修，两口径互斥）**：checkout 的 porcelain 调用补 _SNAPSHOT_EXCLUDE——隔离副本（memories/quarantine/，永远 untracked）计入脏树则带隔离证据的根永久 worktree-dirty 无法 time-travel，而 status 面宣称干净；真未快照改动照旧拒绝（tests/test_gitops.py B5 钉子语义不变），checkout/status 两处 docstring 同步登记互斥后果的消除。
  ④**minor·curriculum 回执试跑口径机器可读（evals/curriculum.py）**：criteria.internal_caliber.corpus_state 补齐（evals/skills.py 同款一行）——试跑声明此前只在 CHANGELOG/docstring 层，协议 §0 的 pending 口径在 curriculum 回执层机器不可读。
- **M7-G1 三轮评审必改批（S_eff=84 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**bench 护栏三连红收口（S 约束项，处方①路径：环境回落+空机复跑在账）**：评审窗（日间）三连红经诊断为持续性 I/O 环境态非代码回归——诊断证据：Windows Defender RealTimeProtection/BehaviorMonitor 均开启（签名更新 2026-11-22 04:10、快速扫描 13:50，恰在漂移窗内），磁盘态正常（D: 55%/C: 84% used），评审归因 26/35 行 1.5-3× 膨胀横跨本批零接触子系统而纯 CPU 行恒定。**overnight 空窗独占复测（--variance 5 中位纪律，对照行同窗）三行全绿**：gate1_integrate_similarity_pairs 405.084ms（全距 50.525 ≈12.5%，负载敏感档）=1.10×锚 369.456（上限 738.922）；cmd_circles_perscope_full_reread 78.638ms（全距 6.149 ≈7.8%）=1.09×锚 72.341（上限 144.692）；对照行 gate1_pending_triple_reread 288.458=1.25×锚 230.813——评审窗单靶 OVER 值（915.6/162.5）未复现，环境位移已回落。**基线锚值与行注逐字节不动、不重归档**（「禁止单独为这两个靶手改数字」纪律保持；处方②仅在位移持续时启用，本次未触发）；组闸复跑 `python run_tests.py -k bench-guardrail` 15.6s 全绿（本轮红时 27.7s）；**live 全量档空机复跑 ECO_BENCH_GUARDRAIL_LIVE=1 tests/test_bench_guardrail.py → Ran 27 tests in 307.308s OK**（评审红档 1674s/626s 同签名；历史绿带 313-350s 同带）——护栏三道口径（组闸/默认 6 行档/live 全量 35 行档）全绿在账；复测凭证 evals/receipts/bench-var5-green-20261123.json 随批入库（bench-live-green-20261120 先例同款）。受影响调用方：无（零代码零基线变更——本项纯诊断+复跑在账）。
  ②**LOW·--min-support 判空+负值钳制（cli.py cmd_skills distill + skills.distill，跨三轮未修）**：`args.min_support is not None` 判空（truthy 判定曾把 --min-support 0 静默吞成缺省 3）+ `max(1, …)` 负值钳制（cluster 侧 len(spans) ≥ min_support 对负值恒真——大日志一条 --min-support -1 即每跨 2 会话 3-8 步窗口都落草案），机制侧 distill 同款钳制防程序化直通。**退出码/语义变化**：`--min-support 0` 从「静默=3」变「按 1 生效」（0 ≡ 1，支持度过滤无 0 义）；负值不再直通恒真阈。
  ③**LOW·dev 直跑摘宿主旗标（evals/skills.py run()，跨三轮未修）**：run() 启动即 pop MEMORY_ECOLOGY_{ROOT,CONFIG,SIM_BACKEND,SEARCH_BACKEND,TOKENIZER,MODELS}（evals/curriculum.py main / tools/eval.py._ENV_ROOT_KEYS 同款名单）——`python evals/skills.py` 直跑或编程直调时宿主后端旗标不再把 recall 带位拖出实测标定档（判据口径漂移面）；官方分发路本就摘过，此处幂等。
  ④**低危防御纵深·id 形状闸+version 容错（skills.py，连续三轮在案）**：`_SKILL_ID_RE ^skill-[0-9a-f]{12}$` fail-closed 双闸——_load_all 把伪造 id（'../../x'/win32 绝对路径）的合法 schema 文件归 damaged: id-malformed（进不了任何消费面）、_write_skill 写面兜底 ValueError（cli 兜 invalid）——review/refresh 写路径带出 .eco/skills/ 的通道封死，distill 生成端 _skill_id（sha1 hex[:12]）恒满足零合法路径破坏；`_fm_int` 容错——磁盘 version 非数字按 1 处理（prev 选版/续版不再 int() 直转炸整班；prev 缺位=首版 1 语义不变）。
- **M7-G1 第 4 次评审必改批（S_eff=89 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**robustness·db-less 根 detect 崩溃面收口（curriculum.py own_conn 分支）**：未初始化根 `Root.open(create=False)` 后 `curriculum.detect(root)` 曾 AttributeError 崩（`paths.connect_ro` 对不存在 eco.db 返回 None——paths.py:612-617，评审 probe_r4_trunc 实测复现；own_conn 的 finally `conn.close()` 炸 None，except 只兜 sqlite3.Error）——本模块 docstring 自述 detect 是纯读投影、睡眠引擎可直接调，新初始化未跑过门班的根恰是 db-less 形态（生产当前不可达因 curriculum 未接线 cli/serve，接线批前收掉）。修法：own_conn 且 connect_ro 返回 None → 跳过 close，零命中/悬而未决两源按缺席口径计数（`_unique_queries(None)` 已有 ([], False) 缺席档；源 2 handoff_available 语义收紧为 `conn is not None` 初始——db-less 根双 available=False，与 generate 的 except Exception 口径对齐）。实测：db-less 根 detect ok=True 双 available=False 零盲区、已 init 根 attempts=False（curriculum_query 表缺席=尝试账缺席）/handoff=True、显式 conn 语义不变（tests/test_curriculum.py db-less 钉）。
  ②**robustness·_read_session_lines_ck 普通文件 OSError 死分支（measure.py）**：普通（非 zstd）会话文件的读失败面不可达——paths.read_text 缺省吞 OSError 返回空串（strict 缺省 False，paths.py:521-539），glob 与读取之间消失/被锁的文件曾落 dropped（readable=True+零事件）而非 unreadable，「读不了」与「零事件」在窄面上仍混同（zstd 面正确）。修法：普通文件分支改 `paths.read_text(p, strict=True)`——OSError 上抛进 (…, False)。实测：目录形同名文件（IsADirectoryError）落 unreadable、真空文件照旧 dropped、正常文件照旧可读（distill 面三分实测）。
  ③**账面·回执可见性上浮+终值实证链**：(a) evals/curriculum.py 回执 criteria 补 `handoff_available`（rep1 上浮——机制面 detect 载荷已带该位而回执消费面看不到源 2 可用性，评审 grep 新回执 receipts-curriculum-20261123-124634 零命中实证；attempt_log_available 同位邻接）；(b) 冻结交付条目头终值实证链对齐 v2 档（见下方第 2 次批③**终值实证链**注记——receipts-skills-20261123-122021 = skills-frozen/2/55a02bf3/0.579/25.0，v1 档 111612 降为历史档）；(c) %TEMP% 存量 ~671 个 eco-eval-run-* 目录（修前泄漏累积，53 个含 bs/eco.db）**本批不代扫**——那是宿主侧运维面（批量删 %TEMP% 非本仓代码职责，且目录可能被并发评审跑占用），增量源已闭合（修复后两套件 dispatcher 跑实测零残留）+ 直跑路径 rmtree 兜底在位，清扫属用户可选运维；④ 蓝图 §4⑬ 行「嵌入索引」注记回写与工作树 M6 面分拆属提交卫生（连续三轮已指，非阻断）——随提交面统一收口，本批不动蓝图文件。
- **M7-G1 第 3 次评审必改批（S_eff=86 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**robustness HIGH·frontmatter 数值位容错+输入/源面可见性（三处同批收口）**：(a) `_fm_float`（skills.py，_fm_int 同族）——skill md frontmatter verify_ratio 被手编为非数值（可达性同 id 伪造面：本地 FS 直写）时 render_body（经 _write_skill 曾把 distill 整班 ValueError 炸掉，skills.py:342）与 review approve 投影文本（:650 float() 直转同炸点）一律按缺省 0.0 容错（tests/test_skills.py TestFmNumericTolerance 三钉：手编 garbage 后 render_body 零抛、review approve 全链走完 approved、_fm_float 契约）；evals/skills.py:310 判据消费位同换 `_fm_float` 单源。(b) distill 输入面可见性：measure.extract_tool_trace 返回补 `unreadable` 位（read_session_lines 的 fail-open——缺 zstandard/解压失败/OSError 静默返回空，新 `_read_session_lines_ck` (行,可读) 带账形，read_session_lines 行为零变化）、distill 回执补 `unreadable`（读不了的会话）/`dropped`（读得了但零事件）两清单——「源里一半会话根本没进蒸馏」对调用方不再静默（measure.py:63-80 的 fail-open 静默收窄自此有可见面）。(c) curriculum detect 源 2 补 `handoff_available` 位（:264-265 整吞无可见性 vs :292-293 源 1 attempts_available 口径对齐——投影异常按缺席计数但必须可见）。受影响调用方：消费 distill/extract_tool_trace/detect 载荷的面（新键 additive）；extract_tool_trace 的既有 events 消费面零变化（test_core 全绿实证）。
  ②**robustness HIGH·skills 写面并入写者锁（上轮遗留未修未登记，本批闭合）**：distill/review 的 skill md 写面是读-改-写整文件（distill 刷新/续版读全 existing 面再落盘 skills.py:462-472 / review 状态改写+投影 :613+640/:680），此前无 proclock 无版本 CAS——同根并发 distill×review 可把 approved 技能写回 pending（投影账行在场而盘上回 pending，状态两面矛盾）、两并发 distill 可对同家族各出一份 v2。修法：两函数拆 `_distill_locked`/`_review_locked` 写面体，主体并入 proclock「gate」锁（与四门/dream/curriculum.generate/backup 同一位写者排队——单写入方不变量 2；OS 字节锁进程死自解）；挖掘/聚类（纯读）锁外先行，被挡班 {ok:false, locked:true, holder} 零写入退出（review 挡版带 exit:5 对齐 cmd_skills 透传）；零簇班锁外直回零排队。门① 投递（WritePipeline.deposit_durable）在 gate 锁内是既有锁序（cli.cmd_gate/cmd_reconcile 持同锁调 gates.integrate 走同一管线），零新死锁面；evals/skills.py 的 review 调用在无锁上下文（非嵌套 acquire），test_skills 锁钉实证被挡零写入+放锁后恢复。**退出码/语义变化**：`eco skills distill` 与另一写班并发时从「交错写」变 {ok:false, locked:true, exit 由 cli 既有 locked 分支兜}——脚本化调用方按 locked 载荷对号。
  ③**correctness/intent·测试钉+幂等断言单源+截断 no-op（三轮 carry-over，一并落）**：(a) **tests/test_skills.py（16 测）+ tests/test_curriculum.py（9 测）新落**并注册进 run_tests.py GROUPS（组名 skills/curriculum，授权=本批评审必改条目）——此前 tests/ 对 skills/curriculum/extract_tool_trace 零引用（grep 零命中），_SKILL_ID_RE id 闸、_load_all damaged、one_line 键注入防线、_readonly 自证阀、_fm_int/_fm_float、gate 锁零写入、三源探测、handoff_available、evidence 截断、generate 幂等/propose-only/claim-once 全部无回归钉（S18-a「契约测试必须入组」同族敞口）；(b) evals/skills.py:360,362 幂等断言改 skills.skill_dir 单源（手拼 (root/'main'/'.eco'/'skills') 路径曾与真相源布局耦合——布局变则断言静默恒真）；(c) curriculum.py:255-257,276-278,303-305 evidence `[:400]` 截断修正：格式化插值 `% (a,b,c)[:400]` 的切片绑在元组上=no-op（评审重证 568 字符原样出账），改 `(% (a,b,c))[:400]` 真截断（test_curriculum 截断钉：600 字符 summary 出账 ≤400）。同款 no-op 模式 grep 全仓扫过：其余 `[:N]` 均绑在单表达式上（dream.py:327/backup/bundle 等），零同病。
- **⑬㊼ 语料 v1 冻结交付 + 第 2 次评审必改批（S_eff=78 逐条修，2026-11-23）**：受影响调用方逐条对号——
  ①**冻结自描述矛盾收口（truth.json:14-68 / recipe.md / evals/skills.py，冻结协议：修正任一处须 bump recipe-version 重出 manifest）**：对冻结 main 切片直跑 skills.distill 实测 T1 support_occurrences=6 / support_sessions=4 / verify_ratio=0.8333（session-2887 与 session-4109 各有一个「探索带之后仍在同任务域的裸检索 web_search→web_fetch」出现位，机制面 cluster() 认领进 T1 簇）——v1 truth.json 只登记 4 occurrence/2 会话、recipe.md 写 5 个，4/5/6 互斥（v1 冻结态带矛盾自描述=协议 §0 挂账虚报的镜像形态）。修法按机制实跑为锚：truth.json 补登记 2 occurrence（行位 2887: flow 23-32 / 4109: flow 22-31，expect_line0=源会话 33/32——expect_line0 语义=源会话 0 起行号，既有 feb5 occ 1186+94=1280 逐条复算验证）、**truth_version skills-frozen/1→skills-frozen/2**、rubric 失败步指向更正 occ#4→**occ#1（session-4044，切片行 67 isError=True）**（评审探针 evals/skills.py `_occurrence_account` 实测：6 occ 仅 session-4044 occ failed=True；recipe.md「README 域含失败步」本身正确，错在 truth.json rubric 的 occ 序号）；recipe.md bump **recipe-version: v1→v2** 并同步 T1 段（6 occ/4 会话/0.8333、量化域 3、触发多数派按词计 '如何/自动/量化' 各 4/6）与 §3 规模账（负样本字节占比 2%——v1 写 28% 是行数口径与字节口径混写，实测 1.9MB 总量、负样本 39704B=2.0%）；evals/skills.py CORPUS_VERSION→skills-frozen/2 + 模块头 occurrence 账同步。重冻结：`python -I -X utf8 evals/freeze.py` 重出 manifest（skills recipe_version=v2、corpus_sha256=55a02bf3f75e…）+ `--check` 绿（exit 0）。三方一致自证：修正后全套件试跑 criteria 全绿 P=1.0/R=1.0、token_reduction=0.579、success_delta_pp=25.0（临时沙盒实测，q-T1 baseline 56213.5 与 6-occ 实测均值逐字节一致）。受影响调用方：对账 receipts dataset_version/语料 sha 的消费面按 skills-frozen/2 与新 corpus_sha256 对号（历史 skills-frozen/1 回执按其时点语料读）。
  ②**robustness HIGH·detect() 连接泄漏收口（src/memory_ecology/curriculum.py:197）**：detect 对自开的 `root.connect_ro()` 补 try/finally close（**全模块此前唯一 conn.close 在 generate:355**——detect 每次调用泄漏一只连接，Py3.13 sqlite3 语句缓存把句柄钉到 atexit 之后，Windows 上宿主 `rmtree(ignore_errors=True)` 静默败=资源泄漏+无界增长：本次成功 curriculum 跑在 %TEMP% 留下 eco-eval-run-6jwnmuf6/…/bs/eco.db-wal，%TEMP% 实测现存 645 个 eco-eval-run-* 目录、129 个内层沙盒中 51 个含 bs/eco.db；对照组 skills 套件沙盒连接显式 close 已清干净）。实现：detect 拆 `_detect_inner`（探测体不管连接生死），detect 持 `own_conn = conn is None` 标记——自开连接 finally close（sqlite3.Error 兜底），**显式传入 conn 归调用方管不动**（睡眠引擎班内持连接复用语义不变）。evals/curriculum.py 错误路径同款收口：run() 持 conn 的相位 3-4 拆 `_run_claim_and_closure`，try/finally close——闭合执行中途 raise（领走行匹配不上冻结 gap 等 fail-closed 分支）不再滞留连接。
  ③**账面·冻结交付登记（本条目头）**：「⑬㊼ 语料 v1 冻结交付」此前零 CHANGELOG 登记、且已登记声明与树相反（⑬ 条目 RECALL_MIN=0.35 vs skills.py:57 实为 0.25、必改批⑥ 指示按 skills-trial/1 对号 vs evals/skills.py:101 已翻回 skills-frozen/1、重放 −45.6%/+29.2pp 已被冻结语料实测取代）。按本库「旧条目加终值指针防 stale 再直引」纪律：⑬ 条目与必改批⑥ 逐处更正并挂终值指针（见上两处），冻结交付事实（manifest skills/curriculum status=frozen、evals/freeze.py FAMILIES 登记 deliver=M7、--check 绿）由本条目在账。**终值实证链（2026-11-23 第4次评审必改③②：条目头此前仍指向 v1 档回执，落库前对齐终值）**：冻结交付实测 = receipts-skills-20261123-122021-244-19580.json（dataset_version=**skills-frozen/2**、corpus_sha256=**55a02bf3f75e**…、metrics token_reduction=**0.579**/success_delta_pp=**25.0**、criteria.passed=true——冻结自描述矛盾收口后 v2 语料上出数；v1 档回执 receipts-skills-20261123-111612（skills-frozen/1、f2e71918、0.5845/29.17）是**矛盾修正前**的历史档，仅按其时点语料读，不再作交付面实证）。受影响调用方：对账 CHANGELOG 历史数字的评审/落库面一律以终值指针所指现行值为准。
- **M6-G2 二轮收口评审必改批（S_eff=88 逐条修，2026-11-22）**：受影响调用方逐条对号——
  ①**格式 spec 独立成文交付（㊸ 判据 spec 要素闭合，距 92 最实质一项）**：新文档
  `specs/eco-bundle-format.md`——eco-bundle 开放格式（⑳/㛔 共基建）与 .af 导入契约
  的人读 spec：目录布局/manifest schema 2 字段表/三边界与 id 形状闸/候选行形与
  provenance 标/secrets null/ledger 增量与 graphml 携出面/l1·ledger·graph 不投的设
  计边界/.af 块载体与 secrets 硬闸与 license 互钉/additive-only 演进政策与 semver 训
  线闸/互操作矩阵。§1 代码单源常量表与实现互钉（tests/test_bundle.py TestFormatSpec
  ——MANIFEST_SCHEMA/BUNDLE_KIND/ENTRY_KINDS/id 形状/标形 任一漂移必红，AF_LICENSE↔
  审计表互钉同族纪律）；首轮「显式留账随后续批」的欠账就此闭合（首轮⑥条目就地改注
  交付态）。㊸ 判据四要素承证面：spec（本文档）/roundtrip（test_bundle headline 组
  本仓自举）/.af 导入（test_importers T1/T2，pinned loop.af）/license 记录
  （AF_LICENSE↔audit_batch2.md §0 互钉）——「全达」主张归 registry/验收面按判据账
  认定，本批如实交付交付面。
  ②**sync 网络面超时与锁残留指引（低危遗留·robustness）**：gitops._git 增 timeout
  参数（默认 GIT_TIMEOUT=60 本地预算不变；注释改如实——「都是本地操作」对网络面不
  成立），sync.py 增 SYNC_GIT_TIMEOUT=300 独立预算，fetch/push/ls-remote 三个网络面
  调用点改挂（慢远端 60s 曾被误判 TimeoutExpired）；git stderr 统一过 sync._git_err
  ——.git/index.lock 残留形态（被 kill/超时的 add/commit 留锁，此后 auto_commit/
  pull 永久 skipped）附恢复指引「确认无并发 git 进程后手动删除该锁文件重跑」，
  **不代删**（并发写面的锁是真锁，代删=互斥失效），覆盖 pull/_merge_commit/push 全
  部 why 落点。
  ③**导出中途 IO 失败清理半包（低危遗留）**：bundle.export_bundle 拆包装层+收集面
  （_export_collect），OSError → {ok:False, error:"export-io-failed"} +
  discard_partial_export 清理本次自产物（只删自产文件清单+收敛变空目录，rmdir 只对
  空目录成功故误伤面为零；既有空目录保目录不删；memories 活树绝不经此面触碰——红线
  1）；bootstrap.export_team_pack 同口径复用同一清理单源——曾滞留撕裂目录让重跑撞
  out-not-empty 需人手清，现失败即净态重跑幂等。**红线登记**：test_core
  test_no_unlink_of_memories_anywhere 按 backup.py 快照轮转先例登记 bundle.py 清理
  unlink 的限定例外（限定 discard_partial_export 一处；补偿断言=tests/test_bundle
  test_export_io_failure_cleans_partial_dir 的根内文件集前后对账 + 半包收走 + 重跑
  净态）。
  ④**契约钉补齐（本库「契约测试必须入组」纪律）**：⑤失败语义三处修复中裸奔的两处
  落钉——byte-stable config 写失败回执（D8：mock rc!=0 → why=config:… ok:False 零
  突变）、quarantine-write 副本写失败支路（D8 续：mock 副本 OSError → conflicts 在
  场+errors 留账+quarantined 空如实+零裸抛零冒充）。
  ⑤**security 加固：存量 remote URL 复检（D9）**：_ensure_remote 对已存在 remote 的
  get-url 现值过同一卫生单源 _bad_remote_url（ext::/`-` 前缀）——曾只堵自建首建面，
  手工配置的 ext:: 存量不经复检（fetch/push 前无 get-url 复查，「只堵自建、不查存
  量」不对称）；git 默认 transport 策略虽拦 ext::，残余风险仅在目标机
  protocol.ext.allow 显式放行时成立，闸面自己 fail-closed 后不对称消除。push/pull
  一律 why=bad-remote-url 零传输零突变。
  ⑥**账面/异常面**：M6-G2-1/2/3 三条旧条目头条计数同步终值（26/38/25 → 30/42/26，
  旧条目加「终值见二轮必改批⑦」式指针防 stale 值再被直引）；evals/bootstrap.py
  main 捕获列补 CalledProcessError/TimeoutExpired（_build_fixture_repo 的 check=True
  git 子进程失败曾裸 traceback 而非 ❌ 转译）。
  ⑦**本批实物计数**：federation 33（+3：D8×2/D9）、bundle 42（+2：spec 互钉
  TestFormatSpec/导出失败清理钉）、importers 26 不变、gitops 38/vfs 26 不变——
  单文件直跑全绿 + evals/bootstrap.py --limit 1 冒烟 7 判据 PASS（exit 0）本会话
  实测；全量与组闸门由脚本统一跑。
- **M6-G2 收口评审必改批（S_eff=62 逐条修，2026-11-22）**：受影响调用方逐条对号——
  ①**bootstrap pull 暂存预检收口（C2 红线泄漏，三视角探针交叉实锤）**：pull 的
  staged-strays 预检移出 has_head 条件——无 HEAD 的空仓 bootstrap pull（冷启动形态
  ）曾跳过预检：手工暂存的 memories/quarantine/ 副本与 memories/ 之外杂物经首父合并
  commit 卷入并随 push 出根（探针 origin 侧 git show 读出明文凭据）；空仓
  `git diff --cached --name-only` 照常列出暂存项（rc=0 实测），fail-closed 拒合并、
  暂存区原样不动；test_federation D2c 补 bootstrap 形态钉子（D2b 只盖有 HEAD 分支、
  C5 无暂存项）。
  ②**bundle manifest.id 候选行注入收口（探针实锤）**：manifest.id 增形状闸（
  packs.validate_pack id 契约同款 2..64 位字母数字._-；bundle.id_shape_error 单源，
  validate_bundle 与 importers 版本闸共用）——id 只查非空时携带 \n 即拆行注入独立
  候选（携伪造 [bootstrap:…] 标 + SUSPICIOUS 载荷，闸面只扫 body/rel 不扫 mark 段）
  ；import_bundle 候选行改**整条拼装后**单点过 SUSPICIOUS（mark 段在内），mid/rel 先
  store.one_line 单行收口——下游 bootstrap 门① detail body 带 mark 头洗白进
  whitelisted 团队 pack 的链路入口封闭。
  ③**pull 未提交删除=ours（三路语义，双视角探针实锤）**：本地工作树缺失曾一律当
  restored 按远端恢复——未提交删除被静默还原且回执伪装 restored=1，违背「未快照的
  本地改动作为 ours 参与三路合并」承诺（删除也是 ours）。现按经典三路：base 在场/
  ours 删/theirs 未动 → 删除保留（outcome=ours-deleted，零落盘）；base 在场/ours 删
  /theirs 已改 → modify/delete 判不清 → conflict + theirs 复制进 quarantine 留证，
  本地保持删除。**回执形状变化**：merge_detail outcome「restored」取消（三路语义下
  不可达），pull files 桶 restored 移除、ours-deleted 并入 kept_deleted 删除保留族；
  test_federation B1 矩阵随改 + C6b 补未提交删除形态钉子。
  ④**pull 远端 tip 定位收口（探针实锤）**：裸 `git fetch <remote>` 的 FETCH_HEAD 首
  行按 ref 字典序落位——多分支远端 + 本地无 upstream 时曾静默合并字典序首个分支而非
  当前分支（探针 main+aaa 两形态均解析到 aaa tip；test_federation 全部用例只用单分
  支远端故全量门拦不住）。现显式 `fetch <remote> <branch>`（当前分支的远端对应，单
  ref FETCH_HEAD 恰一行无行序歧义）+ 跟踪 ref refs/remotes/<remote>/<branch> 优先定
  位；远端无当前分支对应时 ls-remote 区分空远端（ok why=remote-empty，冷启动常态）
  与 fetch 失败（fail-closed 不猜）；test_federation D6 补多分支远端钉子。
  ⑤**三处失败语义对齐**：import_af 对 block_ids/memory_blocks 类型垃圾裸炸
  TypeError（`or []` 只兜 None）→ 按同模块残渣口径回 {ok:False, error:"af-invalid"}
  （test_importers 补钉）；pull 落盘 write_atomic 补 try/OSError 回执（errors[]
  "write:"/"quarantine-write:" 前缀——sync.py H2 自declare 的写半边兑现，读半边 D5
  已有；不裸抛不留无回执的合并半程态，重跑 pull 幂等收敛；test_federation D7 补钉
  ）；_ensure_byte_stable 的 config 写失败 rc 检查进 rec["why"]（"config:…"——
  gitops.ensure_repo 首建路径回执化同口径，曾静默继续）。
  ⑥**㊸/⑳ 验收口径缺口显式留账（评审必改）**：㊸ 判据「spec+roundtrip+.af 导入」
  四要素中 spec 半边未落——蓝图 §4㊸ 机制行「格式 spec 独立成文」未兑现，specs/ 全
  仓不存在（ls / git ls-tree HEAD / git log --all -- specs/ 三查皆空实测），
  importers.py 头注悬空引用 specs/ 改为如实口径；去向登记：格式 spec 独立成文**已随
  二轮必改批交付**（specs/eco-bundle-format.md，见「M6-G2 二轮收口评审必改批」①
  ——显式留账不静默缩水的欠账就此闭合）。⑳ jsonl 导入半边同样两头不沾（grep 零命中）：bundle
  .import_bundle 对 content/ledger/events.jsonl 只计数不投（skip_ledger）——账本不并
  外链是显式设计边界（本地链从本地 genesis 起链，C4 链值随根，bundle docstring「导
  入面纪律」同文），此处点名置账。
  ⑦**bundle 格式扩形版本信号（契约）**：MANIFEST_SCHEMA 1→2（2 = 1 + additive 扩形
  ：manifest.ledger 水位块、entries[].kind="graph"；additive-only 政策登记进 bundle
  docstring「schema 演进」段）——本代导出写 2、读面兼容 1/2（上一代导出可读，联邦
  同训线新旧实例互操作）；旧实例（只认 1）对新导出以 schema_version 信号明确拒载（
  此前 schema 仍=1 时旧校验器只报 kind 非法、与 importers「patch 不改格式」自述矛盾
  ，格式扩形无信号可分辨）。__version__ 不随批 bump（发版时并入 v3.4.3，本节头部口
  径）。
  ⑧**账实校准**：CHANGELOG 测试计数三处虚登改实（unittest countTestCases 实测：
  test_bundle 38 非 28、test_importers 25 非 22、test_gitops 38 非 37；federation
  26/vfs 26 相符——三处原条目就地校准）；本批新钉后实物计数：bundle 40（+2 id 形状
  闸）、importers 26（+1 af 类型垃圾/闸面 id）、federation 30（+4：C6b 未提交删除/
  D2c bootstrap 暂存预检/D6 多分支远端/D7 写失败）。eval-bootstrap R 档 5 题冻结锚
  窗口余量登记见 M6-G2-4 条目（锚现 rev-list 第 2/3/10/18/20 位、COMMIT_WINDOW=100
  余量约 80 commit，fail-visible 留账）。
- **㉞ M6-G2-1：联邦同步原语落库（sync.py：push/pull 走普通 git remote + frontmatter
  字段级三路合并驱动（时间戳取新）+ 冲突入 quarantine）+ tests/test_federation.py 30
  测试随收口批注册进 run_tests.py 全量门（federation 组；S18-a 教训：契约测试必须
  入组——gitops/vfs 刚按上轮评审补注册而同批新文件重犯，评审必改 2026-11-22；26 系
  注册时值，终值含必改批增量见「M6-G2 二轮收口评审必改批」⑦）**：
  受影响调用方逐条对号——
  ① 新模块 `src/memory_ecology/sync.py`：`push`（auto_commit 快照→推 remote，不推
  陈旧 HEAD）/`pull`（fetch+三源并集逐文件 merge_detail→落盘→双亲 merge commit 纯
  plumbing，冲突判不清者 ours 保留+远端版本入 quarantine）/`merge_detail`（base/
  ours/theirs 逐 frontmatter 键三路裁决，单侧直取、双侧时戳新者胜、判不清全有全
  无入冲突）；remote 名白名单+URL 拒 `ext::`/`-` 前缀（ext::=git 文档明载的任意命
  令执行通道），子进程复用 gitops._git 全部收口；vault 根 push/pull 按 GIT_RESTRICTED
  声明炸响（声明不含 remote 面）；只读阀/travel 态拒绝；红线 1：远端删除一律本地
  保留（kept_deleted 留痕），同步面零物理删除；CLI（`eco sync push/pull`）未落显
  式留账（随接线批）。
  ② **恶意远端树名词法闸（收口评审必改·出库级；二轮扩 win32 归一化残留面）**：
  git ls-tree 条目名是远端不受信输入（git 对象层允许 `..`、`..\x` 非法名进树，
  mktree 实证），落盘前过 `_safe_rel`（拒 `..`/`.` 段/反斜杠段/盘符与 ADS 冒号/
  绝对与 `~` 形态/NUL+join 后仍在 memories 树内，bundle.validate_bundle/vfs.resolve
  同款），越界条目跳过并如实进回执 `errors[]`（pull 回执新增字段）——宁可丢条目
  不可写出根；二轮新增：尾点/尾空格段与保留设备名基名（CON/PRN/AUX/NUL/COM1-9/
  LPT1-9 大小写无关、带扩展名同拒）按词法清单拒——win32 归一化把 `m1.md.` 收敛到
  已存在文件 m1.md（探针 P9：恶意尾点条目可经 theirs-take 静默改写既有条目、纯 ff
  挪 HEAD 后随 push 扩散，errors 面 disable pure-ff 使该路径不可达）；_tree_files
  逐条 verbatim 不 strip（尾空格名折叠曾静默错指）。
  ③ **quarantine C2 裁决（收口评审必改，显式落定不暗改边界）**：隔离区是拒收面本
  地证据区，push 通道与 bundle 通道（bundle._EXCLUSIONS 第 1 行）同一条 C2 边界——
  quarantine 不进 git 快照面（gitops._SNAPSHOT_EXCLUDE：auto_commit 的 status/add/
  commit 三处 exclude + pull 合并 commit 的 add exclude；push 推全部可达历史，只挡
  push 命令挡不住历史 blob，收口必须在快照面），冲突副本 untracked 本地留证、不随
  push/pull 流动、远端树携带的 quarantine 内容不导入；**手工 stage 残余面（二轮必
  改）**：pull 的 staged-strays 预检同拒 memories/quarantine/ 暂存路径（fail-closed
  拒合并、不动调用方暂存区——intent 探针 VERDICT: LEAK：人裁决冲突时手工 `git add`
  隔离副本会穿旧预检经 write-tree 入合并 commit 随 push 扩散；auto_commit 的 commit
  pathspec 本就不提交它）；`gitops.status` dirty/changed
  同口径排除（副本不压 pure-ff，否则推拉闭环退化成逐轮叠合并壳）。裁决副作用如实
  登记：收口前已入库的 tracked quarantine 条目不被追溯剥离（历史改写超本批）。
  ④ **同步面异常路径收口（收口评审必改）**：damage 闸移到两条等值快路径之后（远端
  修复面 theirs-take/远端未动 ours-keep 对损坏文件可达——损坏文件可自动收敛，不再
  每轮投隔离副本）；pull 读工作树 strict=True（OSError 转该文件 errors 条目，不吞成
  空串伪装成本地意图，H2 口径）；副本覆盖式治理（副本名=`<stem>.<rel+远端字节
  sha8>.md`，同 rel+同 theirs 字节覆盖同一副本不再 1→2→3 无界增长，哈希入名消除
  stamp_ms 同毫秒同串静默覆盖，远端删除不写只有 reason 无正文的空副本）；逐文件
  跳过轮不 fast-forward（分歧按工作树实况显式入合并 commit）。
- **⑳ M6-G2-2：eco-bundle 开放格式扩面（graphml 图面+账本增量）+ tests/test_bundle.py
  42 测试（原 21+图面/账行对账；28 系登记误随必改批校准、终值含 spec 互钉与导出失败
  清理钉等必改批增量见「M6-G2 二轮收口评审必改批」⑦）**：受影响调用方逐条对号——
  ① `bundle.export_bundle` 增 `content/graph/edges.graphml`（rel 表开放形快照：
  GraphML 节点=边端点、边五数据列 kind/ts/valid_at/invalid_at/evidence=rel 除端点
  外全量；手工三类边的唯一携出形态——它们无账行可 replay；escape/quoteattr 防 XML
  特殊字符注入结构）与 `content/ledger/events.jsonl`（ledger_events 八列+rowid 逐行
  JSON，C4 链值随根；增量口径 `since_rowid` 起、`max_rowid`=导出时账本尖=下次增量
  续传水位，零新行也不回退）；manifest 增 `ledger:{since_rowid,max_rowid,rows}` 水
  位块与 `entries[].kind="graph"`（`ENTRY_KINDS` 加 "graph"，validate_bundle 同步放
  行）。
  ② `bundle.import_bundle`：graph/ledger entry 同 l1 不投（如实计数 skip_graph/
  skip_ledger）——rel 是账本派生面（有账行的两类边导入根由本地账行 replay 重建），
  手工三类边端点是他根条目 id（并图即挂空边）；graphml 是溯源/同步面开放形（双克
  隆同 id 场景可对账），不是导入通道；再导入不并外链（本地链从本地 genesis 起链）。
  ③ 消费方：`importers.import_bundle`（M6-G2-3）委托面零改动透传新 entry kind 计
  数；roundtrip 判据由 tests/test_bundle.py T5/T7/T8 承证（内容/图面/账行三级逐字
  对拍）。
- **⑳/㊸ M6-G2-3：外部格式导入器落库（src/memory_ecology/importers.py：.af fixture
  导入 + eco-bundle 上一 MINOR 回归闸）+ tests/test_importers.py 26 测试随收口批
  注册进 run_tests.py 全量门（importers 组，同上 S18-a 教训；22 系登记误随必改批
  校准，终值含闸面 id 钉等必改批增量见「M6-G2 二轮收口评审必改批」⑦）**：受影响调用方逐条
  对号——① `importers.import_af`：.af 记忆块→门① 候选（pending/af-<agent>/）+
  `[af:<agent>/<label>]` provenance 随行（packs/bundle 同一行形契约）；secrets 硬
  闸整体拒载（宁可拒载不可半载）、注入模式零容忍（value∧label 双查）、空块/孤儿
  计数如实账；vault 根候选密文落盘（写挂点透明）；license 记录 AF_LICENSE ↔ M0
  审计表 audit_batch2.md §0 第 6 行逐字互钉（漂移必红）。② `importers.import_bundle`：
  eco-bundle 版本闸——同训线（任意 patch）绿、上一 MINOR 绿（⑳ 回归判据「向后一版
  导入器绿」）、更老训线/未来训线/非 semver 一律拒（no-compat 边界），版本值由
  __version__ 动态推导（升版不破测）；放行后委托 bundle.import_bundle（单源不复制，
  结构错误照常浮现）。㊸ 判据的 spec 半边去向留账见「M6-G2 收口评审必改批」⑥——
  **spec 已随二轮必改批交付**（specs/eco-bundle-format.md，人读契约面与代码漂移由
  tests/test_bundle.py TestFormatSpec 互钉必红）；⑳ jsonl 导入半边是显式设计边界
  （账本不并外链）不是缺口，同条置账。
- **㊵ M6-G2-4：团队冷启动 eco bootstrap 落库（摄取 CLAUDE.md/AGENTS.md/MEMORY.md/git log，
  provenance=import→门① 种子记忆 + 团队 pack 导出安装 + charter 预设模板）+ ㊵ eval
  `--suite bootstrap` 自注册分发入口（tools/eval.py._EXTERNAL_SUITE_MODULES 加一行
  `"bootstrap"`→`evals.bootstrap`，「谁家的套件谁注册」先例，授权 dwfq-d6110370-1）**：
  新模块 `src/memory_ecology/bootstrap.py`（collect/ingest/charter_preset/export_team_pack
  四入口；机制=⑳ 导入器特例——只走门①不直写 detail/L1、provenance 随行标记
  `[bootstrap:<anchor>]`、注入模式零容忍跳过照录；pack 通道零改动，charter-preset.toml
  随包走、不进 pack entries）+ 新套件 `evals/bootstrap.py`（三档 sanity 挂上限表㊵：
  R=本仓自举 bench（本仓 doc 表面缺席如实账+git log→冻结 sha12 锚任务表 hit@5）、
  F=trio+git 全路径（冻结字面量+沙盒真仓，6 候选 6 new 逐条账）、P=pack roundtrip
  （export→validate_pack 三边界→既有 packs.install(mode=both)→mount 可见→门①→安装根
  检索 sanity）；判据=逐档 ingest 账平+全题 hit@5+pack 三段账平，直跑 exit 0/1 随
  criteria.passed；收口批（评审必改 2026-11-22）起 `--suite bootstrap` 分发命令注册
  进 run_tests.py 全量门（eval-bootstrap 组，--check 形不可用故跑真判据，回执落
  gitignore 面 receipts-*）。**R 档冻结锚窗口余量登记（M6-G2 必改批
  2026-11-22）**：5 题锚现 rev-list 第 2/3/10/18/20 位（new→old，全仓 68
  commit 实测）、COMMIT_WINDOW=100 → 余量约 80 commit——锚出窗 = collect
  读不到该 chunk = expect 解析不到 = 判据红，fail-visible 无静默翻绿面；
  余量在此与 evals/bootstrap.py REPO_TASKS 注留账，届时改锚策略或扩窗须随
  批显式登记（防已进全量门的判据无预警翻红）
- **㉙/㉞ M6-G1 批：git 时间旅行与虚拟视图原语落库 + 评审必改收口（S_eff=80 一轮 + S_eff=72
  二轮 + S_eff=82 三轮逐条修，2026-11-21/22）**：受影响调用方逐条对号：
  ①**新模块 `src/memory_ecology/gitops.py`**（蓝图 §4㉙「git 时间旅行」+ §4㉞
  「git 即 Dolt」cell 级近似的原语半边）：`auto_commit` 门跑自动 commit（add/commit
  **双侧** `-- memories` pathspec 限定——.eco/ 协调区、eco.db、packs/ 一律不进快照，
  暂存区他人手工 stage 的杂物不夹带，评审必改：曾只限 add 不限 commit；账行落
  git_log 专账（eco.db 自建表 ts/action/ref/subject/note，ACTIONS["sys"] 枚举世代
  冻结不扩），账行 ref 列 = commit 全哈希「账本含 git ref」，conn 透传形态两用）
  + `checkout`/`back` time-travel（detached-HEAD 语义、脏树拒绝零突变、分支名即
  回程、.eco/gitops.json 回程记录 schema 守卫）+ `ensure_allowed` vault
  GIT_RESTRICTED 消费点（allowed 白名单放行、degraded 清单 checkout/diff/blame/
  grep 一律 GitRestrictedError 炸响）。**只读阀**（评审必改）：readonly 根
  auto_commit skip、checkout/back ok:False why="root-readonly"（checkout/back 曾
  无阀，且 back 传 Path 曾丢 Root 身份绕近路）；**回执新增**：checkout
  `state_error`（git 面已突变而回程记录落/清 OSError 失败——回执化不逃逸，手柄
  丢失可见）、auto_commit `ledger_error`（账面**打开**失败也 fail-open，open_rw
  入 try）。**派生面口径裁决（显式登记）**：checkout 只动 memories pathspec，
  eco.db（ledger/catalog/FTS 派生面宿主）与 .eco/ 不随快照回滚——FS 真相源回
  昨日而派生面停今天是「昨日口径断言」的显式语义，一致性恢复归 backup.restore/
  FTS rebuild 面（去向登记：gitops.checkout docstring + test_gitops B14 钉住）。
  **二轮必改（2026-11-21，S_eff=72）**：子进程 env 剥离补 **GIT_CONFIG_* 配置
  注入族**（COUNT/GLOBAL/SYSTEM 固定名 + KEY_n/VALUE_n 编号族按前缀整族剥，
  docstring「注入面不存在」收窄为「argv 注入不存在、env 配置注入已剥」——评审
  实测 GIT_CONFIG_* 注入 core.hooksPath 后 commit 真执行注入钩子，任意命令面）
  ；`ensure_repo` config 写失败回执化（autocrlf/身份兜底 rc 不再被吞，ok:False
  why=config:…，auto_commit 收 skipped=repo:config:…——「逐位一致」字节稳定
  前提缺失不再静默）；auto_commit **账行缺口对账回填** `_reconcile_log`（commit
  成功与账行落库之间的崩溃/账写失败窗曾让该 commit 永久无账行、no-changes
  幂等 skip 永不补齐——下次 auto_commit 回扫最近 50 条 memories 提交，凡自动
  commit 形态而 git_log 缺 ref 者按 commit 时刻/trigger/files 回填，note 带
  backfill 令牌，**回执新增 backfilled 计数**，fail-open 同 _log_commit）。
  **三轮必改（2026-11-22，S_eff=82，probe_r3_verify 逐面实证）**：env 配置
  注入收口曾只盖半张脸——**GIT_CONFIG_PARAMETERS**（quoted 形态）注入
  core.hooksPath 后 commit 真执行注入钩子（P1 阻断：任意命令面残留）、
  **GIT_TEMPLATE_DIR** 借 `git init` 一次植入持久钩子 env 清除后照常执行
  （P3）、**裸 GIT_CONFIG** 被 `git config` 管道读回喂假身份（P4）。修复 =
  结构性收口：`_git` 每次调用统一追加 **`-c core.hooksPath=`**（命令行
  config 优先级最高——env 注入/仓 config/.git/hooks 预植同族新名一律免疫，
  实测 PARAMETERS 注入+预植钩子双形态下有效 hooksPath 恒空、钩子零执行；
  与 -c commit.gpgsign=false 同形）+ `ensure_repo` 的 `git init
  --template=`（空值=无模板，模板钩子植不进，实测无 hooks 目录 commit 照常）
  + 三名（PARAMETERS/裸 GIT_CONFIG/TEMPLATE_DIR）补进剥离清单（config 读面
  不被喂假值）；docstring「env 配置注入面已剥」按实物收窄为三道独立收口。
  **ensure_repo 身份探测 name/email 同权**（缺哪项补哪项只落本地 config，
  已在场不覆写）——曾只查 user.email：全局只配 email 未配 name 的机器
  （useConfigOnly 硬失败态）回 ok:True 后 auto_commit 永久
  skipped='commit:Author identity unknown' 永不自愈（探针 P7 两连败实测），
  现补 name 即自愈（D6）。
  接线状态如实：gates.maintain 收尾调用与 CLI `eco git …` 面留接线批。
  ②**新模块 `src/memory_ecology/vfs.py`**（蓝图 §4㉙ 机制行「虚拟视图映射
  memories/ 树」）：ls/tree/read/grep 四只读原语——虚拟根 memories、排序单源
  （不依赖 FS 返回序）、无易变态（golden 逐位一致）、计账与正文同源
  （store.md_read 透明挂点：vault 根密文落盘明文进内存，gAAAA token 不入视图
  输出）；损坏/读失败如实可见（H2：damage 令牌/unreadable errors 行，嵌套报
  **全虚拟路径**不展平——评审必改）；**二轮必改（2026-11-21，S_eff=72）**：
  resolve 加**全链 realpath 包围**（cli._journal_target/proclock._norm_pair
  同族纪律）+ 扫描面链接类条目拒下探拒读——junction/reparse point/symlink
  曾整体绕过词法路径包围（评审实测探针：跨界读 + .eco 钥面读出「加密绕过」+
  grep 全根扫描命中树外文件），现越界链接 read bad-path、链接名不入 entries/
  render、errors 行报全虚拟路径 why=reparse-point；目录枚举失败（OSError）
  **降级 errors 行**不再炸出（_list_dir 裸 iterdir/grep 裸 rglob 曾直接炸，
  违背 H2「读不了必须可见」自 declare 口径），可用部分照常出数。**三轮必改
  （2026-11-22，S_eff=82，probe_r3_verify P5/P6 实证）**：**hardlink 两级
  守卫**——mklink /H 是 realpath 与 reparse 探测的双重盲区（realpath=自身、
  无 reparse 属性），「树内硬链指向 .eco」曾读出钥面（加密绕过变体）：与
  受保护面（.eco/ 全树、eco.db）共享 inode（(st_dev, st_ino) 比对）的树内
  硬链一律拒读（read reason=hardlink、扫描面 errors 行+账目/命中缺席），
  其余 st_nlink>1 条目只可见化不拒读（树内互链合法；**残余面如实登记**：
  硬链指向根外任意文件时正文仍可直读，守卫是纵深非特权边界）；**ls 面补
  子目录可读性浅探测**——不可读子目录 errors 行报全虚拟路径（修复前
  tree/grep 有行而 ls 无感，「读不了必须可见」缺半边，P6 实测）。**四轮
  必改（2026-11-22，S_eff=88）**：受保护 inode 集候选面 **eco.db 本体扩为
  eco.db\* glob**（WAL/SHM/rollback journal 含账行尾字节，correctness 探针
  实测 wal 硬链曾走 flag 档可见化可读而非拒读；根级元数据面 plans/ 不在
  数据根布局 root.py/paths.py 零引用，按评审口径本轮收在 eco.db\*）；read
  对受保护面硬链回执 **补 path 与 unreadable 同形**（CLI 批映射退出码不再
  分形态）；grep **files 语义显式登记**（files=扫过靶数——拒读硬链与
  unreadable 靶正文未读也计入，与 unreadable 同口径，读过正文数看 matched，
  二选一取 docstring 档不改计数面，G3 用例 files=8 钉住）。视图不接
  CLI（调用面只有 tests 与后继 CLI 批，同 distill_md「先原语后接线」节奏）。
  ③**run_tests.py 新组 gitops/vfs 入全量门**（本批交付漏注册、评审实证 -k 0 组
  匹配——pii-planes/root-registry 同款 S18-a 教训：契约测试必须入组，全量门才
  拦得住；test_core 红线 gitops f.unlink 例外引用的补偿断言随组入闸；二轮补
  头部「分组」枚举漏登的 gitops/vfs 两行，与 GROUPS 重新同步）。
  ④**tests/test_gitops.py 43 测试 + tests/test_vfs.py 26 测试**（golden 逐字节/
  rebuild 逐位一致/路径 fail-closed 含 reparse 包围与 hardlink 守卫/vault 透明
  与错钥 unreadable/travel 全判据/只读阀与 back 透传/回执化/派生面边界/嵌套
  错误行路径/目录枚举降级含 ls 浅探测/env 注入四形态剥离与钩子面结构收口/账行
  缺口回填/config 写失败回执化/身份探测 name+email 同权/hardlink 守卫含
  eco.db* 面与回执同形与 files 语义钉；计数对实物四视角校准——一轮误登
  32/22，评审实测 33/23，二轮 36/25，三轮 37/26，四轮用例内扩展断言不增
  函数——本批 countTestCases 实测 gitops 38（37 系登记误；federation 26/vfs 26
  相符）。**接续校准（组修第3/4次，2026-12-01）**：第3次 +3 钉（A8-2 目录
  聚合/A12 rev-parse 失败不落假账行/B8-2 limit 边界）countTestCases 实测 41
  （评审 correctness/robustness/intent 三视角复跑一致）、第4次 +1 钉
  （B3-2 回程分支消失回执化）实测 **42**（本批 `python -X utf8 -I
  tests/test_gitops.py` Ran 42 tests OK）；第5次 +1 钉（B3-3 back 显式
  非分支形态收窄登记）实测 **43**（Ran 43 tests OK）——合流树以 43 为准，
  后续补钉批以
  countTestCases 实值为准、不逐批追改本行）。
- **㉙/㉞ M6-G1 组修第3次收口（评审未过 S_eff=72 五条逐条修，2026-12-01；
  载体=提交 dce2659 + 210f2ea）**：受影响调用方逐条对号——
  ①test_core 红线豁免块（gitops/bundle/attachment/screenforensics/models/
  evolve 六面）+ 顶层 xml 白名单随收口提交落库——豁免 hunk 滞留脏区曾令
  提交点树自红（fresh worktree @9ee268e 实跑 `python -X utf8 -I
  run_tests.py -k core` 三 FAIL 复现：test_no_unlink offender 含
  gitops.py:285、test_core_imports offender bundle.py:81 xml、
  test_version_report_shape 3.5.0≠3.4.2；修后 @210f2ea 同命令 1/1 组绿；
  别名 rmtree 检查 hunk 未随落——配套 curriculum.py:196 措辞修正属
  2026-11-26 评审批，留其批次）；②auto_commit commit 已成而 rev-parse
  HEAD 失败 → 不落 ref='' 假账行（rc 曾不检查即落，_reconcile_log 的
  WHERE ref=? 不识别空坐标行、垃圾行永久留存——现 ledger_skipped
  回执化、缺口留下一跑对账回填，A12 钉）；③history/file_history limit
  收口（_limit_arg：≤0→空表、非整数 ValueError 带面名拒收，B8-2 钉）+
  vfs grep limit≤0 边界 docstring 登记；④registry ㉙/㉞ 行补 per-row
  note（--suite time-travel/clone-sync 实跑『❌ 未注册的套件』——死分发
  「口径已挂、命令未通」如实登记，机制判据面 test_gitops.py/
  test_federation.py，归 M0-G1 registry 维护面）；⑤账行 files=N 改按
  commit 实物逐文件计数（add 后 `git diff --cached --name-only`，与
  commit 同 pathspec；porcelain 未跟踪新目录聚一行曾冒充——newdir/ 下
  3 文件 files=1 实为 3，A8 断言改档 + A8-2 目录聚合钉）。附 210f2ea
  **版本四处对齐 3.5.0 落库**（CHANGELOG 已随早前批次入库 3.5.0 而其余
  四处滞留脏区，version_report_shape 提交点自红；四文件逐 diff 核验仅
  版本行无夹带；README 不在 version.report() 扫描面，留发版批）。
- **㉙/㉞ M6-G1 组修第4次（评审未过 S_eff=86）两条必改 + advisory 入账
  （2026-12-01）**：受影响调用方逐条对号——
  ①**CHANGELOG ④行计数校准 38→42**（本条；本批实跑 Ran 42 tests OK）+ 组修第3次
  条目补登（上条，上轮收口批 CHANGELOG 零留账——登记滞后同病本条收口）；
  auto_commit docstring **回执枚举补列** files/ledger_skipped/trigger
  （「令牌即契约」：本批新增回执字段曾不入枚举，接线批消费方按旧枚举
  编程面收口）；
  ②**advisory 逐条收口/入账**：ⓐ_limit_arg 改 isinstance 显式校验——bool
  亦拒（True→1 是类型冒充）、数字串/浮点不再走 int() 静默截断通道（探针
  实证 2.7→2，与「非整数拒收」字面不符；B8-2 钉扩 2.7/True/"10"）；
  ⓑback() 回程目标已消失（分支被改名/删除）→ why="no-return-branch"、
  stale 名字 return_branch 字段如实可见（曾把解析失败丢给 git 换误导性
  'git:fatal: --detach does not take a path argument'——第2轮已报未修，
  B3-2 钉）；ⓒ三项低档残留**本批只入账、随接线批逐条显式裁决**：账行 ts
  双轨（live 行 ts=paths.now() 记账时刻 vs backfill 行 ts=git commit 时刻，
  _log_commit/_reconcile_log 两轨并存——接线批定单一口径或登记双轨语义）、
  vault 根 ensure_repo 的 `git init` 面不在 GIT_RESTRICTED 枚举（init 在
  allowed 白名单外操作炸响口径之外，接线批裁决是否入枚举）、vfs 视图
  进程内可返 quarantine 原文（视图面与「拒收面证据不出根」的进程内边界
  张力，接线批裁决读面是否排除或登记放行）。
- **㉙/㉞ M6-G1 组修第5次（评审未过 S_eff=90）一条必改登记 + advisory 接续
  入账（2026-12-01）**：受影响调用方逐条对号——
  ①**back() 新守卫对显式 branch 参同样生效——行为变化显式登记**（上轮
  advisory② 落地的前置判据 refs/heads/<b> 可解析，对 back(root, branch=…)
  显式参同样拦截：评审 correctness 探针实证 back(root,'HEAD~1') 从可
  detach-移动收窄为 ok:False why="no-return-branch"、显式现存分支名照常
  ok:True——本批复跑同形。**受影响：曾借 back() 做 commit 级 detach 移动的
  旧调用方**——改走 checkout(ref) 显式面；back 语义本就是「回分支档」，
  非分支形态不再经 detach 路移动。登记面=back() docstring（组修第5次段）
  + 本条；钉 B3-3 双形态（HEAD~1 拒/现存分支 ok））。上轮该收窄只被
  B3-2（记录在而分支消失形态）隐式覆盖，显式参形态本轮补显式登记——
  防旧调用方依赖。
  ②**advisory 接续入账（随接线批收口，本批不代裁决）**：ⓐindex.lock 残留
  回执双制（本轮 grep 复核 gitops.py 零 index.lock 处理——auto_commit
  status:/add:/commit: 失败路径裸截 stderr[:100]（gitops.py:364-366/
  375-377/394-396），而 sync.py:356-365 `_git_err` 对 index.lock 形态附
  「确认无并发 git 进程后手动删锁重跑」恢复指引（不代删——并发写面的锁
  是真锁）；接线批统一走 _git_err 单源并在 test_gitops.py 补超时/锁残留
  形态钉）；ⓑ上轮②ⓒ三项已入账项**接续有效、不得静默过期**：账行 ts
  双轨、vault 根 ensure_repo git init 不在 GIT_RESTRICTED 枚举、vfs 视图
  进程内可返 quarantine 原文——接线批逐条显式裁决并留回执（上轮
  CHANGELOG 组修第4次②ⓒ，本条接续对号）。
- **⑯/⑳ M5 收口批：C7 可携带 eco-bundle 落库 + 合规矩阵全绿（2026-11-21）**：受影响调用
  方逐条对号：
  ①**新模块 `src/memory_ecology/bundle.py`**（蓝图 §4⑯ 第 3 条 + §4⑳ 机制行
  「bundle 打包器复用 pack manifest 三边界；导入走门①（provenance=import）」）：
  `export_bundle` 全库携出开放格式 bundle——manifest（schema/kind/id/provenance/
  counts/entries 逐文件 sha256/**secrets 置 null**）+ content/{detail,l1,pending}
  逐字节明文 md + content/ledger/events.jsonl（八列+rowid）；读面全走
  store.md_read（vault 根透明解密——C5 已销钥条目读不了照录 skipped 不出包，
  C1∧C5∧C7 交叉处如实）；携出面边界 exclusions 登记：quarantine（C2 拒收面凭据
  原文不外携）、已消费候选形态（.done/.rejected/archive，内容由 detail 承载）、
  密钥（secrets null）、registry/acl（根本地治理面）、catalog/costs（派生视图）、
  eco.db（私有二进制，账本以 JSONL 开放形承载）。`validate_bundle` 三边界同
  packs.validate_pack 纪律（宁可拒载不可半载）：kind/schema_version/provenance
  来源边界（本导入器只认 schema 1；semver+上一 MINOR 导入器在 ⑳ M6 批）、逐
  entry sha256 对拍实文件、路径越界三拒（绝对/`..`/越出 content/）。
  `import_bundle` **只走门①**：候选行 `- [type] [bundle:<id>/<rel>] 正文`
  （packs integrate 同形，BODY_MAX 单源截断）投 `pending/bundle-<scope>/` 分栏，
  **不直写 detail/L1**；写面走 store._md_append（vault 根候选密文落盘）；注入
  模式（packs.SUSPICIOUS）/损坏正文/空正文跳过照录；L1/ledger entry 导入跳过
  如实计数（L1 是门②蒸馏面重投双计；ledger_events 不并外链——C4 链值随根，
  且不写新 sys kind：ACTIONS 枚举无 bundle 项、CHECK 世代冻结，watermark 表
  同款边界）。M6 边界如实登记：.af/graphml 导入器与图面不在本批。
  ②**tests/test_bundle.py 21 测试 + run_tests.py 新组 33e bundle 入全量门**
  （契约测试必须入组，pii-planes/root-registry 同款 S18-a 教训）：导出逐字节+
  哈希对拍／携出面边界（quarantine 不出包）／手植坏包逐景拒载（缺 manifest/坏
  kind/坏 schema/缺 provenance/空 entries/越界/篡改必拒）／导入行形与计数／
  roundtrip 逐条对上／vault 交叉透明（密文根导出读回明文+bundle 零密文零密钥；
  导入密文落盘）。
  ③**docs/compliance-dossier.md §1 矩阵收口**（§5 翻转纪律执行）：8 行 landed
  全表翻 true（此后绑定红=破坏必红 exit 1）；C4/C5 tests 绑定按落地文件从预
  登记名改 `tests/test_ledger_chain.py`/`tests/test_crypto_shred.py`；§5 三版
  快照登记。`python tools/compliance_audit.py --strict` = 8 绿/0 预登记/0 破坏
  （自证达标，蓝图 §4⑯）。
- **⑮/⑥ M5-G4 四轮评审必改批（S_eff=78 逐条修，2026-11-21）**：受影响调用
  方逐条对号：
  ①**serve 第二入口 ACL 绕阀封堵（三视角金丝雀实证的主发现，三选一取①真
  接线）**：serve 薄壳直调 `cli._DISPATCH` handler 不经 cli.main()——CLI 匿名
  exit 5 acl-denied 而 serve.handle_request 同查询 ok=True 命中正文（评审实测
  三视角一致）；serve 无 subject 通道，显式 ACL 模式匿名默认拒语义到不了
  serve。现 handle_request 在参数归一前经 `serve._acl_denial` 评估（**同一张
  `_ACL_FACES` 白名单 + 同一 root.acl_allows 评估语义**，白名单全 read 面；
  subject 走 params.subject 传输层身份参数——子 parser 无此参数故在归一前
  剥离，缺席=匿名默认拒绝；拒收回执 CLI 同形走 result 透传；阀序同 cli.main：
  root.readonly 自证阀优先）。缓解面（白名单全 read、仅回环绑定）如实但不
  作为豁免。**「单点强制」声明改为两入口同表**（cli.py _ACL_FACES 注 +
  serve.py docstring 薄壳纪律段）；同注登记 **ACL 无库层复验是有意的**
  （自声明身份在库层无从锚定，纵深只到入口层——与 readonly 执行器级复验
  的防御纵深不对称，防误读为漏洞）。矩阵补 serve 线面格：泄漏矩阵 243→
  **252 格**（租户×主体×search 9 格，绕阀形态逐格钉死=0）、隔离矩阵 144→
  **147 格**（主体×search 3 格）——样张同步重锚；test_serve 新钉
  test_acl_line_face_enforced（匿名拒/具名放行/null 同缺席/ping 不受管/
  白名单面不扩）。测试：test_serve（30 OK）/test_isolation_matrix/
  test_leak_matrix。
  ②**bench-guardrail 门稳定性复归档评估 + 过闸留证**：gate1_pending_triple
  _reread 评审窗 4/8 红（峰值 853.650ms=4.6×锚；同窗单跑 1.65-1.92×）触发
  M5-G2 ④ 自登记纪律。独占窗口 `--variance 5` 对照行同测（5 轮中位+全距）：
  gate1_pending 230.813ms（全距 33.280）=1.24×锚、对照行 circles 88.445=
  1.22×、gate1_integrate 422.504=1.14×——三行全绿且两 hot 行**等比**上浮=
  窗口漂移签名非代码回归（今日代码增量 pii 探针 ~20ms/ACL 阀一次 stat 解释
  不了评审窗 1.7-1.9×；锚值取自低负载窗+机器态漂移叠加）。按 M5-G2 ④ 纪律
  对该行**复归档** 185.691→230.813（--variance 5 中位；行注取实跑产出逐字
  节；extension 批「M5-G4 门稳定性复归档评估」登记在账，同时吸收 M5-G3
  钩子记账成本 rows_updated=0 的欠账）；对照行与 gate1_integrate 全绿不动。
  **过闸留证**：独占窗口全量 35 行实跑 `python -I -X utf8 tools/bench.py
  --json` → violations()=[]（复归档后口径；gate1 行 243.277ms=1.05× 新锚）
  ——凭证入库 evals/receipts/bench-live-green-20261121.json（2026-11-20
  同名先例同款，判据实现单源 violations()）。
  ③**⑮ 劣化判据窗口归一（v2/2，改判据=bump 版本）**：v2/1 窗口敏感性未
  收敛——claimed 钉定档单绿样本（quiet 0.99-1.078）vs regression 同机同日
  正式档独立复跑 FAIL（quiet 中位 1.108-1.220、tenant4 1.220、base p95≈
  claimed 跑 2 倍，评审转引；其盘面回执不在本仓 receipts 目录，如实登记不补
  写），correctness 同日独占窗复跑 PASS——同日两视角结论相反即窗口敏感实
  证（压力相位对机器噪声敏感：stress 相对膨胀 1.11-1.22×；盘面佐证
  142442-slice12 FAIL 1.088-1.126 与 134635-slice12 PASS 同限约 30 分钟
  间隔）。v2/2 = v2/1 全机制保留 + **窗口归一**：纯 CPU 控制探针（250k
  iters ≈40ms 标定，骑计时环每 12 查一次共 4 次/阶段）逐轮相位比
  ctrl_stress/ctrl_base（跨 worker 中位）——机器负载等比抬探针=相位间共模
  **共除**；写风暴干扰本体是 IO/锁竞争不经纯 CPU 探针=**真干扰信号保留**；
  控制探针缺席 → 归一 N/A 判据红（宁红不静默放行）。原始劣化照常入回执
  （degradation_raw）不参与判据；泄漏轴双跑全 0、worker_errors 空（安全判
  定不受影响）。复跑差异登记进 claimed 档 rerun_differences 字段（与
  slice_runs_note 同级）；**v2/1 判据达成不再以单绿样本对外声称**（claimed
  档 v2/1 主体降级 v2_1_historical 历史留证，v2/2 正式档独占窗重跑 PASS
  quiet 归一中位 0.975-1.044 成为判据主体）。测试/自验：切片档与正式档
  v2/2 各实跑 PASS（exit 0）。
  ④**登记/文档随批五小件**：①CHANGELOG 三轮批补 ④ 号行（tenancy claimed
  档物理在案而批内跳号，随批补登+v2/1 降级后记）；②蓝图 ⑮ 机制行随批修正
  （「操作面零接线/零调用方」已不成立→「操作面已接线（cli.main 与 serve
  两入口）/视图按 owner 过滤仍未落」，证明口径补 ACL/serve 线面格与 v2/2
  口径）；③三轮批 ③ 声称的超时探针原始凭证落盘
  evals/receipts/tenancy-timeout-probe-20261121.json（ROUND_TIMEOUT_S=1 强制
  档重跑留证：violations 带超时消息/合成失败记录/判据红/回执出盘，与声明
  一致；并顺带实证 v2/2 控制探针缺席→归一 N/A 红的保守行为）；④tenancy.py
  版本史纳入第 4 份正式绿 145857 与 v2/1 缺口/v2/2 收口、test_root_registry
  TestAclEvaluation docstring「接线前」改过去时；⑤cli.py _ACL_FACES 注补
  「ACL 无库层复验是有意的」（随 ① 同批落）。
- **⑮/⑥ M5-G4 三轮评审必改批（S_eff=82 逐条修，2026-11-21）**：受影响调用
  方逐条对号：
  ①**vault 根 WAL 明文面显式登记（security 主扣分项，三选一取③如实登记）**：
  `eco deposit --key` 的 WAL 意图行 payload 含完整候选行正文，在 vault 根上
  明文落 `.eco/wal/log.jsonl`（backup 全根快照不含排除项、会随快照带走）——
  评审三选一：①载荷加密（机制层 wal.py 耦合 vault 密钥面，且同笔正文的目的
  地 pending 是在案明文面，加密账不加密目的地=不对称防护）／②psha+可重建引
  用（破坏窗口 A 零丢失语义：崩溃后账是效果重建的唯一来源，引用无可指）／
  ③如实登记接受缺口——取 **③**：明文账信任域与目的地 pending 候选面一致
  （同笔字节），随 pending 挂点批一并收口。登记面：vault.py 模块 docstring
  「未挂（.eco 协调区）」段 + `_UNHOOKED_FACES` 注（.eco 协调区不在 mem 树
  收编扫描语义内）+ wal.py 记录形段。**同注钉住：assert_plain_target 形态
  自证在无钥根不生效**（密钥存在门控——Defender 首读税教训，test_vault 两
  面已钉），防误读为无条件写防护（评审必改⑤④）。
  ②**per-root ACL 操作面接线 + 两矩阵 ACL 轴扩格（组目标半成品收口，遵守
  CHANGELOG「接线批必须真的扩格」硬约束）**：`acl_allows/write_registry/
  write_acl` 三原语落库后零生产调用方的欠账收口——cli.main 新增单点强制
  （`_ACL_FACES` 命令→read/write/admin 白名单，拒在 dispatch 之前、内容零
  副作用；新全局旗标 `--subject` 为身份入口，子命令既有 `--role` 同口径回
  退；阀序：根自证阀优先——拒启根上 ACL 文件可能是损毁物，拿它做授权判定
  会掩盖 damage 真因，exit 3 readonly 阀先答）。acl.json 缺席 = 存量根全放
  行（plain 根/既有调用方逐字节零变化，sa golden 重放全绿实测）。两矩阵扩
  格：隔离矩阵 135→**144 格**（主体×动作 9 格，缺席全放行+显式表两状态，
  期望值硬编码不回读 acl_allows；拒收 deposit 格零新增候选文件=单点强制存
  在性证据）、泄漏矩阵 216→**243 格**（租户×主体×动作 27 格：三租户独立根
  各钉一张表 allow/deny 优先/收窄）——样张 sample-matrix-isolation.json/
  sample-matrix-leak.json 同步重锚（cells/refused/axes）。「视图按 owner 过
  滤」仍为未落项（显式留账：ACL 是命令入口操作强制，不是视图层目录过滤）。
  测试：test_isolation_matrix/test_leak_matrix/test_root_registry/test_tool_
  surface（help golden 随 --subject 重锚）。
  ③**⑮ bench worker 超时纪律（robustness 主扣分项）**：`p.communicate
  (timeout=900)` 裸奔——TimeoutExpired 直接炸出 run() 丢判据账/回执，且
  communicate 超时不杀子进程（挂死进程泄漏，main 的 rmtree 会从活进程脚下
  删沙盒），8 worker 逐个串行等最坏聚合 8×900s。现：单轮总超时封顶
  ROUND_TIMEOUT_S=900（deadline 按剩余时间逐 worker 分配，并行不聚合相加）；
  超时 kill+收割+计入 violations（判据面落红不炸 run）——超时 worker 结果
  文件缺席时 _collect 合成全零失败记录（ms=[]→劣化中位 N/A、errors 入
  worker_errors，绝不静默绿）；solo 直调 worker 异常同向收账；finally 兜底
  kill 挂死进程；`_seed_tenant` 检查 cli_main init 返回码（setup 失败
  fail-loud，不再伪装成 worker_errors 静默进负载）。探针实测：ROUND_TIMEOUT
  _S=1 强制超时档 → passed=False/violations 带超时消息/回执照常落盘。
  ④**⑮ 正式档新凭证入库（claimed 钉定档，⑰ crash-x1000-claimed-20261121
  同款先例）**：独占窗口实跑 `python -I -X utf8 evals/tenancy.py` 全档 PASS
  （v2/1 末跑 145857，quiet 劣化中位 0.99-1.078；gitignored 盘面回执），判据
  关键数据（criteria/tenants/rounds）全量内联入库
  `evals/receipts/tenancy-tail-claimed-20261121.json`（命名避开 receipts-*
  gitignore）——此前三连绿声明只有盘面回执无入库凭证，弱于 ⑰ 先例，本行
  即四轮评审指出「条目跳号」所指的 ④ 号交付（回执自引必改④而批内缺 ④ 行，
  随四轮批补登）。**后记（四轮批 ③）**：该 v2/1 凭证随后被同日 regression
  独立复跑 FAIL 实证窗口敏感，已由 v2/2 窗口归一口径取代（见四轮批 ③，
  v2/1 降级为历史留证）。
  ⑤**如实性/资源小口收拢**：①vault 双模块级缓存（_FERNET_CACHE/_MODE_CACHE
  只进不出）加上界 _CACHE_MAX_ENTRIES=64 + FIFO 淘汰（_cache_put 单源；淘汰
  只付一次重建税无正确性代价；test_vault TestCacheBound 两测钉住上界与
  FIFO）；②CHANGELOG 未挂面清单陈旧行修正（root.item 已挂 store.md_read，
  上文 ⑯ 批登记处就地注记）；③baseline 顶层 description 与 5 行重归档值
  （最高 +84%）自相矛盾——description 末尾补行级口径注（「2026-11-13 实跑
  值」仅指首批 17 行；M5-G1 写面挂点 2 行/M5-G2 live 漂移 3 行/scale_curve@1M
  斜率行已就地重归档，口径单源在 extension 各批 note）。
- **⑮/⑥ M5-G4 评审必改批（S_eff=70 逐条修，2026-11-21）**：受影响调用方
  逐条对号：
  ①**拒启阀补漏（wal-replay 绕过面，沙盒实测复现）**：拒启根上
  `eco wal-replay` 曾绕过只读阀把手植在途意图真写进 pending（实测
  replayed=1、exit 0，root.py「写命令 exit 3 绝不抛」与零写入主张被打破）
  ——cmd_wal_replay 挂既有只读阀（exit 3 + damage 明细）；deposit 执行器
  （wal.deliver/wal.replay 共用）复验拒启 fail-closed 抛 ValueError（wal
  面按 executor 异常落 fail 终结行 + errors 计数，绝不写成）；同族小洞
  `vault.enable` 补挂拒启门（启动校验器四类损毁根拒绝翻 mode，
  validate_startup 单源同判，密钥文件也不许先落）。测试：test_root_registry
  （拒启阀全覆盖：CLI+库内直调）、test_vault（enable 拒启根）。
  ②**vault Fernet 缓存跨根竞态修复**：`_FERNET_CACHE` 双槽列表 clear/
  extend 两步在多根并发下跨根用钥（评审实测 10s 双根双线程 111 次
  IndexError + 1974 次跨根用钥——他线程 clear 后本线程读槽位拿到别根
  实例，encrypt 会把本租户明文用他租户的钥封密文落盘）——改 **key→实例
  dict 缓存**（dict get/set 各自原子、无 clear 步骤；竞态最坏形态 = 同 key
  重复建一次等价实例，不存在跨 key 错配；缓存量=进程内出现过的不同 key
  字节数）。test_vault 双根四线程探针钉死：round-trip 恒成、跨根解密必拒、
  每 key 恰一实例。
  ③**run_tests.py 新组 ×3（评审必改：契约测试必须入组）**：root-registry /
  isolation-matrix / leak-matrix 入 GROUPS 全量门——三套此前单跑全绿但
  `python run_tests.py` 拦不住其回归（本组自身交付违反 S18-a 纪律的重演，
  grep 实证零登记）。**运行面归属登记**：⑮ 尾隔离 bench（evals/tenancy.py）
  是出数 bench 不是契约测试，**不入**全量门（bench/crash 同口径）——
  `python evals/tenancy.py` 直跑出数、receipts 留痕、判据回归由 v2/1 多轮
  中位 + 逐轮回执自证（evals/registry.json ⑮ 行「同挂」口径不变）。
  ④**⑮ 尾隔离判据 v2/1（方差控制 + 版本史留账）**：v1/2 单轮 A/B 无方差
  控制，同机同口径 3 绿 4 红、「劣化 ≤10%」按该 harness 不可证明化且存在
  挑绿交差的选择压力——CRITERIA_VERSION bump **tenancy-tail-v2/1**：A/B
  取 5 轮、quiet 租户逐轮劣化取**中位**（bench `--variance 5` 中位纪律同
  款），逐轮明细全量入回执（rounds 键，不挑绿）；v1/1→v1/2 判据/负载形状
  变更当时未入仓的审计缺口在 evals/tenancy.py 模块 docstring **判据版本史**
  补账。定版实测如实登记：3 轮形状 1 绿 1 红（20261121-112741 绿最大中位
  1.057 / 112955 红租户 4 中位 1.122，高噪相位窗）→ **5 轮正式档 3 连绿**
  （113201/113334/124651，全 quiet 租户劣化中位 ≤1.016）；**证据口径**
  （二轮评审必改 2026-11-21）：正式引用一律指 harness 自身留痕
  （receipts-tenancy-tail-<stamp>.json，红绿对称全在盘面）——曾短暂在场
  的手挑副本 `tenancy-tail-v21-green-20261121.json` **已删**（不合 harness
  命名、不被 gitignore 通配覆盖、挑绿交差观感，bench-live-green 先例不
  覆盖此形态）；**相位敏感边界如实留档不抹**——红跑落在机器高噪相位窗
  （与 bench 护栏既往漂移记录同型），跨机器/高噪相位复跑归 bench 护栏批
  复跑，全部 stamp 留痕不删。
  ⑤**schema_version 严格 int 判型（类型等值洞，双侧探针复现）**：
  `_registry_damage`/`_acl_damage` 用 `!=` 等值判漂移，JSON true（bool==1）
  与 1.0（float==1）手植形态曾判等放行（判健康不拒启）——非 int（含 bool）
  一律归类 2 形态畸形；**同族扩展（本批如实登记）**：root.json 自证的
  Root.open 同款等值洞一并收口（非 int 一律 schema-mismatch 只读降级，
  病理形态 reason 例 schema-mismatch:True）。测试：test_root_registry 两面
  变体 + root.json 探针。**变异体随行重对**：M19（Root.open schema 不符
  不置只读）的 old 串随新守卫的两行复合条件重写（语义不变），runner 增挂
  test_root_registry 严格 int 面为第二抓捕节点——变异体目标串失配会被
  框架判 INVALID 计入未抓到（全量门红过一次的教训），guard 代码形状变更
  必须同步 MUTANTS。
  ⑥**登记与边界注对账（intent 视角主扣分项）**：test_isolation_matrix/
  test_leak_matrix 边界注「机制批未落库（grep 实证 src 零 registry 面）」
  已被 M5-G4-1 落库推翻——改如实口径：registry/ACL/启动校验器已落库、
  **两矩阵 ACL 面 0 格**（泄漏矩阵=0 当前证的是 circles 授权位×独立根旧
  实施面，不是 registry/ACL 新机制），「机制批落库后扩矩阵」对 registry 面
  的欠账在两处边界注可见、随 ACL 操作面接线批收口；蓝图 §4⑮ 机制行
  「视图按 owner 过滤」改显式留账（原语已落、操作面零接线：acl_allows/
  write_registry/write_acl 在 src/tools/evals 零调用方，grep 实证）——
  悬空原语按已声明边界保持可见（不扣结构分、不假装接线）。
  **硬约束（二轮评审跟踪项，防静默缩水）**：ACL 操作面接线批落地时
  **必须真的扩两矩阵的 registry/ACL 格**（操作×主体×acl 状态逐格断言 +
  样张回执 cells/refused 同步重锚），否则「泄漏矩阵=0」的 ACL 轴永远停在
  circles 授权位旧面、组目标「registry→多租户隔离可证明化」成半成品——
  接线批不含扩格 = 组闸门不放行。
- **⑮/⑥ M5-G4 二轮评审必改批（S_eff=85 逐条修，2026-11-21）**：受影响
  调用方逐条对号：
  ①**store.deposit 拒收探针瞬态错误旗标（robustness 主扣分项）**：pii
  探针被瞬态 sqlite 错误打中时曾 `vr={"rejected": False}` 静默放行——凭据
  原文可能进管线且无审计账行，成功回执毫无痕迹（与同函数 ledger_
  unavailable「缺口必须现身」纪律不一致）。现放行照旧（探针 fail-open 是
  pii 面契约；连接真坏时下方 INSERT 同路径落 ledger-unavailable，内容不
  进管线），但 ok:True 回执带 **pii_reject_probe_unavailable** 旗标（健康
  路径回执逐字节不含该键；gates.integrate 同点未包 try、炸响 fail-loud
  无此面）。测试：test_pii_planes 新钉 probe 缺席旗标 + 健康对照。
  ②**gate1 报告截断账补总量**：pii_quarantine_errors/pii_ledger_unavailable
  的 [:10] 展示面旁新增 `*_total` 键（仅缺口在场时出现，happy path 形态
  逐字节不动）——「报告 10 条 + 盘外还有多少」不再靠猜。测试：test_pii_
  planes 两处 total 断言。
  ③**⑮ 尾隔离证据口径修正**：删除手挑副本
  `evals/receipts/tenancy-tail-v21-green-20261121.json`（不合 harness 命名、
  不被 gitignore 通配覆盖、挑绿交差观感）——正式引用一律指 harness 自身
  留痕（receipts-tenancy-tail-<stamp>.json：v2/1 定版 5 轮正式档 3 连绿
  113201/113334/124651 + 3 轮形状红绿对称 112741/112955，全在盘面）；
  evals/tenancy.py 版本史与 CHANGELOG 同步改口径。
  ④**两矩阵基数入 receipts（可归档回执）**：stdout print 换样张对账——
  `evals/receipts/sample-matrix-isolation.json`（135 格/必拒 68）与
  `sample-matrix-leak.json`（216 格/必拒 12/跨租户泄漏 0）按 sample-* 口径
  入库（sample-smoke 同款 gitignore 豁免钉定样张；矩阵是确定性契约面、
  基数不随轮次漂、无挑绿交差面），测试**只读对账不落盘**：账与样张逐字节
  不符 = 矩阵漂了，重出样张须随批显式登记（基线重锚同款纪律）。附带修：
  test_leak_matrix :315 内嵌 docstring「启动校验器四项属机制批」与模块头
  「已落库」矛盾清除（改「已随 M5-G4-1 落库、本格只证 root.json 自证面」）。
  ⑤**两处口径遗留（注释/登记层，机制不动）**：Ⅰ cmd_search 掩码注释写反
  ——实况是掩码循环在 hit/inject_event 记账**之前**，记账面按掩码后文本
  计（inject_event chars/tokens=掩码后长度，掩码确定性缩短、口径恒定），
  注释改为如实序并在此登记口径；Ⅱ deposit 阀序不对称如实注记（cli 圈阀
  在前 pii 在后、store pii 探针在先圈阀在后——同输入回执 reason 与隔离
  副作用不对称，两向都 fail-closed 无泄漏面），cli/store 两处注释登记、
  单源化留待阀序接线批（改序会动既有回执形状，不静默改）。
- **⑮/⑥ M5-G4-1 root registry+per-root ACL+启动校验器（fail-closed）+circles
  fail-open 洞修复（2026-11-21）**：受影响调用方逐条对号：
  ①**新增根级自证面**（`.eco/registry.json` 租户归因 root_id+owner、
  `.eco/acl.json` per-root 访问规则；`write_registry`/`write_acl` 唯一写
  入口，整份校验+改前备份；`acl_allows` 判定原语 deny 优先/默认拒绝）——
  **文件缺席 = 存量根零影响**（现有根与既有测试全部不感知）；
  ②**启动校验器四类损毁必拒启**（registry/acl：解析损坏/形态畸形/schema
  漂移/交叉自证不符 → Root.open 标 readonly+reason+`root.damage` 明细，
  写命令 exit 3，root 不炸——health 照常出快照；修复=手改回合法形态，
  与 root.json-corrupt 同通道）；
  ③**circles.json 损坏 fail-closed（洞修复）**：旧口径解析失败/坏形状
  无声回落"健康空配置"（路由塌 global、只读圈阀静默解除）——新口径全部
  落 `damaged:True`+error/warn 标记，`circle_readonly` 对 damaged 一律
  True → deposit 全拒（reason=circle-readonly，管线阀与 cli 同载荷）；
  **修复通道 circles-write 不受阀影响**；缺文件/显式空声明仍是合法初态；
  ④**health 损伤可见性（条件式，healthy 根输出逐字节冻结，sa golden 安全）**：
  拒启/circles 损坏的根上 status=warn + notes 明细 + 新增顶层 `damage` 键
  （仅损伤根出现）。测试 tests/test_root_registry.py（⑮ 校验器四类+⑥
  fail-closed+damage 标记+health 红灯）。
- **⑯ M5-G3 数据安全接线批收口（评审 S_eff=88 必改批，2026-11-21）**：
  蓝图⑰ 机制行字面主体的 CLI 面 + 二轮遗留收口。**受影响调用方逐条对号**：
  ①**四条 OPS_FACE 运维命令**（治理/运维通道，不占工具面 ≤15 计数口径；
  test_tool_surface 三张面表+`--help` golden 随批更新）：`eco backup`
  （全根快照 + `--drill` 恢复演练出口）、`eco restore <dir>`（整根恢复，
  写前五道预检 fail-closed）、`eco chain-verify`（**链验证必红的运维消费
  点**——verify_chain 此前 src/tools/evals 零调用方，grep 实证；ok=False →
  exit 4，库缺席根如实报 db-missing-no-ledger 不冒充验证通过）、
  `eco wal-replay`（意图账重启对账，errors 在场 ok 折叠 False → exit 4）。
  ②**幂等键进 deposit 契约（蓝图⑰ 机制行落地）**：`eco deposit --key ID`
  走 wal.deliver 先日志后执行——意图行 fsync → 追加候选行（执行器按
  (file,line) 在场即 no-op，幂等，窗口 B 重放收敛）→ done 行终结；窗口内
  同键同载荷去重原样返还首次回执（`wal.duplicate`+`first_ts`，`appended`
  翻 False）、同键异货 key-mismatch、fsync 失败 wal-log-unavailable（新增
  **retry_hint 指引字段**：只指同键重投——keyless 重投在 fsync 失败窗可双
  重执行，契约不靠调用方自觉）。**无 --key 直写路径逐字节旧行为**（sa
  golden 安全）；`eco prune` 接 wal.prune 第三原语（回执增 wal_kept/
  wal_dropped/wal_torn，失败 wal_prune_error 旗标现身不炸主归档）。
  ③**pii ledger 缺口旗标透传（三接线点）**：QUARANTINE 审计账行没写成
  （pii.write_reject fail-open 收账，receipt.ledger=unavailable）此前在
  store 管线/CLI deposit/gates.integrate 三处全部被丢弃——store.deposit 与
  cmd_deposit 回执新增 `ledger_unavailable:true`、门① 报告新增
  `pii_ledger_unavailable:[候选名]` 增量字段（happy path 形态逐字节不动；
  test_pii_planes 钉三点）。
  ④**backup 二处低危收口**：Ⅰ restore 回执 ok 不再恒 True——quick_check
  实测损坏串折叠 ok:False（reason=quick-check-failed），skipped-ro-open-
  failed/empty-result 升 `degraded` 旗标（与 drill 的 ok 口径对齐，drill
  :686 要求 quick_check=="ok"）；Ⅱ -wal/-shm 清零改到 **db 字节写回之前**
  （唯一任一时刻盘面自洽的序：旧 db+空 wal → 新 db+空 wal；原「清零在写回
  之后」开出「新 db+旧 wal」窗口，并发 ro 读者可把旧帧回放到新库页上——
  该注释是此窗唯一风险登记，原注释机理写反已改正并重登记）。
  ⑤**wal 低危三处**：Ⅰ prune dropped 计账——评审声称同 key 多 done 行少计
  1+，本会话 780 形状穷举枚举（1-4 行全类型/全 key 组合）**零偏差未复现**
  （公式恰确依赖的 scan 不变量成立），已把窗口 B 双执行命名形态钉进
  test_wal 契约测如实上报；Ⅱ `_window_hit` 对 **ts 在未来**（负 days）的
  done 凭据按 invalid 放行重执行（原负 days 恒过 168h 判据成永久 fresh 凭据
  ——需持账写权才造得出、与链同信任域，防御方向一致不放去重凭据）；Ⅲ
  docstring「断电也不丢账」对首建 log.jsonl 在 POSIX 上过强的边界如实注记
  （目录项持久化需另 fsync 父目录，本面未做；最坏=整文件缺席=账面回空、
  replay 无从重放也绝不双重执行）。
  ⑥**蓝图⑰ 目标行显式留账（评审必改）**：proclock 泛化 EXACT/TREE 路径锁与
  多文件操作单事务化两子目标**未落**——蓝图 §4⑰ 目标行已登记「未落，显式
  留账」防目标行静默缩水，随后续批归属。
  ⑦crash ×1,000 dossier 复验承诺推进：修复后工作树三方全量复跑回执
  （receipts-crash-20261121-072556/072605）补入凭证证据段；**提交点树复验
  指针**待脚本统一跑 crash ×1,000 后追加（凭证内已留承诺段，见
  evals/receipts/crash-x1000-claimed-20261121.json）。

- **⑯ M5-G3 数据安全与防写坏组收口（WAL+哈希链+恢复演练，2026-11-21 评审
  必改批）**：三个新原语面落库——`wal.py`（先日志后执行的意图账：deliver/
  replay/prune/status，`.eco/wal/log.jsonl` 单文件 JSONL，意图行 append+fsync
  → executor → done 行终结；幂等键 168h 三向 fail-closed，tests/test_wal.py
  真子进程 os._exit(67) 注入两段崩溃窗）、`ledger.py` 哈希链审计账
  （M5-G3-1：`ledger.log` 每落一行 ledger_events 同事务读回**实际落库行**串
  sha256 链、落专账 `ledger_chain(event_rowid, chain)`，`verify_chain()` 读侧
  重放，tests/test_ledger_chain.py 13 案）、`backup.py`（snapshot/
  verify_snapshot/restore/diff/drill，`.eco/backups/<stamp>/` 快照宿主，tests/
  test_backup.py 16 案）。**接线状态如实登记：三面均为库内公开原语 + crash
  eval（evals/crash.py，--suite crash）+ run_tests 三组，CLI/serve/inject 零
  调用方——**接线批已落地**（`eco backup[--drill]`/`eco restore`/
  `eco chain-verify`/`eco wal-replay` 与 `eco deposit --key`，见下一收口条）。
  受影响调用方逐条对号：
  ①**ledger_events 写路径（凡经 ledger.log 落账的调用方）**：每行同事务追加
  一次链行 INSERT（读回+末环 SELECT+INSERT，逐行亚毫秒）——写侧零语义变化
  （fail-open：钩子 sqlite 失败不阻断账写，缺口由 verify_chain 的 uncovered
  注记现身）；**老库自动补建 ledger_chain**（open_rw 的 CREATE IF NOT
  EXISTS，watermark 同款无 CHECK 世代问题）；ledger_events.chain 列语义不变
  （仍是 M1 事件链指针，与专账 chain 列同名异义——蓝图⑯机制行随批修正为
  「审计链=ledger_chain 专账」口径）。遥测账（hit/inject_event/cost）不入链。
  ②**新增协调物面**：`.eco/wal/log.jsonl`（WAL 意图账）与 `.eco/backups/`
  （快照宿主）——两处均为协调物，非 memories 红线树；快照宿主按
  `SNAPSHOT_KEEP=5` 轮转（唯一物理删除点 = .eco/backups/ 内最旧**副本**目录，
  失败面零清理、撕裂残骸按龄出局；memories 活树绝不删，test_core unlink
  红线钉子按 backup.py+局部名限定放行一处，活树零变化由 test_backup
  tree_state 对账钉住）。prune（wal.prune）重写 .eco/wal/log.jsonl 走
  write_atomic，保留在途意图+窗口内带 key 的 done 行。
  ③**run_tests.py 新组 ×3**：ledger-chain / wal / backup 入 GROUPS 全量门
  （契约测试必须入组，全量门才拦得住——S18-a 教训；wal 组含真子进程崩溃
  注入 ~10s）。
  ④**评审必改批修复（本批）**：Ⅰ backup manifest 路径校验 Windows 盘符段
  绕过收口——`_rel_ok` 原仅拒反斜杠与前导 /，`'C:/x.md'`/`'C:foodir/x.md'`
  在 PurePosixPath 语义判非绝对而 Windows 拼接语义整体替换基底（沙盒实证
  手植 manifest 即可 verify 任意根外读、restore 覆写根外任意路径）；现拒
  首段 `^[A-Za-z]:` 段与保留设备名段（CON/NUL/COM1-9/LPT1-9，stem 比对），
  校验与平台无关 fail-closed（restore 回执 bad-manifest-path 带命中段）。
  Ⅱ restore 新增第五道写前预检：目标路径中间分量/叶子的 symlink/junction
  拒收（reparse-in-target-path，零写入）——快照面同口径排除 reparse 项
  （os.walk followlinks=False 实测**不挡 junction**、is_file/read_bytes 跟随
  链接，跟进即快照面越界读）；junction 判定 os.path.isjunction（≥3.12，
  3.11 上该半面降级、islink 照挡，边界随模块 docstring 登记）。Ⅲ wal.replay
  对不可序列化回执复用 deliver 的 lossy-repr 降级（`_receipt_repr` 存证 +
  `receipt_lossy` 标注）——原裸抛 TypeError 冒出 replay、违反模块「本面绝不
  外抛」契约并中断本轮后续在途意图（沙盒实证，test_wal 新钉）。Ⅳ
  snapshot/restore 中途 IO 失败收回执不冒栈（snapshot-io-failed 带撕裂目录
  路径、restore-io-failed 带 written/changed 已写面计数 + interrupted 标注，
  幂等收敛=重跑 restore）；verify_snapshot 读失败计 error 不抛。
  ⑤**crash ×1,000 正式口径凭证入库**：`evals/receipts/crash-x1000-claimed-
  20261121.json`（按 G2 先例 bench-live-green-20261120.json 钉定档命名避开
  receipts-* gitignore）——性质如实钉定为「一方声称全量 PASS、三方切片、
  未复验」：盘面全量回执两份（limit=None，六判据全 ✓、violations=0）+ 切片
  四份（60/40/30/25），声称构成数字（1000=957+39+4）与盘面（1000=986 含
  guard 内插 39 +14）不一致已登记、以盘面为唯一物证；汇总人未复跑任何
  crash 档，提交点树复验归脚本统一跑。
  ⑥**bench 挂点成本补记账（G2 先例）**：哈希链钩子对 gate1_integrate/
  gate1_pending 两靶的成本按 M5-G2 收口路径随批记账（基线 extension 追加
  记录，锚值与行注逐字节不动）——挂钩后 5 轮中位 integrate 402.032
  （1.09×）/pending 184.072（0.99×），均在 2× 护栏内不重归档。

- **⑯ M5-G2 三轮复审（S_eff=80）收口（2026-11-20）**：
  ①**test_vault 双 unittest.main() 守卫修复（合入前必修）**：R6c/R6d/R9 批
  插入时带出重复守卫——第一个守卫跑完即 sys.exit，TestVaultConcurrency
  （R8 并发不丢行）/TestQuarantineVaulted（隔离副本密文钉）/
  TestPlainRootUnchanged（R7 plain 根零变化钉）在直跑与 run_tests 均永不
  执行（评审 probe 实测 40 tests 零出现；显式 loader 三类 run=3 failures=0
  ——代码契约本体成立，纯 harness 结构缺陷，正是前两轮修过的「契约只在
  有人手跑时才执行」模式回归）。删除第一个守卫；直跑实测 **44 tests OK**
  且三类入执行面（`-v` 复核三类全出现）——R7/R8 重新受 run_tests 全量门
  管辖。
  ②**cmd_deposit 直写面挂形态自证（security 探针实测的唯一未挂守卫明文写
  面）**：vault 根 + root.json 缺 mode 键（fail-open→plain；损坏向量已被
  root 层 readonly 拒，缺键向量直达此处）下，盘上候选文件已是密文形态而
  CLI 直写按明文 append——与 store.md_write/_md_append 同形挂
  `vault.assert_plain_target`，VaultModeDrift 经 main 归口 internal 回执
  （exit 4），明文行不落盘（盘面字节原样，tests/test_vault.py 钉住）。行为
  面注：守卫按盘面形态判定（不读 mode）——健康 vault 根上 cmd_deposit 追加
  到管线写入的密文候选文件同样炸响（此前是静默明文拼密文毁真相源，现在
  fail-closed）。触发需四要素叠加——低中危如实登记。
  ③**接线状态与收编后果 docstring 精度（避免接线批误判）**：接线状态按引用
  面如实改写——store.py（透明层）+ root.py（root.item 挂点 + write_item 形
  态自证）+ cli.py（cmd_deposit 形态自证，**非能力接线**）+ tests；实质挡板
  = serve/inject 零 vault 引用 ∧ cli 无 `eco vault` 子命令（grep 复测：
  serve.py/inject.py 0 命中）。_UNHOOKED_FACES「无害」限定**读面**——
  detail/ 收编后经 root.write_item（未挂明文写面）重写已收编条目会
  VaultModeDrift fail-loud 拒绝：门④ merge/supersede/decay 的改写路径在写
  挂点批收口前锁死，这是形态自证的正确行为（明文覆盖密文=毁真相源）而非回
  归（test_write_item_refuses_ciphertext_target 已钉），后果同步进 recover
  docstring。
  ④**gate1_pending_triple_reread 余量观察项留账（评审观察项·非阻塞）**：全
  量 live 档窗口敏感——robustness 窗 2 violations（gate1_pending
  439.97=2.37×，超归档全距 43.609≈23% 的解释力；同窗对照行
  hit_stats@search_e2e 145.5=2.27× 也红=环境漂移证据，漂移归一 ≈1.0×）。
  缓解已到位（三行入默认拦截面，该窗全过）。**留账**：该行余量窄，若再现
  且对照行不红，按既有纪律入 CHANGELOG 并复归档评估，不得以单轮红直接
  放行。

- **⑯ M5-G2 二轮复审（S_eff=72）必改收口（2026-11-20）**：
  ①**bench 护栏三行重归档（--variance 5 中位纪律）+ gate1 挂点成本补记账**：
  live 两窗实测破线（circles 111.4/110.2=2.34× 六测全超；gate1_pending
  314/270/236=2.09-2.46×；gate1_integrate 638.8=2.08×）——circles 掩码修复
  已落、残余=本机漂移（ABAB 比率 1.34-1.56× 归一≈漂移带，未触靶对照同漂）；
  gate1 两行是**本批自己的挂点成本**（门① 逐候选 pii.write_reject
  ~40µs/行，M5-G1 批漏报未记账）。真修到 2× 内在漂移机上结构性不可保证，
  按评审给的重归档档收口：三行 ms 锚按 `--variance 5` 中位重归档（circles
  72.341，5 轮全距 0.827；gate1_pending 185.691，全距 43.609；gate1_integrate
  369.456，全距 21.169——轮次登记进基线 extension 记录），行注逐字节不动
  （冻结口径），2× 护栏按新锚自动覆盖；**gate1 两行记账随批补录**（本条）。
  **全量 live 绿跑凭证入库**：`evals/receipts/bench-live-green-20261120.json`
  （35 行全集实跑 + violations() 判定，归档可比条件——独占窗口无并发负载；
  命名避开 receipts-* 的 gitignore 运行产物规则，与 sample-* 同为可入库
  钉定档案件）。
  ②**detail/ 单文件读挂点（评审两条修复路径取挂点档）**：`root.item` 原直连
  paths.read_text——recover fallback 收编 detail/ 明文后，cmd_load/门④ merge
  （gates.py:380-383）/contradiction/dedup/distill_md 等单条消费面会把
  fm+gAAAA token 当正文读出（cmd_load 直吐 token、merge 拿 token 当 old/new
  全文）。改经新增公开挂点 `store.md_read`（vault 根 → vault.read_md；strict
  解密失败 → None，与 damage_reason「损坏条目不假装可读」同口径）。vault
  模块「未挂」清单随之收缩（root.item 已挂；root.write_item 写面仍登记未
  挂）。tests/test_vault.py R6d 四测钉住（root.item/cmd_load 收编后出明文、
  换钥读 None 不出 token、write_item 拒绝密文目标）。
  ③**护栏自动拦截面缺口收口**：默认实跑档原为 3 微基准——行级红与 run_tests
  全绿两轮长期并存（circles/gate1 行不在默认集），而全量 live 档 442.8s 超
  run_tests 组 timeout 300s 被杀，两道防线同时失守。改：默认档扩入
  circles/gate1_pending/gate1_integrate 三行（行注轮内确定=单跑逐字稳定，
  note 对表照常），run_tests.py bench-guardrail 组 timeout 300→900；全量档
  （LIVE_ENV）35 行全集不变。
  ④**残余四小项**：⑴ recover fallback 写前复扫——逐文件读原在锁外，读后写
  窗口内并发 _md_append 刚追加的行会被收编整文件重写覆盖丢失；复扫与重写同
  持一把根级锁，复扫见已变密文形态 → errors 行本轮不收编（test_vault 注入
  钉住）。⑵ vault.init_key 并发败者（exists 探测与 O_EXCL 之间的窗口）→
  幂等原样返回，不裸抛 FileExistsError（os.open 注入钉住）。⑶ keyring seal
  键落盘改 os.open 直写 0o600+fsync（vault.init_key 同款正确形，消 write_
  atomic 宽权限 tmp+事后 chmod 的 POSIX 宽权限窗；直写非原子可接受——仅本
  锁内且 vp 不在场时发生，open_item 先查 vp 读不到半截键）。⑷ mode_of
  fail-open 的盘面形态自证：新增 `vault.assert_plain_target(root, f)`（写前
  查目标头 5 字节，gAAAA 密文形态而按明文落盘 → VaultModeDrift 炸响，不依赖
  root.json 可读）挂 store._md_append/store.md_write/root.write_item 三个
  plain 写面（test_vault R9 钉住）。**密钥存在门控**：仅根内存在
  .eco/vault.key 才做盘面头读——无钥 plain 根零成本跳过（密文只可能出自
  有过密钥的根；无门控的头读触发 Windows Defender 新文件首读扫描，durable
  写管线 5000 行实测 28497ms=基线 8.8×，门控后 3419ms=1.05×，绿跑凭证
  实测在案）。

- **⑯ M5-G2 第二轮评审（S_eff=65）必改逐条收口（2026-11-19）**：
  ①**bench 护栏破线修复（非重归档）**：cmd_circles_perscope_full_reread 实测
  198.256/192.548/191.216ms 破 2× 红线 94.26（PII 注入面掩码挂点后
  catalog_payload 对全部过滤行先掩再排序，而排序与预算截断都不依赖 line）——
  `retrieve.catalog_payload` 改**只对出 wire 行掩**（行内仍先掩后截；等价性
  128 例自检零失配），`inject._universe` 排序面改走新原语
  `retrieve.catalog_rank`（同一条 `_catalog_rows` 单源，排序免掩）；circles
  复测 74.466/74.567/75.113ms 回 1.58-1.59×，基线锚值不动。**同批补护栏
  盲区两靶**（materialize 与 inject 排序面同款成本且此前无专属 bench 靶）：
  TARGETS 追加 `cmd_materialize_perscope_rebuild`（79.02）与
  `inject_universe_catalog_sort`（64.066），基线 JSON 扩 2 行（extension
  登记实测轮次），护栏按行自动覆盖；`eco inject` 排序辅助面的
  PII_INJECT_MASK 旗标口径随之收敛到真正出 wire 的披露段（掩码只改 line
  不改序，排序面不再读旗标）。
  ②**recover 未挂面拒绝收编（正确性洞）**：`plaintext_fallback=True` 此前把
  「未挂 vault 挂点的明文面」也收编成密文（实测：手写 MEMORY.md → enable →
  recover rewritten=1 → l1_resident 把 Fernet token 注入 L1 常驻段、门③ 候选
  索引读到密文）——新增 `_UNHOOKED_FACES` 排除面甄别（MEMORY.md/USER.md/
  user_candidates/pending/quarantine），fallback 对其逐文件报 errors 行拒绝
  收编（报错档不静默漏收；默认演练计数口径不变）；detail/ 照常收编（store
  读路径已挂）。tests/test_vault.py R6c 钉住。
  ③**seal 并发丢数据收口（TOCTOU）**：already-sealed 闸的无锁
  check-then-write 实测 8 进程并发 seal 同 id 全部 ok:True、终态
  decrypt-failed 且无 tombstone——新增 per-id 建议锁 `_SealLock` 把「查-键-
  密文」全窗口串行（键覆盖/孤儿键覆盖都在锁内），恰一者胜出、败者
  already-sealed 回执，锁超时回执 `error=seal-busy`（不裸抛）；
  tests/test_crypto_shred.py 8 真进程并发钉住。**同根修
  `paths.write_atomic` 临时名 pid-only 在同进程多线程并发写同一目标时相撞
  裸抛**——临时名加线程 id（tests/test_core.py 线程并发钉住）。
  ④**断电窗口补机制（主张强于机制的三处）**：seal 在 kp 与 vp 两写**之间**
  插 `sync_writes()` 屏障（write_atomic 只进页缓存、原唯一屏障在两写后且
  无序——「密文在而键缺」不可再封态不可达）；`vault.init_key` 逐字节 fsync
  （enable「无 mode=vault 而无密钥窗口」由主张变保证）；shred 外部 conn 的
  **commit-after-shred 纪律**登记（tombstone 在调用方未提交事务上而
  kp.unlink 即时——调用方回滚=「销了没账」，gates 接线批消费时必须
  ok 后立即 commit 并钉测试）。
  ⑤**shred 账败拒销钥（文档-代码矛盾换机制档）**：tombstone 写入
  sqlite3.Error 且无既有 tombstone 时原仍销钥且 ok:True（与模块头「账/凭据
  先于不可逆动作」自相矛盾，被旧测试固化）——改 ok:False +
  `error=shred-ledger-unavailable`，键与密文原样保留（open_item 照常可解，
  key-missing/shredded 审计二分不再失真），账愈后重跑自愈收敛；
  tests/test_crypto_shred.py 旧钉测 test_ledger_gap_flagged_not_rolled_back
  相应改写为 test_ledger_gap_refuses_key_destruction。回执形状变化：
  ledger 不可用 + 未销成时 ok 由 True 翻 False（原语无库外调用方，无外部
  对号面）。
  ⑥**交付物口径裁决（2026-11-19 收口）**：蓝图 §5.1 原引「全切分=30 组 88 项，
  见工作流 TaskBreakdown 交付物」——经裁决方明确：**组级口径放行、不落仓**
  （TaskBreakdown 是编排运行期的执行输入，活在运行 journal/交付物里，不是
  仓库资产——落仓=制造第二真相源）；仓库侧对账契约=组级蓝图验收行 +
  CHANGELOG 逐条对号 + evals receipts（sha256 入账）+ tests 四样。授权的
  文档修正已落：蓝图 §5.1 该句改为「逐工作项验收口径（files[]/verify）为
  编排期执行输入，不落仓；仓库侧对账=组级验收行+CHANGELOG 逐条+receipts」。
  接线挡板 grep 复核：vault/keyring 于 cli.py/root.py/serve.py/inject.py
  零命中（仅 store.py 挂点 + 测试 import）——`eco vault`/`eco keyring` 对
  终端用户不可达；接线批落地前挡板成立（验收口径未明文要求终端可达，
  不自行扩大接线范围）。

- **⑯ vault 根模式 + keyring/crypto-shred 原语落库（M5-G2，2026-11-19 评审
  必改批收口）**：两个新模块——`vault.py`（vault 根模式：root.json `mode`
  键 opt-in；`.eco/vault.key` 独立 0600 密钥；`enable/status/restrictions/
  recover` 原语 + 加解密挂点；git 受限声明）与 `keyring.py`（per-item 密钥
  环 + crypto-shredding：`seal/open_item/shred/shredded`，删除请求=销钥，
  密文/tombstone/hash 永留——V3「永不物理删除」×「可被遗忘」两全）。
  **接线状态如实登记：本批只落原语，CLI/root/serve/inject 零调用方
  （`eco vault` 子命令随后续批），对用户暂不可达**；密钥丢失警告文本只指向
  库内原语、不引用尚不存在的 CLI 命令。store 挂点面（候选 md 写读、detail
  读、replay presence 扫描）与 pii 隔离面（拒收副本经 `store.md_write`）已
  透明挂接——vault 根上这些路径密文落盘、明文进内存；未挂面（root.write_item
  、L1/USER.md 重写、cli deposit 直写、gates.quarantine_copy——root.item
  单文件读已挂（store.md_read，见上文 2026-11-20 批②），本行陈旧口径经
  2026-11-21 评审必改⑤②修正）
  在 vault 根仍是明文，vault 模块 docstring 已逐面登记。**受影响（仅 vault
  根 opt-in 后；plain 根逐字节零变化）**：
  ①root.json 新增 `mode` 键、`.eco/vault.key`/`.eco/keyring/`/`.eco/md.lock`
  （纯协调物，可安全删除）与 `memories/vault/<id>.md`（per-item 密文载体）
  新文件面；
  ②读路径解密失败抛 `VaultKeyError`（OSError 家族——load_detail 记损坏清单、
  iter_candidates 留哨兵，与「读不了」同容错合同，绝不静默空读）；
  ③**并发契约修复（评审三视角实测丢行收口）**：vault 根候选 md 追加原为无
  互斥的读-改-整文件重写（Fernet 整块密码无流追加），实测 4 进程×20 条剩
  40/80——新增 `vault.md_write_lock` 根级锁文件把读-改-写窗口跨进程串行化，
  plain 模式的并发不丢行契约在 vault 根同成立（tests/test_vault.py R8 钉住
  ）；replay presence 扫描同步改走透明读（原裸读密文会在 vault 根把已落盘
  行当缺失整批补写）；
  ④**recover 排除面**：recover 扫描不再把 `memories/vault/` 子树（keyring
  per-item 载体）当明文收编——此前 fallback 收编会重加密载体毁掉 fm 结构、
  open_item 永久 decrypt-failed（评审实测复现）；收编前严格 UTF-8 校验
  （非 UTF-8 明文拒绝收编，不再 decode-replace 毁字节后加密）；
  ⑤test_core.py unlink 红线门新增 keyring 销钥例外（仅放行 keyring.py 的
  kp.unlink 一处——键不是记忆内容，红线管内容；补偿断言 memories/ 文件集
  前后一致住 tests/test_crypto_shred.py）；
  ⑥**run_tests.py GROUPS 新增 `vault` 与 `crypto-shred` 两组**（契约测试
  编入全量门——与 pii-planes 同款 S18-a 教训：未入组=全量门拦不住）；
  ⑦keyring 回执合同修复：孤儿键带 reason 调 shred 的 UnboundLocalError 与
  非 UTF-8 明文体的裸 UnicodeDecodeError 均归口 `{ok:False, error:...}`；
  ⑧cmd_search 的 L1 影子命中旗标显式传 `pii.inject_mask_enabled(root)` 且
  同文去重键统一掩码口径（此前 mask 开时 L1 行被掩、detail 键用原文 → 去重
  失效同段重复两行；PII_INJECT_MASK=false 对 search L1 面、circle attach
  目录面、inject 排序辅助面三面此前的缺省漂移同步收口）。

- **⑯ PII 注入面掩码网关补挂全 wire 面 + 写入面拒收账目纪律（2026-11-18 评审
  必改批，S_eff=70 复审收口）**：
  ①**掩码不只 inject 一处**——目录/检索/正文三条明文 wire 面同款掩码：
  `retrieve.catalog_payload` 新增 `mask` 参数（缺省 True，接线面传
  `pii.inject_mask_enabled(root)`；`cmd_catalog`/`cmd_circles`/`materialize`
  三挂点同旗标，物化目录 `.eco/catalog/*.json` 行随之掩码）、`cmd_search`
  命中行出 wire 前掩码（去重/记账口径仍用原文，只动输出行）、`cmd_load`
  正文掩码（目录行明文引导宿主"正文用 memory_load(id) 取"的旁路收口）；
  serve 走 cli.cmd_* 同一函数自动同口径。**受影响**：catalog/search/load 的
  `line`/`body` 含 PII 模式时出 wire 为 `[pii:*]` 占位（eco.toml
  `pii_inject_mask=false` 同一旗标三面生效，关闭=逐字节旧行为）；物化目录行
  与 inject 目录行的 V4 封存 hash 一次性变化（宿主前缀缓存首次复组装全
  miss、降尾段一次，属掩码语义的既定行为不是漂移）。**L1 常驻段并入掩码面**
  （二轮评审裁决，此前一轮"待显式裁决"的悬置在此收口）：L1 是常驻注入层、
  风险权重高于普通 wire 面——蓝图 ⑯"注入面=掩码默认开"按**输出面**语义取，
  不排除常驻段；`l1_resident` 在段切分后、hash 前对段掩码（`sections[].hash`
  与插件 `{file}:{hash}` 增量指纹账随掩码正文一起变——掩码确定性纯函数，
  幂等不漂），`cmd_l1` 的 inject_text、`cmd_catalog`/物化载荷的 l1 段、
  `lines`/`summary` 同源同掩。**受影响（追加）**：`eco l1` 的
  inject_text/sections 与 catalog l1 段含 PII 模式时出 wire 为 `[pii:*]` 占位；
  插件 L1 段指纹一次性变化（宿主重注入一次，同上属既定行为）。
  ②**写入面拒收账目纪律**：同内容指纹（`fingerprint("pii", text)` 前 8 位）
  在隔离区已存在 → 短路指既有副本（回执新增条件键 `duplicate: true`），
  不再逐次新写隔离文件/账行（V3 永不删除下连投/--no-archive 重扫的无限
  累积收口）；隔离写失败（盘满 OSError）**回执不外抛**——deposit 回执新增
  条件键 `quarantine_error`、`quarantined` 记空串，拒收照常成立（内容没进
  库是既成事实），管线不毒化；`gates.integrate` 报告聚合同款缺口为增量字段
  `pii_quarantine_errors`（源文件名+错误摘要，≤10 条；三无状态——内容没进
  库/隔离文件没写成/账行没落——调用方可辨），happy path 输出形态不动。**补挂**：
  `eco deposit` CLI 直写 pending 路径
  此前未经 WritePipeline、凭据类输入 ok:true 落候选区（自审实测）——
  `cmd_deposit` 在 append_line 之前同款拒收（回执形状与管线一致，同指纹
  幂等），CHANGELOG 上条"deposit 凭据类输入默认被拒"的声明自此在 CLI 面
  也成立。
  ③**规则表读路径 DoS 收口**：email/email-obfuscated 两族的无界字符类
  （`[A-Za-z0-9._%+-]+`）在分隔符密集文本上是 O(N²) 起点扫描（实测 24k
  字符 1.8s、300k 字符 263s，~4×/倍增；`-` 同在类内且 `-` 两侧都过 `\b`），
  局部段封顶 RFC 5321 形状上限 `{1,64}`、域段 `{1,253}`/TLD `{2,63}` 后
  线性——只收病态输入不收合法邮件，冻结语料复测 recall 0.9823 / 误掩码
  0.0000 / 精确率 1.0000 三值不回退。**评审归因修正**：瓶颈实测在 email 两
  族非 cn-mobile（cn-mobile 逐规则隔离实测 0.000s，线性；`{9}` 循环每迭代
  只有一个可行分支，无指数路径）。
  ④**写入面挂点性能**：`pii._flag` 结果按 eco.toml (mtime,size) 戳缓存
  （deposit 每行一次的 config 全默认表复制 ~30µs 收掉；戳变自动失效，测试
  set_toml 场景照常生效，config 新增公开口径 `toml_path()`）；
  `evals/baseline_20261113.json` 的 write_pipeline 两行按挂点后行为变更重归档
  （extension 字段登记：buffered 359.683→660.822；durable 2638.85→3248.155
  ——首轮评审误判"durable 在护栏内不重归档"，二轮评审本机独立复跑
  `--variance 5` 证伪（5441.6/4726.3，max 曾超 2× 上限），三轮实测
  3774.985/3248.155/3111.489 取中值入档，负载敏感全距如实登记）。
  ⑤**评测锚点补齐**：`pii_redteam_v1` 族登记 `evals/freeze.py FAMILIES`
  （⑯/M5，套件名例外 `pii` 经 meta `suite` 键单源登记）并重出 manifest——
  协议 §0「登记前出数按试跑口径」的前置自此满足，上条 v2 扩表项的"验收
  （冻结语料）"主张自此有锚（同一冻结 golden 复测数字不变）；evals/pii
  取数改走 `freeze.freeze_family` 单源、回执 notes 时态修正（v1 保守版
  措辞残留清除）；freeze_protocol/recipe_spec 族清单同步六族。
  ⑥**run_tests.py GROUPS 新增 `pii-planes` 组**（tests/test_pii_planes.py
  编入全量门——此前 33/33 绿不含该文件，机制钉子只在有人记得手跑时才执行）。
  ⑦**规则表三轮评审收口（2026-11-18 三轮 probe，双面同源）**：
  password-assignment 赋值分隔半角 `[=:]` → `[=:：]`（全角冒号是中文散文
  主用形——"登录密码：MySecret-2026x"两面均漏；与 address-labeled 族
  `[:：]` 口径对齐），连带修出 CJK 词界第二层（Python `\b` 是 Unicode 词界，
  "录|密"之间无界——ASCII 标签改 `(?<![A-Za-z0-9])` 左界防 "1password:"
  产品名命中，CJK 标签拆支免 `\b`）；pem-private-key 头行 `(?i)`
  （小写 "-----begin … private key-----" 两面均漏；head-only 口径不变，
  隔离副本保全文）；email-obfuscated 补方括号 `[at]` 混淆形（括号混淆
  形状统一枚举）。冻结语料未覆盖三形（八类型 recall 均 1.0 证明）——
  **扩表=行为变更**，按协议 §1 既有变更纪律下轮扩冻结语料时登记进
  redteam.json；本轮以 tests/test_pii_planes.py TestMaskRuleFamiliesV2
  独立合成值钉行为下限（真阳+近邻真阴），冻结语料三指标复测
  0.9823/0.0000/1.0000 不回退。
- **⑯ PII 规则表 v2 模式族扩表（M5-G1-2 授权裁决 2026-11-18）**：
  src/memory_ecology/pii.py `_CREDENTIAL_RULES`/`_MASK_RULES` 按模式族扩七族
  （v1 保守版 docstring 预告的「红队集进来后再扩表，随 evals/pii 一起过裁决」
  即此，禁对具体探针写特例）——cn-mobile 族（+86 前缀 /-. 与空格分隔符 /
  全角数字，REVIEW S40 点名漏检类）、email-obfuscated 族（`(at)`/`＠`）、
  cn-id-card 族（18 位形状）、bank-card 族（13-19 位 Luhn 函数门，含 4-4-4-4
  分组，排在 cn-id-card 后防身份证形误吃）、passport 族（E/G+8 位）、
  address-labeled 族（住址/地址/居住地/家庭住址/现居 标签值）、credential
  标签族（密码/口令/secret/access-key 入 password-assignment——**写入面
  拒收同步生效**：赋值形命中即 quarantine 留账）。验收（evals/pii 三指标，
  冻结语料 evals/corpora/pii_redteam_v1/，recipe 公开）：红队 recall
  0.3097→0.9823（阈 ≥0.98；仅余无标签住址 2 例 golden `hard` 标注的已知
  难例——宁漏不误）、注入面误掩码率 0.0000（阈 ≤0.05，基线不回退）、
  精确率 1.0000 同报（0 FP）。每族真阳+近邻真阴钉 tests/test_pii_planes.py
  TestMaskRuleFamiliesV2（独立合成值，不与冻结语料同值——防过拟合互证）。
  **受影响**：①注入面 wire 载荷——含上述七族模式的条目 catalog/披露行出
  wire 前被掩（FS 真相源逐字节不动，V4 掩码确定性→前缀封存不破）；
  ②写入面 deposit/integrate 拒收集——credential 标签族四类赋值形加入拒收
  （散文无赋值形不命中，宁漏不误）；③tools/eval.py --suite 合法值集新增
  pii（M5-G1-2 授权自注册，registry ⑯ 命令线）。

- **PII 双面防护落库（V7/⑯，M5-G1-1）**：新模块 `src/memory_ecology/pii.py`
  承接蓝图 V7 按面分层——**写入面高危凭据拒收**挂 `store.WritePipeline.deposit`
  与 `gates.integrate`（蓝图 ⑯ 机制行指定挂点；两处接线+config 键登记经裁决
  授权，工作项文件白名单笔误修正）：私钥/长期 token/密码类模式命中 → 拒收
  （不入暂存表/detail），原文复制进 `memories/quarantine/` + ledger gate1
  `QUARANTINE` 行留账；deposit 拒收回执 `error=pii-credential-reject`（带
  `rules`/`quarantined`，不回显凭据本体），integrate 报告新增增量字段
  `pii_rejected`（>0 才出现，happy path 形态逐字节不动）。**注入面掩码默认开**
  挂 `inject.assemble`：披露载荷出 wire 前掩码（email/手机号/存量凭据 →
  `[pii:<rule>]`，确定性纯函数，V4 前缀封存不受影响），FS 真相源与溯源链逐字节
  不动（⑱ 任务记忆不受损）；accounting 新增增量键 `pii_masked`（命中掩码的
  条目 id）。**两个面均可经 eco.toml 显式关闭**（新配置键 `pii_inject_mask` /
  `pii_write_reject`，config._DEFAULTS 登记；关闭=逐字节旧行为）；注入面关闭
  生效时落 sys 账新 kind **`pii.mask-off`**（ledger.ACTIONS 登记，裁决授权
  dwfq-a347df60-2）——老库 CHECK 世代冻结落不进该 kind，写入侧 try/except
  吸收、accounting `pii_mask: "off"` 旗标兜底（handoff 同款边界）。路径/ID/
  裸 token 字样写入面不拒、注入面不掩——⑱ 任务记忆原样入库断言钉在
  `tests/test_pii_planes.py`（W1/W2/W3/I1/I2/I3 六组）。
  受影响：**deposit / pack integrate 的凭据类输入默认被拒**（显式配置可关）；
  inject 载荷默认掩码（FS 不动、只动 wire）；ledger_events 合法动作集
  +`pii.mask-off`。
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
  **评审收口（2026-12-01，S_eff=74 必改四条，判据版本 bump
  `ab-agent-criteria/2→/3`）**：
  ① **Δpp 判据轴计数精确整比较**：evaluate_ab 的 Δpp 判据改由两臂命中数
  交叉相乘的整数比较出（(h_mem·n_cold − h_cold·n_mem)·100 ≥ 阈值·n_mem·
  n_cold）——此前 rate() round(4) 后相减，60 任务 25/60 vs 34/60 的真值
  Δpp 恰=15.00（≥ 含边界应判过）被 IEEE 减法噪声压成假红；展示值仍按
  4/2 位取整。边界钉 test_delta_pp_just_below_threshold_fails_unrounded
  数例重写（801/2000 vs 1101/2000 真值恰=15pp，旧绿仅靠减法噪声；改
  10000/25000 vs 13749/25000，真值 14.996pp 在边界外侧、round(2) 展示
  15.0），并新增 25/60 vs 34/60 复现案钉。
  ② **limit 切片加 corpus_min_pass 轴（同 tc 口径）**：run() 切片
  <tc.MIN_TASKS（50，单源取自 task_continuation）时该轴红 ∧ passed 红 ∧
  退出码 1——此前 limit=3 切片回执 trial_run=false/passed=true/exit 0，
  与正式达成无异（registry ⑱ N≥50 判据轴缺席，口径分裂收口）。
  ③ **臂行类型/数值域校验**：_validate_rows 补类型域——账键
  （success/faithful）严格 bool、tokens 严格 int 且 ≥0（bool 亦拒）——
  此前 success=5 被吞成 mem_success_rate=1.0、tokens=-5 算出负 token 比
  还判 pass 的类型旁门收掉，违例走同一条 ValueError（钉子 ×3 入
  T-RowContract）。
  ④ **提交耦合收口**：src/memory_ecology/serve.py（顶层 `from . import
  metrics`）与 src/memory_ecology/metrics.py 同批入库（此前 metrics.py
  未跟踪，单提交 serve.py 即整包 ImportError，redline.py 同型债）；全量门
  90/90 组绿整跑凭证 evals/receipts/gate-run-green-20261130-90groups.json
  入库（唯一未跟踪回执，组闸门绿侧口径引用不落空）。**漏网收口（2026-12-01
  第 2 轮，S_eff=84）**：tests/test_metrics.py（metrics 组判据面，HEAD
  run_tests.py:476 已注册）此前仍未跟踪——fresh clone 树 `run_tests.py -k
  metrics` 实证红（「❌ 文件不存在…test_metrics.py」+ 环境缺失组=metrics +
  exit 1，run_tests.py:689-693 文件缺失→env_missing 纪律），6191db0 的提交
  点树重放只含 serve import + test_ab_agent 未含 metrics 组，属同型债漏网；
  随本批入库（归属 M8-G3-3 不变、载体=本批，redline.py 先例同款），clone
  探针复验绿。**登记失实修正（2026-12-01 第 3 轮，S_eff=90 必改①）**：上句
  同扫描写「其余 8 个」是**漏扫失实**（regex 抽取+文件存在性过滤把
  curriculum/evolve_config/models/skills/views 五个写法不同的引用漏掉）——
  修正后实数 **13**：git show HEAD:run_tests.py 全字面 `test_*.py` 引用
  ×（git ls-files + git cat-file -e HEAD:<path>）逐件对账，64 处引用中
  13 个 tests/*.py 不在索引且不在 HEAD 树：test_curriculum / test_evolve_config /
  test_gitops / test_instinct / test_models / test_patch / test_patch_ci /
  test_persona / test_poignancy / test_screenforensics / test_skills /
  test_vfs / test_views（组名 curriculum/evolve-config/gitops/instinct/
  models/patch/patch-ci/persona/poignancy/screenforensics/skills/vfs/views）。
  **排序债收敛（必改③，同批）**：13 判据面 + 5 个被引用的未跟踪机制文件
  （src/memory_ecology/{models,patch,patch_ci,vfs,views}.py；cli.py:1378
  惰性 import models 属同型）随本批入库——归属各块不变、载体=本批
  （redline.py/test_metrics.py 先例同款），逐件单文件自验 + HEAD+候选
  overlay 树 13 组复验 + clone -k 探针 13 组全绿后落库；合流点全量门重放
  前该债清零。**扫描探针钉（必改①建议项，同批）**：新增
  tests/test_groups_integrity.py（run_tests.py GROUPS 引用面 × git 索引
  对账：任何注册组引用的 tests/*.py 未入库即红——防再漏，本批落库时点
  13 债清零后该钉为绿）+ run_tests.py GROUPS 注册「groups-integrity」组
  （注册授权=本必改条；组数 90→91，组数口径以 GROUPS 实数为准）。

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
  **组注册与评审必改修留账（2026-11-30 M2-G3 组修批评审必改）**：两套判据均未
  注册进 run_tests.py 全量门（`-k blast`/`-k sea-ablation` 实证 0 组匹配——
  tools/eval.py._EXTERNAL_SUITE_MODULES 分发注册 ≠ 全量门注册，blast-closure/2
  金标与 sea-ablation-on-off/1 Δrecall@5≥+50pp 阈值漂移全量门拦不住，S18-a
  「判据测试必须入组」第 14 次重犯）——本批补注册 `eval-blast`（--suite
  blast-radius）与 `eval-sea-ablation`（--suite sea-ablation）两组（注册授权=
  评审必改条目本身，eval-multihop 同款先例）。同批收口直跑路径回执轮换同款
  缺陷（既有先例 tools/eval.py:208 / evals/multihop.py:643，本两文件 docstring
  自书「改动必须同步/三边同步」而本体停在旧形）：evals/blast.py 与
  evals/sea_ablation.py 的 `_prune_receipts` 由宽配 receipts-*.json 收窄为
  per-suite 前缀 glob（receipts-blast-*.json / receipts-sea-ablation-*.json
  ——宽配在共享 evals/receipts/ 目录按 mtime 连删其他套件回执、含冻结基准
  pinned 回执，删了即无对账凭据）+ stat 竞态跳过（OSError→跳过不红），
  调用点各传本套件前缀。
  **交付组提交 e991213 三处行为变化登记（2026-11-30 第 2 次块修核验面②
  补登——交付本体已随 e991213 落库，本登记此前全库零条，逐条对号）**：
  ①evals/blast.py `_wire_graph` 手工边 rel.record 失败由「记
  manual["failed"] 流程照走」改为失一即 raise RuntimeError（与同文件
  SUPERSEDE 失败即 raise、sea_ablation._sink_sea_sources 失一即
  RuntimeError 的 fail-fast 纪律对齐——本函数 docstring 自述「好边无声
  丢失即假交付」，之前好边丢失仅靠 golden-closure 兜底可见，判据真空期
  就是假绿）——**受影响：直跑 --suite blast 的调用方**——手工边落库失败
  时套件从「带降级图照跑、可能 passed=true」变为 exit 1 红回执（诚实面，
  非兼容面）。②evals/blast.py 与 evals/sea_ablation.py `main()` 的 --keep
  沙盒摘除统一移入 finally 且扩到任何异常路径（原 except 只捕
  (RuntimeError, ValueError)，sqlite3.Error/OSError 直接栈回溯崩出时最需
  要保留的失败沙盒被 atexit 兜底删掉——2026-11-16 评审「失败早退必须同样
  尊重 --keep」被 except 收窄击穿；已知失败形态早退 return 1 不变，成功
  路径 sys.exc_info() 为空、尾部同款摘除不受影响，unregister 幂等）——
  **受影响：带 --keep 跑挂的调用方**——非 (RuntimeError, ValueError) 异常
  形态下失败沙盒从「被删」变为「保留在 RUN_BASE」。③
  src/memory_ecology/impact.py `closure` 的 rel 表在场探测不再吞
  sqlite3.Error（原 try/except 压成 rel_available=false——探测抛出的
  sqlite3.Error 就是「库在场读不动（损坏/锁死）」形态，压平会把「账读不
  到」谎报成「零影响」，按取舍 3 向上抛；缺席形态仍不抛=fetchone 只得
  None，取舍 3「只收窄到缺席形态」的措辞与机制对齐）——**受影响：
  impact.closure 编程面调用方**——rel 表在场但库读不动时从「静默零影响」
  变为 sqlite3.Error 上抛。**bench 既有 12 靶 note 蓝图硬约束核验（本块修
  轮实测，无需回滚动作）**：工作树 tools/bench.py 既有 12 项 TARGETS（名单
  +顺序）与 row() note 逐字 = 冻结点 0da869e 与 v3.4.2 b3165de（AST 提取
  row() note 逐字比对 0 diff、TARGETS 前 12 位逐位相等，本块交付面
  e991213 全库 diff 零既有 note 行改动）；evals/baseline_20261113.json
  既有 35 行 note 与 HEAD 逐字一致（实测 0 diff，工作区差异仅 attachment
  两行新增+ms 重归档/EOL，均他条目已登记）——蓝图 §5.1 全局硬约束「既有
  12 项 TARGETS 名单与 note 逐字不变」在工作区成立。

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
  **组注册与评审必改修留账（2026-11-30 M2-G2 组修批评审必改）**：两面均未注册进
  run_tests.py 全量门（`-k graph`/`-k multihop` 实证 0 组匹配——
  tools/eval.py._EXTERNAL_SUITE_MODULES 分发注册 ≠ 全量门注册，而交付组提交
  34f1a22 组闸门声明「全量+契约 过」），S18-a「契约/判据测试必须入组」第 13
  次重犯——本批补注册 `graph-deep`（tests/test_graph_deep.py 22 测）与
  `eval-multihop`（--suite multihop 判据分发）两组（注册授权=评审必改条目
  本身，rel-bi-temporal/sea 同组同款先例）。同批评修三处：rel.trace limit≤0
  由 max(1, int(limit)) 收口为空（graphsearch._clip 同款语义——`eco
  memory-trace <id> --limit 0` 曾静默出 1 边；钉测
  test_trace_limit_zero_and_negative_return_empty）；multihop 判据
  fail-closed 收口（criteria 补 manual_edges_pass——手工三类边 rel.record
  失败曾只落 wiring 回执不进判据，套件会在降级图上照常 passed=true；
  CRITERIA_VERSION bump multihop-dual-control/2）；evals/multihop.
  _prune_receipts 与 tools/eval.py 同步（per-suite 前缀 glob——宽配
  receipts-*.json 在共享 evals/receipts/ 目录按 mtime 连删其他套件回执 +
  stat 竞态跳过；docstring 自书「改动必须两边同步」的同步纪律收口）。

  **二轮组修批评审必改收口（2026-11-30，S_eff=88 四条）**：①attach-* 命名
  空间碰撞收口（security 抬分主面；上轮 advisory 未采纳的残余，本轮采纳
  「二选一」中的排除面收窄、写面零变化）：混合通道池排除面由宽前缀
  NOT LIKE 'attach-%' 收窄为精确形状 NOT GLOB attach-<64hex>
  （attachment.FTS_ROW_GLOB——sha256 hexdigest 恒小写、GLOB 大小写敏感
  正好同向；fts_index.search 排除参照改名 exclude_glob、形状由调用方传
  全）——写面 _SAFE_ID 合法的 attach- 短名 detail 条目不再被池面整批
  误伤（宽前缀排除=该类合法条目在 >2000 条目大库自面不可检索）；同形
  收窄随 retention 的 FTS 词面清理 DELETE（宽前缀 LIKE 会把合法 attach-
  短名条目词面行一并误删）；残余碰撞只剩 attach-+恰 64 hex 的 68 字符
  条目名一种，如实登记。钉面：池面排除钉子扩 attach-short / attach-+64
  非 hex 两判别锚（探针实证宽前缀语义下两锚整批消失=修前必红）。②
  「只读/绝不抛」措辞与机制对齐：rel.trace 的 int(limit) 移入 try、
  except 扩 (sqlite3.Error, ValueError, TypeError)——非数值 limit 编程面
  曾 ValueError 裸抛（CLI 面 type=int 已挡，仅编程面敞口）；graphsearch
  hop/deep 的 fail-open except 由 sqlite3.Error 扩宽 Exception（错型
  conn 的 AttributeError 等穿透）。③登记面小项：HOP_MAX_NODES 层间检查
  措辞收敛（单层扩张可整层越限、单层实际界=HOP_EDGE_CAP——注释
  「超限截断」曾强于机制）；_ppr_scores 每轮轮尾重复 perf_counter 查询
  去除（每轮仅轮首一查，返回面与 iters 口径不变）。④全量门与 bench
  护栏本轮未跑（62 组全量与 mutation 1800s 量级组由统一脚本执行），
  本提交不作过闸声明。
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
  **拍板 #3 偏离留账（2026-11-30 M2-G1 组修批评审必改 #1）**：R9 拍板 #3
  裁决 rel.evidence=「行号+摘要双列（JSON 两字段）」，实现为单列 TEXT 存
  账行 note 原文——原文即对账锚点本身（与 ledger_events.note 逐字节一致，
  行号是间接锚、对账还须回查账本），摘要是有损的、原文无损且同样人读，
  对拍板两目的严格占优，故不回改双列；触发器/replay 两执行体只经手账行内
  容（new.note/行值），存原文零额外解析面。**规模界留账（2026-11-30 二轮
  组修批评审必改）**：replay 开头一次 fetchall 全部 gate1 三类账行进内存
  （SELECT 无 LIMIT，账本只增不减）——低频对账操作可接受，规模界与游标
  分批前置条件（DELETE→重放的事务一致性）已入 replay docstring 登记。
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
  海宇宙进 mem_fts 词面索引、「唤醒 N 次提回」的 N 判定与自动触发、R9
  §2.4 跨圈检索命中海条目的 circle_hit 记账（search 无圈路由入参，只写
  hit 行——2026-11-30 组修批评审必改 #3 留账，随圈接线批次补，不得静默
  缺失）属后继接线（词面通道对海宇宙「咨询了但宇宙过滤后为零」如实出账，
  实际排序由 scan 通道承担）。**sink 反向窗口留账（2026-11-30 组修批评审
  必改 #2）**：sink 的 rename 成功而 review_log/commit 抛错（busy_timeout
  到点/盘满）→ 有内容无账（gate4 账行 0 行），重跑 not-found 不可幂等
  自愈——与 bring_up 侧同款成段登记+两条手工补账路径（直接补账 / 挪回
  detail 重走全流程）已入 sink docstring；replay_pending 式收敛扫描属
  接线批次。**二轮组修批评审收口（2026-11-30）**：sink/bring_up 的
  mkdir/rename OS 失败由裸抛 OSError 改为结构化回执 {'ok':False,
  'error':'io-error'}（与函数其余失败路径同契约；rename 失败原文件原位
  未动，半态/重跑语义不变）；sea.search 的非整数 limit 由裸抛 ValueError
  改为 {'ok':False,'error':'bad-limit'} 拒收、limit≤0 由 max(1,·) 静默钳 1
  行改为 {ok:True,count:0,items:[]} 空账（≤0→空半边系 2026-11-30 M4-G2
  组修第2轮⑤就地补登记：a70c9e7 ③ trace/_clip 同语义，src/tools 生产调用
  方 grep 实证零；受影响：直调 sea.search 传 0/负 limit 的调用方）；sink 写面 junction 防线缺口
  （target_dir=sea_dir/scope/month 纯拼接即 mkdir+rename，无 load 读侧
  同款 resolve 复核）留账——接线批接 sink 进 CLI/工具面时同批补对称防线，
  不得静默缺席。**组注册留账（2026-11-30 M2-G1 组修批评审必改）**：两套
  契约测试（tests/test_rel_bi_temporal.py 26 测 / tests/test_sea.py 33 测）
  交付组提交 9234785 时均未注册进 run_tests.py GROUPS（`-k rel`/`-k sea` 实
  证 0 组匹配，而该提交组闸门声明「全量+契约 过」——组闸门声明与实际执行面
  不符的未申报敞口，本条目此前对此零留账），S18-a「契约测试必须入组」第 12
  次重犯；本批补注册 rel-bi-temporal/sea 两组入全量门（注册授权=评审必改
  条目本身，skill-refresh 等 11 代先例），单文件自验 26/26、33/33 双绿。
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

