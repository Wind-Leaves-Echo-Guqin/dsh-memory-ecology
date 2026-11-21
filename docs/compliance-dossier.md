# 合规自证包 · compliance dossier（M5-G1-3）

蓝图挂点：`docs/超越SOTA蓝图-v3.5.0-设计.md` §4⑯ 第 3 条（合规轴自定义并自证）、
§6 M5 行（compliance_audit 全绿）、§11⑯ 证明口径（控制矩阵全绿签名报告）。

## 0 立场：为什么是自证，不是认证

上限表·⑯ 的 caveat 是全行业性的：**记忆系统「合规认证」无 holder**——我们自己
没有，对手也没有。按 2026-11-12 拍板的「定义轴 + 可跑判据 + receipts 自证」
三路打法，本 dossier 不虚标认证、不虚构外审结论，自证三件套：

1. **机器可查控制矩阵**（本文 §1，唯一事实源）：每控制行绑定
   实现模块 + 证明测试 + receipts 命令三件 + landed 落地声明——
   已声明行绑定缺一/破坏必红，预登记行记 PENDING 不算破坏；
2. **可跑判据**：`python tools/compliance_audit.py` 对矩阵逐行三绑定核验 +
   `--selftest` 变异验证（任一控制破坏必红）；
3. **签名报告**：审计产物带 HMAC 签名（口径见 §4，如实注记不虚标）。

升级路径（蓝图 ⑯）：外部审计机构复用本 dossier 复测 → 等级 C 升 B。

## 1 控制矩阵（机器可查 · 单源）

审计器只从下面这一个 JSON 块解析矩阵；改矩阵只改这里，脚本不持第二份口径
（两处写同一矩阵必然漂移——measure.py 薄壳立场同款）。结构规约：每行必含
`id/slug/title/gdpr/iso27001/landed/modules/tests/receipts`；`landed` 是
矩阵作者的**落地声明**（bool）：`true`=该控制已落地承证（绑定红=破坏必红），
`false`=预登记（绑定未落地或不绿只记 PENDING 观察项，不算破坏；三绑定全绿
也不自动 PASS——声明滞后提示请翻 landed）。翻转纪律见 §5。`receipts` 只接受
`python tools/eval.py --suite <名>`（套件名须在注册面）与
`python tools/compliance_audit.py`（自证命令，形状核验）两种形状，
其余形状 fail-closed 拒收。

