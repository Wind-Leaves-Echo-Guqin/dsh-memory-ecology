"""gitops —— git 时间旅行原语（蓝图 §4㉙「记忆即文件系统」git 面 +
§4㉞「git 即 Dolt」cell 级近似；M6-G1-1）。

**验收口径 ↔ 交付面**（本批组织原则，真源 docs/超越SOTA蓝图-v3.5.0-设计.md
§4㉙/§4㉞ + §5 验收矩阵行 ㉙「逐位一致；昨日口径断言；vault 受限测试」）：

  ①「门跑自动 commit（账本含 git ref）」（㉙/㉞ 机制行）→ `auto_commit`：
     快照 `memories/` 真相源树，账行落 git_log 专账、`ref` 列 = commit
     全哈希——「账本含 git ref」的字面兑现，ref↔账行映射是 time-travel
     的坐标面；
  ②「checkout 任意历史」（㉙ 目标行）→ `checkout`/`back`：detached-HEAD
     语义的时间旅行，验收「逐位一致；昨日口径断言」的可执行落点——
     worktree 逐位回到历史快照，`back()` 回分支；
  ③「vault 下 git 受限行为」（㉙ 目标行 + vault.GIT_RESTRICTED）→
     `ensure_allowed`：声明唯一消费点，allowed 白名单放行、白名单外
     （degraded 清单 diff/blame/grep/checkout <历史>）一律炸响 fail-closed；
  ④「per-detail 文件历史 = cell 级近似」（㉞ 目标行）→ `file_history`：
     单条目时间线，Dolt cell 级历史在文件树真相源上的近似。

**接线状态（如实登记）**：本模块只落**原语**。gates.maintain 收尾调用
（机制行本体）未接线——gates.py 不在 M6-G1-1 文件清单（只授权 gitops.py +
tests/test_gitops.py），且 sa 契约把 gate stdout 逐字节钉死
（tests/test_sa_contract.py golden），不顺手改；接线批在 maintain() 收尾补
`gitops.auto_commit(root, conn=…, trigger="maintain")` 一行（fail-open，与
_auto_prune 同款：git 缺席/盘面异常不挡四门）。CLI 面（`eco git …`）随后续
批。圈=分支（蓝图括注「可选」）未落；㉞ 的 push/pull remote 面与 frontmatter
字段级三路合并**原语已落库**（sync.py，M6-G2-1——本模块的 auto_commit/_git/
_log_commit/ensure_allowed 是它的复用底座），CLI 接线（`eco sync push/pull`）
未落显式留账（随接线批）；本批 checkout/back 只在分支与任意历史 ref 之间
移动。

**账面边界（如实登记）**：自动 commit 的账行落 **git_log 专账**（eco.db 内
本模块自建表：ts/action/ref/subject/note 五列），不进 ledger_events——
ACTIONS["sys"] 枚举是 ledger.py 的冻结事实源（CHECK 世代烘进既有库 DDL，
老库 INSERT 新 kind 必 IntegrityError，ledger.py 顶部注），而 ledger.py 不在
本批文件清单。裁决与 watermark 表同款：CHECK 冻结缺口用专表收口，不手扩
枚举、不写假 kind 冒充。接线批若把 "git.commit" 显式扩进 ACTIONS["sys"]
（ledger.py 注原文：「新增 kind 必须显式改这份枚举」），可在 auto_commit 里
补一行 ledger_events 镜像账；在那之前 git_log 是「账本含 git ref」的唯一
落地，time-travel 的 ref↔账行映射靠它。

**git 缺席 = 能力流关闭**（V5 旗标语义，VecUnavailable 同口味）：
`available()` 探测 shutil.which("git")，auto_commit 收 skipped="no-git"
回执、checkout/back 收 ok:False why="no-git"，不假装等价、不留半截仓库。

**子进程纪律**：`subprocess.run` 无 shell、argv 直传（ref/路径不拼串——
argv 注入面不存在）。env 注入面三道独立收口（评审二/三轮必改，探针逐面
实证）：① 定位族剥离——GIT_DIR/GIT_WORK_TREE/GIT_INDEX_FILE 等（调用方
进程恰好在别的仓里时，git 必须按 cwd 解析到**本记忆根的** .git，而不是
外层仓）；② 配置注入族剥离——GIT_CONFIG_COUNT/KEY_n/VALUE_n（编号族按
前缀整族剥）/GLOBAL/SYSTEM/PARAMETERS（quoted 形态实测可注入
core.hooksPath 让 commit 真执行任意钩子）/裸 GIT_CONFIG（git config 管道
读回注入值，身份探测可被喂假值）/GIT_TEMPLATE_DIR（借 git init 植持久
钩子）；③ 钩子面结构性收口——_git 每次追加 `-c core.hooksPath=`（命令行
config 优先级最高：env 注入、仓 config、.git/hooks 植入同族新名一律免疫
——本仓自动化快照不需要任何钩子）+ ensure_repo `git init --template=`
（空值=无模板，模板面钩子植不进，实测无 hooks 目录 commit 照常）。每次
commit 带 `-c commit.gpgsign=false`（全局 gpgsign 配置不拦自动快照）。
仓库以根内 `.git` 的**存在性**判定（不用 `git rev-parse --git-dir`
——记忆根若嵌在外层仓内，rev-parse 会解析到外层仓，add 就把记忆写进别人的
仓了；本地 `.git` 不在时 `git init` 建嵌套独立仓，语义正确）。ensure_repo
首建时本地关 `core.autocrlf`（truth-source 快照字节稳定，Windows 换行不改写
——验收「逐位一致」的前提）并只在机器未配置身份时补本地默认 user.name/
user.email（不动全局/既有配置）。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path, PurePosixPath

from . import paths

# ── 常量 ────────────────────────────────────────────────────────────────

# git_log 专账（见模块 docstring「账面边界」）。表名过 ledger.log 的
# ^[a-z_][a-z0-9_]*$ 白名单；append-only，无淘汰（ref 是时间旅行的坐标，
# 剪掉 = 且回不去，永不 prune）。
GIT_LOG_TABLE = "git_log"
_GIT_LOG_SCHEMA = ("CREATE TABLE IF NOT EXISTS git_log("
                   "ts TEXT NOT NULL, action TEXT NOT NULL, "
                   "ref TEXT NOT NULL DEFAULT '', "
                   "subject TEXT NOT NULL DEFAULT '', "
                   "note TEXT NOT NULL DEFAULT '')")

# time-travel 回程记录（.eco/gitops.json，schema 守卫与 registry/acl 同族）。
# 只承载「detach 前在哪个分支」一件事；checkout 分支名即回程，文件是 back()
# 的便利面，不是第二真相源（git HEAD 本身才是）。
STATE_SCHEMA = 1

GIT_TIMEOUT = 60   # 秒；默认预算按本地操作定（快照/checkout/diff 等），60s
                   # 足够且防挂死。**网络面例外**：sync.py 的 fetch/push/
                   # ls-remote 传自己的 SYNC_GIT_TIMEOUT 预算（慢远端 60s
                   # 曾被误判 TimeoutExpired 炸响——评审必改），本默认值
                   # 不随网络面放宽（本地面挂死照旧快速失败）

# 快照面 C2 裁决（M6-G2 收口评审必改）：memories/quarantine/ 是**拒收面本地
# 证据区**（pii.write_reject 原文、sync-pull 冲突副本）——高危凭据原文不出根，
# bundle 通道已按 C2 exclusions 拒外携（bundle._EXCLUSIONS 第 1 行），git 快照
# 通道必须同一边界：quarantine 不进 status 盘点、不进 add、不进 commit。push
# 推的是**全部可达历史**，只挡 push 命令挡不住历史里的 blob——所以收口在快照
# 面（任何 commit 都不含 quarantine），push 面由此结构性不可泄漏。副作用两处
# 如实登记：① quarantine 副本永远 untracked（本地证据、backup.restore 面仍
# 覆盖；时间旅行的 checkout 不触碰 untracked 文件，证据反而免于随快照翻转）；
# ② 收口前已入库的 tracked quarantine 条目不被追溯剥离（历史改写超出本批），
# status/add/commit 的 exclude 只保证新内容不再进来。
# ③ 手工 `git add` 进暂存区的 quarantine 项不经 add 面——pull 的
# staged-strays 预检同拒 memories/quarantine/ 暂存路径（fail-closed 拒合并、
# 不动调用方暂存区），auto_commit 的 commit pathspec 本就不提交它；
# intent 探针 VERDICT: LEAK（评审二轮必改）即此面的收口。
_SNAPSHOT_EXCLUDE = ':(exclude)memories/quarantine/'

# 子进程 env 剥离清单：定位族（调用方进程在别的仓里时，git 必须按 cwd 解析
# 到本记忆根的 .git）+ 配置注入族（评审二/三轮必改：GIT_CONFIG_* 可注入
# core.hooksPath 等行为面，实测带 #!/bin/sh 的注入钩子被 auto_commit 的
# commit 真执行——任意命令面；GIT_CONFIG_PARAMETERS quoted 形态、裸
# GIT_CONFIG 喂假身份、GIT_TEMPLATE_DIR 借 init 植持久钩子，探针逐面实证）。
# KEY_n/VALUE_n 带编号可无限扩展，固定名清单盖不住——编号族在 _git_env 里
# 按前缀整族剥；钩子面另有 _git 的 -c core.hooksPath= 结构性收口（命令行
# config 优先级最高，本清单漏登同族新名也免疫），env 剥离保的是身份探测等
# config 读面不被喂假值。
_GIT_ENV_STRIP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                  "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                  "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL",
                  "GIT_CONFIG_SYSTEM", "GIT_CONFIG_PARAMETERS",
                  "GIT_CONFIG", "GIT_TEMPLATE_DIR")


def _git_env() -> dict:
    """调用方 env 的剥离副本（_git 唯一取用处）。GIT_CONFIG_KEY_n/VALUE_n
    编号族按前缀剥（n 可任意扩展）；GIT_CONFIG_NOSYSTEM 不在注入族（它只
    收窄系统配置面，重定向不了行为），保留原语义不随族误伤。"""
    return {k: v for k, v in os.environ.items()
            if k not in _GIT_ENV_STRIP
            and not k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))}

_LOG_FMT = "%H%x1f%h%x1f%ci%x1f%s"   # ref 全哈希␟短哈希␟提交时刻␟subject

_AUTO_COMMIT_PREFIX = "eco auto commit ("   # 自动 commit subject 形态（对账识别面）
_RECONCILE_SCAN = 50   # 对账回填的回扫深度（崩溃窗短，50 条足够且廉价）


class GitRestrictedError(RuntimeError):
    """vault 根上的 git 受限操作（vault.GIT_RESTRICTED 白名单外）。

    与 VaultModeDrift 同款纪律：这是根声明与操作面的二义，必须炸响由人
    裁决（fail-closed）——vault 根「checkout <历史>」在 degraded 清单
    （Fernet 随机 IV → 密文逐字节不可解，历史快照的 diff 面失去意义），
    静默放行 = 把密文历史当明文历史用。调用方（接线/CLI 批）不吞它。"""


# ── 基础面 ──────────────────────────────────────────────────────────────

def _root(root) -> Path:
    """Root 或任意路径 → 根路径（vault._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def available() -> bool:
    """git 能力探测（V5 旗标语义的探测面）。缺席 = 能力流关闭，调用方收
    skipped/why 回执，绝不假装等价。"""
    return shutil.which("git") is not None


