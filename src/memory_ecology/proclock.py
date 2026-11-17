"""proclock —— 四门/维护的进程级锁（「唯一写者」的跨进程防线）。

背景（v17 对照 · 缺口 3）：门可能同时被多个触发源拉起——hermes 内部 cron、
插件 `agent/turn-stopping` 维护、人手 CLI。四门各自幂等（指纹 + 文件状态），
但**并发写同一个 root**（backup → write_atomic → ledger commit）没有跨进程
互斥时仍可能交错出脏状态。

## 互斥机制（质量门②重设计，为什么换了基座）

文件锁（pid+ts+30 分钟判死）被两轮对抗测试证明**修不干净**：
  - 第一轮：check-then-act 双获锁 → O_EXCL 修掉；
  - 第二轮：接管路径 write+回读校验仍有 TOCTOU（W1.verify 与 W2.write 的
    交错窗口），5 轮复现 4 轮双获锁。文件协议要正确需要原子的多步状态机，
    而 Windows 上没有可移植的办法把"判断+接管"做成一个原子动作。

真正的答案是**让操作系统当裁判**：`<name>.guard` 旁路文件上的**字节范围
建议锁**（Windows `msvcrt.locking` / POSIX `fcntl.flock`，与 paths._append_lock
同一套已实测的模式）：
  - 非阻塞 try-lock：拿到 = 本进程持有互斥；拿不到 = 另一班在跑 → locked；
  - **进程死锁自解**（OS 关闭句柄即释放）——30 分钟判死从"正确性机制"降级
    为不需要的东西；半写锁/损坏锁/未来时间戳全部不再是威胁（它们只是证据）；
  - `memories/MEMORY.md.lock` 证据文件照写（pid/ts，health/status 的观测面），
    但**只有持锁者写它**，不存在竞争。

权限类环境故障（guard 打不开/锁目录只读）仍 fail-open 放行并带 `degraded`
标注——锁是保险不是闸门，锁坏了不让四门全停，但必须可见（落账）。

`release` 由调用方在 finally 调：写 released 证据 → 解字节锁 → 关句柄。
pid 复用无绕过路径（release 只解除本进程自己持有的句柄）。

## 路径锁（蓝图 ⑰ · M4-G2-2：EXACT/TREE 作用域泛化）

锁粒度从「一个名字」扩为「一个路径 + 作用域档」：EXACT(P) 只互斥 P 本身，
TREE(A) 互斥 A 的整棵子树。冲突矩阵（唯一要记的东西，test_path_lock_scope_
matrix 逐格钉住）：
  EXACT(P) × EXACT(Q)  冲突 iff P == Q
  EXACT(P) × TREE(A)   冲突 iff P ∈ subtree(A)（A 是 P 的祖先或自身）
  TREE(A)  × TREE(B)   冲突 iff 两子树相交（一方为另一方的祖先或相等）
机制与名字锁同基座（OS 字节锁当裁判），但一个锁拿的是**一组** guard：
每个路径节点一个 guard 目录（normcase+realpath 后 sha256 定名——路径可超长/
含非法字符；锁身份取解析后的真实路径，见下方「路径锁」节边界登记），节点内 `x.guard`（目标互斥位）+ `n0..n{n}.guard`（意图槽位）。
Windows 字节锁只有排他档，意图相容性用槽位仿真：
  - EXACT(P)：拿 x@P，并在每个真祖先节点（父目录…root 含 root）占一个
    空闲槽位——「我下面有东西被锁了」的意图标记；
  - TREE(A)：拿 x@A **加全部槽位**（对子树全权），同样每真祖先占一槽。
槽位间天然相容（各占不同槽），TREE 的全槽独占使「祖先 TREE × 后代任意锁」
必然撞车；兄弟锁只共享槽位——逐格核对即得上矩阵。全程非阻塞、要么全拿
要么全放（无等待即无死锁）；同进程重入由 _PATH_HELD 拒绝。单祖先并发意图
最多 _SLOTS 个，超出按 locked 拒绝（保险丝，不是正确性机制）。
崩溃回收同名字锁（进程死 OS 自解互斥）；死者残留的证据文件由 sweep()
探锁清理——guard 能独占拿到 = 无活持有者，证据即死 residue，只归档观测面、
guard 永不删除。
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from . import paths

STALE_MINUTES = 30   # 仅作 status() 的证据新鲜度口径（互斥本身不依赖它）

# 进程内句柄表：guard 路径 → fd。互斥句柄必须活到 release。
_HELD: dict[str, int] = {}


def lock_dir(root_path) -> Path:
    return Path(root_path) / ".eco" / "locks"


def lock_path(root_path, name: str) -> Path:
    return lock_dir(root_path) / (str(name or "gate").strip() + ".lock")


def guard_path(root_path, name: str) -> Path:
    """互斥旁路文件（字节范围锁的载体）。纯协调物，1 字节，永不删除。"""
    return lock_dir(root_path) / (str(name or "gate").strip() + ".guard")


def _read_holder(p: Path) -> dict:
    try:
        data = json.loads(paths.read_text(p) or "{}")
        return data if isinstance(data, dict) else {}
    except (ValueError, TypeError, OSError):
        return {}


def _payload() -> dict:
    return {"pid": os.getpid(), "ts": paths.now(),
            "host": os.getenv("COMPUTERNAME", "")}


def _mutex_try_lock(g: Path) -> int | None:
    """打开 guard 并尝试非阻塞独占字节锁。→ fd（持有）或 None（被占/打不开）。

    与 paths._append_lock 同款：锁 fd 与证据写 fd 分开（同一 fd 上再写会撞上
    自己的锁）；锁文件永不删除（删了会引入 inode 竞态，见 _append_lock 注释）。
    """
    try:
        fd = os.open(str(g), os.O_RDWR | os.O_CREAT |
                     getattr(os, "O_BINARY", 0), 0o644)
    except OSError:
        return None
    try:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)
        return None


def acquire(root_path, name: str, stale_minutes: float = STALE_MINUTES) -> dict:
    """拿锁（非阻塞）。→ {ok: bool, locked?/degraded?, holder?}。

    **绝不抛**——锁机制的任何故障都不能让四门崩掉。
    `stale_minutes` 保留参数位（v1 文件协议的 30 分钟判死已被 OS 互斥取代，
    只影响 status() 的证据新鲜度口径）。
    """
    key = str(guard_path(root_path, name))
    try:
        lock_path(root_path, name).parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": True, "degraded": "lock-dir-unwritable:%s" % str(exc)[:120]}
    if key in _HELD:
        # 同进程重复 acquire：互斥字节锁按句柄生效，这里直接拒绝
        return {"ok": False, "locked": True, "holder": {"pid": os.getpid()},
                "reason": "already-held-in-process"}
    fd = _mutex_try_lock(Path(key))
    if fd is None:
        # 被占（正常并发）或打不开（权限类）。区分二者：能打开（os.open 返回的
        # 是 int fd，必须用 os.close）= 被占 → locked；打不开 = 权限类 fail-open。
        probe = None
        try:
            probe = os.open(key, os.O_RDWR | os.O_CREAT |
                            getattr(os, "O_BINARY", 0), 0o644)
        except OSError as exc:
            return {"ok": True, "degraded": "guard-unopenable:%s" % str(exc)[:120]}
        finally:
            if probe is not None:
                try:
                    os.close(probe)
                except OSError:
                    pass
        holder = _read_holder(lock_path(root_path, name))
        return {"ok": False, "locked": True,
                "holder": holder or {"detail": "mutex-held"},
                "reason": "another-gate-run-in-progress"}
    # 持有互斥：写证据锁文件（只有持锁者写，无竞争；写不了不挡门）
    try:
        paths.write_atomic(lock_path(root_path, name),
                           json.dumps(_payload(), ensure_ascii=False))
    except OSError:
        pass
    _HELD[key] = fd
    return {"ok": True}


def release(root_path, name: str) -> None:
    """放锁：写 released 证据 → 解字节锁 → 关句柄。**只解除本进程持有的句柄**。"""
    key = str(guard_path(root_path, name))
    fd = _HELD.pop(key, None)
    if fd is None:
        return   # 不是持有者（或已释放）——pid 复用/误调用都到不了这里
    try:
        try:
            paths.write_atomic(lock_path(root_path, name), json.dumps(
                {"pid": os.getpid(), "ts": paths.now(), "released": True,
                 "host": os.getenv("COMPUTERNAME", "")}, ensure_ascii=False))
        except OSError:
            pass   # 证据写不了不挡放锁
        finally:
            if os.name == "nt":
                import msvcrt
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            else:
                import fcntl
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def status(root_path, name: str) -> dict:
    """锁现状（health 只读用，**证据口径**）。

    证据文件显示 held 且 mtime 在 30 分钟内 → 报 held（真实的并发挡门
    以 `gate.lock-blocked` 事件为准）；证据过期/缺失/released → 未持有。
    """
    try:
        return _status_from(lock_path(root_path, name))
    except OSError:
        return {"held": False}


def _status_from(p: Path) -> dict:
    """证据文件 → held 判定（status/status_path 共用，30 分钟新鲜度口径）。"""
    if not p.exists():
        return {"held": False}
    holder = _read_holder(p)
    if holder.get("released"):
        return {"held": False}
    age = None
    days = paths.days_between(str(holder.get("ts") or ""))
    if days is not None:
        age = days * 1440.0
    else:
        try:
            import datetime
            age = (datetime.datetime.now().timestamp() - p.stat().st_mtime) / 60.0
        except OSError:
            age = None
    if age is None or age >= STALE_MINUTES:
        return {"held": False}   # 证据过期 = 持有者已死（OS 已释互斥）
    return {"held": True, "pid": holder.get("pid"), "ts": holder.get("ts"),
            "age_min": round(age, 1)}


# ── 路径锁（蓝图 ⑰ · M4-G2-2）：EXACT/TREE 作用域泛化 ────────────────────
#
# 机制与冲突矩阵见模块 docstring「路径锁」节。节点 guard 目录布局：
#   paths/<sha256(realpath)[:20]>/  内含 x.guard（目标互斥位）、
#   n0..n<_SLOTS-1>.guard（意图槽位）、holder.lock（证据，仅持有者写）。
# 两条如实登记的边界（评审必改，消费方知情）：
#   · **无 GC、单调增长**：guard/节点目录永不删除——guard 文件的删除存在
#     「open 后、lock 前被删」竞态窗口（两进程各持新旧 inode = 互斥失效），
#     sweep 只归档证据文件。路径锁把观测面扩成「历史用过的路径全集」的
#     节点目录 + guard 文件（量级小、无回收）；规模治理留给未来带协议的
#     清理，此处只登记代价不硬凑。
#   · **fail-closed 与名字锁面语义分叉**：guard 权限类故障在本面报
#     {ok:False, locked, reason:'path-locked'}（名字锁面 acquire() 的
#     degraded 是 fail-open 放行）——消费方须把 locked=True 当「此刻拿
#     不到」处理，不得复用名字锁 degraded 语义。

_SLOTS = 16                    # 单节点意图槽位上限（并发子锁保险丝）
_SCOPES = ("exact", "tree")

# 进程内路径锁句柄表：scope\x00normpath → {"fds": [(guard, fd)...],
# "evidence": Path}。同名字锁的 _HELD：防同进程重入 + release 的解锁凭据。
_PATH_HELD: dict[str, dict] = {}


def _norm_pair(root_path, path) -> tuple[str, str]:
    """(root, path) 统一 normcase+realpath（Windows 大小写不敏感入键）。
    path 为相对路径时按 root 解析。**用 realpath 不用 abspath**（评审必改）：
    junction/symlink 只按字面路径判定时，同一真实文件可经「root 内链接指向
    root 外目录」绕过 path-outside-root 防线、并持第二把字面路径不冲突的
    锁——锁身份必须取解析后的真实路径，字面不同、真实相同的两个路径落
    同一节点目录，互斥与越界防线都对真实文件成立。"""
    root_n = os.path.normcase(os.path.realpath(str(root_path)))
    p = str(path or "")
    if not os.path.isabs(p):
        p = os.path.join(root_n, p)
    return root_n, os.path.normcase(os.path.realpath(p))


def _node_dir(root_path, norm: str) -> Path:
    tag = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:20]
    return lock_dir(root_path) / "paths" / tag


def _slot_paths(node: Path) -> list[Path]:
    return [node / ("n%d.guard" % i) for i in range(_SLOTS)]


def _unlock_all(held: list[tuple[Path, int]]) -> None:
    """逆序解锁并关全部句柄（回收/放锁共用；单条失败不挡其余）。"""
    for _g, fd in reversed(held):
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass


def acquire_path(root_path, path, scope: str = "exact") -> dict:
    """路径锁（非阻塞）。scope="exact" 只互斥 path 本身；"tree" 互斥整棵
    子树。返回契约与 acquire() 同形：{ok:True} / {ok:False, locked, holder,
    reason} / {ok:True, degraded}。越界路径（root 之外）与未知档位
    fail-closed 拒绝；相对路径按 root 解析；锁身份取 **realpath**（junction/
    symlink 解析后入键——root 内链接指向 root 外的路径按真实位置判越界，
    同一真实文件字面路径不同也落同一节点，见 _norm_pair）。**边界披露**：
    guard 权限类故障在本面 fail-closed 报 path-locked，与名字锁面
    acquire() 的 degraded fail-open 语义分叉（见上方边界登记注释）。
    **绝不抛**。"""
    if scope not in _SCOPES:
        return {"ok": False, "reason": "bad-scope", "scope": str(scope)}
    root_n, p = _norm_pair(root_path, path)
    if p != root_n and not p.startswith(root_n + os.sep):
        return {"ok": False, "reason": "path-outside-root", "path": str(path)}
    key = scope + "\x00" + p
    if key in _PATH_HELD:
        # 同进程重复 acquire：字节锁按句柄系统级生效，直接拒绝（同 acquire）
        return {"ok": False, "locked": True, "holder": {"pid": os.getpid()},
                "reason": "already-held-in-process"}
    # 真祖先链：父目录 → … → root（含 root 自身；path==root 时为空）
    ancestors: list[str] = []
    cur = os.path.dirname(p)
    while cur == root_n or cur.startswith(root_n + os.sep):
        ancestors.append(cur)
        if cur == root_n:
            break
        cur = os.path.dirname(cur)
    node = _node_dir(root_path, p)
    try:
        for d in [node] + [_node_dir(root_path, a) for a in ancestors]:
            d.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": True, "degraded": "lock-dir-unwritable:%s" % str(exc)[:120]}
    held: list[tuple[Path, int]] = []
    # ① 目标互斥位；TREE 追加全槽位独占（对子树全权，撞掉后代一切意图）
    guards = [node / "x.guard"]
    if scope == "tree":
        guards += _slot_paths(node)
    for g in guards:
        fd = _mutex_try_lock(g)
        if fd is None:
            _unlock_all(held)
            holder = _read_holder(node / "holder.lock")
            return {"ok": False, "locked": True,
                    "holder": holder or {"detail": "mutex-held"},
                    "reason": "path-locked"}
        held.append((g, fd))
    # ② 每个真祖先占一个空闲槽位（意图标记；槽满 = 并发意图超保险丝）
    for a in ancestors:
        got = None
        for s in _slot_paths(_node_dir(root_path, a)):
            fd = _mutex_try_lock(s)
            if fd is not None:
                got = (s, fd)
                break
        if got is None:
            _unlock_all(held)
            return {"ok": False, "locked": True,
                    "holder": {"detail": "intent-slots-exhausted"},
                    "reason": "path-locked"}
        held.append(got)
    # ③ 证据（只有持锁者写，无竞争；写不了不挡锁）
    evidence = node / "holder.lock"
    try:
        paths.write_atomic(evidence, json.dumps(
            dict(_payload(), path=p, scope=scope), ensure_ascii=False))
    except OSError:
        pass
    _PATH_HELD[key] = {"fds": held, "evidence": evidence}
    return {"ok": True}


def release_path(root_path, path, scope: str = "exact") -> dict:
    """放路径锁：写 released 证据 → 逆序解全部 guard → 关句柄。
    只解除本进程持有的锁（句柄表为准）；返回状态 dict 绝不静默（评审必改：
    scope 与 acquire 不一致曾静默 no-op——持锁条目泄漏，同进程重取
    already-held-in-process 永久卡死）。句柄未命中时按 path 试另一档兜底
    （acquire tree / release 缺省 exact 的误用面），仍无 → {ok:False,
    not-held}；未知档位 → {ok:False, bad-scope}。句柄表是唯一凭据，不存
    在「放掉别人的锁」。"""
    if scope not in _SCOPES:
        return {"ok": False, "reason": "bad-scope", "scope": scope}
    _root_n, p = _norm_pair(root_path, path)
    entry = _PATH_HELD.pop(scope + "\x00" + p, None)
    if entry is None:
        other = next((s for s in _SCOPES if s != scope), None)
        entry = _PATH_HELD.pop(other + "\x00" + p, None)
        if entry is None:
            return {"ok": False, "reason": "not-held", "path": p,
                    "scope": scope}
        scope = other
    try:
        paths.write_atomic(Path(entry["evidence"]), json.dumps(
            dict(_payload(), released=True, path=p, scope=scope),
            ensure_ascii=False))
    except OSError:
        pass   # 证据写不了不挡放锁
    _unlock_all(entry["fds"])
    return {"ok": True, "path": p, "scope": scope}


def status_path(root_path, path, scope: str = "exact") -> dict:
    """路径锁现状（health 只读用，证据口径同 status()）。"""
    if scope not in _SCOPES:
        return {"held": False}
    _root_n, p = _norm_pair(root_path, path)
    try:
        return _status_from(_node_dir(root_path, p) / "holder.lock")
    except OSError:
        return {"held": False}


def sweep(root_path) -> dict:
    """崩溃回收（stale lease 清理）：扫全部证据文件（名字锁 `<name>.lock`
    + 路径锁 `paths/*/holder.lock`），逐份探其 guard——字节锁能独占拿到
    = 持有者已死（OS 早已放锁），证据即死 residue → 改名归档；探锁失败
    = 活持有者在场（含本进程自己），零误伤。互斥正确性不依赖本函数
    （进程死 OS 自解），回收的只是观测面残留；guard 永不删除、证据也不
    物理删除（红线 1：改名 `.swept` 后 glob/exists 均不再命中，天然幂等）。"""
    base = lock_dir(root_path)
    pairs: list[tuple[Path, Path]] = []
    try:
        for ev in base.glob("*.lock"):
            pairs.append((ev, ev.with_name(ev.name[:-len(".lock")] + ".guard")))
        pdir = base / "paths"
        if pdir.is_dir():
            for d in sorted(pdir.iterdir()):
                ev = d / "holder.lock"
                if ev.exists():
                    pairs.append((ev, d / "x.guard"))
    except OSError as exc:
        return {"ok": True, "degraded": "sweep-scan:%s" % str(exc)[:120]}
    removed: list[str] = []
    kept = 0
    for ev, guard in pairs:
        fd = _mutex_try_lock(guard)
        if fd is None:
            kept += 1   # 活持有者在场，证据是它的观测面，不动
            continue
        _unlock_all([(guard, fd)])
        try:
            # 红线 1（核心包零物理删除）：死 residue 证据改名 `.swept` 归档
            # 而非 unlink——os.replace 原子覆盖（绝不先删后改），改名后
            # `*.lock` glob 与 holder.lock exists 均不再命中，天然幂等。
            os.replace(ev, ev.with_name(ev.name + ".swept"))
            removed.append(str(ev))
        except OSError:
            kept += 1
    return {"ok": True, "removed": len(removed), "kept": kept,
            "removed_paths": removed}
