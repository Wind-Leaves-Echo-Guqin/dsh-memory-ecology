# eco-bundle 开放格式 spec（agent 状态开放格式 · 蓝图 ⑳/㛔「格式 spec 独立成文」）

状态：**现行**（随实现批维护；本文与代码漂移必红——互钉测试
tests/test_bundle.py::test_format_spec_tracks_code 把「代码单源常量表」钉住）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4⑳（「eco-bundle 开放格式
（manifest+content+graph+ledger 增量+sha256，secrets 置 null）」）与 §4㛔
（「agent 状态开放格式（.af 类）……与⑳共基建；格式 spec 独立成文」）；
上限表 ⑳ 判据「roundtrip+.af fixture+上一 MINOR 导入｜无损；secrets null；
向后一版导入器绿」、㛔 判据「spec+roundtrip+.af 导入｜无损；导入绿；
license 记录」。实现单源：`src/memory_ecology/bundle.py`（eco-bundle 导出/
校验/导入）与 `src/memory_ecology/importers.py`（.af 导入 + semver 版本闸）；
本文是格式的**人读契约面**，不承载第二实现。

## 0. 设计立场

- **开放格式**：无 sqlite dump、无 pickle、无密文——任何一方用明文 md +
  JSON + JSONL + GraphML 即可读出全部携出面（§2）。
- **宁可拒载不可半载**：校验任一条不过即整体失败，不存在「一部分 entry 已
  进库」的状态（bundle.validate_bundle / packs.validate_pack 同一纪律）。
- **只走门①**：bundle/.af 内容投成候选行写 `pending/<scope>/`，由治理门①
  消费成 detail——不直写 detail/L1（直写=绕门，破坏四道门治理内核）。
- **同一条不受信内容不因通道不同获得两种安全等级**：注入模式（packs.SUSPICIOUS）
  零容忍、候选行**整条拼装后**过闸、manifest.id 形状闸、远端树名词法闸同族。

## 1. 代码单源常量表（互钉面——改这里必须同步改实现与测试）

| 常量 | 现值 | 代码单源 |
|---|---|---|
| MANIFEST_SCHEMA | 2 | `bundle.MANIFEST_SCHEMA` |
| BUNDLE_KIND | `eco-bundle` | `bundle.BUNDLE_KIND` |
| ENTRY_KINDS | `detail / pending / l1 / ledger / graph` | `bundle.ENTRY_KINDS` |
| manifest.id 形状 | 2..64 位 `[A-Za-z0-9._-]`（packs.validate_pack id 契约同款） | `bundle.ID_RE` / `bundle.id_shape_error` |
| 候选行 provenance 标 | `[bundle:<id>/<rel>]` | `bundle.BUNDLE_MARK` |
| 候选正文截断 | BODY_MAX = 800 字符 | `store.BODY_MAX` |
| .af provenance 标 | `[af:<agent>/<label>]` | `importers.AF_MARK` |
| 导入分栏前缀 | `bundle-<id>` / `af-<agent>` | `bundle.IMPORT_DIR_PREFIX` / `importers.AF_DIR_PREFIX` |
| secrets 字段 | 恒 `null`（manifest.secrets；.af 每 agent secrets 非空即整体拒载） | `bundle.export_bundle` / `importers.import_af` |

## 2. 目录布局

```
<bundle>/
  manifest.json                     本 spec §3
  content/detail/<name>.md          L2 条目逐字节原文（fm 是明文 md，非私有形态）
  content/l1/MEMORY.md|USER.md      L1 蒸馏面原文
  content/pending/<scope>/<名>      未消费候选原文（.done/.rejected/archive/
                                    已消费形态不携出——内容由 detail 承载）
  content/ledger/events.jsonl       ledger_events 八列+rowid 逐行 JSON；增量
                                    口径只携 rowid > since_rowid 的账行，
                                    max_rowid = 导出时账本尖（下次增量续传
                                    水位）；零新行不回退、无该文件=零新行
  content/graph/edges.graphml       rel 表开放形快照（GraphML：节点=边端点，
                                    边五数据列 kind/ts/valid_at/invalid_at/
                                    evidence = rel 除端点外全量；手工三类边
                                    的唯一携出形态——它们无账行可 replay）
```

携出面排除（manifest.exclusions 照录）：memories/quarantine/（C2 拒收面凭据
原文不外携）、已消费候选形态、密钥（.eco/vault.key 与 keyring per-item）、
registry/acl（根本地治理面）、catalog/costs（派生视图）、rel 表 sqlite 二进制
（以 graphml 开放形承载）、eco.db（账本以 JSONL 开放形承载）。

## 3. manifest.json（schema 2）

```json
{
  "schema_version": 2,
  "kind": "eco-bundle",
  "id": "<root_id 或 unclaimed>",
  "version": "<导出方 semver X.Y.Z>",
  "provenance": "eco-bundle export (memory_ecology <ver>, root <id>)",
  "exported_at": "<ISO 时戳>",
  "counts": {"detail": N, "pending": N, "l1": N, "ledger_events": N, "graph_edges": N},
  "ledger": {"since_rowid": N, "max_rowid": N, "rows": N},
  "entries": [{"path": "content/<kind>/<rel>", "sha256": "<64 hex>", "kind": "<kind>"}],
  "exclusions": [{"surface": "...", "why": "..."}],
  "secrets": null
}
```

来源边界（validate_bundle，任一不过整体拒载）：
- `kind` 必须恰为 `eco-bundle`（其它包形一律拒载）；
- `schema_version` 必须是 int（bool 不算）且 ∈ {1, 2}——本导入器读 1/2，
  本代导出写 2（§5 演进政策）；