def _git(repo: Path, *args: str, timeout: int = GIT_TIMEOUT) -> tuple[int, str, str]:
    """跑一条 git 命令，返回 (rc, stdout, stderr)。子进程纪律见模块
    docstring：无 shell、argv 直传、env 走 _git_env 剥离副本、utf-8 解码
    （errors=replace 容忍非 UTF 字节——rc 判断不依赖消息全文）。每次调用
    统一追加 `-c core.hooksPath=`：命令行 config 优先级最高（高于 env 注入
    族/仓 config/全局），钩子面结构性收口——实测 GIT_CONFIG_PARAMETERS
    注入 + .git/hooks 预植钩子双形态下有效 hooksPath 均为空、钩子零执行；
    本仓自动化快照不需要任何钩子（同 -c commit.gpgsign=false 的收窄形）。
    timeout：默认 GIT_TIMEOUT（本地面预算）；网络面调用方（sync fetch/
    push/ls-remote）传自己的预算（见 GIT_TIMEOUT 注）。"""
    env = _git_env()
    try:
        proc = subprocess.run(["git", "-c", "core.hooksPath=", *args],
                              cwd=str(repo), env=env,
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", "%s: %s" % (type(exc).__name__, str(exc)[:120])
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _branch(rp: Path) -> str:
    """当前分支名（detached → 空串）。"""
    rc, br, _err = _git(rp, "symbolic-ref", "--short", "HEAD")
    return br.strip() if rc == 0 else ""


def ensure_repo(root) -> dict:
    """幂等建仓（记忆根=git 仓，蓝图 ㉞ 目标行本体）。根内 `.git` 在场即
    no-op（首建时才写本地 config，见模块 docstring「子进程纪律」）；git
    缺席 → ok:False why="no-git"，不建半截仓。返回 {ok, created, why?}。"""
    rp = _root(root)
    if (rp / ".git").exists():
        return {"ok": True, "created": False}
    if not available():
        return {"ok": False, "why": "no-git"}
    # --template=（空值）= 无模板：GIT_TEMPLATE_DIR 注入的钩子植不进
    # .git/hooks（评审三轮必改——init 一次注入、此后每次 commit 持久执行，
    # 探针实测 marker 落盘）。本仓自动化快照不需要任何模板文件；无模板时
    # git 不建 .git/hooks 目录，commit 照常（实测 rc=0）。
    rc, _out, err = _git(rp, "init", "--template=")
    if rc != 0:
        return {"ok": False, "why": "init:%s" % err.strip()[:120]}
    # 字节稳定：truth-source 快照不做换行改写（验收「逐位一致」的前提；
    # Windows autocrlf=true 会把 checkout 出来的 md 换行翻面）。写失败必须
    # 回执化（评审二轮必改）——此前 rc 全被忽略，config 写失败仍回
    # {ok:True, created:True}，「逐位一致」前提静默缺失且回执面不可见。
    rc, _out, err = _git(rp, "config", "core.autocrlf", "false")
    if rc != 0:
        return {"ok": False, "why": "config:%s" % err.strip()[:120]}
    # 身份探测 name/email 同权（评审三轮必改：只查 email 时，全局只配 email
    # 未配 name 的机器上回 ok:True，随后每次 auto_commit commit 必败——
    # 表现为永久 skipped="commit:…" 且永不自愈）。缺哪项补哪项，只落本地
    # 仓 config（不动全局/既有身份——已有的项绝不覆写）；写失败同样回执化
    # （无身份的仓 commit 必败，失败面要提前可见）。
    rc_name, name, _e = _git(rp, "config", "user.name")
    rc_mail, email, _e = _git(rp, "config", "user.email")
    need = []
    if rc_name != 0 or not name.strip():
        need.append(("user.name", "eco"))
    if rc_mail != 0 or not email.strip():
        need.append(("user.email", "eco@local"))
    for key, val in need:
        rc, _out, err = _git(rp, "config", key, val)
        if rc != 0:
            return {"ok": False, "why": "config:%s" % err.strip()[:120]}
    return {"ok": True, "created": True}


def ensure_allowed(root, op: str) -> dict | None:
    """vault 根的 git 操作裁决（GIT_RESTRICTED 声明的唯一消费点，验收
    「vault 受限测试」的实现面）。

    plain 根 → 返回 None（不受任何约束，零成本路径）。vault 根 → `op` 在
    声明 allowed 白名单内放行（返回声明副本供调用方回显），白名单外（含
    degraded 清单 diff/blame/grep/checkout <历史>）一律 GitRestrictedError
    炸响——fail-closed，消息带声明 reason（vault.py：声明不是策略偏好，
    技术依据可溯源）。调用方不吞：受限操作是真相源突变意图，必须可见。"""
    from . import vault   # 惰性（仓库惯例）：plain 根热路径不付 import 面
    if not vault.engaged(root):
        return None
    r = vault.restrictions()
    allowed = tuple(r.get("allowed") or ())
    if op in allowed:
        return r
    raise GitRestrictedError(
        "vault 根 git 受限：%r 不在声明 allowed 清单 %s（degraded=%s）——%s"
        % (op, allowed, tuple(r.get("degraded") or ()), r.get("reason", "")))


# ── 回程记录（.eco/gitops.json）────────────────────────────────────────

def _state_path(rp: Path) -> Path:
    return rp / ".eco" / "gitops.json"


def _read_state(rp: Path) -> dict:
    try:
        d = json.loads(paths.read_text(_state_path(rp)) or "{}")
    except (ValueError, TypeError):
        return {}   # 损坏/世代不符容忍为无记录（守卫与 registry/acl 同族）
    if not isinstance(d, dict) or d.get("schema_version") != STATE_SCHEMA:
        return {}
    return d


def _write_state(rp: Path, d: dict) -> None:
    # schema_version 在写入侧统一盖章——读侧守卫（_read_state）只认本世代
    # 形态，写入面是唯一事实源，不留无世代记录被守卫打回的窗口。
    paths.write_atomic(_state_path(rp),
                       json.dumps({"schema_version": STATE_SCHEMA, **d},
                                  ensure_ascii=False, indent=2))


def _clear_state(rp: Path) -> None:
    f = _state_path(rp)
    if f.exists():
        f.unlink()   # test_core 红线唯一放行的 gitops 删除点：删的是 .eco/
                     # 协调区状态文件，memories 活树绝不经此面触碰（活树零
                     # 变化由 tests/test_gitops.py tree_state 对账钉住）


# ── ① 门跑自动 commit（机制行「门 maintain 收尾自动 commit（账本含 git ref）」）──

def auto_commit(root, conn=None, trigger: str = "maintain",
                dry_run: bool = False) -> dict:
    """门跑收尾自动 commit + 账行落 ref。fail-open（_auto_prune 同款）：
    环境性失败（git 缺席/无变化/盘面异常/账写失败）与 vault 白名单外操作
    （GitRestrictedError）一律转译成回执字段（skipped/why/ledger_error），
    **绝不抛**——接线后它站在四门收尾，不能挡四门。

    口径：
      - 快照面 = `memories/` 真相源树（add 与 commit **双侧** pathspec
        限定 `-- memories`：只限 add 不限 commit 时，暂存区里他人手工
        stage 的 .eco/ 杂物会被夹带进快照 commit，账行 note files=N 只数
        memories、与 commit 内容就脱钩了）；.eco/ 协调区、eco.db、packs/
        不进 commit——db 快照面归 backup.py（账本进 git 会让每次门跑都带
        一份二进制 churn）；memories/quarantine/ 同样不进（_SNAPSHOT_EXCLUDE
        ——C2 裁决：拒收面证据不出根，status/add/commit 三处 exclude 同口径，
        只有 quarantine 变化时 status 盘点为空 → skipped="no-changes"）；
      - 账行 = git_log 专账一行（ts/action/ref/subject/note），ref = commit
        全哈希，subject = trigger（接线批传 "maintain"），note 带 files
        计数（commit 实物口径：add 后 staged 逐文件数，非 porcelain 盘点
        行数——未跟踪新目录在 porcelain 聚成一行，二者可差）与分支名；账
        行与 commit 同生同死（commit 失败不落账；commit 已成而 rev-parse
        HEAD 读不到 → 不落 ref='' 假账行，rec["ledger_skipped"] 如实记）；
        同生同死的失败窗（commit 已成而账行未落——崩溃/账写失败/rev-parse
        失败）由下次 auto_commit 的 _reconcile_log 回扫回填（no-changes 幂
        等跑同样先对账，backfilled 计数进回执），ref↔账行坐标面不留无人
        修复缺口；
      - conn 形态（接线批两用）：None → 自开自关自提交；传打开的连接 →
        只写行**不替调用方 commit**（接线批把它并进门跑既有事务）；
      - detached（time-travel 进行中）→ skipped="time-travel-detached"：
        历史快照的 worktree 不产生新 commit——在 detached HEAD 上 commit
        会造出游离对象，污染 ref↔账行映射；
      - dry_run=True → 只盘点 changed 计数，不 add 不 commit 不落账（对账
        回填同属落账面，一并跳过）。

    回执：{ok, committed, ref, branch, changed, files, skipped, ledger_row,
    backfilled, trigger, why?, ledger_error?, ledger_skipped?}——files=
    commit 实物逐文件计数、ledger_skipped=commit 已成而 rev-parse HEAD 读
    不到时的不落账回执（组修第3次新增，2026-12-01 补列）；trigger 令牌
    自始在 rec 而枚举漏列，一并补——「令牌即契约」，回执枚举随批更新。"""
    rec = {"ok": True, "committed": False, "ref": "", "branch": "",
           "changed": 0, "skipped": "", "ledger_row": False,
           "backfilled": 0, "trigger": trigger}
    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["skipped"] = "root-readonly"   # 只读阀：与写命令 readonly 同口径
        return rec
    if not available():
        rec["skipped"] = "no-git"          # V5 旗标语义：留痕不假装
        return rec
    try:
        ensure_allowed(root, "add")
        ensure_allowed(root, "commit")     # 声明白名单收窄时逐 op 拦
    except GitRestrictedError as exc:
        rec["skipped"] = "git-restricted"
        rec["why"] = str(exc)[:200]
        return rec
    repo = ensure_repo(rp)
    if not repo["ok"]:
        rec["skipped"] = "repo:%s" % repo.get("why", "")[:100]
        return rec
    if not (rp / "memories").is_dir():
        rec["skipped"] = "no-memories"
        return rec
    if not _branch(rp):
        rec["skipped"] = "time-travel-detached"
        return rec
    if not dry_run:
        # 对账回填先于 changed 判定：崩溃窗留下的「commit 已成而无账行」
        # 缺口恰在 worktree 干净（no-changes skip）的下一跑才补得齐，放在
        # skip 之后它就永不执行（评审二轮必改）。
        rec["backfilled"] = _reconcile_log(rp, conn, rec)
    paths.sync_writes()   # 合批写先落盘：commit 快照的是磁盘字节（屏障语义
                          # 见 paths.sync_writes 注——不 sync 会快到旧内容）
    rc, out, err = _git(rp, "status", "--porcelain", "--", "memories",
                        _SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["skipped"] = "status:%s" % err.strip()[:100]
        return rec
    rec["changed"] = len([ln for ln in out.splitlines() if ln.strip()])
    if not rec["changed"]:
        rec["skipped"] = "no-changes"
        return rec
    if dry_run:
        rec["skipped"] = "dry-run"
        return rec
    rc, _out, err = _git(rp, "add", "-A", "--", "memories", _SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["skipped"] = "add:%s" % err.strip()[:100]
        return rec
    # files 计数取 add 后 staged 的逐文件清单（diff --cached --name-only，
    # 与 commit 同 pathspec；unborn HEAD 首commit 前对空树照常工作）：
    # porcelain 盘点（rec["changed"]）把未跟踪新目录聚成一行（newdir/ 下
    # 3 新文件数 1），账行 files=N 曾宽于 commit 内容——「note files=N 与
    # commit 内容恒等」按 commit 实物口径兑现（2026-11-30 评审 MED）。
    rc, nout, err = _git(rp, "diff", "--cached", "--name-only",
                         "--", "memories", _SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["skipped"] = "files:%s" % err.strip()[:100]
        return rec
    rec["files"] = len([ln for ln in nout.splitlines() if ln.strip()])
    msg = "eco auto commit (%s) %s files=%d" % (trigger, paths.now(),
                                                rec["files"])
    rc, _out, err = _git(rp, "-c", "commit.gpgsign=false",
                         "commit", "-m", msg, "--", "memories",
                         _SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["skipped"] = "commit:%s" % err.strip()[:100]
        return rec
    rc, ref, _err = _git(rp, "rev-parse", "HEAD")
    if rc != 0 or not ref.strip():
        # commit 已成而 HEAD 坐标读不到（2026-11-30 评审 MED：rc 曾不检查
        # 即落 ref='' 假账行——git_log「含 git ref」坐标面被空坐标行污染，
        # _reconcile_log 的 WHERE ref=? 不识别不清理，垃圾行永久留存）：
        # 不落账，缺口留给下一跑 _reconcile_log 回扫回填（同生同死失败窗
        # 同款出口），回执如实记 ledger_skipped，不冒充落账。
        rec["committed"] = True
        rec["ledger_skipped"] = "rev-parse:%s" % _err.strip()[:100]
        return rec
    rec["ref"] = ref.strip()
    rec["branch"] = _branch(rp)
    rec["committed"] = True
    rec["ledger_row"] = _log_commit(rp, conn, rec)
    return rec


def _log_commit(rp: Path, conn, rec: dict) -> bool:
    """git_log 账行（模块 docstring「账面边界」：ledger_events 世代冻结，
    专表收口）。fail-open：账写失败落 rec["ledger_error"]，不回收执——
    commit 已成，回执先说 git 面；账缺口如实可见，不冒充落账。open_rw 也
    在 try 内：建库/迁移中途抛错（如 database is locked）同样不穿透
    auto_commit，「绝不抛」契约必须覆盖账面打开失败这半程。"""
    from . import ledger   # 惰性（仓库惯例）：gitops 其余读面不付 sqlite 面
    own = conn is None
    try:
        if own:
            # open_rw 在 try 内：建库/迁移中途抛错（如 database is locked）
            # 不穿透 auto_commit，「绝不抛」契约覆盖账面打开失败这半程；
            # 失败时 conn 仍是入参 None，finally 不空关。
            conn = ledger.open_rw(rp / "eco.db")
        conn.execute(_GIT_LOG_SCHEMA)   # 幂等建账（无 CHECK，世代无碍）
        ledger.log(conn, GIT_LOG_TABLE, {
            "ts": paths.now(), "action": "auto-commit", "ref": rec["ref"],
            "subject": rec.get("trigger", ""),
            "note": "files=%d branch=%s" % (rec["files"], rec["branch"]),
        })
        if own:
            conn.commit()
        return True
    except Exception as exc:   # noqa: BLE001 - fail-open（见 docstring）
        rec["ledger_error"] = "%s:%s" % (type(exc).__name__, str(exc)[:120])
        return False
    finally:
        if own and conn is not None:
            conn.close()   # open_rw 中途抛错时 conn 仍 None，不空关


def _reconcile_log(rp: Path, conn, rec: dict) -> int:
    """账行缺口对账回填（评审二轮必改）：commit 成功与账行落库之间的崩溃/
    账写失败窗（A9 形态真实存在：committed=True 而 ledger_row=False）会让
    该 commit 永久无账行，no-changes 幂等 skip 又永不补齐，ref↔账行坐标面
    出现无人修复的缺口。回扫最近 _RECONCILE_SCAN 条 memories 提交，凡
    subject 是本模块自动 commit 形态而 git_log 无此 ref 者，按 commit 时刻/
    trigger/files 解析回填（note 带 backfill 令牌可溯源；branch 不假装——
    回填时刻的分支不是提交时刻的事实）。手工 commit 不在识别面内（无账行
    是它们的常态，不冒充）。fail-open 同 _log_commit：异常落 rec[
    "ledger_error"] 返回 0，绝不穿透 auto_commit。返回回填行数。"""
    rows = [r for r in _log_rows(rp, ("-n", str(_RECONCILE_SCAN)),
                                 ("memories",))
            if r["subject"].startswith(_AUTO_COMMIT_PREFIX)]
    if not rows:
        return 0   # 无自动 commit 在场：连账面都不必开（首跑/手工仓零成本）
    from . import ledger   # 惰性（仓库惯例）：gitops 其余读面不付 sqlite 面
    own = conn is None
    try:
        if own:
            conn = ledger.open_rw(rp / "eco.db")
        conn.execute(_GIT_LOG_SCHEMA)   # 幂等建账（A9 形态下表可能还没建）
        n = 0
        for row in rows:
            if conn.execute("SELECT 1 FROM git_log WHERE ref=? LIMIT 1",
                            (row["ref"],)).fetchone():
                continue   # 已有账行：幂等不重插
            subject = row["subject"][len(_AUTO_COMMIT_PREFIX):]
            files = subject.rsplit("files=", 1)[-1]
            ledger.log(conn, GIT_LOG_TABLE, {
                "ts": row["ts"], "action": "auto-commit",
                "ref": row["ref"],
                "subject": subject.split(")", 1)[0],
                "note": "backfill files=%s" % (files if files.isdigit()
                                               else "?"),
            })
            n += 1
        if own:
            conn.commit()
        return n
    except Exception as exc:   # noqa: BLE001 - fail-open（同 _log_commit）
        rec["ledger_error"] = "%s:%s" % (type(exc).__name__, str(exc)[:120])
        return 0
    finally:
        if own and conn is not None:
            conn.close()


# ── ② 时间旅行（checkout 任意历史 / back 回分支；验收「逐位一致；昨日
#    口径断言」的实现面）─────────────────────────────────────────────────

def checkout(root, ref: str) -> dict:
    """checkout 任意历史（蓝图 ㉙ 目标行本体；验收「昨日口径断言」）。

    ref 形态两档：
      - 分支名（`refs/heads/<ref>` 可解析）→ 整身切回分支（time-travel 的
        回程面），清回程记录；
      - 其余（短哈希/全哈希/HEAD~n/标签）→ `git checkout --detach`：
        worktree 逐位变成历史快照；detach 前若在分支上，把分支记进
        `.eco/gitops.json`（return_branch，连续 travel 不覆盖首条），
        `back()` 靠它回来。

    安全面（全部先于任何工作树突变）：
      - 只读根（readonly=True）→ ok:False why="root-readonly"（突变面全拒
        ——auto_commit 只读阀同口径，time-travel 同样是真相源突变）；
      - vault 根 → ensure_allowed("checkout") 炸响（degraded 清单）；
      - worktree 在 memories pathspec 上脏 → ok:False why="worktree-dirty"
        （先 auto_commit 或自行处理，checkout 绝不裹挟未快照改动）；quarantine
        隔离副本不计入（_SNAPSHOT_EXCLUDE，与 status 快照面同口径——副本是
        本地证据不是未快照改动，2026-11-22 二轮评审必改对齐）；
      - ref 以 `-` 开头/空串 → ok:False why="bad-ref"（选项注入卫生）。

    派生面边界（显式登记，tests/test_gitops.py B14 钉住）：checkout 只动
    memories pathspec——eco.db（ledger/catalog/FTS 派生面的宿主）与 .eco/
    协调区**不随快照回滚**：FS 真相源回昨日而派生面停今天，这是「昨日口径
    断言」的显式语义（视图/账行读的是当下派生面，不是历史快照里的旧派生
    面）；派生面一致性恢复归 backup.restore / FTS rebuild 面，不在 checkout
    职责内（去向登记，勿误读为丢失）。

    回执：{ok, moved, head, detached, return_branch, why?, state_error?}。
    state_error = git 面已突变而回程记录落/清失败（OSError 回执化）——back()
    手柄丢失对调用方可见，不静默：此刻 status 报 detached 且 return_branch
    空，恢复走 checkout(分支名) 显式回程或裸 git。"""
    rec = {"ok": False, "moved": "", "head": "", "detached": False,
           "return_branch": "", "why": ""}
    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["why"] = "root-readonly"   # 只读阀：突变面全拒（与写命令同口径）
        return rec
    ref = str(ref or "").strip()
    if not ref or ref.startswith("-"):
        rec["why"] = "bad-ref"
        return rec
    ensure_allowed(root, "checkout")   # vault 根：策略面最先炸，零突变
    if not available():
        rec["why"] = "no-git"
        return rec
    if not (rp / ".git").exists():
        rec["why"] = "no-repo"
        return rec
    paths.sync_writes()   # 脏检测看真实磁盘态（合批写不裹挟判定）
    # 脏检测与 status 快照面同口径排除 quarantine（_SNAPSHOT_EXCLUDE，2026-11-22
    # 二轮评审必改）：隔离副本永远 untracked，计入脏树则带隔离证据的根永久
    # worktree-dirty 无法 time-travel，而 status 面宣称干净——两口径互斥。
    # 真未快照改动（detail 新增/改写）照旧拒绝，B5 钉子不受影响。
    rc, out, err = _git(rp, "status", "--porcelain", "--", "memories",
                        _SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["why"] = "status:%s" % err.strip()[:100]
        return rec
    if out.strip():
        rec["why"] = "worktree-dirty"
        return rec
    rc, _out, _err = _git(rp, "rev-parse", "--verify", "--quiet",
                          "refs/heads/%s" % ref)
    to_branch = rc == 0
    if to_branch:
        rc, _out, err = _git(rp, "checkout", ref)
        if rc != 0:
            rec["why"] = "git:%s" % err.strip()[:120]
            return rec
        try:
            _clear_state(rp)   # 回到分支 = travel 结束，回程记录清账
        except OSError as exc:   # git 面已成功，回执化不回收执
            rec["state_error"] = "clear:%s:%s" % (type(exc).__name__,
                                                  str(exc)[:100])
    else:
        cur = _branch(rp)   # detach 前先读分支名（detach 后就没有了）
        rc, _out, err = _git(rp, "checkout", "--detach", ref)
        if rc != 0:
            rec["why"] = "git:%s" % err.strip()[:120]
            return rec   # 失败零突变：回程记录也不许残留
        if cur:
            state = _read_state(rp)
            state.setdefault("return_branch", cur)   # 连续 travel 保首条
            try:
                _write_state(rp, state)
            except OSError as exc:   # git 面已突变、回执面崩掉：异常逃逸
                # 会留下 detached 且无回程记录的半程态无人知晓——回执化让
                # 手柄丢失可见（回执面与 git 面各说各的真，不互相冒充）。
                rec["state_error"] = "write:%s:%s" % (type(exc).__name__,
                                                      str(exc)[:100])
    rc, head, _err = _git(rp, "rev-parse", "HEAD")
    rec.update(ok=True, moved=ref, head=head.strip(), detached=not to_branch,
               return_branch=_read_state(rp).get("return_branch", ""))
    return rec


def back(root, branch: str | None = None) -> dict:
    """time-travel 回程：回 return_branch 记录（或显式 branch），清记录。
    本质是 checkout 的分支档（连带清账），vault 根同样炸响。没有记录且
    未给分支 → ok:False why="no-return-branch"（如实报，不猜）。

    回程目标已消失（分支被改名/删除，记录还在）→ 同回
    why="no-return-branch"、stale 分支名在 return_branch 字段如实可见
    （组修第4次 advisory②，第2轮已报：解析失败曾丢给 git，换回误导性的
    'git:fatal: --detach does not take a path argument'——名字看着像
    pathspec 是 git 对不可解析 arg 的兜底措辞，非本模块语义）；前置判据 =
    refs/heads/<b> 可解析（git 缺席/非仓根不预判，交给 checkout 原有
    no-git/no-repo 面，行为零漂移）。

    **显式 branch 参同受此守卫**（组修第5次登记，评审 correctness 探针与
    本批复跑一致：back(root, 'HEAD~1') = ok:False why="no-return-branch"、
    显式现存分支名照常 ok:True）——back 的语义本就是「回分支档」，非分支
    形态（HEAD~1/哈希/标签）不再经 detach 路移动，需要 commit 级移动走
    checkout(ref) 显式面；旧调用方若曾借 back() 做 detach 移动，随接线批
    对号改 checkout。

    root 身份**原样透传**给 checkout：传 `_root(root)` 的 Path 会丢掉 Root
    身份（readonly 字段丢失），只在 checkout 补的只读阀被 back 这条近路
    绕过。"""
    rp = _root(root)
    b = str(branch or "").strip() or _read_state(rp).get("return_branch", "")
    if not b:
        return {"ok": False, "moved": "", "head": "", "detached": False,
                "return_branch": "", "why": "no-return-branch"}
    if available() and (rp / ".git").exists():
        rc, _out, _err = _git(rp, "rev-parse", "--verify", "--quiet",
                              "refs/heads/%s" % b)
        if rc != 0:
            return {"ok": False, "moved": "", "head": "", "detached": False,
                    "return_branch": b, "why": "no-return-branch"}
    return checkout(root, b)


# ── ④ 读面（history / file_history = ㉞ cell 级近似）────────────────────

def _log_rows(rp: Path, rev_args: tuple[str, ...],
              pathspecs: tuple[str, ...] = ()) -> list[dict]:
    """git log 统一解析（␟ 分隔四列）。--pretty 必须排在 `--` 路径限定符
    之前——`--` 之后一切皆 pathspec，pretty 串混进去整条命令就废了。
    rc!=0（含空仓 no-commits）→ []：读面不抛，空仓与错误同为空表（错误
    详情在 stderr，调用方要区分时走 status 面）。"""
    argv = ["--no-pager", "log", *rev_args, "--pretty=format:" + _LOG_FMT]
    if pathspecs:
        argv += ["--", *pathspecs]
    rc, out, _err = _git(rp, *argv)
    if rc != 0 or not out.strip():
        return []
    rows = []
    for ln in out.splitlines():
        parts = ln.split("\x1f")
        if len(parts) == 4:
            rows.append({"ref": parts[0], "short": parts[1],
                         "ts": parts[2], "subject": parts[3]})
    return rows


def _limit_arg(limit, who: str) -> str:
    """limit 收口（2026-11-30 评审 MED——同周 a70c9e7③/sea.search 消灭
    静默变形同型残留）：isinstance(int) 显式校验——bool 亦拒（True→1 是
    类型冒充）；数字串/浮点不再走 int() 静默截断通道（组修第4次 advisory①
    实证 2.7→2、True→1，与「非整数拒收」字面不符，2026-12-01 收口）。
    ≤0 → "0"（空表语义，调用方明说要空，不再被 max(1,·) 钳成 1；负数 git
    自带语义是「不限数」——实测 `-n -5` 返回全量，必须归一到 0 才是空）；
    其余非整数（"abc"/[]）显式 ValueError 拒收——message 带面名。返回
    list[dict] 的读面（消费面直读 rows）没有 {'ok':False,...} 回执通道，
    拒收走异常面并在此显式登记——file_history 越界路径 ValueError 同族。"""
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("%s: limit 非整数 %r" % (who, limit))
    return str(max(limit, 0))


def history(root, limit: int = 20) -> list[dict]:
    """最近 commit 表（时间旅行的候选坐标面；vault 根 log 在 allowed 白名单
    内照常可用——账行/历史面不受限，受限的是 diff/blame/grep/checkout）。
    limit 边界见 _limit_arg（≤0 → 空表、非整数 ValueError，显式登记）。"""
    ensure_allowed(root, "log")
    rp = _root(root)
    if not (rp / ".git").exists() or not available():
        return []
    return _log_rows(rp, ("-n", _limit_arg(limit, "history")))


def file_history(root, rel: str, limit: int = 20) -> list[dict]:
    """per-detail 文件历史（蓝图 ㉞「per-detail 文件历史=cell 级近似」的
    兑现面）：`git log -- memories/<rel>`——Dolt 的 cell 级历史在文件树
    真相源上的近似，单条目粒度的时间线。**不带 --follow**：follow 的改名
    启发式会把没动过该文件的邻近提交误接进时间线（实测：B 提交新增 m2、
    follow 让 A 也出现在 m2 历史里）；detail 条目按 slug 原名写盘、本项目
    无改名语义，plain log 才是单条目的真实时间线。路径卫生：越界（绝对/
    盘符/.. 逃逸）ValueError 拒绝（backup manifest 越界防线的同族）。
    limit 边界见 _limit_arg（≤0 → 空表、非整数 ValueError，显式登记）。"""
    ensure_allowed(root, "log")
    p = PurePosixPath(str(rel or "").replace("\\", "/"))
    if p.is_absolute() or not p.parts or any(seg == ".." for seg in p.parts) \
            or ":" in str(rel):
        raise ValueError("file_history: 越界路径 %r" % (rel,))
    rp = _root(root)
    if not (rp / ".git").exists() or not available():
        return []
    return _log_rows(rp, ("-n", _limit_arg(limit, "file_history")),
                     ("memories/" + str(p),))


def status(root) -> dict:
    """只读快照（读面不 sync 不写盘）：repo/branch/head/detached/dirty/
    changed/return_branch。branch 空串 = detached（travel 进行中）。
    dirty/changed 与快照面同口径排除 quarantine（_SNAPSHOT_EXCLUDE——隔离
    副本永远 untracked，若计入 dirty，pull 的 pure-ff 判定会被自有证据副本
    永久压住、推拉闭环退化成逐轮叠合并壳；checkout 的脏树拒绝另有自己的
    porcelain 调用、不走本函数，但排除口径已与本函数对齐——2026-11-22 二轮
    评审必改：隔离证据在场时 status=干净而 checkout=worktree-dirty 的互斥
    曾经成立，带隔离副本的根永久无法 time-travel）。"""
    rp = _root(root)
    st = {"git_available": available(), "repo": (rp / ".git").exists(),
          "branch": "", "head": "", "detached": False, "dirty": False,
          "changed": 0, "return_branch": ""}
    if not st["repo"] or not st["git_available"]:
        return st
    st["branch"] = _branch(rp)
    st["detached"] = not st["branch"]
    rc, head, _err = _git(rp, "rev-parse", "HEAD")
    if rc == 0:
        st["head"] = head.strip()
    rc, out, _err = _git(rp, "status", "--porcelain", "--", "memories",
                         _SNAPSHOT_EXCLUDE)
    if rc == 0:
        lines = [ln for ln in out.splitlines() if ln.strip()]
        st["changed"] = len(lines)
        st["dirty"] = bool(lines)
    st["return_branch"] = _read_state(rp).get("return_branch", "")
    return st
