<div align="center">

<!-- 品牌图位：把 hero-dark.svg / hero-light.svg 放进 .github/assets/ 后，取消下面这段注释。
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/hero-light.svg">
  <img alt="dsh-memory-ecology" src=".github/assets/hero-light.svg" width="840">
</picture>
-->

<h1>记忆生态 · dsh 独立插件</h1>

[![version](https://img.shields.io/badge/version-v3.5.0--pre-2ea043?style=flat-square)](VERSION.md) [![python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/) [![core deps](https://img.shields.io/badge/%E9%9B%B6%E4%BE%9D%E8%B5%96-stdlib-success?style=flat-square)](#-30-秒上手) [![tests](https://img.shields.io/badge/tests-93%20%E7%BB%84-2ea043?style=flat-square)](#-测试) [![deletion](https://img.shields.io/badge/%E7%89%A9%E7%90%86%E5%88%A0%E9%99%A4-%E4%BB%A3%E7%A0%81%E5%B1%82%E7%A6%81%E7%94%A8-8957e5?style=flat-square)](#-四道门它到底治理什么) [![hosts](https://img.shields.io/badge/%E5%AE%BF%E4%B8%BB-dsh%20%7C%20%E4%BB%BB%E6%84%8F%20Python-8957e5?style=flat-square)](#-兼容什么)

**给 agent 的记忆做生命周期治理：四道门自动运转，生态圈和记忆包按声明装配，观测舱负责看。零 cron、零配置。核心不拉第三方依赖，永不物理删除。**

</div>

agent 的记忆通常"只进不出、写入靠自觉、超限不可见"。
这个项目不管「怎么召回」——那是检索层的事；它管**召回之前**：什么该进、进来放哪、什么时候忘、忘了能不能找回来。

v3.5.0-pre 是预发布：能用的部分是真能用，没接完的线不装存在。满血版 3.5.0 要等 3.5.1 的接线收口批落地再发，清单这里不列。

仓库：<https://github.com/Wind-Leaves-Echo-Guqin/dsh-memory-ecology>

---

## ⚡ 30 秒上手

不装也能跑：核心只用标准库，`cd src` 就能用模块方式启动。

```bash
git clone https://github.com/Wind-Leaves-Echo-Guqin/dsh-memory-ecology
cd dsh-memory-ecology/src

python -m memory_ecology --root /tmp/eco-demo init
python -m memory_ecology --root /tmp/eco-demo deposit --session s1 --text "用户偏好中文回复"
python -m memory_ecology --root /tmp/eco-demo gate all      # 顺跑四门
python -m memory_ecology --root /tmp/eco-demo search "中文"  # 词面检索
python -m memory_ecology --root /tmp/eco-demo catalog       # 注入上下文的就是它
```

跑完你会看到：候选文件在 `memories/pending/`，门①把它收成 `memories/detail/<id>.md` 一条；
`search` 的 `count` 至少是 1；`catalog` 的 `items[]` 里能看到 `line` 为「用户偏好中文回复」的那条（`budget_chars` 默认 600）。

每一步都是参数进、单行 JSON 出，退出码分档——方便宿主封装，也方便你自己接脚本。
想装成命令，回仓库根跑 `pip install .`，之后 `eco` 和 `python -m memory_ecology` 等价（离线机器用 `pip install --no-build-isolation .`，构建后端要 setuptools）。

<sub>想接 dsh 或装观测舱，见 [🚀 完整上手](#-完整上手)。</sub>

---

## English TL;DR

Memory Ecology is an agent-memory lifecycle governor for dsh. Four gates handle ingest, quota,
distillation, and review; memories live as plain files by default, move `active → dormant → archived`,
and are never unlinked. The core is stdlib-only Python with no host dependencies. The dsh plugin is a thin
shell: it assembles a catalog section into the system prompt, exposes read-only tools, and calls the
core through one subprocess (argv in, one-line JSON out). A local observatory GUI ships in the same tree.

Retrieval is lexical; recall quality is not the selling point. A vault root (opt-in, needs
`cryptography`) stores ciphertext and supports crypto-shredding: destroying a per-item key leaves the
ciphertext, tombstone, and hash in place, mathematically unreadable. `v3.5.0-pre` is a deliberately
stripped pre-release; the full 3.5.0 line follows the 3.5.1 wiring batch. MIT licensed.

---

## 🚪 四道门：它到底治理什么

周一记了条「这个项目的端口是 8791」，周四把同一件事换个说法又记了一遍。门① 按指纹和相似度认出是同一条，合并；两周后它已经被搜到两次，门② 把它提进 L1；三个月没再用，门④ 把它降成 dormant。文件一直在 `detail/` 里，`bring-back` 能拿回来。这中间没有 cron，四道门挂在会话生命周期上：

| 门 | 治理动作 | 不跑会怎样 |
|---|---|---|
| **① 写入整合** | 候选 → 指纹去重 → 同源合并 → 类型归一 → 取代链 | 候选堆成山，同一件事存十份 |
| **② 配额巩固** | L2 → L1 提升；L1 超限 → 挤出回 L2（**绝不丢**） | L1 变成"只出不进"的单向漏斗 |
| **③ 画像蒸馏** | 跨会话稳定事实 → USER 画像（观察期 + 交叉印证） | 用户画像永远停在三个月前 |
| **④ 复核降级** | 遗忘曲线：active → dormant → archived（**文件一直在**） | 陈旧记忆腐烂，或最活跃的反被归档 |

L1 是每次会话常驻的那层（`memories/MEMORY.md`），L2 是一条一个文件的详情层（`memories/detail/`）。

四道门默认纯规则跑，离线可用。能接 LLM 的只有两处：门③的措辞（不接就原文截断），门①的判圈终审（可插拔，判错也只是挪错归属，fail-open 保持原 scope）。

门①的指纹是 `sha1('cand' + NUL + scope + NUL + norm_text(正文)[:800])`。scope 是故意放进去的：同一句"端口 8791"在两个项目里应该是两条记忆，只按正文去重会把它们塌成一条，另一个项目就再也看不到自己的那条。

门②没提升的条目会给出原因（`no-criterion` / `cooldown` / `already-in-L1`…），观测舱的四门实况直接显示。门④被检索命中的条目会刷新 `last_verified`——用得多的不会反被归档。

### 两条硬纪律（机制保证）

**1. 物理删除在代码层禁用。**
只有状态迁移（active→dormant→archived）、取代标记、隔离区移动。`tests/test_core.py` 里有一条 `test_no_unlink_of_memories_anywhere` 扫源码，发现 `unlink`/`remove` 记忆文件就红；`redline.py` 还会拦住试图改这条测试、或给核心加删除调用的补丁。

**2. 一个数据根只允许一个写者。**
并发只追加靠 pid 唯一临时名 + 单次 `O_APPEND` + SQLite WAL，三者缺一即丢写。Windows 上 `O_APPEND` 不是原子的：并发写会整行覆盖，而且 `os.write` 返回满长度、查返回值发现不了。所以单写者这事没得商量。

---

## 🆚 和别的记忆方案比，差别在哪

多数方案把力气花在召回（向量、重排、RAG）。召回做好了，记忆依然会过期、会互相矛盾、超限后静默丢掉最新的。

| | 本项目 | 典型 RAG / 向量记忆 |
|---|---|---|
| 核心问题 | 记忆的生命周期（进/放/忘/找回） | 检索质量 |
| 检索方式 | 词面 + 圈过滤（**召回质量不是卖点**） | 向量 / 混合检索 |
| 写入 | 指纹判重 + 同源合并 + 取代链 | 通常直接 append |
| 超限 | 挤出回 L2，**绝不丢** | 截断或丢最旧 |
| 删除 | **代码层禁用**，只能降级 | 通常可删 |
| 依赖 | 核心纯 stdlib；密文仓要可选 `cryptography` | 向量库 / embedding 模型 |
| 体量 | 核心 58 个 `.py` | — |

> **什么场景下你不该选它**：如果你要的是"把十万篇文档塞进去做语义检索"，这里帮不上忙——检索只有词面匹配（中文 2-gram + 整串），上面也明说"召回质量不是卖点"。它是给**单个 agent** 的长期记忆做治理的；要找通用检索引擎，得另配一层。

---

## 🧱 数据面：文件、git、密文仓、隔离区

**记忆就是文件。** 一条记忆一个 `.md`，frontmatter 记状态和来源，正文是正文，放在 `memories/detail/<id>.md`。候选走 `memories/pending/`，append-only；消费过的候选改名 `.done.md` 留在原地，不删。`memories/quarantine/` 只收复制/移动进来的冲突副本和凭据原文，从不删除。`memories/_bak-archive/` 放超期备份，`eco.db` 记账。

这个布局的好处很土：`grep`、`cat`、`git diff` 都能直接用，不用先起服务，记忆正文也不锁在数据库里。

**git 是可选的。** 数据根本身可以是一个 git 仓。`gitops` 判定仓库用的是"根内有没有 `.git` 这个目录"，不用 `git rev-parse`——记忆根如果嵌在别的仓里，`rev-parse` 会解析到外层仓，一次 `add` 就把它暂存进外层仓，下一次 commit 会带上。冷启动那条路径（`bootstrap.py`）会读仓库的 `git log`，逐 commit 取 subject/body 当语料；读不到就跳过，不编内容顶数。

> 预发布的 git 接线到这里：快照、`checkout`、`back` 的原语都在；四门维护链收尾的自动快照还没接（`gitops.py` 头注自己登记了这件事）。所以现在把它当可选的时间机器，别当默认行为。

**密文仓是 opt-in。** `root.json` 的 `mode` 写 `vault` 才开，默认 `plain`。开了之后 detail 落盘是 Fernet 密文（AES-128-CBC + HMAC-SHA256），加密只走 `cryptography`——代码里叫它 cryptography extra，但当前 `pyproject.toml` 没声明这个 extra，要自己 `pip install cryptography`。没装就 fail-closed 抛 `VaultUnavailable`，不会假装自己能加密。vault 根上 `checkout`/`blame` 之类操作被白名单挡掉，也是 fail-closed。这套安全面落在 `vault.py` / `keyring.py` / `pii.py` 三个模块里。

**crypto-shredding 是真的。** 每条记忆有自己的密钥。删除请求来的时候，销毁的是那把密钥：密文还在、tombstone 还在、hash 还在，"永不物理删除"这条红线一个字没动；但密文在数学上解不开了。`tests/test_crypto_shred.py` 用 property 钉住"销钥后全根字节扫不到钥材料"。

---

## 🏗 架构总览

```
宿主层    dsh（plugin/） │ 观测舱 GUI │ 任意能 spawn Python 子进程的宿主
          插件只碰这一层：拼 argv、读 JSON、把目录段放进 system prompt
                          │  一次子进程，argv 进、单行 JSON 出
                          ▼
数据根    <root>/：pending 候选 · detail 正文 · quarantine 隔离 · .eco/catalog 物化 · eco.db 账本
                          ▲
                          │  单写入方：pid 唯一临时名 + 单次 O_APPEND + WAL
                          │
治理核心  src/memory_ecology（stdlib only，零宿主依赖）
          ├─ 四道门  ① 写入整合 → ② 配额巩固 → ③ 画像蒸馏 → ④ 复核降级
          ├─ 状态机  active → dormant → archived（文件原地不动）
          └─ 检索 / 圈 / 只读记忆包 / 密文仓
```

---

## 📦 仓库结构

| 目录 | 是什么 | 动它之前 |
|---|---|---|
| **`src/memory_ecology/`** | **核心，58 个 `.py`**：四道门、状态机、检索、圈、包、密文仓、PII、git 原语 | 唯一维护线，新功能和修复只进这里 |
| `plugin/` | dsh 插件：拼 argv、读 JSON、装配目录段 | 头注是版本位，归宪章 §7.1 管 |
| `integrations/gui-v3/` | 观测舱 v5 前端（React + Vite） | `dist/` 是构建产物，不入库 |
| `integrations/gui/` | 观测舱服务层（`eco_gui.py`，8788） | 只绑回环；写动作转发核心 |
| `tests/` | 判据面：核心 / 兼容 / 并发 / 稳定性 / 变异 / 回归 | 红线 R2 禁止改 unlink 钉子 |
| `tools/` | `bench.py` / `measure.py` / `quickstart_check.py` / demo | 运维与回测脚本 |
| `decisions/` | 治理台账，5 件 | 只追加；每件带 `owner_review` |
| `docs/` | ARCHITECTURE / OPS / 宪章 / 合规档 | 文档标题是版本位（§7.1） |
| `run_tests.py` | 93 组的总入口 | 横幅动态读版本，不写死 |

核心模块（节选，完整分层见 `docs/ARCHITECTURE.md`）：

```text
gates.py       四道门
store.py       frontmatter / L1 / L2 / 候选 / 圈配置
retrieve.py    词面检索 / 目录载荷 / 物化（唯一实现）
ledger.py      账本（门 + 注入 + 成本）
paths.py       根解析 / 原子写 / 备份 / SQLite
root.py        根自证 + 只读降级
similarity.py  相似度统一层
config.py      阈值常量（每个键都必须有消费者）
packs.py       记忆包 mount/integrate + 安全边界
measure.py     成本度量（读真实会话日志）
vault.py       密文仓（opt-in，fail-closed）
keyring.py     per-item 密钥 + crypto-shredding
pii.py         凭据拒收 + 注入掩码
version.py     版本八处自检
cli.py         唯一对外接口
```

**硬边界**：插件与核心之间只有一条通道——一次子进程、argv 进、单行 JSON 出。插件里不许出现领域规则，核心里不许出现宿主概念。插件不知道什么叫相似度，也不知道状态该怎么迁。核心那边没有 dsh 的 phase，也没有 Hermes 的 cron。

---

## 🚀 完整上手

### 1) 只用核心 CLI（任何宿主 / 无宿主）

```bash
cd src
python -m memory_ecology --root <数据根> init
python -m memory_ecology --root <数据根> deposit --session s1 --text "用户偏好中文回复"
python -m memory_ecology --root <数据根> gate all          # 顺跑四门
python -m memory_ecology --root <数据根> search "中文"      # 词面检索
python -m memory_ecology --root <数据根> catalog           # 目录载荷（注入用）
python -m memory_ecology --root <数据根> materialize       # 物化到 .eco/catalog/
python -m memory_ecology --root <数据根> health
python -m memory_ecology version                          # 版本八处对齐自检

python -m memory_ecology --root <数据根> stats | prune
python -m memory_ecology --root <数据根> circles | route --cwd <目录>
python -m memory_ecology --root <数据根> circles-write --json '<...>'
python -m memory_ecology --root <数据根> pack list|install|enable|disable|uninstall|mounted
```

单行 JSON 输出。退出码：`0` 成功 / `2` 用法错 / `3` 只读降级 / `4` 内部错误 / `5` 校验失败（pack 或圈配置非法）。只读降级仍然能读：根对不上时它拒写、留痕，不阻塞读取。

### 2) dsh 宿主

```powershell
dsh plugin --profile <profile> add link:<本仓>/plugin
```

不配也能用：默认根是 `%LOCALAPPDATA%\dsh\memory-eco`，首次自动建。要固定位置就在 `~/.dsh/profiles/<profile>/cordis.patch.yml` 里配：

```yaml
- id: eco-memory
  config:
    rootPath: <你的数据根目录>
    catalogLimit: 20
    catalogMaxChars: 600
```

数据根、核心路径、解释器可以分别用 `ECO_HOME` / `ECO_CORE` / `ECO_PYTHON` 覆盖；目录条数（`catalogLimit`）和字符预算（`catalogMaxChars`）只走 YAML 配置。

插件做的事不止注册只读工具：启动时 `init` + `materialize`，会话创建时补账，回合收尾排一条 `gate all`（有间隔门控，不会每轮真跑）。但它自己不改记忆文件——所有写都通过子进程交给核心。

### 3) 观测舱 GUI（可选，人类宿主）

**当前发布版 = `integrations/gui-v3/`，观测舱 v5，23 个注册视图。** 主屏 23 枚图标收成 19 枚 + 一个「经典版」入口（点进去是 v0.3 的旧根九视图）；被收掉的四个视图在各自父应用里有显式入口，没有死链。

```bash
cd integrations/gui-v3
npm install
npm run build          # dist 不入库，第一次必须自己构建（Node 20.19+ 或 22.12+）

cd ../gui
python eco_gui.py --eco-root <你的数据根>
# → http://127.0.0.1:8788/
```

核心视图：四门实况（哪个门死了、死了多久）/ 圈的视角 / 注入观测 / 成本面板 / 记忆包 / 圈管理 / 急救箱 / 动作日志。完整清单、每个视图读哪个根，见 `integrations/gui-v3/README.md`。

安全边界：只绑 `127.0.0.1`，端口被占就往上扫；`Host` 头精确校验（防 DNS rebinding，`localhost:8788.evil.com` 这种会被拒）；写通道查 Host / Origin / 回环地址三重；每个动作落 `action_log.jsonl`，能对账。写通道在 dsh 根这侧只放 5 个写按钮：圈配置、记忆包开、记忆包关、立即跑四门、重建目录视图。它们全部转发核心 CLI，核心写前自己备份。注册表里另有 9 个 v3.1 旧根动作（其中 cron 重跑和 cron 钉住走 Hermes CLI）；它们不在 v5 的 dsh 根界面里，别在 dsh 根上点。

观测舱自己不改记忆内容：不直接写 `detail` / `MEMORY` / `user` / `pending`。唯一会动到门的是「立即跑四门」——那是你按下去才跑的，跑门的是核心，判定也在核心。

**判据只有一条**：打开观测舱，能一眼看出哪个门死了、这次注入有没有用、记忆目录花了多少字符。

### 4) 上下文成本：目录拼在 system prompt 里，不额外发消息

dsh 的记忆目录会被拼进系统提示词，作为一段 section 存在。所以每会话追加的消息数是 **0 条**。一条都不发。

常驻的就三类：`memory_load` 的 schema、`memory_search` 的 schema、目录段。目录有字符预算（`catalogMaxChars`，默认 600），超了核心自己裁；正文和检索结果按需取。具体每个 schema 占多少字符不在这里写死，`tools/measure.py` 读真实会话日志算，观测舱的成本面板读同一本账。

物化视图不是性能优化，是正确性要求：系统提示词在会话刚创建时就装配完了，子进程现取数赶不上；目录必须先以文件形式躺在 `.eco/catalog/` 里，插件只读它。

---

## 📋 治理面：决策台账与版本纪律

改口径、撤功能、改阈值，都会在 `decisions/` 留一张卡。现在 5 件，每件带 `owner_review` 复核签名；`verdict` 可以是 `waived`，但豁免依据要写清。它回答的是"当时按什么判据定的"；最后发了什么，CHANGELOG 里有。

宪章（`docs/产品版本演进宪章-v3.5至6.x.md`）里放着流程细则：§6.4 窗口版本登记、§7.2 环境锚生命周期、§7.3 发布物提交集纪律。版本锚本身（八处 + 文档标题/插件头注）写在下面「版本与历史」，这里不重复。

---

## ⚠️ 当前边界与已知限制

写在前面，省得你试完才失望：

1. **检索是词面的**：中文按 2-gram + 整串；短查询、同义改写会漏。embedding 后端留了接口，默认关。
2. **目录排序只看命中次数与新旧**，不看语义相关性。新任务跟历史无关时，主动 `memory_search`。
3. **本次会话新增的条目，要到下次会话才进目录**——目录在会话早期就装配完了。
4. **`hit` 表会增长**：`gate all` 收尾每天至多自动归档一次，人工 `prune` 随时能跑；两次归档之间它还是会涨。
5. **门③ 的 USER 替换只按相似度判定**，"语义是否矛盾"仍靠人，没有 LLM 终审。
6. **门④ 的"使用"信号来自 `hit` 表**，只覆盖通过本插件的检索和加载。
7. **真机验证只在 Windows 上做过**：`O_APPEND` 旁路锁、`os.replace` 重试这些代码都是 Windows 上撞出来的；Linux/macOS 未实测。

观测舱是可选件，核心不依赖它；没装 Node 也能用全部治理能力，只是看不到图。

### ⚠️ 从旧版本升级时必读

**如果你从 ≤3.2.1 跳上来**：门②③④ 在旧版里因 phase 竞态从未真正执行过。修好后第一次跑 `gate all`，会按遗忘曲线把久未使用的条目从 active 降成 dormant，它们不再出现在注入目录，看起来像"少了一半记忆"。数据没丢：文件都在，`bring-back` 能恢复回目录。

| 你想做什么 | 怎么做 |
|---|---|
| 先看会降哪些 | `eco --root <R> gate 4 --dry-run` |
| 恢复回目录 | `eco --root <R> bring-back <id>` |
| 只读正文 | `eco --root <R> search <关键词>`，再 `load <id>` |

**如果你从 3.4.x 换到 pre 版**：几个没接线的模块连同送料通道一起摘掉了（`decisions/` 里的 DEC-2026-12-08-005），满血版随 3.5.1 回来；观测舱从 companion 仓转正进树，`dist` 不入库，第一次要自己 `npm run build`。

---

## 🧩 兼容什么

| 消费者 | 怎么用 | 入口 |
|---|---|---|
| **任意 Python 程序** | `eco` / `python -m memory_ecology` 子命令，单行 JSON | `src/` |
| **dsh** | cordis 插件：目录段注入 + 只读工具 + 回合收尾维护链 | `plugin/`（随树发布的唯一宿主插件） |
| **观测舱 GUI** | 本机浏览器，只绑 `127.0.0.1` | `integrations/` |
| **共享数据根** | 多个宿主把数据根指到同一个目录（CLI 用 `--root` / `MEMORY_ECOLOGY_ROOT`，插件用 `ECO_HOME` / `rootPath`） | 单写入方纪律保证同一时间只有一个调度器跑门 |
| **其他宿主** | 照 `plugin/index.js` 写薄壳：拼 argv、读 JSON、拼目录段 | 核心零改动 |

新宿主不需要改核心。这一版树里只带 dsh 插件和观测舱，其他宿主的参考实现不在这里。

---

## ✅ 测试

```bash
cd <本仓根>
python run_tests.py              # 全量，93 组
python run_tests.py --fast       # 跳过变异与并发，改代码时的快反馈

python tests/test_core.py        # 四门 / 圈 / 包 / 数据安全
python tests/test_compat.py      # 旧库兼容 + 数据安全（只读真实根）
python tests/test_concurrency.py # 8 个进程并发投递 + 4 个进程并发整合
python tests/test_mutation.py    # 变异测试：证明上面几套真能抓 bug
python tools/bench.py            # 性能基线（tempfile 沙盒；--json 机器可读）
(cd plugin && node test_plugin.mjs)
(cd integrations/gui-v3 && npm install && npm test)   # 契约 / 性能 / 延迟 / 设计
```

2026-12-08 发版当日的记录是 **93/93 组全绿**。组是组，条是条：每组真实条数以输出里的 `Ran N tests` 为准，文档里不写死——写死必过期。

`run_tests.py` 的 93 组里含 `gui-logs` / `gui-views`（契约）/ `gui-perf`（性能）三组；`npm test` 会把四套一起跑（契约 / 性能 / 延迟 / 设计），其中前两套在 93 组里也有对应组。

观测舱测试在 fresh clone 上不能直接跑：`node_modules` 不入库，先 `npm install`；`gui-perf` 的本机 e2e 还要 Edge 或 Chrome，找不到浏览器会红，不会跳过（可用 `GUI_E2E_BROWSER` 指路）。缺 python、node 或依赖时其他测试同样**显式失败**。变异测试专门把关键修复逐个改回错误实现，看断言会不会红；红了才算这套测试守得住。

---

## 🧭 已知未完成项（如实登记）

> 债清单一向"让债可见"。下面几件事有明确结论，只是还没做。

### 1. 3.5.1 的接线收口批

**结论**：满血版 3.5.0 等 3.5.1 的接线收口批落地后发。
**为什么现在不做**：预发布先把能用的部分发出来，没接线的模块连同送料通道一起摘掉，不留死信管道。
**怎么验证**：`CHANGELOG.md` 首条是剥离登记；`git tag` 的 3.5 线现在只有 `v3.5.0-pre`。

### 2. git 自动快照还没接进维护链

**结论**：`gitops` 的 `auto_commit` / `checkout` / `back` 原语在，维护链收尾还没调它。
**为什么现在不做**：接线要改 `gates.maintain` 的收尾，而这条路径的 stdout 被 sa 契约逐字节钉住，不能顺手改。
**怎么验证**：看 `gitops.py` 头注的"接线状态"；或在数据根里 `git log`，现在不会有 `eco auto commit`。

### 3. 门③ 没有 LLM 终审，门④ 的"使用"只看本插件

**结论**：门③ 的 USER 替换只按相似度，语义矛盾靠人；门④ 的 hit 只覆盖本插件的检索/加载。
**为什么现在不做**：让 LLM 自动判"谁对谁错"再删一条，违背"物理删除禁用"和"宁可重复不可丢内容"，判错不可逆。
**怎么验证**：`gate 3` 的 `blocked[]` 里能看到 `not-stable` / `similar-not-same`；`hit` 表只由本插件写。

### 4. 附件管线观测视图还没接线

**结论**：视图已经在观测舱里，读不到采集面时如实标"端点已接 · 采集未接线"，不假造数据。
**为什么现在不做**：采集链路属于后续接线批。
**怎么验证**：打开附件管线视图，未接线时角标会写明；代码在 `integrations/gui-v3/src/views/` 下。

---

## 📄 版本与历史

- 当前版本位 **3.5.0**，发布 tag 是 **`v3.5.0-pre`**。预发布不另立版本号，`-pre` 标在 tag 上。
- 唯一真源：`src/memory_ecology/__init__.py` 的 `__version__`。`python -m memory_ecology version` 校验八处：核心 / `pyproject.toml` / `plugin/package.json` / `VERSION.md` / `CHANGELOG.md` 首条 / `run_tests.py` 横幅（允许动态读）/ `integrations/gui-v3/package.json` / `index.html` 标题。gui-v3 那两处是可选位：文件不在就查六处，缺席位在 `absent_optional` 里显式列出，不静默。当前自检输出是 `ok:true`，八处全 `3.5.0`，`absent_optional` 为空（2026-12-08 实跑）。
- GUI 组件版本自 v3.4.0 起并入产品版本轴：`integrations/gui-v3/package.json` 与 `index.html` 标题跟着产品版本走，`version` 自检把两处一起校验。不要单独 bump 前端版本。
- 宪章 §7.1 在这八处之外还管文档标题和插件头注——`docs/ARCHITECTURE.md`、`docs/OPS.md`、`plugin/index.js` 头注都算版本位，发版前要一起扫。
- 版本要点：[VERSION.md](VERSION.md)；完整变更：[CHANGELOG.md](CHANGELOG.md)；架构与取舍：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)；零运维手册：[docs/OPS.md](docs/OPS.md)；治理台账：[decisions/](decisions/)；规则：[宪章](docs/产品版本演进宪章-v3.5至6.x.md)。
- 历史版本用 git 标签管理：`git checkout <tag>`，或 Releases 页下载。

## 📄 License

MIT © 2026 Wind-Leaves-Echo-Guqin（沿用上游 memory-ecology 许可）
