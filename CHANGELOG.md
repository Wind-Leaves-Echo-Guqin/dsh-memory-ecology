# 变更记录

版本号唯一权威来源：`src/memory_ecology/__init__.py: __version__`。
一致性由 `python -m memory_ecology version` 校验（八处：核心 / pyproject / plugin/package.json / VERSION.md 首条 / CHANGELOG 首条 / run_tests 横幅 / gui-v3 的 package.json 与 index.html 标题；gui-v3 两处为可选位，文件存在才查）。

---

## 未发布（v3.4.3 进行中；发版时并入对应 `## vX.Y.Z` 小节）

> 本节登记工作区已落库、随下一版发布的**输出语义变化**——受影响调用方逐条对号。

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

