# 冻结协议 · 自建语料 v1（蓝图 ⑤⑧⑨⑯⑬㊼ 前置）

> 版本：`protocol/2`（版本常量单源在 `evals/freeze.py PROTOCOL_VERSION`；改本文档
> 语义必同步 bump——v2：⑧ dream-delta/⑨ dedup 两族随 v3.5.0-pre 剥离回撤，
> 族清单收缩为四族，见 CHANGELOG 剥离登记）。本文是**协议**：什么算「语料 v1
> 已冻结」、冻结后许不许动、各族各自的验收前置怎么挂。各族语料**怎么造**在
> 同目录 `recipe_spec.md`。

## 0. 为什么要有这份协议

蓝图 §0 等级总账（docs/超越SOTA蓝图-v3.5.0-设计.md:32）：B 级维度的同轴超越主张，
参照系=**冻结自建语料**或自家消融——「冻结」不是修辞，是参照系的资格线：语料不
冻结，跑分可以随语料重写而漂移，超越主张就不可复跑。（冻结后回撤的族：原语随
被裁模块一并摘除，不搬入存续模块——回撤留账在 CHANGELOG 剥离登记。）

各族语料的证明口径在蓝图 §4 各自要求了「先冻结 + recipe 公开」前置（本协议 §2
逐族挂勾）。**前置的含义**：对应维的 eval 套件在语料 v1 冻结（manifest
`status=frozen` 且 `recipe_version ≥ v1`）之前，出任何 receipts 都只能算试跑，
不得据此对上限表 ⑤⑯⑬㊼ 宣称达成——判据原文带的前置条件不满足，数字再好也是
空转。

## 1. 冻结的定义与纪律

**什么算「已冻结」**——三条同时成立：

1. 语料目录 `evals/corpora/<族名>/` 内容齐备（构造物 + `recipe.md`，构造要求见
   `recipe_spec.md`）；
2. manifest（`evals/corpora/manifest.json`，由 `evals/freeze.py` 生成）里该族
   `status=frozen`，逐文件 sha256 + 族级 `corpus_sha256` 已登记；
3. `python evals/freeze.py --check` 绿（磁盘内容与 manifest 逐文件一致）。

**冻结纪律**（变更规则，只许按这条路径动）：

- 冻结后语料文件**只读**：改内容、增删文件都不许直接做；`--check` 检出漂移即红。
- 确要变更：先 bump `recipe.md` 的 `recipe-version` 行（语义变了必须换版本，同名
  版本下内容不同 = 参照系漂移，`--check` 一律按漂移报红，不体谅原因），再改语料、
  重出 manifest，入库时旧版本 manifest 随 git 历史自然可回溯（本仓不额外存档）。
- manifest 本身**无时间戳、无随机量**：canonical JSON（sort_keys + 紧凑分隔符，
  同 `evals.dataset_sha256` 口径）序列化，两次运行逐字节一致——「冻结」的机器判据
  就是 manifest sha 不随运行变化。

## 2. 族清单（前置挂勾）

| 族名（=目录名=套件名） | 维标 | 交付里程碑 | 蓝图证明口径要点（§4 原文挂勾） |
|---|---|---|---|
| `contradictions` | ⑤ | M3 | 场景库 v1 先冻结（构造 recipe 公开，行 338）→ evals/contradictions ≥100 场景 |
| `pii_redteam_v1` | ⑯ | M5 | 红队集三指标（recall ≥0.98 + 误掩码 ≤5% + 精确率同报）语料先冻结 + recipe 公开（行 490-513）→ evals/pii |
| `skills` | ⑬ | M7 | 冻结语料 v1 + recipe 公开（行 445）→ evals/skills |
| `curriculum` | ㊼ | M7 | 盲区集 v1 先冻结（构造 recipe 公开，行 935-936）→ evals/curriculum |

（v3.5.0-pre 剥离回撤 `dream-delta`/`dedup` 两族：模块已裁、语料不搬——manifest
条目与冻结目录一并摘除，留账见 CHANGELOG 剥离登记。）

族名与套件名同串：`evals/registry.json` 里 ⑤⑯⑬㊼ 四行的 `--suite` 值就是这四个
名字（`tests/test_freeze_manifest.py` 对此互证，漂移必红）。唯一例外：`pii_redteam_v1`
的目录名带语料版本后缀，套件名是 `pii`（registry ⑯ 命令线 `--suite pii`）——例外
值由 `evals/freeze.py FAMILIES` meta 的 `suite` 键单源登记（2026-11-18 M5-G1
评审必改补登记，登记前 evals/pii 的出数按试跑口径，此后协议 §0 前置满足）。
语料升级到 v2 时改目录内 recipe-version 重出 manifest，不改目录名/套件名。

## 3. 生成与校验命令

```bash
python evals/freeze.py            # 生成/重出 manifest（幂等：两次运行 sha 一致）
python evals/freeze.py --check    # 校验磁盘内容与 manifest 一致（漂移即退出码 1）
```

族未交付（目录不存在或无 `recipe.md`）时 manifest 记 `status=pending` 并带交付
里程碑——pending 不是过错，**pending 出 receipts 宣称达成才是过错**（§0 前置）。
