"""patch_ci —— L4 隔离执行器（蓝图 §4㊹「代码补丁走证明携带协议」，M8-G2-2）。

蓝图 §4㊹（行 958-967，上限表·㊹）的机制行逐条落点：

  · **证明携带协议**：L4 代码补丁 = 结构化提案（``files`` 面携带目标文件
    **完整新内容**——不做文本 diff 拼接：文本 apply 的上下文行漂移是补丁
    失败的头号来源，且 diff 拼接面是注入面；文件级盖章幂等、可逐字节对账）；
  · **隔离克隆（git worktree）跑全量套** → `ci()`：``git worktree add
    --detach <tmp> HEAD`` 建一次性隔离树（与真身 .git 子树隔离，诱饵红线
    同源——隔离实验绝不在真身跑），把补丁文件盖进树，子进程跑
    ``run_tests.py``（全量套=GROUPS 全部，--fast 不放行：隔离跑的意义就是
    变异/并发组也在场）+ 崩溃注入组（test_wal/test_write_pipeline——真进程
    os._exit 注入的崩溃窗在套件内，这里点名复跑防未来组拆分后被 --fast
    类开关旁路）；
  · **全绿才可入 review**：ci() 绿 + redline 净 → 提案状态 ``review``（
    落账 + dream_queue 通道——review 面只认账行）；任一红 → 状态 ``rejected``
    + 逐段账（suite 摘要/crash 摘要/红线 violations 全文入 verdict 列）；
  · **人审 apply** → `apply_patch()`：propose-only 默认（allow_apply=False
    一律拒）；apply 前再过一次 `redline.gate` 硬拒（独立检查器，补丁内容
    在基线源码扫描——patch_ci 被改写也绕不过）+ 盖进**真身工作树** + git
    commit（root 仓的 gitops 面；git 缺席 fail-closed——真相源突变必须有
    ref 可回）；
  · **红即自动回滚** → `recheck()` + `rollback_patch()`：apply 后发现的
    坏补丁回程——`git revert`-free 的文件级恢复（apply 账行 note 记忆
    pre-patch 快照 commit，回程 checkout 该快照的补丁文件——不 revert
    整仓，不碰他人在场的并发提交）。闭环接线=**recheck()**：apply 后复测
    （复用 ci()，隔离树自 HEAD 建树=已含补丁）红 → 自动调 rollback_patch
    落 rollback 账行（拒收≠红：锁/readonly/红线/spawn 没跑出执行裁定
    不触发回滚，见 recheck docstring「触发面判定」）。**自动回滚演示**：
    apply → 复测红 → 自动回程逐字节还原（tests 钉 c5）。回滚**失败**也
    落账（verdict="rollback-failed"，2026-12-02 评审必改——中间态只留
    回执等于事后不可复盘，见 _rollback_failed）。

**账面**：`ci_log` 专表（evolve_log 同款裁决——ACTIONS["sys"] CHECK 世代
冻结，git_log/gate_log 专表先例；阶段枚举烘进本模块 DDL），列 = ts/stage/
proposal_id/verdict/ref/note；全过程（redline/suite/crash/apply/rollback）
每阶段一行，表由 `ensure_log` 幂等建。

**边界与留账（如实登记）**：
  - 跑套预算：run_tests.py 全量 ≈5-8 min（本机实测 80s --fast 档；全量档
    含 mutation ≈10min 级）——ci() 的 timeout 入参默认 1800s，超时=红
    （TIMEOUT 也留账，不假装等价）；
  - worktree 崩溃自清：worktree add/remove 走 gitops._git 收口（env 剥离/
    hooksPath 结构性收口复用，不复制第二份安全关键代码）；进程中途崩掉
    留下的残树由下次 ci() 的 `worktree prune` 收口（git 官方机制）；
  - 隔离树与 data/：评测数据集 gitignore 在案（data/ 不入库），隔离树天然
    缺数据——受影响组（eval-batch*）在隔离树按「数据缺失=红」如实失败，
    **不 junction 不复制**（把 1.6G 评测语料链接进「隔离」树等于隔离面
    开洞；蓝图口径「全量套」的绿以数据在场为前提，缺席即如实红）；
  - crash 段点名两组而非全组复跑：套件段已含全部组（含 crash 注入组），
    crash 段是**对抗形态的专项复跑**（防 --fast 类开关把注入组旁路），
    非套件段的子集替代——两段都跑、各自留账；
  - propose-only 默认：apply_patch 的 allow_apply 缺省 False；延迟选项
    （提案落账 24h 后方可 apply，可配）随 ⑲ review/CAS 接线批（本批是
    ㊹ 的 L4 隔离面——review inbox 统一入口在 ⑲ 工作项，两批间以账行
    staged 态衔接）；
  - 「红即自动回滚」闭环的运营接线**尚无生产调用方**（M8-G3 组修评审必改
    2026-12-02 如实降级登记：src 全仓 grep recheck 仅 evolve_config.py 的
    recheck-regression 同名异义拒绝轴，无一处调 patch_ci.recheck）——闭环
    当前只在测试演示面激活（c5 系钉子）；运营入口（apply 账行后的定时复测，
    dream_queue 消费侧）待 ㊹ 接线批排程，在那之前它是演示态语义不是
    在线语义，不对外声称「红即自动回滚」已在线生效。
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from . import gitops, paths, redline

SCHEMA = "patch-ci/1"             # 机制面版本（提案 id 指纹域）
JOB = "selfimprove-patch"         # dream_queue 命名空间（㊹ review 通道）
QUEUE_KIND = "code-patch"         # dream_queue 提案 kind
_STAGES = ("redline", "suite", "crash", "apply", "rollback")

# 隔离跑套预算（见模块 docstring「边界与留账」）。
CI_TIMEOUT = 1800                 # 秒；全量套 + 崩溃注入组的 Wall clock 上限

# 崩溃注入专项组（真进程 os._exit 注入的两组——suite 段之外的对 NamedGroup
# 对抗复跑，防 --fast 类开关旁路；docstring「crash 段点名两组」注同源）。
CRASH_GROUPS = ("wal", "write-pipeline")

# 崩溃注入探针退出码（test_write_pipeline/test_wal 的注入 worker 契约——
# 超时/异常不算"崩成功"，只有这两组按退出码断言的形态在此钉住）。
_CRASH_EXIT = 67

_LOG_TABLE = "ci_log"
_LOG_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS ci_log(
        ts TEXT NOT NULL, stage TEXT NOT NULL, proposal_id TEXT NOT NULL
        DEFAULT '', verdict TEXT NOT NULL DEFAULT '', ref TEXT NOT NULL
        DEFAULT '', note TEXT NOT NULL DEFAULT '',
        CHECK (stage IN ('redline','suite','crash','apply','rollback')))""",
    "CREATE INDEX IF NOT EXISTS ix_ci_log_pid ON ci_log(proposal_id)",
)