```json
{
  "compliance_matrix_version": 1,
  "issued": "2026-11-18",
  "blueprint_ref": "docs/超越SOTA蓝图-v3.5.0-设计.md §4⑯ / §6 M5 行 / §11⑯",
  "controls": [
    {
      "id": "C1",
      "slug": "enc-at-rest",
      "title": "加密-at-rest（per-tenant vault 加密根 + keyring per-item 密钥）",
      "gdpr": ["Art.32(1)(a)"],
      "iso27001": ["A.8.24"],
      "landed": true,
      "modules": ["src/memory_ecology/vault.py"],
      "tests": ["tests/test_vault.py"],
      "receipts": ["python tools/compliance_audit.py"]
    },
    {
      "id": "C2",
      "slug": "pii-write-high-risk",
      "title": "PII 写入面：高危凭据拒收（私钥/长期 token/密码类 → quarantine 留账，不落正文库）",
      "gdpr": ["Art.25", "Art.5(1)(c)"],
      "iso27001": ["A.8.12"],
      "landed": true,
      "modules": ["src/memory_ecology/pii.py", "src/memory_ecology/store.py", "src/memory_ecology/gates.py"],
      "tests": ["tests/test_pii_planes.py"],
      "receipts": ["python tools/eval.py --suite pii"]
    },
    {
      "id": "C3",
      "slug": "pii-inject-mask",
      "title": "PII 注入面：掩码默认开（catalog/render/load 组装；完全关闭需显式配置留账）",
      "gdpr": ["Art.25", "Art.32(1)(a)"],
      "iso27001": ["A.8.11"],
      "landed": true,
      "modules": ["src/memory_ecology/pii.py", "src/memory_ecology/inject.py", "src/memory_ecology/retrieve.py", "src/memory_ecology/cli.py"],
      "tests": ["tests/test_pii_planes.py"],
      "receipts": ["python tools/eval.py --suite pii"]
    },
    {
      "id": "C4",
      "slug": "audit-chain",
      "title": "审计链：哈希链账（ledger 防损坏/篡改造证；不防持钥恶意者，rebase 如实注记）",
      "gdpr": ["Art.5(2)", "Art.30"],
      "iso27001": ["A.8.15", "A.8.16"],
      "landed": true,
      "modules": ["src/memory_ecology/ledger.py"],
      "tests": ["tests/test_ledger_chain.py"],
      "receipts": ["python tools/compliance_audit.py"]
    },
    {
      "id": "C5",
      "slug": "erasure-shredding",
      "title": "被遗忘权：crypto-shredding（删除请求=销毁该条密钥：密文/tombstone/hash 永留且密文数学上不可解）",
      "gdpr": ["Art.17"],
      "iso27001": ["A.8.10"],
      "landed": true,
      "modules": ["src/memory_ecology/vault.py", "src/memory_ecology/store.py"],
      "tests": ["tests/test_crypto_shred.py"],
      "receipts": ["python tools/compliance_audit.py"]
    },
    {
      "id": "C6",
      "slug": "minimization",
      "title": "数据最小化（不收不存：写入面拒收留账 + 注入面掩码默认开，两面默认收紧）",
      "gdpr": ["Art.5(1)(c)"],
      "iso27001": ["A.5.34"],
      "landed": true,
      "modules": ["src/memory_ecology/pii.py", "src/memory_ecology/inject.py", "src/memory_ecology/store.py", "src/memory_ecology/gates.py"],
      "tests": ["tests/test_pii_planes.py"],
      "receipts": ["python tools/eval.py --suite pii"]
    },
    {
      "id": "C7",
      "slug": "portability-eco-bundle",
      "title": "可携带：eco-bundle 全库导出（可携出/可再导入，不依赖本库私有形态）",
      "gdpr": ["Art.20"],
      "iso27001": ["A.5.33"],
      "landed": true,
      "modules": ["src/memory_ecology/bundle.py"],
      "tests": ["tests/test_bundle.py"],
      "receipts": ["python tools/compliance_audit.py"]
    },
    {
      "id": "C8",
      "slug": "retention-integrity",
      "title": "保留策略：永不物理删除 ∧ 全程可追溯（quarantine/archive/取代链/账本只读打开）",
      "gdpr": ["Art.5(1)(e)"],
      "iso27001": ["A.5.33", "A.8.10"],
      "landed": true,
      "modules": ["src/memory_ecology/store.py"],
      "tests": ["tests/test_core.py"],
      "receipts": ["python tools/compliance_audit.py"]
    }
  ]
}
```

## 2 控制族映射与对读注记

| 行 | GDPR | ISO 27001:2022 Annex A | 机制落点 | 证明口径 | receipts |
|---|---|---|---|---|---|
| C1 加密-at-rest | Art.32(1)(a) 处理安全 | A.8.24 密码学使用 | vault 根挂 store 写读路径之下透明 | vault roundtrip + 错误密钥拒读 + 无 extra fail-closed | 审计签名报告 |
| C2 写入面拒收 | Art.25 设计保护 / Art.5(1)(c) 最小化 | A.8.12 数据泄露防护 | deposit 与 pack integrate 挂点 | 红队凭据集拒收 + quarantine 留账 | eval --suite pii |
| C3 注入面掩码 | Art.25 / Art.32(1)(a) 假名化 | A.8.11 数据掩码 | catalog/render/load 组装挂点 | 误掩码 ≤5% + 精确率同报 + FS 真相源保真 | eval --suite pii |
| C4 审计链 | Art.5(2) 问责 / Art.30 处理记录 | A.8.15 日志 / A.8.16 监视 | ledger_chain 专账（ledger.log 逐行读回串链，M5-G3-1；ledger_events.chain 列是事件链指针，同名异义） | 链验证必红 + rebase 注记 | 审计签名报告 |
| C5 被遗忘权 | Art.17 删除权 | A.8.10 信息删除 | keyring per-item 密钥销毁 | shredding property：销钥后密文不可解 ∧ tombstone/hash 在 | 审计签名报告 |
| C6 数据最小化 | Art.5(1)(c) | A.5.34 PII 隐私保护 | = C2+C3 两面默认收紧 | 与 C2/C3 共享证明面（不另造机制） | eval --suite pii |
| C7 可携带 | Art.20 数据可携带 | A.5.33 记录保护（最近邻，见下） | eco-bundle 导出 | 导出/再导入 roundtrip | 审计签名报告 |
| C8 保留策略 | Art.5(1)(e) 存储限制 | A.5.33 / A.8.10 | store 隔离区/无 unlink/账本只读 | test_core T-Safety（无 unlink、候选不被吞、账本只读打开） | 审计签名报告 |

