# QUICKSTART · 5 分钟从 clone 到首查询

> 本页每条承诺都有**机器自验**：`python tools/quickstart_check.py`（实测
> ~20s，验收口径 ≤300s 硬上限）——它在一个全新沙盒里真实执行
> `git clone → pip install → init/deposit/reconcile/search` 并逐项钉死错误
> 码 golden 与帮助分层，红了即本页与实测不符。改 CLI 面 / 错误分类 / 帮助
> 文本后重跑它。

前置：Python ≥3.11 + git + **setuptools 在场**（裸 venv 不自带，先
`pip install setuptools`；运行时本身**只用标准库、零依赖**）。pip 默认构建
隔离可能临时联网拉取构建后端，离线机器直接用
`pip install --no-build-isolation .`——quickstart_check 的装机步就是这么跑的。

---

## 1. 安装（一步）

```bash
git clone <仓库地址> dsh-memory-ecology
cd dsh-memory-ecology
pip install .                # 开发改码用 pip install -e .
```

两个入口同源（都进 `memory_ecology.cli:main`，JSON 进 JSON 出）：

```bash
eco --version                          # console script（pyproject [project.scripts]）
python -m memory_ecology --version     # 无 console script 的环境用这个，行为逐字同款
```

数据根按优先级解析：`--root` 显式旗标 > `MEMORY_ECOLOGY_ROOT`（**进程级**
env，不要设用户级/全局）> `~/.dsh/memory-eco-root` > 布局派生。本页示例全部
显式给 `--root`，不依赖 env。

## 2. 五步走（复制粘贴即用）

```bash
ROOT=~/.dsh/quickstart-demo

eco --root $ROOT init                                        # ① 建根（幂等，重复跑无副作用）
eco --root $ROOT deposit --session s1 --text "项目端口 8791"  # ② 投一条候选
eco --root $ROOT reconcile                                   # ③ 门①：候选 → 正式条目
eco --root $ROOT search "8791"                               # ④ 首查询（应命中上条，count ≥ 1）
eco --root $ROOT catalog --limit 5                           # ⑤ 目录载荷（宿主注入面）
```

判「跑通」看回执字段：`reconcile` 的 `"new":1`、`search` 的 `"count":≥1`、
`catalog` 的 `"count":≥1`——`count:0` 的成功回执不算通（S18 同纪律：跑通与
没产出分开算）。删掉演示根就是 `rm -rf $ROOT`：记忆都在根目录里，无后台
进程、无全局状态。

日常只记四个词：**init 一次，然后 deposit → reconcile → search**。五步已
用到工具面 3 个（deposit/search/catalog），其余 12 个工具命令（注入/交接/
溯源/健康…）见下一节分层表。

## 3. 操作面分层（`eco --help` 尾部同源披露）

| 层 | 命令 | 谁用 |
|---|---|---|
| 工具面（15 个，上限表㉟「≤15」） | deposit search catalog load inject l1 charter circles circles-stats route handoff memory-trace stats health version | agent/宿主的记忆调用面 |
| 运维/治理面（17 个） | init reconcile gate materialize prune bring-back circles-write pack migrate-ledger backup restore chain-verify wal-replay skills attach models review | 宿主侧治理，不计工具面 |
| 兼容面（旧名/别名） | circle-attach circle-detach memory_trace | 行为同原命令，不另计 |

顶层 `--help` 只披露到命令名（三段，RawDescriptionHelpFormatter 渲染、不随
终端宽度回流）；**详情永远一层下探**：`eco <cmd> --help`（工具面 15 命令
逐个可达，quickstart_check 全量实测）。分层就这两层：顶层看有什么、下探看
怎么用。常驻服务面不在 CLI 里：`python -m memory_ecology.serve --stdio`
（或 `--http --port 8642`）。

## 4. 错误码表（退出码契约 × 高频 error 码）

失败输出恒为单行 `{"ok":false, …}`，绝不 print 半截。**退出码分档**
（契约，`cli.py` docstring 同源）：