_PATCH_MSG_PREFIX = "eco patch"   # commit subject 识别前缀（对账面；与
                                  # gitops 的 auto commit / evolve 的 apply
                                  # 前缀不同形——reconcile 不误接）


# ── 基础面 ──────────────────────────────────────────────────────────────

def _root(root) -> Path:
    """Root 或任意路径 → 根路径（gitops._root 同款口径）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（review._readonly 同款）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        return False
    return bool(ro)


def _rmdir_quiet(p: Path) -> None:
    """空目录收敛（bundle.discard_partial_export 同款纪律）：rmdir 只对
    **空**目录成功——git worktree remove 已搬走树本体，这里只收掉它留下的
    空壳目录；有残骸（remove 失败的撕裂树）跳过留场，残骸可见不冒充净态
    （下次 ci() 的 worktree prune 收 git 侧元数据，盘面残留同样可见）。
    **零物理删除调用**（红线 1：本模块无 unlink/rmtree/os.remove——沙盒
    隔离面是自建目录，rmdir 语义天然只吞空壳）。"""
    try:
        p.rmdir()
    except OSError:
        pass


def ensure_log(conn) -> bool:
    """ci_log 建表（幂等；evolve.ensure 同款纪律——失败 False，调用方如实
    报 unavailable，绝不带病写）。"""
    if conn is None:
        return False
    try:
        for stmt in _LOG_SCHEMA:
            conn.execute(stmt)
        conn.commit()
        return True
    except Exception:   # noqa: BLE001 - sqlite3.Error 兜底 + 半开连接回收
        try:
            conn.rollback()
        except Exception:   # noqa: BLE001 - 回滚失败不再遮真因
            pass
        return False


def _log(conn, stage: str, proposal_id: str, verdict: str, *,
         ref: str = "", note: str = "") -> None:
    conn.execute(
        "INSERT INTO ci_log(ts, stage, proposal_id, verdict, ref, note) "
        "VALUES (?,?,?,?,?,?)",
        (paths.now(), stage, proposal_id, verdict[:400], ref, str(note)[:400]))


def history(conn, proposal_id: str | None = None,
            stage: str | None = None) -> list[dict]:
    """过程账读口（rowid 序=时间序；表缺席→[]，观测面 fail-open）。"""
    if conn is None:
        return []
    q = "SELECT rowid, ts, stage, proposal_id, verdict, ref, note FROM ci_log"
    cond, params = [], []
    if proposal_id is not None:
        cond.append("proposal_id=?")
        params.append(proposal_id)
    if stage is not None:
        cond.append("stage=?")
        params.append(stage)
    if cond:
        q += " WHERE " + " AND ".join(cond)
    q += " ORDER BY rowid"
    try:
        rows = conn.execute(q, params).fetchall()
    except Exception:   # noqa: BLE001 - 空史兜底（_history 同款）
        return []
    cols = ("rowid", "ts", "stage", "proposal_id", "verdict", "ref", "note")
    return [dict(zip(cols, r)) for r in rows]


def proposal_id_of(files: dict) -> str:
    """提案身份 = files 全内容的确定性指纹（同内容同 id——幂等与防重提的
    地基；内容即身份，无 id 可篡改面）。"""
    canon = ";".join("%s=%d" % (k, len(str(v)))
                     for k, v in sorted((files or {}).items()))
    return "lp-" + paths.fingerprint(SCHEMA, canon,
                                     *(str((files or {}).get(k, ""))
                                       for k in sorted(files or {})))


def make_proposal(files: dict, tests: list[str] | None = None,
                  note: str = "") -> dict:
    """组装 L4 提案（files=完整新内容面；tests=提案自带生成测试的组名——
    ㊹「提案自带生成测试」，在 crash 段后以 -k 过滤复跑）。"""
    return {"id": proposal_id_of(files), "files": dict(files or {}),
            "tests": list(tests or []), "ts": paths.now(), "note": note}


def _files_sha(files: dict) -> str:
    """files 内容哈希（= proposal_id_of 的派生值；staged-review 凭据行的
    对账锚——ci() 绿路落账时带上，apply 面拿提案 files 现算比对，借 pid
    重放/手插账行对不上即拒，评审必改 2026-11-26）。"""
    return proposal_id_of(files or {})


# ── 隔离执行（worktree 建树 → 盖章 → 跑套 → 崩溃注入复跑）────────────────

def _stamp(wt: Path, files: dict) -> list[str]:
    """补丁文件盖进隔离树（父目录自动建；返回盖章路径列表）。

    realpath 包围（评审必改 2026-11-25）：`_norm` 词法闸之后**写入前**再用
    realpath 对树根实测包围（patch._write_into 同款双保险——词法闸挡声明
    形态，realpath 挡 symlinks/reparse point 等词法闸看不见的竞态与链面；
    Windows 大小写变体经 normcase 归一后比对）。越界 = ValueError，调用方
    （ci/apply_patch）按各自回执面报错，文件零落盘。"""
    stamped = []
    real_root = os.path.normcase(os.path.realpath(str(wt)))
    for rel, text in sorted((files or {}).items()):
        norm = _norm(rel)   # 词法闸（../、盘符、绝对形态）先拒
        p = wt / norm
        real = os.path.normcase(os.path.realpath(str(p)))
        if real != real_root and not real.startswith(real_root + os.sep):
            raise ValueError("patch_ci: 补丁路径越界（realpath 包围）: %r"
                             % rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(text), encoding="utf-8", newline="")
        stamped.append(norm)
    return stamped


def _norm(rel: str) -> str:
    """补丁文件路径 → 树内相对形（posix 归一；`..` 段与**盘符/绝对路径段**
    拒绝——目录逃逸面。探针实证 `_stamp(wt, {"C:/evil/x.txt": …})` 曾把文件
    写到仓外 C:/evil/：`wt / "C:/evil/x.txt"` 在 Windows 上按盘符绝对路径
    解析，树根包围失效。拒绝判据收绝对形态本身（盘符段/根段），vfs 同款；
    Windows 大小写变体（`C:/`↔`c:/`）由 normcase 比对收口——`.lower()` 后
    判盘符形态，大小写变体同样命中拒绝）。**Win32 尾点/尾空格剥离形拒**
    （评审必改 2026-12-01 S_eff=60 探针实证）：Win32 落盘剥**每段**尾部
    点/空格——`tests/test_core.py.` 实际写到 `tests/test_core.py`（禁改
    清单宿主）——声明名与落盘名分叉，按申报名记账/回执即失真。红线面
    （redline._norm_rel）按剥离后落盘名比对禁改清单裁定，本写面直接**拒
    剥离形**（申报名在盘上不存在，非可兑现的写入面）——纵深两层各司其职。"""
    p = str(rel or "").replace("\\", "/")
    parts = [s for s in p.split("/") if s not in ("", ".")]
    if any(s == ".." for s in parts):
        raise ValueError("patch_ci: 补丁路径含 `..`（目录逃逸）: %r" % rel)
    for s in parts:
        if s != s.rstrip(". "):
            raise ValueError("patch_ci: 补丁路径段含 Win32 尾点/尾空格剥离形"
                             "（落盘名≠申报名）: %r" % rel)
    first = parts[0] if parts else ""
    # 盘符段（C:、c: 大小写变体一网打尽）/ POSIX 根段 = 绝对路径 → 拒。
    import re as _re
    if not parts or _re.fullmatch(r"[A-Za-z]:", first) or p.startswith("/"):
        raise ValueError("patch_ci: 补丁路径是绝对/盘符形态（树外写入面）: %r"
                         % rel)
    return "/".join(parts)


def run_suite(wt: Path, timeout: int = CI_TIMEOUT) -> dict:
    """隔离树里跑全量套（run_tests.py 全档；--fast 不放行——docstring 注）。
    回执 {ok, rc, tail, why?}；tail=输出末 2KB（账面摘要，全文不进账）。"""
    # 子进程 env：剥离宿主根注入（MEMORY_ECOLOGY_ROOT 指向的根不是这棵树
    # ——套件自证按 cwd 解析，宿主 env 的根注入是串台面；test_mutation.
    # child_env 同款剥离清单）。
    import os
    e = dict(os.environ)
    for k in ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG"):
        e.pop(k, None)
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        r = subprocess.run(
            [sys_executable(), "run_tests.py"],
            cwd=str(wt), env=e, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=max(1, timeout))
        rc, out = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return {"ok": False, "rc": None, "tail": "", "why": "suite-timeout"}
    except OSError as exc:
        return {"ok": False, "rc": None, "tail": "",
                "why": "spawn-failed:%s" % str(exc)[:100]}
    tail = out[-2048:]
    ok = rc == 0
    return {"ok": ok, "rc": rc, "tail": tail,
            "why": "" if ok else "suite-rc:%s" % rc}


def sys_executable() -> str:
    """当前解释器（子进程绝对路径——单源 paths.env_python：同一解释器跑
    套件与宿主，避免 PATH 里换了个 python 的串台面）。"""
    return paths.env_python()


def run_crash(wt: Path, tests: list[str] | None = None,
              timeout: int = CI_TIMEOUT) -> dict:
    """崩溃注入专项复跑：套件内的注入组 + 提案自带生成测试（-k 逐组）。

    run_tests 的 -k 是「组名含该串」的**单串**匹配（run_tests.py:431 起
    main 的 args.k 逐组 `args.k not in name`——逗号串整段当子串，实测
    `-k wal,write-pipeline` 0 组匹配 exit 1），所以逐组各起一个子进程；
    任一组红即整体红（rc 取首个失败的）。回执 {ok, rc, tail, why?}，
    tail 拼各组摘要（run_tests 汇总段）。
    """
    import os
    e = dict(os.environ)
    for k in ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG"):
        e.pop(k, None)
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    ks = list(CRASH_GROUPS) + [str(t) for t in (tests or []) if str(t)]
    tails, first_bad = [], None
    for k in ks:
        try:
            r = subprocess.run(
                [sys_executable(), "run_tests.py", "-k", k],
                cwd=str(wt), env=e, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=max(1, timeout))
            rc, out = r.returncode, (r.stdout or "") + (r.stderr or "")
        except subprocess.TimeoutExpired:
            return {"ok": False, "rc": None, "tail": "",
                    "why": "crash-timeout:%s" % k}
        except OSError as exc:
            return {"ok": False, "rc": None, "tail": "",
                    "why": "spawn-failed:%s" % str(exc)[:100]}
        tails.append(out[-512:])
        if rc != 0 and first_bad is None:
            first_bad = (k, rc)
    if first_bad is not None:
        return {"ok": False, "rc": first_bad[1],
                "tail": "\n".join(tails)[-2048:],
                "why": "crash-rc:%s(group=%s)" % (first_bad[1], first_bad[0])}
    return {"ok": True, "rc": 0, "tail": "\n".join(tails)[-2048:], "why": ""}


def ci(root, proposal: dict, conn=None, timeout: int = CI_TIMEOUT) -> dict:
    """L4 隔离跑套全流程：红线 → worktree 全量套 → 崩溃注入 → 裁定。

    顺序即防线：红线先于跑套（对抗补丁不值得为它付 10 分钟套件——也防
    补丁内容在隔离树里**执行**出红线效果：静态拒收在先，执行面根本不建树）。

    全绿才可入 review：ci() 绿 → 状态 review + dream_queue 入队（㊹ 通道，
    人审 apply 面的读口）；任一红 → rejected + 逐段账行。**绿路入队**落
    dream_queue（job=JOB）而非直接 apply——propose-only 默认的字面兑现。

    回执：{ok, state, proposal_id, redline, suite, crash, why?}；全程落
    ci_log（redline/suite/crash 各一行，verdict 带裁定全文摘要）。

    写面持 proclock「gate」锁（评审必改 2026-11-25：与 patch.py/⑲ review/
    四门/dream 同一位写者排队——ci_log 落账与 dream_queue 入队是治理写面，
    单写入方不变量）。

    **锁代价如实登记（评审必改 2026-11-26 探针实证）**：锁在 ci() 入口取、
    全流程（worktree 建树 + 全量套 + 崩溃注入复跑，suite 超时 1800s、crash
    段每组再 1800s）持有——本模块 docstring 曾声明「跑套不持锁、锁只护账面
    段」，与实现相反；持锁跑电池期间 gate all/四门/review/apply/patch 全被
    挡（locked 形态回执）。现状按「如实登记代价」收口而非拆段持锁：拆段
    会让账段之间出现无主跑套窗（绿路 dream_queue 入队与 suite/crash 账行
    不在同一临界区，状态机要引入第三态衔接），风险大于收益——ci() 是
    批处理维护面（人审 apply 前的一次性电池），调用方应择窗跑；并发消费方
    按 {ok:false, locked:true, holder:…} 对号。
    """
    pid = str((proposal or {}).get("id") or proposal_id_of(
        (proposal or {}).get("files") or {}))
    rec = {"ok": False, "state": "rejected", "proposal_id": pid, "why": ""}
    # 身份≡内容（评审必改 2026-11-26：pid 此前直接取调用方传入值——ci() 绿
    # proposal A 后可借同 id 提交 proposal B（内容已换、账行同 id）；id 缺省
    # 即内容派生，显式传 id 时强制与 proposal_id_of(files) 对账）。
    if str((proposal or {}).get("id") or "") and \
            pid != proposal_id_of((proposal or {}).get("files") or {}):
        rec["why"] = "id-files-mismatch"
        return rec
    rp = _root(root)
    files = dict((proposal or {}).get("files") or {})
    if _readonly(root):
        return {**rec, "why": "readonly"}
    from . import proclock as _proclock
    lock = _proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {**rec, "locked": True, "holder": lock.get("holder"),
                "why": "another-gate-run-in-progress"}
    try:
        return _ci_locked(rp, pid, rec, files, proposal, conn, timeout)
    finally:
        _proclock.release(rp, "gate")


def _ci_locked(rp: Path, pid: str, rec: dict, files: dict, proposal: dict,
               conn, timeout: int) -> dict:
    """ci 主体（持「gate」锁内；锁账由 ci 管）。"""
    own = conn is None
    try:
        if own:
            from . import ledger
            conn = ledger.open_rw(rp / "eco.db")
        if not ensure_log(conn):
            rec["why"] = "ci-log-table-unavailable"
            return rec

        # ── 段 1：独立红线检查器（本模块只调用，判定单源在 redline.py）──
        rl = redline.scan(files)
        _log(conn, "redline", pid, rl["verdict"],
             note="violations=%d" % len(rl["violations"]))
        if not rl["ok"]:
            rec["why"] = "redline:%s" % rl["verdict"][:200]
            rec["redline"] = rl
            _log(conn, "crash", pid, "skipped-after-redline", note=rec["why"])
            conn.commit()
            return rec
        rec["redline"] = rl

        # ── 段 2：隔离克隆（git worktree add --detach HEAD）─────────────
        if not gitops.available():
            rec["why"] = "no-git"
            _log(conn, "suite", pid, "skipped-no-git", note=rec["why"])
            conn.commit()
            return rec
        rc, _out, err = gitops._git(rp, "worktree", "prune")
        if rc != 0:   # 残树清收失败不挡建树（prune 是观测性收口）——如实留
            pass      # 账但继续（add 仍会成功，残树只占盘面）
        wt = Path(tempfile.mkdtemp(prefix="eco-patchci-"))   # 空目录 = worktree
                                                             # 本体（git 接受
                                                             # 既有空目录）
        rc, _out, err = gitops._git(rp, "worktree", "add", "--detach",
                                    str(wt), "HEAD")
        if rc != 0:
            rec["why"] = "worktree-add:%s" % err.strip()[:120]
            _log(conn, "suite", pid, "worktree-add-failed", note=rec["why"])
            conn.commit()
            _rmdir_quiet(wt)
            return rec
        try:
            _stamp(wt, files)
            # ── 段 3：全量套（--fast 不放行）───────────────────────────
            su = run_suite(wt, timeout=timeout)
            rec["suite"] = {"ok": su["ok"], "rc": su["rc"],
                            "why": su.get("why", ""),
                            "tail": su["tail"][-400:]}
            _log(conn, "suite", pid,
                 "green" if su["ok"] else su.get("why") or "suite-red",
                 note=su["tail"][-300:])
            if not su["ok"]:
                rec["why"] = su.get("why") or "suite-red"
                conn.commit()
                return rec
            # ── 段 4：崩溃注入专项复跑（含提案自带生成测试）────────────
            cr = run_crash(wt, tests=(proposal or {}).get("tests"),
                           timeout=timeout)
            rec["crash"] = {"ok": cr["ok"], "rc": cr["rc"],
                            "why": cr.get("why", ""),
                            "tail": cr["tail"][-400:]}
            _log(conn, "crash", pid,
                 "green" if cr["ok"] else cr.get("why") or "crash-red",
                 note=cr["tail"][-300:])
            if not cr["ok"]:
                rec["why"] = cr.get("why") or "crash-red"
                conn.commit()
                return rec
            # ── 全绿 → 入 review（dream_queue ㊹ 通道）─────────────────
            from . import dream
            if not dream.ensure(conn):
                rec["why"] = "dream-table-unavailable"
                conn.commit()
                return rec
            evidence = json.dumps({"files": sorted(files),
                                   "note": (proposal or {}).get("note", "")},
                                  ensure_ascii=False)
            conn.execute(
                "INSERT OR IGNORE INTO dream_queue(key, job, kind, "
                "subject_id, target, evidence, status, created_at) "
                "VALUES (?,?,?,?,?,?,'pending',?)",
                (pid, JOB, QUEUE_KIND,
                 json.dumps(sorted(files), ensure_ascii=False)[:80],
                 ",".join(str(t) for t in (proposal or {}).get("tests", [])
                          )[:200],
                 evidence[:400], paths.now()))
            rec.update(ok=True, state="review")
            _log(conn, "apply", pid, "staged-review",
                 note="全绿入 review（人审 apply 前置就位） files_sha=%s"
                      % _files_sha(files))
            conn.commit()
            return rec
        finally:
            gitops._git(rp, "worktree", "remove", "--force", str(wt))
            _rmdir_quiet(wt)
    except Exception as exc:   # noqa: BLE001 - 回执化（不外抛炸调用方）
        rec["why"] = "ci-error:%s:%s" % (type(exc).__name__, str(exc)[:120])
        try:
            if conn is not None:
                conn.rollback()
                _log(conn, "suite", pid, rec["why"][:120])
                conn.commit()
        except Exception:   # noqa: BLE001 - 账面也坏了：回执仍带真因
            pass
        return rec
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:   # noqa: BLE001
                pass


# ── 人审 apply（红即自动回滚的另一半：生效面）────────────────────────────

def apply_patch(root, proposal: dict, allow_apply: bool = False,
                conn=None) -> dict:
    """review 态提案 → 真身工作树盖章 + git commit。

    五道闸（顺序即防线）：
      0. 身份≡内容：pid == proposal_id_of(files)（评审必改 2026-11-26——
         pid 直接取传入值时，ci() 绿过的内容可被同 id 换包重放）；
      1. propose-only 默认阀（allow_apply 缺省 False 一律拒）；
      2. **独立红线检查器 apply 前硬拒**（redline.gate——补丁内容在基线
         源码扫描，patch_ci 自身被改写也绕不过；位次在凭据对账前——对抗
         内容先拒，账面信任后置）；
      3. review 凭据：ci_log 里本提案的 staged-review 行在场且行的
         files_sha 与提案 files 现算哈希对账（红状态的提案没有这行——
         「全绿才可入 review」的账面兑现；手插裸账行无哈希锚即拒）；
      4. git 面 fail-closed（vault ensure_allowed / 仓在场 / 脏区不裹挟）。

    回执：{ok, applied, committed, ref, stamped, why?}。

    写面持 proclock「gate」锁（评审必改 2026-11-25：真身树盖章+commit 是
    治理写面——与 patch.apply/⑲ review/四门同一位写者排队，单写入方不变量）
    + 延迟闸（patch.delay_hours 同源——ci staged-review 账行 ts 落账后静置
    满 delay_hours 方可 apply，fail-closed：ts 解析不出=拒）。"""
    rec = {"ok": False, "applied": False, "committed": False, "ref": "",
           "stamped": [], "written": False, "why": ""}
    pid = str((proposal or {}).get("id") or "")
    files = dict((proposal or {}).get("files") or {})
    if not allow_apply:
        rec["why"] = "propose-only"
        return rec
    if not pid or not files:
        rec["why"] = "empty-proposal"
        return rec
    # 闸 0：身份≡内容（评审必改 2026-11-26 探针实证：pid 此前直接取调用方
    # 传入值、闸 2 只查 ci_log 是否存在该 pid 的 staged-review 行——ci() 绿
    # VALUE=42 后借同 id 提交 VALUE=999，或手插账行借 pid 重放到别的文件集，
    # apply ok=True 真身被覆盖。闸 2 前强制 pid == proposal_id_of(files)，
    # staged-review 行的 files_sha 对账在闸 2 内）。
    if pid != proposal_id_of(files):
        rec["why"] = "id-files-mismatch"
        return rec
    rp0 = _root(root)
    if _readonly(root):
        rec["why"] = "readonly"
        return rec
    from . import proclock as _proclock
    lock = _proclock.acquire(rp0, "gate")
    if not lock.get("ok"):
        return {**rec, "locked": True, "holder": lock.get("holder"),
                "why": "another-gate-run-in-progress"}
    try:
        return _apply_patch_locked(rp0, pid, rec, files, proposal, conn)
    finally:
        _proclock.release(rp0, "gate")


def _apply_patch_locked(rp0: Path, pid: str, rec: dict, files: dict,
                        proposal: dict, conn) -> dict:
    """apply 主体（持「gate」锁内；锁账由 apply_patch 管）。"""
    own = conn is None
    root = rp0   # 锁内主面沿用外部根参数（签名收敛——原 root 参数由调用方绑定）
    try:
        if own:
            from . import ledger
            conn = ledger.open_rw(rp0 / "eco.db")
        if not ensure_log(conn):
            rec["why"] = "ci-log-table-unavailable"
            return rec

        # 闸 3：独立红线（apply 前硬拒；独立模块调用——判定单源。位次在
        # 凭据对账之前：对抗内容先拒，账面信任后置——test_c4 同序语义）
        g = redline.gate(rp0, proposal, conn=conn)
        if not g["ok"]:
            rec["why"] = g["why"]
            _log(conn, "apply", pid, "redline-rejected", note=rec["why"])
            conn.commit()
            return rec

        # 闸 2：review 凭据（账面裁定，evolve_config.apply 同款）+ 凭据行
        # 内容对账（评审必改 2026-11-26：staged-review 行落 files 内容哈希
        # （ci() 绿路写入 note 的 files_sha=）——手插的裸账行没有哈希锚，
        # 借 pid 重放到别的文件集对不上即拒）。
        sha = _files_sha(files)
        staged_all = history(conn, pid, "apply")
        staged_rows = [r for r in staged_all if r["verdict"] == "staged-review"
                       and ("files_sha=%s" % sha) in str(r["note"])]
        if not staged_rows:
            rec["why"] = "no-review-record"
            return rec

        # 闸 1.5：延迟闸（patch.delay_hours 同源——staged-review 账行 ts 落账
        # 后静置满 delay_hours 方可 apply；fail-closed：ts 解析不出 = 0 小时
        # = 拒。patch.apply 面同款闸，评审必改 2026-11-25 补齐）。
        from . import patch as _patch
        dh = _patch.delay_hours(rp0)
        age_h = (paths.days_between(staged_rows[-1]["ts"], paths.now())
                 or 0.0) * 24.0
        if age_h < dh:
            rec["why"] = "delay-not-elapsed"
            rec["delay_hours"] = dh
            rec["age_hours"] = round(age_h, 2)
            return rec

        # 闸 4：git 面（fail-closed；evolve_config.apply 同款收口）
        rp = rp0
        if not gitops.available():
            rec["why"] = "no-git"
            return rec
        try:
            gitops.ensure_allowed(rp, "add")
            gitops.ensure_allowed(rp, "commit")
        except gitops.GitRestrictedError as exc:
            rec["why"] = "git-restricted:%s" % str(exc)[:150]
            return rec
        repo = gitops.ensure_repo(rp)
        if not repo["ok"]:
            rec["why"] = "repo:%s" % repo.get("why", "")[:100]
            return rec
        # 补丁文件必须已快照在场（tracked）——untracked 源文件的改写不裹挟
        # （evolve_config 的 worktree-dirty:untracked 同款立场：真相源突变
        # 只收快照过的面）。
        for rel in sorted(files):
            norm = _norm(rel)
            rc, tracked, err = gitops._git(rp, "ls-files", "--", norm)
            if rc != 0:
                rec["why"] = "ls-files:%s" % err.strip()[:100]
                return rec
            if not tracked.strip():
                rec["why"] = "untracked-file:%s" % norm
                return rec
        # apply 前快照 pre-patch 状态（回滚坐标）——快照 commit 的 subject
        # 带提案 id，rollback_patch 按它定位回程点。快照收**补丁文件
        # pathspec**（评审必改 2026-11-25：裸 `add -A` 曾把用户工作区里
        # 未快照的其它文件一并卷进快照 commit——patch.apply 面的 pathspec
        # 收口对照；只收补丁面，untracked 其余文件零裹挟）。
        targets = sorted({_norm(rel) for rel in files})
        paths.sync_writes()
        rc, _out, err = gitops._git(rp, "add", "-A", "--", *targets)
        if rc != 0:
            rec["why"] = "add:%s" % err.strip()[:100]
            return rec
        rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                    "commit", "-m",
                                    "%s pre (%s) %s" % (_PATCH_MSG_PREFIX,
                                                        paths.now(), pid[:16]),
                                    "--", *targets)
        if rc != 0:
            # 无可快照（树已干净）也放行——pre-commit 只是回滚坐标的兜底，
            # 干净树本身就可回（HEAD 即坐标）；仅真 git 错误才拒。
            rc2, head, _e = gitops._git(rp, "rev-parse", "HEAD")
            if rc2 != 0:
                rec["why"] = "pre-commit:%s" % (err.strip()[:100]
                                                or head.strip()[:40])
                return rec
        rc, pre_ref, _e = gitops._git(rp, "rev-parse", "HEAD")
        pre_ref = pre_ref.strip()

        # 盖章（真身树；realpath 包围同 _stamp——词法闸+实测包围双保险，
        # 真身树是记忆仓工作树，越界写入面比隔离树更要命）
        try:
            stamped = []
            real_root = os.path.normcase(os.path.realpath(str(rp)))
            for rel, text in sorted(files.items()):
                norm = _norm(rel)
                p = rp / norm
                real = os.path.normcase(os.path.realpath(str(p)))
                if real != real_root and not real.startswith(real_root + os.sep):
                    raise ValueError("patch_ci: 补丁路径越界（realpath 包围）"
                                     ": %r" % rel)
                p.parent.mkdir(parents=True, exist_ok=True)
                # 原子写（评审必改 2026-11-26 第二轮：真身树盖章曾用
                # write_text 非原子——中途崩溃留撕裂 tracked 文件；
                # paths.write_atomic 全仓统一纪律，LF 逐字节同价）
                paths.write_atomic(p, str(text))
                stamped.append(norm)
        except OSError as exc:
            rec["why"] = "stamp-failed:%s" % str(exc)[:100]
            _rollback_files(rp, pre_ref, sorted(files))
            return rec
        rec["stamped"] = stamped
        rec["written"] = True

        # commit（pathspec 收口：只提交补丁文件）
        msg = "%s apply (%s) %s files=%s" % (_PATCH_MSG_PREFIX, paths.now(),
                                             pid[:16],
                                             ",".join(rec["stamped"]))
        rc, _out, err = gitops._git(rp, "add", "-A", "--",
                                    *rec["stamped"])
        if rc != 0:
            rec["why"] = "add:%s" % err.strip()[:100]
            _rollback_files(rp, pre_ref, rec["stamped"])
            _log(conn, "rollback", pid, "auto-rolled-back", ref=pre_ref,
                 note=rec["why"])
            conn.commit()
            return rec
        rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                    "commit", "-m", msg, "--",
                                    *rec["stamped"])
        if rc != 0:
            rec["why"] = "commit:%s" % err.strip()[:100]
            _rollback_files(rp, pre_ref, rec["stamped"])
            _log(conn, "rollback", pid, "auto-rolled-back", ref=pre_ref,
                 note=rec["why"])
            conn.commit()
            return rec
        rc, ref, _e = gitops._git(rp, "rev-parse", "HEAD")
        rec.update(ok=True, applied=True, committed=True, ref=ref.strip())
        _log(conn, "apply", pid, "applied", ref=rec["ref"],
             note="pre=%s files=%s" % (pre_ref[:12], ",".join(rec["stamped"])))
        conn.commit()
        return rec
    except Exception as exc:   # noqa: BLE001 - 回执化
        rec["why"] = "apply-error:%s:%s" % (type(exc).__name__,
                                            str(exc)[:120])
        return rec
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:   # noqa: BLE001
                pass


def _rollback_files(rp: Path, pre_ref: str, rels: list[str]) -> None:
    """文件级回程（git checkout <pre_ref> -- <files>；不 revert 整仓——
    不碰他人在场的并发提交）。**逐文件** checkout（评审必改 2026-11-26：
    pathspec 全有全无——回程清单混着补丁新增文件（不在 pre 快照）时整条
    命令报错，被改文件也回不了）。git 失败静默回执面可见（调用方 rec 已
    带 why，这里的失败只少恢复、不掩盖——路径由 pre commit 快照兜底）。"""
    if not pre_ref or not rels:
        return
    for rel in rels:
        gitops._git(rp, "checkout", pre_ref, "--", rel)


def rollback_patch(root, proposal: dict, conn=None,
                   ref: str = "") -> dict:
    """apply 后发现的坏补丁显式回程（apply 账行 pre 坐标 → 文件级恢复 +
    rollback commit）。

    前置：apply 账行在场（没应用过就无所谓回滚）；回程坐标 = apply 行
    note 的 pre=<sha>（apply_patch 写入），显式传 ref 覆盖（演示测试用）。

    回执：{ok, rolled_back, committed, ref, restored, why?}。

    失败落账（评审必改 2026-12-02）：回程起步后（no-pre-ref/add/commit/
    异常）失败都落 verdict="rollback-failed" 账行（_rollback_failed）——
    「复测红→回滚失败」的中间态只留回执等于事后不可复盘。边界：锁竞争
    （another-gate-run-in-progress，锁在别人手里，不越权写账——并发行的
    账行自见）/ no-git / readonly / ci_log 表不可用四态不落账（前三者连
    conn 都未开，后者无账可写），只回执透传。

    写面持 proclock「gate」锁（评审必改 2026-11-26：真身 checkout/add/
    commit 与 ci_log 落账全程此前不持锁——与 ci()/apply_patch 已收口拿锁的
    自述矛盾，git index 与 ci_log 双竞争面；回程是秒级短段，全程持锁）。"""
    rec = {"ok": False, "rolled_back": False, "committed": False, "ref": "",
           "restored": [], "why": ""}
    pid = str((proposal or {}).get("id") or "")
    files = sorted(dict((proposal or {}).get("files") or {}))
    if not pid or not files:
        rec["why"] = "empty-proposal"
        return rec
    rp = _root(root)
    if _readonly(root):
        rec["why"] = "readonly"
        return rec
    if not gitops.available():
        rec["why"] = "no-git"
        return rec
    from . import proclock as _proclock
    lock = _proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {**rec, "locked": True, "holder": lock.get("holder"),
                "why": "another-gate-run-in-progress"}
    own = conn is None
    try:
        try:
            if own:
                from . import ledger
                conn = ledger.open_rw(rp / "eco.db")
            if not ensure_log(conn):
                rec["why"] = "ci-log-table-unavailable"
                return rec
            applied = [r for r in history(conn, pid, "apply")
                       if r["verdict"] == "applied"]
            if not applied:
                rec["why"] = "no-apply-record"
                return rec
            pre = ref or _pre_of(applied[-1]["note"])
            if not pre:
                rec["why"] = "no-pre-ref"
                _rollback_failed(conn, pid, rec["why"],
                                 note="apply 行缺 pre= 坐标，回程没起步"
                                      "（真身未触碰，补丁仍在）")
                conn.commit()
                return rec
            _rollback_files(rp, pre, files)
            rec["restored"] = files
            rec["written"] = True
            msg = "%s rollback (%s) %s files=%s" % (_PATCH_MSG_PREFIX,
                                                    paths.now(),
                                                    pid[:16], ",".join(files))
            rc, add_out, err = gitops._git(rp, "add", "-A", "--", *files)
            if rc != 0:
                rec["why"] = "add:%s" % (err.strip() or add_out.strip())[:100]
                # 失败落账（评审必改 2026-12-02）：checkout 已恢复工作树、
                # add 未过——真身=已恢复未提交中间态，只留回执=状态不可复盘。
                _rollback_failed(conn, pid, rec["why"],
                                 note="pre=%s files=%s（checkout 已恢复、"
                                      "add 未过：真身=已恢复未提交中间态）"
                                      % (pre[:12], ",".join(files)))
                conn.commit()
                return rec
            rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                        "commit", "-m", msg, "--", *files)
            if rc != 0:
                # why 捕获 stderr+stdout（M8-G3 组修评审必改 2026-12-02）：
                # git 的 nothing-to-commit 类失败走 **stdout**（stderr 空）
                # ——只取 err 时 why="commit:" 冒号后为空，归因失真。
                rec["why"] = "commit:%s" % (err.strip() or _out.strip())[:100]
                # 失败落账（评审必改 2026-12-02，同 add 路）
                _rollback_failed(conn, pid, rec["why"],
                                 note="pre=%s files=%s（checkout+add 已过、"
                                      "commit 未过：真身=已恢复未提交中间态）"
                                      % (pre[:12], ",".join(files)))
                conn.commit()
                return rec
            rc, ref2, _e = gitops._git(rp, "rev-parse", "HEAD")
            rec.update(ok=True, rolled_back=True, committed=True,
                       ref=ref2.strip())
            _log(conn, "rollback", pid, "rolled-back", ref=rec["ref"],
                 note="pre=%s files=%s" % (pre[:12], ",".join(files)))
            conn.commit()
            return rec
        except Exception as exc:   # noqa: BLE001 - 回执化
            rec["why"] = "rollback-error:%s:%s" % (type(exc).__name__,
                                                   str(exc)[:120])
            try:
                # 失败落账（ci() ci-error 异常路同款：账面可能也坏了，
                # 回执仍带真因——评审必改 2026-12-02）
                if conn is not None:
                    conn.rollback()
                    _rollback_failed(conn, pid, rec["why"])
                    conn.commit()
            except Exception:   # noqa: BLE001 - 账面也坏了：回执仍带真因
                pass
            return rec
        finally:
            if own and conn is not None:
                try:
                    conn.close()
                except Exception:   # noqa: BLE001
                    pass
    finally:
        _proclock.release(rp, "gate")


def _rollback_failed(conn, pid: str, why: str, note: str = "") -> None:
    """回滚失败也落账（verdict="rollback-failed"，M8-G4 组修评审必改
    2026-12-02）：回程 checkout/add/commit 任一步失败后，真身处于「已恢复
    未提交（或恢复失败）」的中间态——这个状态此前只存在于易失回执，事后
    读账只见 apply 行，「复测红→回滚失败」不可复盘，且无本行时已回滚短路
    （c5e）无从谈起、后续每次 recheck 都重付整套 ci 电池。verdict 是自由
    文本（DDL 只 CHECK stage 枚举），容得下该行；同文件 ci() 的 ci-error
    异常路径本就补账，本函数对齐该惯例。调用方持「gate」锁、conn 在场且
    已过 ensure_log；不 commit——事务边界归调用方（成功路 _log 后
    conn.commit 同段收口）。"""
    _log(conn, "rollback", pid, "rollback-failed",
         note=str(note or why))


def _pre_of(note: str) -> str:
    """apply 账行 note 的 pre=<sha> 坐标提取（12 位短哈希入 note，回程用
    全长不必须——git checkout 接受短哈希）。"""
    for tok in str(note or "").split():
        if tok.startswith("pre="):
            return tok[4:]
    return ""


def _retest_red(c: dict) -> bool:
    """ci() 回执 → 复测是否真跑出了红裁定（recheck 的回滚触发面）。

    判定口径（见 recheck docstring「触发面判定」）：suite/crash 段回执
    **在场且败**才算——段回执只在对应段真跑过时才挂上 rec（锁占用/
    readonly/红线拒收/worktree 建树失败的回执没有段键）；超时按 ci 的
    「超时=红」语义计（rc=None 但 why 为**本模块自产前缀**
    suite-timeout/crash-timeout——「timeout」子串判定已收口：spawn 失败的
    why 原文嵌 OS 错误串，英文 Windows WinError 121 "The semaphore timeout
    period has expired" 照样含 timeout 字样，子串命中会把它误判成真红触发
    自动回滚，拒收≠红被击穿，M8-G4 组修评审必改 2026-12-02）；spawn 失败
    （rc=None 且非超时前缀）没跑出裁定，不触发回滚。"""
    for seg in ("suite", "crash"):
        s = c.get(seg)
        if isinstance(s, dict) and not s.get("ok", True):
            why = str(s.get("why", ""))
            # 前缀匹配只认自产 why（run_suite/run_crash 的 TimeoutExpired
            # 分支产出）；spawn-failed 的 OS 错误串不再被「timeout」子串误判。
            if s.get("rc") is not None or why.startswith(
                    ("suite-timeout", "crash-timeout")):
                return True
    return False


def recheck(root, proposal: dict, conn=None, timeout: int = CI_TIMEOUT) -> dict:
    """apply 后复测闭环（蓝图 §4㊹ 机制行「人审 apply，红即自动回滚」+
    证明口径「自动回滚演示测试」的接线面）：已 apply 的提案重跑 ci()
    （隔离树自 HEAD 建树=已含补丁，盖章幂等），复测红 → **自动**调
    rollback_patch 按账面 pre= 坐标回程（落 rollback 账行）。

    触发前置：ci_log 里本提案的 applied 行在场（没应用过无所谓复测回滚，
    no-apply-record 快速拒——也不付一次全量套）；**已回滚短路**（M8-G3
    组修评审必改 2026-12-02）：ci_log 里已有本提案的 rolled-back 行时直接
    按账面语义回执（state="rolled-back"、why="already-rolled-back"），不
    重跑 ci——rollback 账行只追加、不注销 apply 行，apply 行永远在场，
    没有这道闸时已回滚提案的每次 recheck 都重付整套 ci 电池（suite+crash
    持 gate 锁最长 2×timeout），再以「回滚 commit nothing-to-commit」失败
    收场——红因已被回滚清除，属必然失败不是复测；且红因瞬时消失时会错误
    落到 state="green"（状态混叠）。

    触发面判定（**拒收 ≠ 红**）：只有 suite/crash 段真跑出败裁定才回滚
    （超时按 ci「超时=红」语义计——只认本模块自产前缀 suite-timeout/
    crash-timeout，spawn 失败 why 原文嵌 OS 错误串不被「timeout」子串误判，
    tests 钉 c5h）；锁占用/readonly/红线拒收/spawn 失败没跑出执行裁定——
    不触发回滚，why 如实透传（回滚只由真红触发，不由「没跑成」触发，tests
    钉 c5c）。回滚失败面：rollback_patch 落 rollback-failed 账行（账面可见，
    评审必改 2026-12-02；锁竞争态除外——锁在别人手里，本函数不自持锁不
    越权写账，回执 why 透传）。

    锁：本函数**不自持**——ci()/rollback_patch 各自取放「gate」锁（锁非
    重入，外层再取会同进程自拒）；两段之间的窗口如实登记：回程坐标来自
    账行，rollback_patch 自带 applied 行复验，被并发写面插足时以 why
    失败不静默（坏补丁留真身且账面可见，绝不报绿）。

    回执：{ok, state, proposal_id, ci?, rolled_back, rollback?, why?}——
    复测绿 {ok:True, state:"green", rolled_back:False}；复测红回滚成
    {ok:True, state:"rolled-back", rolled_back:True}；已回滚短路同形但无
    ci 键、why="already-rolled-back"；复测红回滚败/拒收面 {ok:False,
    why=真因}（ci 回执原样挂 rec["ci"]，红不吞）。"""
    pid = str((proposal or {}).get("id") or "")
    files = sorted(dict((proposal or {}).get("files") or {}))
    rec = {"ok": False, "state": "rejected", "proposal_id": pid,
           "rolled_back": False, "why": ""}
    if not pid or not files:
        rec["why"] = "empty-proposal"
        return rec
    rp = _root(root)
    if _readonly(root):
        rec["why"] = "readonly"
        return rec
    own = conn is None
    pre_conn = None
    try:
        if own:
            from . import ledger
            pre_conn = ledger.open_ro(rp / "eco.db")   # 缺库→None，绝不创建
        else:
            pre_conn = conn
        applied = ([r for r in history(pre_conn, pid, "apply")
                    if r["verdict"] == "applied"]
                   if pre_conn is not None else [])
        rolled = ([r for r in history(pre_conn, pid, "rollback")
                   if r["verdict"] == "rolled-back"]
                  if pre_conn is not None else [])
    except Exception as exc:   # noqa: BLE001 - 回执化（复测前置读不炸调用方）
        rec["why"] = "recheck-precheck:%s:%s" % (type(exc).__name__,
                                                 str(exc)[:120])
        return rec
    finally:
        if own and pre_conn is not None:
            try:
                pre_conn.close()
            except Exception:   # noqa: BLE001
                pass
    if not applied:
        rec["why"] = "no-apply-record"
        return rec
    if rolled:
        # 已回滚短路（M8-G3 组修评审必改 2026-12-02，见 docstring「触发前置」）：
        # 账面已有 rolled-back 行 = 闭环已履行，按账面语义回执，不重付 ci
        # 电池、不再撞必然失败的二次回滚，红因瞬时消失也不得混叠成 green。
        rec.update(ok=True, state="rolled-back", rolled_back=True,
                   why="already-rolled-back")
        return rec
    # 复测（ci 自取放「gate」锁；账行由 ci 落——复测过程在 ci_log 可见）
    c = ci(root, proposal, conn=conn, timeout=timeout)
    rec["ci"] = c
    rec["proposal_id"] = c.get("proposal_id", pid)
    if c.get("locked"):
        rec["locked"] = True
        rec["holder"] = c.get("holder")
    if c.get("ok"):
        rec.update(ok=True, state="green", why="")
        return rec
    rec["why"] = c.get("why", "")
    if not _retest_red(c):
        return rec   # 拒收/基础设施面：没跑出裁定，不回滚（why 已透传）
    rb = rollback_patch(root, proposal, conn=conn)
    rec["rollback"] = {"ok": rb.get("ok", False),
                       "committed": rb.get("committed", False),
                       "ref": rb.get("ref", ""), "why": rb.get("why", "")}
    if rb.get("ok"):
        rec.update(ok=True, state="rolled-back", rolled_back=True, why="")
    else:
        # 回滚失败：rollback-failed 账行由 rollback_patch 在锁内自落（本函数
        # 不自持锁、不越权补写）——账面见 rollback-failed 行即知「复测红→
        # 回滚失败」；重试语义保留（回滚失败≠回滚完成，下一次 recheck 重付
        # 电池重试回程，失败态可读不静默）。唯一不落账的失败=锁竞争（回执
        # why 透传，并发行的账行自见）。
        rec["why"] = "recheck-red-rollback-failed:%s" % rb.get("why", "")[:150]
    return rec