对读注记（如实，不硬凑）：

- **ISO 无「可携带权」直接控制**：C7 取 A.5.33（记录保护/归还）最近邻对读，
  这是映射的现实约束，不是达标声明。
- **Art.5(1)(e) 存储限制 ×「永不物理删除」红线（V3）表面冲突**：本库以 C5
  crypto-shredding 达成「可遗忘」——删除请求后密文在数学上不可解，保留的
  密文/tombstone/hash 不再含可读个人信息；C8 是**完整性轴**（无痕、可追溯），
  不是留存轴。两行合起来才是完整的存储限制答卷。
- **C6 与 C2/C3 共享证明面**：数据最小化在本架构 = 写入面拒收 + 注入面掩码
  默认开两面收紧，不另造机制；矩阵行是映射条目，允许共享证据。
- PII 双面拆 C2/C3 两行是同一轴的两个面（蓝图 ⑯ 第 1 条），拆开是为让每行
  三绑定各自可核。

## 3 审计器用法

```bash
python tools/compliance_audit.py                 # 审计当前仓库（人读汇总）
python tools/compliance_audit.py --json          # 全量签名报告（JSON）
python tools/compliance_audit.py --out 路径       # 同上并落盘
python tools/compliance_audit.py --strict        # 收口闸门档：非全绿即红
python tools/compliance_audit.py --run-receipts  # 额外实跑 eval 类 receipts 命令
python tools/compliance_audit.py --verify 报告.json   # 验一份已签报告
python tools/compliance_audit.py --selftest      # 变异验证（六景，全临时区）
```

- 行判定三值：**PASS**（landed 且三绑定全绿）／**PENDING**（预登记未落地，
  绑定红降级为观察项，证据照录）／**FAIL**（landed 行绑定红 = 已声明控制
  破坏必红）。
- 退出码：`0`=无破坏（PENDING 允许，如实报数）；`1`=任一已声明控制破坏
  （`--strict` 档非全绿也是 1）；`2`=结构错（矩阵缺失/重复/坏 schema，
  fail-closed 不猜）。普通档是最小验证口径，`--strict` 是 M5 收口把门位
  （全绿=自证达标，蓝图 §4⑯）。
- 三绑定核验口径：模块存在且可 import；测试文件子进程实跑通过（不是只查
  存在）；receipts 命令注册面核验（`--suite pii` 未注册 = PENDING，套件落地
  才翻绿；形状违约 = FAIL 不论 landed）。
- `--selftest` 六景：绿景（landed 行绑定真实模块/测试/套件 → 全绿+签名可验）、
  测试破坏必红（临时区注入一个必红的真测试文件 → landed 行 FAIL）、形状违约
  必红（bench 无注册面 fail-closed）、PENDING 不算破坏（预登记行，普通档
  exit 0 但 --strict 红）、报告篡改必炸、矩阵损坏必炸（exit 2）。
  全程临时区，不碰仓库文件。

## 4 签名口径与威胁模型（如实注记）

- 算法 HMAC-SHA256；钥在 `data/compliance-audit.key`（首跑自动生成 32 字节
  hex；`/data/` 已 gitignore，钥不入库）。`--key` 可指定外部钥。