| 退出码 | 档 | 含义 |
|---|---|---|
| 0 | 成功 | |
| 2 | 用法错误 | argparse 用法错 / 门号·子动作枚举外 |
| 3 | 只读降级 | 根未建 / schema 不符 / 不可写 / 圈只读 |
| 4 | 失败（显式） | io-error / not-found / internal 等（`invalid` 跨 2/4/5 多档，详见下表 ★ 行） |
| 5 | 校验拒绝 | 可预期但非法的输入（bad-json / acl-denied / 圈校验） |

高频 error 码与**下一步**（标 ★ 的行被 quickstart_check 的 golden 钉死，
实测回执逐字段对账；其余码同源在 `src/memory_ecology/cli.py` 及其调用模块）：

| error | 退出码 | 含义 → 下一步 |
|---|---|---|
| ★ `root-not-initialized`（readonly 载荷，无 error 键） | 3 | 根未建 → 先 `eco --root <根> init` |
| ★ `unknown-gate` | 2 | 门号非法 → 只认 `1\|2\|3\|4\|all`（回执回显你给的值） |
| `unknown-pack-action` | 2 | pack 子动作外 → `eco pack --help` 看枚举 |
| ★ `not-found` | 4 | 条目 id 不在目录 → id 从 `catalog`/`load` 输出的 `id` 位取 |
| `empty-text` | 4 | deposit 空正文 → 带正文重投 |
| ★ `invalid` | 5 | 输入不合法（校验失败档，如 `attach --modality bogus` 未知模态） → `detail` 是原话，修输入；缺必选/用法档的同码走 2 |
| `io-error` | 4 | 磁盘/文件层错误 → `detail` 是原始 OSError（截 300 字） |
| `internal` | 4 | 未预期异常 → 回执带 `trace` 尾段，报 issue 时附上 |
| ★ `unknown-skill-action` / `unknown-review-action` / `unknown-model-action` | 2 | 子动作枚举外：CLI 上 argparse 先拒（stderr 逐名列出子动作 choices）→ `eco <cmd> --help` 同览；同名 JSON 码只在 serve 直调路径出现（无退出码面） |
| ★ `bad-json` | 5 | JSON 解析失败 → `detail` 带行列定位，照着修 |
| ★ `acl-denied` | 5 | per-root ACL 默认拒绝 → 带 `--subject <身份>`，或修 `.eco/acl.json`（deny 优先 + 默认拒绝；detail 已写明） |
| `undeclared-circle` / `not-attachable` | 5 | 圈未在 circles.json 声明 / 声明了不可挂 → 先声明或换圈 |

★ 行的 argparse 用法错三态也钉死：未知命令（exit 2，stderr **逐名列出全部
choices**，运维/兼容命令的可发现性不丢）、缺必选参数（exit 2，stderr 指名
缺哪个旗标）与子动作枚举外（exit 2，stderr 逐名列出子动作 choices）。

## 5. 自验与下一步

```bash
python tools/quickstart_check.py          # 本页承诺的机器自验（三段，实测 ~20s）
python tools/quickstart_check.py --keep   # 排障：保留沙盒目录不清理
```

自验三段：① fresh clone → pip install → 首查询 **整段计时**（≤300s 硬上限；
安装可达性三验：装机成功 + entry_points 元数据 + 安装副本版本对账。本组改动
尚未 commit 时，装机内容先把工作树 src/pyproject/README 覆写进 clone——验的
是即将提交的面，不是旧 HEAD）；② 9 个失败场景的错误码 golden（§4 表标 ★ 的
七行 + argparse 用法错三态——子动作枚举外即 ★ 行 unknown-skill-action，去重
九场景）；③ 帮助分层快照（`--help` 三段披露 ↔ cli 单源逐字节 + COLUMNS
80/120 不回流 + 工具面 15 命令二级帮助全量可达 + §3 分层表命令集 ↔ cli 三张
面表对账 + §2「其余 N 个」页内算术对账）。

下一步：架构与四道门语义读 `docs/ARCHITECTURE.md`；零运维手册（GUI/插件/
会话生命周期挂门）读 `docs/OPS.md`；性能口径与护栏读 `tools/bench.py` 文件头。