- `id` 过 §1 形状闸（缺失/换行/空白/超长/非法字符即拒——id 随候选行
  provenance 标与 scope 目录落库，携带换行即拆行注入独立候选）；
- `provenance` 非空（来源不可追溯的包不载）；
- `entries` 非空数组；逐 entry：path 不得绝对/含 `..` 段/越出 `content/`，
  kind ∈ ENTRY_KINDS，文件存在且 sha256 与实文件逐位对拍（哈希不符整体拒）。

导入面纪律（bundle.import_bundle / importers.import_bundle）：
- version 闸先行（§5）；detail entry → 候选行 `- [<type>] [bundle:<id>/<rel>]
  <正文>`（正文 norm_text + BODY_MAX 截断；**整条拼装后**过 packs.SUSPICIOUS，
  mark 段在闸面内）；pending entry → 原文整文件追加（非候选行被解析面忽略，
  候选行单行契约缺尾 \n 携入前补齐）；损坏/空正文/命中注入模式跳过照录
  （skipped_damaged / skipped_suspicious 如实计数）；
- `l1` / `ledger` / `graph` entry **不投**（如实计数 skipped_l1/ledger/graph）：
  L1 是门② 维护的蒸馏面（重投双计）；ledger_events 不并外链（本地链从本地
  genesis 起链，C4 链值随根——jsonl 是携出/对账面不是导入通道）；graph 边端
  点是他根条目 id（并图即挂空边），graphml 是溯源/同步面开放形；
- 导入不写 ledger_events（sys ACTIONS 枚举世代冻结）；provenance 由候选行
  标承载。

## 4. .af 导入契约（letta agent-file）

输入：单文件 JSON（官方 agent-file 序列化，顶层 `agents/blocks/tools/
mcp_servers/messages/...`）。承证：pinned fixture `data/evals/batch2/loop.af`
（sha256 与 evals/datasets/audit_batch2.md §5 互钉）+ 合成 fixture 组。

- **块载体**：agent 记忆块 = `block_ids`（引用顶层 blocks）∪ `memory_blocks`
  （内嵌），按 id 去重保序（同块身份不得双计）；两载体字段类型垃圾（非
  None 且非 list）→ 整体拒载 `{ok:false, error:"af-invalid"}`；
- **secrets 硬闸**：任一 agent 的 `secrets` 非 None 且非空容器 → 整体拒载
  `{ok:false, error:"af-carries-secrets"}`（官方导出置 null，本闸把官方自觉
  升格为导入硬闸——凭据面不进候选区）；
- **注入零容忍**：块 value 或 label 命中 packs.SUSPICIOUS → 该块跳过照录；
- **残渣如实计数**：空 value / 无 label 无 id / inline 非对象 → 跳过并计数
  （不给门① 喂解析残渣）；
- **不导入面**：tools（可执行面——「不含可执行内容」红线的导入侧）、
  mcp_servers（连接配置面）、messages 与 initial_message_sequence（会话流水）
  ——计数照录；
- **候选行形**：`- [<type>] [af:<agent>/<label>] <正文>`，正文 norm_text +
  BODY_MAX 截断，落 `pending/af-<agent>/`（每 agent 独立分栏）；
- **license 记录**：导入回执随行 `AF_LICENSE`（format/upstream/license/审计
  锚点），与 evals/datasets/audit_batch2.md §0 第 6 行逐字互钉（单侧漂移
  必红，tests/test_importers.py::TestLicenseRecord）。

## 5. schema / 版本演进政策（additive-only + semver 闸）

- **MANIFEST_SCHEMA 2 = 1 + additive 扩形**（2 相对 1 增：manifest.ledger
  水位块、entries[].kind="graph"）。同 schema 代内格式**只增不改**：
  additive-only 政策——既有字段语义冻结，只允许新增 entry kind / 新增
  manifest 块 / 新增 exclusions 行。
- **读面兼容 1/2、导出写 2**：上一代导出可读（联邦同训线新旧实例互操作）；
  旧实例（只认 1）对新导出以 schema_version 信号明确拒载（格式扩形必须带
  版本信号——同版本号新格式曾使旧校验器只报 kind 非法，互操作无信号可分辨）。
- **semver 训线闸**（importers.version_gate，对 manifest.version）：严格
  X.Y.Z 三段（带前缀/后缀不认）；训线 major.minor ∈ {当前, 上一} 放行
  （同训线任意 patch 放行——patch 不改既有格式面，additive 扩形以
  schema_version 信号承载）；更老训线不接（no-compat 边界：内部 legacy
  不接，对外只保一版）、未来训线不接（格式演进未知，不猜）。
- bump MANIFEST_SCHEMA 的条件：破坏性变更（改既有字段语义/删 entry kind）；
  版本史随 CHANGELOG 显式登记。

## 6. 互操作矩阵

| 导出方 \ 导入方 | 本代（读 1/2，闸 semver） | 上一代（只读 1） |
|---|---|---|
| 本代导出（schema 2，含 graph/ledger 扩形） | ✅ | ❌ schema_version 拒载（明确信号） |
| 上一代导出（schema 1） | ✅（additive 兼容读） | ✅ |

无损判据的承证面：tests/test_bundle.py headline 组（本仓自举 roundtrip：
collect→ingest→门①→export→再导入，内容/图面/账行三级逐字对拍）+
tests/test_importers.py T5（同训线/上一 MINOR 绿、更老/未来/非 semver 拒）。
