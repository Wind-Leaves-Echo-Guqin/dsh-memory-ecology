"""sync —— push/pull 联邦同步（蓝图 §4㉞「git 即 Dolt：push/pull 走普通
git remote，frontmatter 字段级三路合并驱动」；M6-G2-1）。

**验收口径 ↔ 交付面**（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4㉞ 机制行 +
§5 验收矩阵行 ㉞「双克隆同步+time-travel；字段级合并断言；冲突入隔离」；
上限表 ㉞ 判据 Dolt cell-level/branch/push-pull/schema guard 的我方兑现，
测试 tests/test_federation.py）：

  ①「push/pull 走普通 git remote」（㉞ 目标行）→ `push`/`pull`：远端是
     任意 git 可达仓（裸仓/路径/URL 均由 git 自己接管）。push 先
     auto_commit 快照本地真相再推（不推陈旧 HEAD——工作树有未快照改动
     而快照失败时拒推）；pull 走 fetch + 本模块合并驱动，**全程不调
     `git merge`**——文本级 merge 的冲突面由字段级驱动接管，git 只承担
     对象存储与传输；
  ②「字段级三路合并（时间戳取新）」（机制行）→ `merge_detail`：base
     （merge-base 树）/ours（工作树真相）/theirs（远端树）三版逐
     frontmatter 键三路裁决——单侧改动直取改动侧；双侧改动看时戳
     （`updated` → `created` 回退，paths.parse_ts），新者胜；正文同款
     三路整体裁决（不逐行 diff——蓝图只钉 frontmatter 字段级）；
  ③「冲突入 quarantine」（机制行）→ 双侧同改一字段且时戳判不清（缺
     时戳/相等）→ 本地保留 ours，远端版本复制进 memories/quarantine/
     （副本 + quarantine_reason/quarantined_at，gates.quarantine_copy 同
     款形态）。**判得清的冲突不进隔离**——时戳裁决留 resolved 回执；
     隔离区语义与门面一致：只收「判不清谁新」的远端证据副本。副本名 =
     `<stem>.<rel+远端字节 sha8>.md` 覆盖式：同 rel+同 theirs 字节的重
     冲突轮覆盖同一副本（不随轮次无界增长），异内容才是新证据；哈希入
     名同时消除同进程同毫秒同串的静默覆盖。副本是**本地证据**（C2 裁决，
     见「C2 边界」）：不进任何 commit、不随 push/pull 流动；
  ④「双克隆同步」（§5 行）→ origin 裸仓 + 两克隆互推互拉的闭环验收：
     异字段双改 → 字段级合并取并集 + 推拉全链三头收敛；同字段双改判
     不清 → pull 方保留己见 + 远端版本入隔离，裁决随合并快照传播——
     对端在 merge-base 之上无新提交时一跳采纳（theirs-take），双侧都有
     新提交时各留己见 + 互留隔离副本（判不清不冒充收敛，人裁决后手改/
     补时戳再同步）。time-travel 面归 tests/test_gitops.py（M6-G1）。

**接线状态（如实登记）**：本批落**原语**（push/pull/merge_detail 三个
Python 面）；tests/test_federation.py 注册进 run_tests.py 全量门
（federation 组，S18-a 教训：契约测试必须入组）。CLI 面
（`eco sync push/pull`）未落显式留账（随接线批）。

**合并驱动边界（如实登记）**：
  - 时戳取新是**版本级**不是字段级——frontmatter 无逐字段时戳，整个
    文件的冲突字段集由同一对新旧时戳一次性裁决；`updated` 本仓生产写面
    暂无维护者（预留给人手编辑/外部联邦面），缺省流程下同字段双改的
    两侧 `created` 同源相等 → 判不清 → 入隔离（fail-safe 默认：不冒充
    收敛，等价于冲突提交给门面 quarantine 通道）；
  - 修复走拉平语义：远端整改的文件按快路径逐字节取远端（theirs-take
    不重排版），字段级合成才走 dump 重排——合成结果与本地逐字节同形时
    降级零落盘（零 churn）；
  - 损坏面（store.damage_reason 在场）：坏 frontmatter 的解析结果不可信
    （损坏条目可能「全文当正文」），**合成路径**不消费——三版互异且有
    损坏 → conflict("(damaged)") 调用方入隔离（H2「损坏必须隔离，不当
    成正常」的同步面口径）。损坏闸在两条等值快路径**之后**：本地未动
    （ours==base）逐字节取远端（远端修复面——损坏文件经此自动收敛），
    远端未动（theirs==base）零落盘（本地损坏保留，可见性归
    scan_damaged 扫描面，不每轮投隔离副本）；远端删除（theirs 无文本）
    本地保留、不写只有 reason 没正文的空副本。字节导入面（theirs-new/
    theirs-take）不消费解析结果——远端字节原样携入（含损坏
    字节，如实呈现远端真相），H2 可见性由扫描面承担；
  - 全有全无：文件内任一字段判不清 → 整文件 conflict（text=None 调用方
    保留 ours），不写半合成的混杂文件冒充合并成功。

**红线 1（零物理删除）**：本模块对 memories 树零 unlink——远端删除一律
**本地保留** + 回执 kept_deleted 留痕（分歧可见，不静默追赶远端删除）；
删改冲突（远端删/本地改）同口径保留本地并回执。保留分歧 disable
pure-ff（见 pull 注）：保留文件按工作树实况显式入合并 commit——分支
tip 必须对应 worktree 实况，不许静默指向内容不一致的远端 tip。

**C2 边界（quarantine 不出根，与 bundle 通道同一条线）**：memories 的
detail/pending/user_candidates/MEMORY.md/USER.md 进同步面；**quarantine/
不进**——隔离区是拒收面本地证据区（pii.write_reject 高危凭据原文、
pull 冲突副本），bundle 通道按 C2 exclusions 拒外携（bundle._EXCLUSIONS
第 1 行），push 通道必须同一边界：同一条被拒收内容不走两条安全等级。
裁决的机制落点是**快照面**（gitops._SNAPSHOT_EXCLUDE：status/add/commit
三处 exclude——push 推全部可达历史，只挡 push 命令挡不住历史里的 blob，
任何 commit 都不含 quarantine 才结构性不可泄漏）：pull 的冲突副本写盘
留证但永远 untracked，对端 pull 看不到本端的隔离副本（证据各根自留）；
远端树携带的 quarantine 内容不导入不合并（跳过，不加账）；手工 stage
的 quarantine 暂存项由 staged-strays 预检提前拒（write-tree 写整棵暂存
树，预检漏掉就会随合并 commit 出根）。冲突裁决本身（时戳裁决、字段级
合并结论）仍随快照传播——隔离的是拒收原文，不是裁决结论。
eco.db/.eco/packs 不进同步（派生面与协调区，gitops 快照面同口径，派生
面一致性归 backup.restore/重建面）。

**合并拓扑**：pull 的合并快照是**双亲 merge commit**（plumbing：
add→write-tree→commit-tree→update-ref，parents=[HEAD, 远端]）——单亲
不够：本地历史不含远端提交时 push 永远 non-fast-forward，时戳裁决
「ours 胜」内容零落盘的轮次尤其如此（拓扑不合流，推拉闭环闭不上）。
本地无新提交（HEAD==merge-base）且零冲突零跳过零分歧零脏树 → 退化纯
fast-forward（分支直移远端 tip，不叠空合并壳——否则两克隆永远各挂一层
壳，三头不相等）。commit subject 沿用 "eco auto commit (sync-pull) …"
形态：gitops reconcile 靠面前缀识别自动 commit，账行缺口回填把 pull
合并 commit 同样接住（ref↔账行坐标面不留缺口；账行走 gitops._log_commit
落 git_log 专账，不直写 ledger_events——ACTIONS 枚举世代冻结，gitops
docstring「账面边界」同款）。bootstrap（无本地史的空仓 pull）单亲挂
远端，全量导入。

**vault 根**：push/pull/fetch 不在 vault.GIT_RESTRICTED 声明 allowed
清单（vault.py:105 只放行 add/commit/status/log）——vault 根 push/pull
一律 GitRestrictedError 炸响（ensure_allowed 唯一裁决点，与 checkout 同
纪律；声明是真源，扩清单是声明批的事）。

**子进程纪律**：复用 gitops._git（无 shell、argv 直传、env 注入族剥离、
钩子面 -c core.hooksPath= 结构性收口）——push/pull 继承其全部收口，本
模块只补 remote 面特有防线：① remote 名走 ^[A-Za-z0-9][A-Za-z0-9._-]*$
白名单（`-` 开头的"名字"会被 git 当 flag 吃——选项注入面）；② URL 拒
`ext::` 传输与 `-` 前缀形态（ext:: 是 git 文档明载的任意命令执行通道，
`git remote add origin 'ext::sh -c …'` 即 RCE；**存量 remote 同过闸**
——_ensure_remote 对已存在 remote 的 get-url 现值复检同一卫生单源
_bad_remote_url，只堵自建不查存量曾是不对称面）；③ 网络面独立超时
（fetch/push/ls-remote 走 SYNC_GIT_TIMEOUT=300s——慢远端 60s 本地预算
曾误判 TimeoutExpired，本地面仍走 gitops.GIT_TIMEOUT=60s 快速失败）；
④ 失败 why 经 _git_err 附锁冲突恢复指引（.git/index.lock 残留形态，
指引人清不代删——并发写面的锁是真锁）。克隆来源的仓不进
ensure_repo 首建 config 路径，「逐位一致」前提（core.autocrlf=false）在
push/pull 前置补挂（幂等，只写本地仓 config）。

**远端树名词法闸（出库级）**：git ls-tree 的条目名是**远端不受信输入**
，拼进写盘路径前必须过 _safe_rel（bundle.validate_bundle 三边界 /
vfs.resolve 段级拒绝同款：拒 `..` 段/`.` 段/反斜杠段/盘符与 ADS 冒号/
绝对与 `~` 形态/NUL/尾点尾空格段/win32 保留设备名——git 对象层允许
`..`、`..\\x`、`m1.md.` 这类非法或归一化危险名进树（mktree 实证可造）
，尾点条目在 Windows 上读写同一已存在文件，不做闸 pull 会写出根外或
静默改写既有条目）。越界条目跳过并如实进回执 errors（宁可丢条目不可
写出根，bundle「宁可拒载不可半载」的同步面口径），其余条目照常合并；
逐文件跳过（errors 在场）disable pure-ff——分歧按工作树实况显式入
commit，工作树读失败（strict 读 OSError）同样留账跳过不吞成空串。
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

from . import gitops, packs, paths, store

# ── 常量 ────────────────────────────────────────────────────────────────

# 时戳取新的键链：updated（人手编辑/外部联邦面预留，本仓生产写面暂无
# 维护者）→ created（一切生产写面必落，gates.py 写面保证）。两侧取不到
# 一对可解析且不同的时戳 → 判不清。
_TS_KEYS = ("updated", "created")

# remote 名白名单（子进程纪律①：选项注入面收口）。
_REMOTE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")

# 网络面超时预算（评审必改）：fetch/push/ls-remote 走远端，慢网络 60s 的
# 本地操作预算（gitops.GIT_TIMEOUT）曾把慢远端误判成 TimeoutExpired 炸响
# ——sync 面独立 300s（GIT_TIMEOUT 注同文）。本地面调用（diff/rev-parse/
# add/commit-tree…）仍走默认 60s 快速失败。
SYNC_GIT_TIMEOUT = 300

# 时戳裁决回执行的合并上限（冲突字段集过大时截断回执明细，计数不受限）。
_RESOLVED_CAP = 50

# 隔离副本命名的证据键长（rel + 远端字节 sha256 前 8 位）。
_COPY_KEY_LEN = 8

# win32 保留设备名基名（大小写无关；带扩展名同拒——归一化行为未逐一
# 实测，闸按词法清单从严）。
_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL",
                 *("COM%d" % i for i in range(1, 10)),
                 *("LPT%d" % i for i in range(1, 10))}

# merge_detail outcome → pull 回执 files 桶。ours-new/ours-keep/clean 同为
# 「本地动远端未动或无净变化」族，并入 clean——回执只报落盘面差异。
# ours-deleted（本地删除保留，三路语义）与 theirs-deleted（远端删除保留，
# 红线 1）同入 kept_deleted——「删除保留」族留账（分歧 disable pure-ff）。
_OUTCOME_FILE_KEY = {"clean": "clean", "ours-new": "clean",
                     "ours-keep": "clean", "theirs-new": "added",
                     "theirs-take": "taken", "merged": "merged",
                     "ours-deleted": "kept_deleted",
                     "theirs-deleted": "kept_deleted"}


def _root(root) -> Path:
    """Root 或任意路径 → 根路径（gitops._root 同款口径）。"""
    return Path(getattr(root, "path", root))


# ── 远端树名词法闸（远端输入不受信，见模块 docstring）──────────────────

def _safe_segment(seg: str) -> bool:
    """单段词法闸。拒：空/`.`/`..` 段、冒号（盘锚与 ADS 流名）、NUL、
    尾点/尾空格段（win32 归一化把 `m1.md.` 收敛到已存在文件 m1.md——
    词法面直接拒、不做平台归一化对拍）、保留设备名基名。"""
    if seg in ("", ".", "..") or ":" in seg or "\x00" in seg:
        return False
    if seg != seg.rstrip(" ."):     # 尾点/尾空格段（win32 归一化收敛面）
        return False
    return seg.split(".")[0].upper() not in _WIN_RESERVED


def _safe_rel(rel: str) -> bool:
    """远端树条目名 → 写盘 rel 的词法闸。反斜杠（posix 树名不该有它，
    win32 上它是分隔符——不归一直接拒）、绝对/盘符/`~` 形态
    （packs._is_absolute_like 单源）、段级清单（_safe_segment）。"""
    s = str(rel or "")
    if not s or "\\" in s or packs._is_absolute_like(s):
        return False
    return all(_safe_segment(p) for p in s.split("/"))


# ── 合并驱动（纯函数——合成面不碰盘，验收「字段级合并断言」的实现面）────

def _tri(base_v, ours_v, theirs_v) -> tuple[object, str]:
    """单键三路裁决 → (值, 归属)。None = 键缺席（parse_frontmatter 不产
    None 值，None 只来自 .get 缺席——frontmatter 缺键与空串区分）：
    双侧一致（含双双删除）直取；单侧改动取改动侧；双侧异改 = 冲突。"""
    if ours_v == theirs_v:
        return ours_v, "agree"
    if base_v == ours_v:
        return theirs_v, "theirs"
    if base_v == theirs_v:
        return ours_v, "ours"
    return None, "conflict"


def _version_ts(fm: dict):
    """版本时戳：updated → created 回退，paths.parse_ts 宽松解析；取不到
    → None（调用方判不清处理）。"""
    for key in _TS_KEYS:
        d = paths.parse_ts(str(fm.get(key) or ""))
        if d is not None:
            return d
    return None


def merge_detail(base_text: str | None, ours_text: str | None,
                 theirs_text: str | None) -> dict:
    """单条目三路合并（机制行「frontmatter 解析器+字段级三路合并（时间戳
    取新）」的兑现面；纯函数，不碰盘）。

    入参三版字节（None = 该侧树上无此文件）；返回 {outcome, text,
    conflicts, resolved, ts_rule}：
      - outcome：clean（双侧逐字节同）/ theirs-new（本地无，导入）/
        ours-new（远端无，不动）/ ours-deleted（本地缺失=删除是 ours 且
        远端未动——三路语义保留删除，不按远端恢复）/ theirs-deleted（远
        端删除，红线 1 本地保留不追删——含本地损坏形态，不投空副本）/
        theirs-take（本地未动，逐字节取远端——修复走拉
        平不重排版，损坏文件经此自动收敛）/ ours-keep（远端未动或合成
        结果与本地逐字节同形，零 churn）/ merged（字段级合成）/ conflict
        （判不清谁新，text=None 调用方保留 ours；含 modify/delete 形态
        ——本地已删/远端已改，conflicts=["(delete/modify)"]）；
      - text：写盘目标（None = 不写）；theirs-take 携带远端**原始字节**；
      - conflicts：判不清的字段集（"(body)" 标正文冲突、"(damaged)" 标
        损坏——损坏闸只在合成路径生效，等值快路径与字节导入面先行）；
      - resolved：{字段: 胜侧}（时戳裁决留痕，仅合成路径携带）；
      - ts_rule：本次是否动用了时戳取新。"""
    if ours_text == theirs_text:
        return {"outcome": "clean", "text": None, "conflicts": [],
                "resolved": {}, "ts_rule": False}
    if base_text is None:
        if ours_text is None:      # 本地无 + 基线无：远端新建 → 导入
            return {"outcome": "theirs-new", "text": theirs_text,
                    "conflicts": [], "resolved": {}, "ts_rule": False}
        if theirs_text is None:    # 远端无 + 基线无：本地新建 → 不动
            return {"outcome": "ours-new", "text": None,
                    "conflicts": [], "resolved": {}, "ts_rule": False}
        base_fm, base_body = {}, None   # 双侧独立建同 id：基线视作空
    else:
        if ours_text is None:      # 本地缺失：base 在场 → 删除是 ours（未
                                   # 快照的本地改动作为 ours 参与三路合并
                                   # ——删除也是 ours，pull docstring 承诺
                                   # 面；曾一律按远端恢复 = 未提交删除被
                                   # 静默还原且回执伪装 restored，评审必改）
            if theirs_text == base_text:
                # 远端未动 → 经典三路（base 在场/ours 删/theirs 未动）删除
                # 胜：保留删除，零落盘零回填（提交/未提交删除同态——ours=
                # 工作树真相）
                return {"outcome": "ours-deleted", "text": None,
                        "conflicts": [], "resolved": {}, "ts_rule": False}
            # 远端已改 + 本地已删 → modify/delete 判不清 → conflict（ours=
            # 删除保留，theirs 版本由调用方复制进 quarantine 留证）
            return {"outcome": "conflict", "text": None,
                    "conflicts": ["(delete/modify)"], "resolved": {},
                    "ts_rule": False}
        if theirs_text is None:    # 远端删除：红线 1 本地保留（回执留痕，
                                   # 绝不复原为本地物理删除）——含本地损坏
                                   # 形态，不写只有 reason 无正文的空副本
            return {"outcome": "theirs-deleted", "text": None,
                    "conflicts": [], "resolved": {}, "ts_rule": False}
        if ours_text == base_text:  # 本地未动：逐字节取远端（不重排版）
            return {"outcome": "theirs-take", "text": theirs_text,
                    "conflicts": [], "resolved": {}, "ts_rule": False}
        if theirs_text == base_text:  # 远端未动：本地动 → 不落盘（本地
            return {"outcome": "ours-keep", "text": None, "conflicts": [],
                    "resolved": {}, "ts_rule": False}   # 损坏同样保留）
        base_fm, base_body = store.parse_frontmatter(base_text)
    # 损坏闸：到这里是三版互异、要消费解析结果的合成路径。坏 frontmatter
    # 的解析结果不可信（可能「全文当正文」），字段级驱动不消费——全有
    # 全无，conflict("(damaged)") 调用方入隔离（H2 同步面口径）。闸在两
    # 条等值快路径之后：损坏文件「本地未动」仍可逐字节取远端自动收敛、
    # 「远端未动」零 churn 不再每轮投隔离副本。
    if (ours_text and store.damage_reason(ours_text)) \
            or (theirs_text and store.damage_reason(theirs_text)):
        return {"outcome": "conflict", "text": None,
                "conflicts": ["(damaged)"], "resolved": {}, "ts_rule": False}
    ours_fm, ours_body = store.parse_frontmatter(ours_text)
    theirs_fm, theirs_body = store.parse_frontmatter(theirs_text)

    # 版本级时戳裁决：两侧时戳可解析且不等 → 新侧整族胜；缺/相等 → 判
    # 不清交字段级（不奖励不守纪律的写面——单侧缺时戳不默认判旧）。
    ts_side = ""
    o_ts, t_ts = _version_ts(ours_fm), _version_ts(theirs_fm)
    if o_ts is not None and t_ts is not None and o_ts != t_ts:
        ts_side = "ours" if o_ts > t_ts else "theirs"

    conflicts: list[str] = []
    resolved: dict[str, str] = {}
    # 键序 = ours 序为基 + theirs 新增键（基线与本地都无）尾接：合成结果
    # 对本地版本位移最小，且输出确定（同输入同键序）。
    keys = list(ours_fm) + [k for k in theirs_fm
                            if k not in ours_fm and k not in base_fm]
    merged_fm: dict = {}
    for key in keys:
        val, side = _tri(base_fm.get(key), ours_fm.get(key),
                         theirs_fm.get(key))
        if side == "conflict":
            if ts_side:            # 时间戳取新：新侧的值整族胜出
                val = ours_fm.get(key) if ts_side == "ours" \
                    else theirs_fm.get(key)
                resolved[key] = ts_side
            else:                  # 判不清谁新：全有全无，整文件入冲突
                conflicts.append(key)
                continue
        if val is None:
            continue               # 双方同意删除（或单侧删、他侧未动）
        merged_fm[key] = val

    val, side = _tri(base_body, ours_body, theirs_body)
    if side == "conflict":
        if ts_side:
            val = ours_body if ts_side == "ours" else theirs_body
            resolved["(body)"] = ts_side
        else:
            conflicts.append("(body)")
    merged_body = "" if val is None else val

    if conflicts:
        return {"outcome": "conflict", "text": None, "conflicts": conflicts,
                "resolved": {}, "ts_rule": False}
    text = store.dump_frontmatter(merged_fm, merged_body)
    if text == ours_text:          # 合成结果与本地逐字节同形：零 churn
        return {"outcome": "ours-keep", "text": None, "conflicts": [],
                "resolved": resolved, "ts_rule": bool(ts_side)}
    if text == theirs_text:        # 合成收敛为远端形态：按字节取（不重排版）
        return {"outcome": "theirs-take", "text": theirs_text,
                "conflicts": [], "resolved": resolved, "ts_rule": bool(ts_side)}
    return {"outcome": "merged", "text": text, "conflicts": [],
            "resolved": resolved, "ts_rule": bool(ts_side)}


# ── git 面（复用 gitops 子进程收口；本模块只补 remote 面防线）────────────

def _git_err(err: str) -> str:
    """git stderr → 回执 why 片段。锁冲突形态附恢复指引（评审必改：被
    kill/超时的 add/commit 可留 .git/index.lock，此后 auto_commit/pull 永
    久 skipped 需人手清锁——指引让恢复路径可见；**不代删**：并发写面的锁
    是真锁，代删=互斥失效，人确认无并发 git 进程后手动清）。"""
    e = (err or "").strip()[:120]
    if "index.lock" in e:
        return ("%s（.git/index.lock 残留：崩溃/超时被杀的 git 进程锁未释"
                "放——确认无并发 git 进程后手动删除该锁文件重跑）" % e)
    return e


def _ensure_remote(rp: Path, name: str, url: str | None) -> str:
    """remote 就绪检查/首建（幂等）。返回 "" = 就绪，否则 why 令牌。
    已存在但 url 入参与现值不符 → 拒（remote 重指向是显式动作，同步面
    不静默改道）。URL/名字卫生见模块 docstring「子进程纪律」。"""
    if not _REMOTE_NAME.fullmatch(name or ""):
        return "bad-remote-name"
    rc, cur, _err = gitops._git(rp, "remote", "get-url", name)
    if rc == 0:
        # 存量 remote 同过 URL 卫生闸（评审必改：曾只堵自建首建面，手工
        # 配置的 ext:: 残存量不经复检——「只堵自建、不查存量」不对称；
        # git 默认 transport 策略虽拦 ext::，闸面自己 fail-closed 才对称）
        if _bad_remote_url(cur.strip()):
            return "bad-remote-url"
        if url and url.strip() and url.strip() != cur.strip():
            return "remote-url-mismatch"
        return ""
    if not url or not url.strip():
        return "no-remote"
    u = url.strip()
    if _bad_remote_url(u):
        return "bad-remote-url"
    rc, _out, err = gitops._git(rp, "remote", "add", name, u)
    return "" if rc == 0 else "remote-add:%s" % _git_err(err)


def _bad_remote_url(u: str) -> bool:
    """remote URL 卫生（首建与存量复检共用单源）：`-` 前缀形态（选项注入
    面）与 `ext::`（git 文档明载的任意命令执行通道）。"""
    return u.startswith("-") or u.lower().startswith("ext::")


def _ensure_byte_stable(rp: Path) -> str:
    """克隆来源的仓不进 ensure_repo 首建 config 路径（.git 在场即 no-op），
    全局 core.autocrlf=true 的机器上 clone 出的工作树会被换行翻面——
    「逐位一致」前提缺失。push/pull 前置补挂本地 false（幂等，不动全局
    ——ensure_repo 首建路径同款口径）。返回 "" = 就绪，否则 why 令牌
    （config 写失败 rc 回执化——gitops.ensure_repo 首建路径同款口径，评审
    必改：曾静默继续，「逐位一致」前提缺失不可见）。"""
    rc, _out, err = gitops._git(rp, "config", "core.autocrlf", "false")
    return "" if rc == 0 else "config:%s" % _git_err(err)


def _tree_files(rp: Path, ref: str) -> dict[str, str | None] | None:
    """ref 树下 memories/ 的 {rel: None} 条目清单（rel 相对 memories/，
    posix；文本在 _blob 按需取）。ref 不可解析（空仓/无 FETCH_HEAD）→
    None。`ls-tree -z`：中文 slug 的旧文件名不带 -z 会被 C 引号转义
    （"\\346\\226…"），路径对不上工作树。条目名逐条 verbatim 不 strip——
    尾空格名是合法字节，strip 折叠会把条目静默指到别的文件（越界/危险
    形态交 _safe_rel 拒 + errors 留账）。"""
    rc, out, _err = gitops._git(rp, "ls-tree", "-r", "--name-only", "-z",
                                ref, "--", "memories")
    if rc != 0:
        return None
    files: dict[str, str | None] = {}
    for raw in out.split("\0"):
        # pathspec 之外的条目（恰名为 memories 的根 blob 等）不进合并宇宙。
        if not raw or not raw.startswith("memories/"):
            continue
        files[raw[len("memories/"):]] = None
    return files


def _blob(rp: Path, ref: str, rel: str) -> str | None:
    """ref:memories/<rel> 的文本（utf-8 errors=replace，与 _git 解码同
    口径）；缺席/不可读 → None。"""
    rc, out, _err = gitops._git(rp, "show", "%s:memories/%s" % (ref, rel))
    return out if rc == 0 else None


def _worktree_files(rp: Path) -> list[str]:
    """工作树 memories/ 下的 rel 清单（未跟踪的新文件也是本地真相——
    auto_commit 的 add -A 同样收它）。"""
    base = rp / "memories"
    if not base.is_dir():
        return []
    return [f.relative_to(rp).as_posix()[len("memories/"):]
            for f in sorted(base.rglob("*")) if f.is_file()]


# ── pull（fetch + 字段级合并 + 合并快照 commit）────────────────────────

def pull(root, remote: str = "origin") -> dict:
    """拉取远端并用字段级三路合并落地（机制行本体）。

    流程：preflight（只读阀/vault 裁决/git 缺席/travel 态/remote 卫生/
    字节稳定补挂）→ fetch（显式取当前分支的远端对应）→ merge-base 定基线
    → 三源并集（基线树/远端树/工作树；远端条目名先过词法闸、quarantine
    面不参与）逐文件 merge_detail → 落盘（theirs-take/merged/theirs-new）
    → 判不清者 ours 保留 + 远端版本复制进 quarantine（本地留证，不进快照
    ——C2）→ 拓扑落地（**双亲 merge commit** 或纯 fast-forward）+ git_log
    账行。

    为什么必须合流：pull 只合内容不合拓扑的话，本地历史永远不含远端
    提交，push 一直 non-fast-forward（时戳裁决「ours 胜」内容零落盘的
    轮次尤其如此）——推拉闭环要求本轮 pull 之后 push 必然 fast-forward。
    远端未领先（merge_base==remote_head）且无落盘时不 commit（无拓扑可
    合，不产空壳）。

    与 gitops.checkout 的 worktree-dirty 拒绝语义分野：pull **不拒脏树**
    ——未快照的本地改动不覆写也不销毁，而是作为 ours 参与三路合并，随后
    随合并快照一并 commit（checkout 会销毁未提交改动，pull 不会）。
    无本地提交的空仓 pull = 全量导入（merge-base 缺席按空基线，冷启动
    bootstrap 的最简形态，commit 单亲挂远端）；有本地提交而无共同祖先 →
    拒（unrelated-history，fail-closed，不猜历史）。暂存区杂物先拒
    （staged-strays）：write-tree 写的是**整棵暂存树**，memories/ 之外的
    杂物与 memories/quarantine/ 的手工暂存都会经合并 commit 随 push 出根
    （C2：拒收面不出根；auto_commit 的 commit pathspec 双侧收口在
    plumbing 面没有对应物，提前拒是同款纪律）——fail-closed 拒合并，
    调用方暂存区原样不动。**bootstrap 形态（无 HEAD）同受检**：空仓
    `git diff --cached --name-only` 照常列出暂存项，手工暂存的
    quarantine 副本/根外杂物同样会经首父合并 commit 卷入并随 push 出根
    （评审必改：预检曾只在 has_head 分支内跑，探针实锤 C2 红线泄漏）。

    回执：{ok, remote, remote_head, merge_base, fetched, trigger, files
    {clean, added, taken, merged, kept_deleted}, conflicts[],
    resolved_fields[], quarantined[], errors[], ref, committed, changed,
    ledger_row, branch?, why?}。conflicts/quarantined 非空时 ok 仍为
    True——冲突是同步的预期产物（验收「冲突入隔离」），不是机械故障；
    机械故障（fetch 失败等）才 ok:False。kept_deleted 是「删除保留」族
    （theirs-deleted 远端删除保留 + ours-deleted 本地删除保留，两种驱动
    同桶留账）。errors[] 记逐文件安全跳过（远端树名越界 rel-escape /
    工作树读失败 read:OSError / 落盘写失败 write:OSError / 冲突副本写
    失败 quarantine-write:OSError）——跳过该条、其余照常合并，ok 不翻
    False（安全处置不是机械故障），但证据必须可见（宁丢条目不写出根；
    IO 失败不伪装成本地意图——H2 口径，读写两半边都回执化）。"""
    rec = {"ok": False, "remote": remote, "remote_head": "", "merge_base": "",
           "fetched": False, "trigger": "sync-pull",
           "files": {"clean": 0, "added": 0, "taken": 0, "merged": 0,
                     "kept_deleted": 0},
           "conflicts": [], "resolved_fields": [], "quarantined": [],
           "errors": [],
           "ref": "", "committed": False, "changed": 0, "ledger_row": False,
           "why": ""}
    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["why"] = "root-readonly"     # 只读阀：真相源突变面全拒
        return rec
    gitops.ensure_allowed(root, "pull")  # vault 根：声明不含 pull，炸响
    if not gitops.available():
        rec["why"] = "no-git"            # V5 旗标语义：能力流关闭不假装
        return rec
    st = gitops.status(root)
    if st["detached"]:
        rec["why"] = "time-travel-detached"   # travel 态不合并（worktree
        return rec                            # 是历史快照，合并污染坐标面）
    repo = gitops.ensure_repo(rp)
    if not repo["ok"]:
        rec["why"] = "repo:%s" % repo.get("why", "")[:100]
        return rec
    why = _ensure_remote(rp, remote, None)
    if why:
        rec["why"] = why
        return rec
    why = _ensure_byte_stable(rp)
    if why:
        rec["why"] = why                 # config 写失败回执化（评审必改：
        return rec                       # 曾静默继续，前提缺失不可见）
    branch = gitops._branch(rp)          # 当前分支（travel 态已在 preflight
    if not branch:                       # 拒；空仓 unborn 分支照常返回名）
        rec["why"] = "no-branch"
        return rec
    # 显式 fetch 当前分支的远端对应（评审必改）：裸 `git fetch <remote>` 的
    # FETCH_HEAD 首行按 ref 字典序落位——多分支远端 + 本地无 upstream 时曾
    # 静默合并字典序首个分支而非当前分支（探针 main+aaa 两形态均解析到 aaa
    # tip）。单 ref fetch 的 FETCH_HEAD 恰一行，行序歧义不存在。
    rc, _out, err = gitops._git(rp, "fetch", remote, branch,
                                timeout=SYNC_GIT_TIMEOUT)
    if rc != 0:
        # 区分空远端（冷启动常态，ok 回执）与分支缺席（fail-closed 不猜
        # ——远端没有当前分支的对应，pull 无从定位远端 tip）。
        rc2, refs, _e = gitops._git(rp, "ls-remote", "--heads", remote,
                                    timeout=SYNC_GIT_TIMEOUT)
        if rc2 == 0 and not refs.strip():
            rec["ok"] = True             # 远端空仓：无可拉，如实回执
            rec["why"] = "remote-empty"
            return rec
        rec["why"] = "fetch:%s" % _git_err(err)
        return rec
    rec["fetched"] = True
    # 远端 tip 定位：跟踪 ref 优先（fetch 已按显式 ref 更新），缺席回退
    # FETCH_HEAD——单 ref fetch 后恰一行，无行序歧义。
    rc, sha, _err = gitops._git(rp, "rev-parse", "--verify", "--quiet",
                                "refs/remotes/%s/%s" % (remote, branch))
    if rc != 0:
        rc, sha, _err = gitops._git(rp, "rev-parse", "--verify", "--quiet",
                                    "FETCH_HEAD^{commit}")
    if rc != 0:
        rec["ok"] = True
        rec["why"] = "remote-empty"
        return rec
    remote_head = sha.strip()
    rec["remote_head"] = remote_head
    rc, head, _err = gitops._git(rp, "rev-parse", "--verify", "--quiet", "HEAD")
    has_head = rc == 0
    # staged-strays 预检（零合并写，突变未开始）：write-tree 写整棵暂存树，
    # memories/ 之外的杂物与手工暂存的 quarantine 副本都会随合并 commit 出
    # 根（C2）——fail-closed 拒，暂存区原样不动。**无 has_head 条件**：
    # bootstrap（无 HEAD）形态同受检——空仓 diff --cached 照常列出暂存项
    # ，预检曾只在 has_head 分支内跑，手工暂存的 quarantine 副本/根外杂物
    # 会经首父合并 commit 卷入并随 push 出根（评审必改，探针实锤）。
    rc, staged, _err = gitops._git(rp, "diff", "--cached", "--name-only")
    if rc != 0:
        rec["why"] = "status:%s" % _git_err(_err)
        return rec
    for ln in staged.splitlines():
        p = ln.strip()
        if p and (not p.startswith("memories/")
                  or p.startswith("memories/quarantine/")):
            rec["why"] = "staged-strays"
            return rec
    base_ref = ""
    if has_head:
        rc, mb, _err = gitops._git(rp, "merge-base", "HEAD", remote_head)
        if rc != 0:
            rec["why"] = "unrelated-history"   # 有本地史而无共同祖先：不猜
            return rec
        base_ref = mb.strip()
        rec["merge_base"] = base_ref
    base_files = _tree_files(rp, base_ref) if base_ref else {}
    theirs_files = _tree_files(rp, remote_head)
    if theirs_files is None or base_files is None:
        rec["why"] = "tree:%s" % ("theirs" if theirs_files is None else "base")
        return rec
    rels = sorted(set(base_files) | set(theirs_files)
                  | set(_worktree_files(rp)))

    # 合批写先落盘：合并读的工作树必须是磁盘实况（屏障语义见
    # paths.sync_writes 注——不 sync，读面可能拿到旧内容）。
    paths.sync_writes()
    quarantine = rp / "memories" / "quarantine"
    base_tree = rp / "memories"
    n_changed = 0
    for rel in rels:
        # 词法闸先于一切路径拼接（出库级）：ls-tree 条目名是远端不受信
        # 输入，越界形态跳过留证，绝不写出 memories 树。
        if not _safe_rel(rel):
            rec["errors"].append("rel-escape:%s" % store.one_line(rel, 80))
            continue
        if rel.startswith("quarantine/"):
            continue   # C2：隔离区是本地证据面——远端携带的不导入，本地
                       # 副本不参与合并（gitops._SNAPSHOT_EXCLUDE 同边界）
        wf = base_tree / rel
        if base_tree not in wf.parents:   # 双保险（vfs.resolve 同款第二道）
            rec["errors"].append("rel-escape:%s" % store.one_line(rel, 80))
            continue
        try:   # strict 读：IO 失败必须留账跳过——非严格读把读失败吞成空
               # 串参与三路合并 = IO 失败伪装成本地意图，违背 H2。
            ours_text = paths.read_text(wf, strict=True) if wf.is_file() \
                else None
        except OSError as exc:
            rec["errors"].append("read:%s:%s" % (rel, str(exc)[:80]))
            continue
        theirs_text = _blob(rp, remote_head, rel)
        m = merge_detail(_blob(rp, base_ref, rel) if base_ref else None,
                         ours_text, theirs_text)
        if m["outcome"] == "conflict":
            rec["conflicts"].append(rel)
            # 冲突入隔离（机制行）：本地保留 ours，远端版本复制进
            # quarantine/（副本 + reason，gates.quarantine_copy 同款形态）
            # ——两侧候选都在盘上，人裁决后手改/补时戳再同步即收敛。副本
            # 名 = <stem>.<rel+远端字节 sha8>：同 rel+同 theirs 字节的重
            # 冲突轮覆盖同一副本（不随轮次无界增长），异内容才是新证据；
            # 哈希入名消除同进程同毫秒同串的静默覆盖。副本是本地证据
            # （C2）：不进快照（_merge_commit add 同款 exclude），不随
            # push/pull 流动。远端删除（theirs 无文本）不写只有 reason
            # 没正文的空副本（merge_detail 的 theirs-deleted 不进本分支）。
            stem = PurePosixPath(rel).stem
            if not stem or not _safe_rel(stem):   # stem 出自已过闸 rel，
                rec["errors"].append(             # 落盘前仍按评审口径复闸
                    "rel-escape:%s" % store.one_line(rel, 80))
                continue
            theirs_fm, theirs_body = store.parse_frontmatter(theirs_text
                                                             or "")
            try:   # H2 写半边（评审必改）：副本写失败回执化不裸抛——ours
                   # 保留是事实（conflicts 在场），副本缺席是机械故障，绝
                   # 不伪装成已隔离（read 半边 D5 同款口径）
                quarantine.mkdir(parents=True, exist_ok=True)
                copy_key = hashlib.sha256(
                    ("%s\x00%s" % (rel, theirs_text)).encode("utf-8")
                ).hexdigest()[:_COPY_KEY_LEN]
                target = quarantine / ("%s.%s.md" % (stem, copy_key))
                paths.write_atomic(target, store.dump_frontmatter(
                    dict(theirs_fm,
                         quarantine_reason="sync-pull field-conflict: %s "
                                           "(kept ours)"
                                           % store.one_line(
                                               ",".join(m["conflicts"]), 100),
                         quarantined_at=paths.now()),
                    theirs_body))
            except OSError as exc:
                rec["errors"].append("quarantine-write:%s:%s"
                                     % (rel, str(exc)[:80]))
                continue
            rec["quarantined"].append(str(target))
            n_changed += 1
            continue
        rec["files"][_OUTCOME_FILE_KEY[m["outcome"]]] += 1
        if m["outcome"] == "theirs-deleted":
            continue               # 红线 1：本地保留，不追删（分歧 disable
                                   # pure-ff，见 pull 尾注）
        for field, side in m["resolved"].items():
            rec["resolved_fields"].append("%s:%s->%s" % (rel, field, side))
        if m["text"] is None or m["text"] == ours_text:
            continue               # clean/ours-keep/ours-new/ours-deleted：
                                   # 零落盘（删除保留不回填）
        try:   # H2 写半边（评审必改）：落盘 OSError 回执化不裸抛——曾半程
               # 态裸抛 PermissionError，合并中断且无回执；留账跳过，重跑
               # pull 幂等收敛（write_atomic 原子写，目标无半截文件）
            paths.write_atomic(wf, m["text"])
        except OSError as exc:
            rec["errors"].append("write:%s:%s" % (rel, str(exc)[:80]))
            continue
        n_changed += 1
    rec["resolved_fields"] = rec["resolved_fields"][:_RESOLVED_CAP]
    rec["changed"] = n_changed
    # commit 条件 = 拓扑需合流（远端领先/无本地史）；纯拓扑轮（内容零落
    # 盘）也 commit——push 的 fast-forward 靠它。远端未领先时 theirs==base
    # 合并必零落盘，不产生空 commit。fast-forward 只在本地无新提交
    # （HEAD==merge-base）且**零分歧**时走：冲突（ours 保留）、errors
    # （逐文件跳过——词法闸越界/IO 读失败）、kept_deleted（保留文件与远
    # 端删除 tip 不一致）、脏树（未快照改动）都让分支按工作树实况显式
    # 入合并 commit，不许静默指向内容不对应的远端 tip。
    need_commit = (not has_head) or base_ref != remote_head
    if need_commit:
        diverged = bool(rec["conflicts"] or rec["errors"]
                        or rec["files"]["kept_deleted"])
        pure_ff = (has_head and base_ref == head.strip()
                   and not st["dirty"] and not diverged)
        rec["committed"], rec["ref"], rec["ledger_row"] = _merge_commit(
            rp, root, remote_head, head.strip() if has_head else "",
            pure_ff, rec)
    rec["ok"] = True
    return rec


def _merge_commit(rp: Path, root, remote_head: str, head_sha: str,
                  pure_ff: bool, rec: dict) -> tuple[bool, str, bool]:
    """合并拓扑落地（plumbing）：双亲 merge commit 或纯 fast-forward。
    返回 (committed, ref, ledger_row)。任何一步失败即回执化返回（worktree
    合并结果保留、分支不动——半程态可见，重跑 pull 幂等收敛），绝不抛
    （同步站在门跑与 CLI 之间，不能掀调用方）。

    subject 用 "eco auto commit (sync-pull) …" 形态：gitops reconcile 识别
    面前缀——账行缺口回填把 pull 合并 commit 同样接住（ref↔账行坐标面
    不留无人修复缺口）。账行经 gitops._log_commit（私有复用，bundle→
    store._md_append 同款跨模块口径），ledger_error 落本 rec 回执可见。
    commit 身份取 git 常规配置（与 auto_commit 同前提，ensure_repo 兜底
    只在首建仓路径）。"""
    branch = gitops.status(root)["branch"]
    if not branch:
        rec["why"] = "no-branch"
        return False, "", False
    # add 与快照面同口径排除 quarantine（gitops._SNAPSHOT_EXCLUDE——C2：
    # 冲突副本不进合并 commit；push 推全部可达历史，历史里有 blob = 泄漏
    # ，收口必须在 add 面。手工 stage 进暂存区的隔离项不经本 add 的
    # exclude——pull 的 staged-strays 预检提前拒，两道收口互补）。
    rc, _out, err = gitops._git(rp, "add", "-A", "--", "memories",
                                gitops._SNAPSHOT_EXCLUDE)
    if rc != 0:
        rec["why"] = "add:%s" % _git_err(err)
        return False, "", False
    if pure_ff:
        # 快进：分支移到远端 tip（合并写入的文件字节即远端树，add 后
        # index/worktree/HEAD 三者一致，状态干净）。
        rc, _out, err = gitops._git(rp, "update-ref",
                                    "refs/heads/%s" % branch, remote_head)
        if rc != 0:
            rec["why"] = "update-ref:%s" % _git_err(err)
            return False, "", False
        rec["branch"] = branch
        rec["ref"] = remote_head
        row = gitops._log_commit(rp, None, rec)
        return True, remote_head, row
    rc, tree, err = gitops._git(rp, "write-tree")
    if rc != 0:
        rec["why"] = "write-tree:%s" % _git_err(err)
        return False, "", False
    tree = tree.strip()
    # parents=[本地 HEAD, 远端]（本地在前 = 第一亲）：bootstrap（无本地史）
    # 单亲挂远端——下次 pull/pull 后 push 才能沿同一历史线 fast-forward。
    # 第一亲必须是本地 HEAD——漏掉它本地提交全部脱链成孤儿（commit-tree
    # 只挂远端时，A 的提交不在任何可达历史里，git_log ref↔账行映射悬空）。
    parents = []
    if head_sha:
        parents.append(head_sha)
    if remote_head and remote_head != head_sha:
        parents.append(remote_head)
    argv = ["commit-tree", tree]
    for p in parents:
        argv += ["-p", p]
    argv += ["-m", "eco auto commit (sync-pull) %s files=%d"
             % (paths.now(), rec["changed"])]
    rc, new, err = gitops._git(rp, *argv)
    if rc != 0:
        rec["why"] = "commit-tree:%s" % _git_err(err)
        return False, "", False
    new = new.strip()
    rc, _out, err = gitops._git(rp, "update-ref", "refs/heads/%s" % branch,
                                new)
    if rc != 0:
        rec["why"] = "update-ref:%s" % _git_err(err)
        return False, "", False
    rec["branch"] = branch
    rec["ref"] = new
    row = gitops._log_commit(rp, None, rec)
    return True, new, row


# ── push（auto_commit 快照 + 推普通 git remote）────────────────────────

def push(root, remote: str = "origin", *, url: str | None = None) -> dict:
    """推送本地分支到远端（㉞「push/pull 走普通 git remote」的推半边）。

    流程：preflight（只读阀/vault 裁决/git 缺席/travel 态/remote 卫生/
    字节稳定补挂）→ auto_commit(trigger="sync-push") 快照本地真相 →
    `git push -u <remote> <branch>`。**不推陈旧 HEAD**：工作树有未快照
    改动而快照 commit 失败时拒绝推送（ok:False why="commit-incomplete"）
    ——推出去的就是旧真相，远端静默落后比推不出去更糟。远端拒绝（本地
    落后，典型：对端先推了）→ why="non-fast-forward"，先 pull 合并再推
    （联邦推拉闭环，tests/test_federation.py A 组验收）。

    回执：{ok, pushed, remote, branch, head, committed, changed, auto_skip,
    why?}。"""
    rec = {"ok": False, "pushed": False, "remote": remote, "branch": "",
           "head": "", "committed": False, "changed": 0, "auto_skip": "",
           "why": ""}
    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["why"] = "root-readonly"
        return rec
    gitops.ensure_allowed(root, "push")  # vault 根：声明不含 push，炸响
    if not gitops.available():
        rec["why"] = "no-git"
        return rec
    st = gitops.status(root)
    if st["detached"]:
        rec["why"] = "time-travel-detached"
        return rec
    if not st["head"]:
        rec["why"] = "no-commits"        # 空仓无可推：如实报，不猜分支
        return rec
    rec["branch"] = st["branch"]
    rec["head"] = st["head"]
    repo = gitops.ensure_repo(rp)
    if not repo["ok"]:
        rec["why"] = "repo:%s" % repo.get("why", "")[:100]
        return rec
    why = _ensure_remote(rp, remote, url)
    if why:
        rec["why"] = why
        return rec
    why = _ensure_byte_stable(rp)
    if why:
        rec["why"] = why                 # config 写失败回执化（评审必改，
        return rec                       # 同 pull 半边）
    auto = gitops.auto_commit(root, trigger="sync-push")
    rec["committed"] = bool(auto.get("committed"))
    rec["changed"] = int(auto.get("changed") or 0)
    rec["auto_skip"] = str(auto.get("skipped") or "")
    if rec["changed"] and not rec["committed"]:
        rec["why"] = "commit-incomplete:%s" % rec["auto_skip"][:80]
        return rec
    rc, _out, err = gitops._git(rp, "push", "-u", remote, rec["branch"],
                                timeout=SYNC_GIT_TIMEOUT)
    if rc == 0:
        rec["ok"] = True
        rec["pushed"] = True
        return rec
    low = err.lower()
    if "non-fast-forward" in low or "[rejected]" in low \
            or "fetch first" in low:
        rec["why"] = "non-fast-forward"  # 本地落后：先 pull 合并再推
    else:
        rec["why"] = "push:%s" % _git_err(err)
    return rec
