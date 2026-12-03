# 版本

- **v3.5.0**（2026-11-27）—— 超越 SOTA v3.5.0 重构（M0–M8 全批落库：自进化/路由/SLO、review·补丁四级·红线·L4 隔离执行器、git 联邦与开放格式、安全面、认知增量层、观测舱 v5 等）+ **发版收口未完成，发版闸保持关闭**（版本八处对齐 3.5.0 自检 ok:true；sa 契约终验双绿；末窗 live 全量凭证 2026-12-02——干净 HEAD(e7863f4) worktree 三窗 failures=1 / failures=1 / 927.453s OK：按 2026-11-27 硬前置原文「warm 族 live 中位回绿之前不得落」**中位判=红，硬前置未满足**，「回绿窗为唯一绿依据」系无授权软化已撤回（「同命令红绿跨窗翻转=窗口态非代码」仅作观察留档不改判据）；数量轴 1,703<3,000（记账时点 2026-12-02 当日；c5g/c5h 钉后同窗复测 1,705——以发版窗 collect 实值为准）按冻结降档协议如实 ❌；发版 commit 至今零落（HEAD=30289ea 仍为 M8-G3 系提交），合流点统一脚本末窗凭证仍归统一脚本——见 CHANGELOG M8-G4-4 条终局段；末窗续记（2026-12-03 编排面第 7 次实跑，用户裁决「按验收口径从头再来」）：版本八处 ok:true、sa 契约 ×2+sync --check 双绿（剥段 sha256 80c6c9f9825b2c2a）、bench 全量护栏两窗校准闸 fail-closed 红（io 比率 5.08/5.15 出 clamp [0.5,3.0] 同签名、全量对表未起跑、其余 44 测全绿）——bench 轴环境红未回窗，发版闸维持关闭；collect 实值 1,724（<3,000 降档协议 ❌ 维持））
- **v3.4.2**（2026-11-12）—— 运行时性能收口：12 热点基线→优化后复测（门③蒸馏 19252.8ms→80.3ms、门①整合 19937.9ms→340.2ms）；新交付物 `tools/bench.py`
- **v3.4.1**（2026-11-05）—— R8 GUI 性能 + 三件 P1 收口 + 候选键单源化
  - R8：18 视图改 React.lazy，入口 chunk 1009KB → 97.6KB；three 552KB 独立成块只在进 3D 视图时加载
  - 05-P1-1 急救箱假修复 / 05-P1-2 发布链 SystemExit 绕过清场 / 05-P1-3 meta 的 init 写副作用
  - 01-P1-2 候选匹配键单源化（低词密度正文不再每轮重造候选 + 垃圾 trait 不再反复晋升）
  - 版本自检扩面到 gui-v3/index.html 标题；M2c 改确定性断言
- **v3.4.0**（2026-11-05）—— 3.4.0 重构：测试可信度（R1）+ 版本大一统（R7）+ 多生态圈动态机制转正
  - R1：三条红全为断言过期，改语义回归（TestGateStatusSemantics）+ S18 假绿四路全堵 + S33 三套件入 pytest（收集 167→213）+ S34 恒真清零
  - R7：版本号大一统（含 GUI/CHANGELOG/README），run_tests 横幅动态化；version.py 扩面 + 精确比对（S47 修复）
  - root.py 中文名两档放行落库（对齐 C 仓 26cdee7）