- 签名防的是**事后篡改/替换已出报告**；不防持钥恶意者——与哈希链审计账
  （C4，rebase 如实注记）同一威胁模型口径。本库不自证「密钥管理已达 A.8.24
  认证级」，只自证「报告可被证明未改」。
- 报告带 commit sha + 脏区标记 + dossier sha256：对读外审时先核这三个，
  再验签名。

## 5 当前状态快照与 landed 翻转纪律（日期戳 · 非机器字段）

- **2026-11-18 初版**：M5 收口未至，矩阵 8 行**全部 `landed: false` 预登记**。
  实测当时共享工作树处并行 M5 工作项中途态（`tests/test_core.py` 17 失败 +
  40 错误，其中 T-Safety 组 2 errors——deposit 输出形状正被改），任何基于
  测试的「已落地」声明此刻都不成立；审计如实记 PENDING 观察项（含绑定红
  证据），普通档 exit 0，`--strict` 档如实红。
- **2026-11-18 二版（绑定按落地文件修正，M5-G1 评审必改）**：C2/C3/C6 的
  tests 绑定按实际落地文件从预登记名 `tests/test_pii.py` 改为
  `tests/test_pii_planes.py`（§5 翻转纪律"以落地文件为准改 §1 矩阵"的执行）；
  C2 modules 同步改为真实挂点 `store.py`（deposit 拒收）+ `gates.py`
  （integrate 拒收）——原绑 `cli.py`/`packs.py` 零 PII 引用（grep 实证），
  是预登记名与落地的偏差；C3 modules 补挂 `retrieve.py`/`cli.py`（目录行/
  检索行/load 正文三面掩码网关 + L1 常驻段（l1_resident/cmd_l1）并入掩码面
  ——2026-11-18 两轮评审补挂，二轮裁决 L1 按输出面语义取不排除常驻段）；
  C6 modules 随 C2/C3
  两面拼齐。`landed` 仍全表 false：翻转要等 run_tests 全量门通过，本版只修
  绑定不翻声明。
- **landed 翻转纪律**：某行对应机制落库**且承证回绿**（含 run_tests 全量门
  通过）时，才把该行 `landed` 翻 `true`——此后该行绑定红即破坏必红（exit 1）。
  翻转只改 §1 矩阵（单源），不许改审计器口径；`--strict` 全绿时点 = M5 收口
  = 自证达标（蓝图 §4⑯「全绿签名报告」）。
- **2026-11-21 三版（M5 收口：绑定按落地文件修正 + landed 全表翻转）**：
  M5 各组机制落库且承证回绿（C1 vault 48 测试 / C2·C3·C6 pii_planes 34 /
  C4 ledger_chain 15 / C5 crypto_shred 15 / C7 bundle 21 / C8 core 139，
  各绑定测试文件子进程实跑通过；run_tests 全量门由收口脚本统一跑），按 §5
  翻转纪律把 8 行 `landed` 全表翻 `true`——自此绑定红=破坏必红（exit 1）。
  同版执行「以落地文件为准改 §1 矩阵」②：C4 tests 从预登记名
  `tests/test_audit_chain.py` 改为落地文件 `tests/test_ledger_chain.py`
  （M5-G3 落库名），C5 tests 从预登记名 `tests/test_shredding.py` 改为
  `tests/test_crypto_shred.py`（M5-G2 落库名）。C7 的机制面
  `src/memory_ecology/bundle.py` + `tests/test_bundle.py` 于本批交付落库
  （蓝图 §4⑳ 机制行：复用 pack manifest 三边界；导入走门①
  provenance=import；M6 的 .af/semver 全量导入器不在本批，模块 docstring
  如实登记边界）。`--strict` 全绿即本版时点 = M5 收口。
- **绑定预登记注记**：未落地行的模块/测试/套件名按蓝图规划预登记；对应 M5
  工作项落库时若实际文件名有出入，**以落地文件为准改 §1 矩阵**（单源），
  审计器始终对账实际仓库——绑错名只会 PENDING/红，不会绿。