- **v3.2.2**（2026-10-29）—— 五条治理缺陷修复（不采信报告结论，逐条独立复核后修）
  - **H1 门②③④ 结构性从不运行**（最严重）：根因在宿主调用顺序——`turn()` 内部派发
    `agent/turn-stopping` → turn 返回 → `kick().finally` 才切 idle，所以处理器运行时
    `phase.kind` 必然是 `running`，而 `runMaintenance` 非 idle 即抛；插件每轮必抛、
    catch 只 `logger.debug`，于是 `gate all`（门②③④ 唯一调用点）从未执行。
    改为直接 `enqueueMaintenance`（不抢 phase），catch 提为 `warn`。
  - **H2 损坏即隔离**：宽松解析对坏 frontmatter 返回 `({}, 全文)` → `scope` 回落
    `"global"`（最宽取值），损坏把隔离单向放宽成全局可见；门④ 又把"全文"当正文回写，
    造出两个 frontmatter 块 + 矛盾 status。新增 `store.damage_reason()`，
    损坏条目**不进目录/检索/门**，`root.item()` 拒绝读，`health` 增加 `damaged[]`。
  - **H3 `merged` 不消费候选** → `occurrences` 灌水（空跑 reconcile 也能 2→5）、
    pending 永久卡住、`hits=0` 的条目被提升进 L1。`merged` 分支补 `known.add(fp)`，
    已消费文件指纹剔出 `known`（防回退），"判重"与"判消费"共用 `candidate_lines()`。
  - **H4 冷路径无圈隔离**：核心 `--scope` 语义本来是对的，缺陷在插件把 scope 交给
    模型填。`memory_search`/`memory_load` 都用已算好的 `state.circle` 兜底；
    显式 `scope=global` 仍放行；跨圈 `load` 回"没有这条记忆"，不确认其存在。
  - **新发现：dormant 永远回不到目录**。目录只收 `active`，而 `review()` 的
    `used_recently` 分支只刷 `last_verified` 不改 `status`，且 `bring_back()`
    一直没有 CLI 入口 → 记忆被反复使用却回不到上下文、用户无恢复通道、目录单向收缩。
    H1 不修时该缺陷被掩埋，H1 一修立刻暴露。改为：被使用 → dormant 回 `active`
    （记 `review_log revive` 账）+ 新增 `bring-back` 命令；`archived` 保持终态。
  - **测试**：修正 N1 三条"把 bug 当规格"的用例（`detail` 1→0、补 `search` 冷路径、
    `dormant`→`active`）；新增插件 T8d/T13、regressions 7 条、core 2 条、mutation
    M9 对齐 + M9b/M9c。每条新用例都在旧代码上验证过会红。
  - 全量 7 组 7/7；`publish_compat` 重建发布树通过（脱敏扫描 + 守卫），`core/` 子树
    源码逐字节一致。已知未修（路线问题而非工程缺陷）：检索词面化、衰减/阈值调参、
    `core/` 与 `src/` 合并。

- **v3.2.1**（2026-10-28）—— v3.2.0 核心引擎并入主仓库 `core/`，版本号对齐
  - 本目录是 **v3.2.0 重写版核心的唯一真源**（14 个模块 / 纯 stdlib / 零宿主依赖）：
    四道门（`gates.py`）+ 账本（`ledger.py`）+ 存储与指纹（`store.py`）+
    圈与路由（`config.py`/`root.py`）+ 检索（`retrieve.py`）+ 只读记忆包（`packs.py`）+
    dsh 插件本体（`plugin/`）。
  - 从独立仓库并入主仓库 `core/` 子目录（原来只在本地 `D:\work\dsh-memory-ecology`，
    **GitHub 上一直没有**）——主仓库 `src/` 下是 v3.1 的 50 个脚本
    （`write_gate.py`/`eco_quota.py`），两套实现完全不同，只有 `__init__.py`/`similarity.py`
    同名，所以并存而非替换。
  - 版本号 3.2.0 → **3.2.1**；四处（`__init__.py`/`pyproject.toml`/`plugin/package.json`/
    `VERSION.md`）对齐。
  - 修 `test_version_report_shape`：原来硬编码 `"3.2.0"`，发版必红；改为断言
    「四处一致 + 形如 X.Y.Z」——这才是"对齐"该验的东西。

- **v3.2.0**（2026-10-27）—— 四道门真正跑起来 + 剪断 Hermes 脐带

  判据（一句话）：**在没有任何 cron、没有任何 Hermes 的机器上，四张账本都持续有新增行，
  且 dsh 会话里能看到本圈记忆；打开观测舱能一眼看出哪个门死了。**

  - **核心重写为单源**（`src/memory_ecology/`，stdlib only、零宿主依赖、运行期可切根）
  - **门② 根治 promote 恒为 0**：提升判据不再依赖"L1 里已有同源条目"（那是循环判据），
    改为「驻留 ≥14 天且被检索命中 ≥2 次」等三条任一成立
  - **门③ 根治 89 候选 0 晋升**：保留 30 天观察期，新增交叉印证旁路（≥2 个来源可提前晋升）
  - **门④ 修掉"最活跃的记忆反被归档"**：`last_verified` 由"被使用"刷新
  - **零 cron**：四门挂 `agent/created` + `agent/turn-stopping`，幂等可补账
  - **声明式圈** `circles.json`：最长前缀路由 + 圈级预算 + 隔离断言
  - **记忆插件化**：mount（只读挂载）/ integrate（走门）两种接入 + 白名单/哈希/不可执行
  - **观测舱 v0.4**：8 视图，四门实况优先；GUI 与核心同源（数字逐值一致）
  - 测试：核心 86 / GUI 35 / 插件 21 / 兼容与数据安全 22 / 并发 1 套 / 变异 24

- v3.1.0（2026-10-25）—— 回原文 + 配置 Guard + 备份加密 + 手艺分圈证据（见 `CHANGELOG.md`）
- v3.0.1（2026-10-24）—— 注入可观测性 + scope 数据地基
- v3.0.0a1（2026-10-24）—— 门② EXTRUDE 前向记账 · v3 线起步

> 版本号唯一权威来源：`src/memory_ecology/__init__.py: __version__`。
> 校验：`python -m memory_ecology version`（四处一致才 ok）。
