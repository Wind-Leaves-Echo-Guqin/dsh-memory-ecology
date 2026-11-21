"""backup —— eco backup/restore 恢复演练（蓝图 ⑰ · M5-G3-3）。

挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4⑰ 目标行「eco backup/restore 演练」
+ 上限表 ⑰ 证明口径「**恢复演练 diff 为空**」。

## 口径（先说清边界，再做机制）

- **快照 = 全根字节真相**（memories/ + eco.db + .eco/root.json + circles.json
  + configs/ + packs/ + .eco/catalog/），**排除面**只收协调物与瞬态：
  `.eco/backups/`（快照自身，防嵌套）、`.eco/locks/`（proclock guard/证据，
  纯协调物——恢复它们没有意义，字节锁按句柄生效）、`*.appendlock`
  （paths._append_lock 的旁路锁，「备份跳过它」是既有约定）、`*.tmp`
  （write_atomic 残影）、`eco.db-wal/-shm`（WAL 瞬态）、`.write-probe.*`。
  派生视图 catalog **进**快照：物化虽可重跑，但快照面少一个例外，「恢复后
  与快照逐字节全等」的口径就少一个豁免。
- **db 走 sqlite3 backup API**（paths.connect 持「gate」锁的 rw 打开作源）：
  出的是 checkpoint 过的一致页快照，不靠文件级复制 db+wal 拼一致——WAL 模式
  下已提交帧可以还躺在 -wal 里，文件级复制会丢（实测：ro 连接能读到仅在
  -wal 里的已提交行）。db 不存在（从未落账的根）如实记 `db: null`。
- **diff 口径**：manifest 登记的每个相对路径，在根下逐字节 sha256 全等
  （missing/differ 都算不等）∧ 根下无快照外多余文件（extras 空）。两者都空
  = `diff 为空`。db 的字节口径是 **checkpoint 后**的形态：对活跃根先 diff
  可能因未 checkpoint 的帧在 wal 里而报 differ——那是如实（恢复后 wal 已
  清零、db 落回 checkpoint 字节，diff 才为空）。
- **restore 纪律**：写前五道预检全过才动第一笔（manifest 形与路径越界——
  含 Windows 盘符段/保留设备名段，PurePosixPath 语义下判非绝对而 Windows
  拼接语义会整体越界 → 快照完整性逐文件哈希 → schema 版本 guard → 根写
  自证 → 目标路径上的 symlink/junction 拒收），任一拒绝 = 零写入；写全程
  持 proclock「gate」锁（与四门/dream 同一把单写者锁），锁面 **fail-closed**
  ——四门的 degraded 放行是「锁是保险不是闸门」，restore 是整根覆写维护
  操作，撕裂的 restore 比 refused 的 restore 贵得多，语义分叉如实登记
  （与 proclock.acquire_path 的 fail-closed 同款先例）。
- **reparse 面（symlink/junction）**：快照/restore/diff 三面同一排除口径
  ——遍历不跟进 reparse 目录、reparse 文件不收录（os.walk 的 followlinks=
  False 只挡 symlink **不挡 junction**，实测跟进；跟进即把根外字节拷进快照
  = 快照面越界读），restore 写回前逐 manifest 路径核对中间分量与叶子，
  在场即拒（fail-closed 零写入）。边界如实登记：junction 判定用
  os.path.isjunction（Python ≥3.12），3.11 上该面留缺口（islink 照挡）。
- **快照保留/轮转（接线批前定界，评审必改 2026-11-21）**：`SNAPSHOT_KEEP=5`
  ——每次快照**成功落 manifest** 后轮转 `.eco/backups/`：按目录名字典序
  （stamp_ms 定长前缀，字典序即时间序）留最新 5 份、其余整目录移除（含无
  manifest 的撕裂残骸——restore 拒收态不值得保留）。删除的只是快照宿主里
  的**副本**（协调物面，非 memories 活树——红线 1 分域口径与 keyring 销钥
  unlink 例外同款，test_core 钉子按 backup.py + 局部名放行这一处）；快照
  **中途失败不清理**：撕裂目录如实带路径上报，下一次成功快照的轮转把它
  按龄出局——失败面绝不删，与「只进不出」纪律同源。演练沙盒边界不变：
  一律保留（缺省系统临时目录，`work_dir=` 可指定宿主），清理归调用方。
- **红线兑现**：restore 只覆写/新建，**绝不 unlink**——损伤期多出的文件走
  extras 上报不动手；残留 `-wal/-shm` 用**零字节覆写**清掉（不删文件）。
  零字节 WAL 合法（无帧即无回放）；不清的后果是真实的：旧 -wal 里的有效帧
  在下次打开时按帧回放（实测 ro 连接可读仅在 -wal 里的已提交行），会把损伤
  期的页影盖回恢复后的库。垃圾 -wal 实测会被 SQLite 校验拒收，但「有效旧帧」
  这条路防不住，必须主动清。
- **审计边界（如实登记）**：ACTIONS 枚举是 CHECK 世代冻结的事实源（ledger.py，
  sys 账写入点须显式收编），本批不动 ledger.py——restore **不落 ledger_events
  行**，回执由返回值承担；CLI 接线（`eco backup/restore` 子命令）与
  run_tests/CHANGELOG/蓝图登记随收尾批，本批白名单只有本文件与 test_backup.py。
- **vault 根**：字节级快照对 vault 天然透明（密文进、密文出，密钥面照旧）；
  `vault.key` 照常入快照（丢了它 = 密文全部不可解），POSIX 下按 manifest
  登记的 mode 复原权限（0600 不放宽）；快照内含密钥 = 机密性与根同域，
  **不是**离线备份的替代（KEY_HEADER 的「离线备份一份」口径不变）。

## 演练（`drill` / 脚本面）

`drill(root)` = 真根**只读**复制一份沙盒（「gate」锁内复制 = 一致态），沙盒里
跑完整周期：snapshot → 三形损伤（文本损坏 / db 字节损坏 / 文件缺失）→
restore → diff。要求 diff 为空（上限表 ⑰）∧ 真根零写入（复制前后哈希清单
由调用方对账，见 test_backup.py）。

**演练自身也零删除**：文件缺失损伤用 `os.replace` 把沙盒内的 md **迁出**到
沙盒宿主的 `damaged/` 暂存点（字节仍在，可对账）——不是 unlink；沙盒一律
**保留不清理**（缺省在系统临时目录，`work_dir=` 可指定宿主），清理归调用方
——核心包零物理删除调用是 test_core 红线钉子（test_no_unlink_of_memories_
anywhere）的全局性质，快照/恢复/演练都是「只进不出」纪律的同源兑现；本模块
唯一的物理删除点 = 上一条**快照轮转**（只删 `.eco/backups/` 副本目录，钉子
有限定放行），失败面与演练面零删除。脚本面：

    python -m memory_ecology.backup --root <path> [--work-dir DIR]

exit 0 = 演练过（回执 JSON 打 stdout，含沙盒路径）；exit 1 = 演练红。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path, PurePosixPath

from . import paths, proclock
from .root import Root, SCHEMA_VERSION

MANIFEST_SCHEMA = 1
BACKUP_DIR = ".eco/backups"        # 快照宿主（根内相对路径，posix 形）
MANIFEST_NAME = "manifest.json"
DATA_DIR = "data"                  # 快照载荷子目录（manifest 与 payload 分离）
DB_NAME = "eco.db"                 # 与 root.Root.db 同名（root.py:107）
WAL_SUFFIXES = ("-wal", "-shm")    # restore 后必须清零的库旁瞬态
CORRUPT_MARKER = b"\n# drill-corruption\n"   # 演练文本损伤标记（确定性）
SNAPSHOT_KEEP = 5                  # 快照保留份数（轮转策略，见模块 docstring）

# 排除口径的真源：快照遍历 / diff 的 extras 遍历 / 演练沙盒 copytree 三个消费
# 面共用同一组谓词，改口径只改这里（三面漂移 = diff 口径自相矛盾）。
EXCLUDE_REL_DIRS = (BACKUP_DIR, ".eco/locks")
EXCLUDE_SUFFIXES = (".appendlock", ".tmp")
EXCLUDE_EXACT = (DB_NAME + "-wal", DB_NAME + "-shm")

# manifest 段校验的 Windows 越界面（_rel_ok 的两份词表，见其 docstring）：
# 盘符段 = ^[A-Za-z]:（'C:/x.md' 盘符绝对 / 'C:foodir/x.md' 盘符相对同防）；
# 保留设备名 = 经典 DOS 设备（stem 比对，'CON.md' 与 'CON' 同判）。
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_WINDOWS_RESERVED = frozenset(
    ["CON", "PRN", "AUX", "NUL"]
    + ["COM%d" % i for i in range(1, 10)]
    + ["LPT%d" % i for i in range(1, 10)])


def _is_reparse(p: Path) -> bool:
    """路径项是否为 symlink/junction（reparse 面，见模块 docstring）。

    islink 全平台判 symlink；junction 是 Windows 特有的 reparse 点，CPython
    ≥3.12 的 os.path.isjunction 才判（本仓 requires-python ≥3.11——3.11 上
    该半面如实降级，islink 照挡，缺口登记在模块 docstring）。"""
    if os.path.islink(p):
        return True
    isj = getattr(os.path, "isjunction", None)
    return bool(isj) and bool(isj(p))


def _excluded_dir(rel_parts: tuple[str, ...]) -> bool:
    """相对路径（posix parts）是否命中排除目录（目录前缀精确匹配——按相对
    路径不按裸目录名，`memories/detail/backups` 这类同名目录**不**误伤）。"""
    r = "/".join(rel_parts)
    return any(r == e or r.startswith(e + "/") for e in EXCLUDE_REL_DIRS)


def _excluded_file(name: str) -> bool:
    return (name.endswith(EXCLUDE_SUFFIXES) or name in EXCLUDE_EXACT
            or name.startswith(".write-probe."))


def _iter_root_files(root_path: Path, *, include_db: bool):
    """根内全部常规文件的确定序遍历（排除口径见模块 docstring）。

    `include_db=False` 给 snapshot 的走查（db 经 backup API 单独处理）；diff
    的对账与 extras 遍历要看到 db，用 True。reparse 项（symlink/junction）
    三面同口径不收录：目录不跟进——os.walk 的 followlinks 缺省 False 只挡
    symlink，**junction 会被跟进**（实测），跟进即把根外字节拷进快照；文件
    也不收录——is_file() 跟随链接，reparse 文件的 read_bytes 读的是链接
    目标（快照面越界读的另一半）。断链/非常规文件跳过。
    """
    rp = Path(root_path)
    for dirpath, dirnames, filenames in os.walk(rp):
        rel = Path(dirpath).relative_to(rp)
        parts = rel.parts if str(rel) != "." else ()
        dirnames[:] = sorted(d for d in dirnames
                             if not _excluded_dir(parts + (d,))
                             and not _is_reparse(Path(dirpath) / d))
        for name in sorted(filenames):
            if _excluded_file(name):
                continue
            if not include_db and name == DB_NAME and str(rel) == ".":
                continue
            f = Path(dirpath) / name
            if f.is_file() and not _is_reparse(f):
                yield f


def _sha256_bytes(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def _as_root(root) -> Root:
    return root if isinstance(root, Root) else Root(root)


def _rel_ok(rel: str) -> bool:
    """manifest 路径校验：相对、posix 形、无越界段。manifest 是盘上 JSON，
    手改/损坏时 restore 必须 fail-closed 而不是照着写（root._SAFE_ID 同精神）。

    Windows 盘符段与保留设备名段同样拒（评审必改 2026-11-21）：PurePosixPath
    语义下 'C:/x.md'、'C:foodir/x.md' 判**非**绝对、'..' 不在 parts、str 全等
    ——校验全过；而 Windows 拼接语义里带盘符的段整体替换基底
    （Path('root')/'C:/x.md' → 'C:/x.md'，实测），手植 manifest 即可让
    verify 任意根外读、restore 覆写根外任意路径。校验与平台无关（POSIX 上
    这些段拼不出根外路径也一并拒——fail-closed 不看宿主）。保留设备名段
    （CON/NUL/COM1…，取首段点号前的 stem 大写比对）顺带拒：还原写出落到
    设备名的越界面一并封死；POSIX 上合法文件名撞设备名的条目会被误拒——
    快照/恢复是维护操作，误拒（零写入、可查）比误放（根外覆写）便宜。"""
    if not rel or "\\" in rel or rel.startswith("/"):
        return False
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts or str(p) != rel:
        return False
    for seg in p.parts:
        if _WINDOWS_DRIVE_RE.match(seg):
            return False
        if seg.split(".")[0].upper() in _WINDOWS_RESERVED:
            return False
    return True


def _load_manifest(snapshot_dir: Path):
    """读 manifest → (dict, None) 或 (None, 拒收回执)。路径段校验在这里。"""
    mp = Path(snapshot_dir) / MANIFEST_NAME
    if not mp.is_file():
        return None, {"ok": False, "reason": "manifest-missing",
                      "manifest": str(mp)}
    try:
        man = json.loads(paths.read_text(mp) or "{}")
    except (ValueError, TypeError):
        return None, {"ok": False, "reason": "manifest-corrupt",
                      "manifest": str(mp)}
    if not isinstance(man, dict) or man.get("schema") != MANIFEST_SCHEMA:
        return None, {"ok": False, "reason": "manifest-schema",
                      "manifest": str(mp)}
    files = man.get("files")
    if not isinstance(files, list) or not files:
        return None, {"ok": False, "reason": "manifest-empty-files",
                      "manifest": str(mp)}
    for e in files:
        if not isinstance(e, dict) or not _rel_ok(str(e.get("path") or "")):
            return None, {"ok": False, "reason": "bad-manifest-path",
                          "path": e.get("path") if isinstance(e, dict) else None,
                          "manifest": str(mp)}
    return man, None


# ── 快照 ──────────────────────────────────────────────────────────────

def _prune_snapshots(host: Path) -> list[str]:
    """快照宿主轮转：留最新 SNAPSHOT_KEEP 份，更旧的整目录移除——含无
    manifest 的撕裂残骸（restore 拒收态不值得保留；中途失败的 snapshot
    不自删，靠这里的按龄出局收口，见模块 docstring「快照保留/轮转」）。

    只动 host（= `<root>/.eco/backups/`，协调物面）下的**副本目录**——
    memories 活树绝不删（红线 1 的分域口径与 keyring 销钥 unlink 例外同款；
    test_core 钉子按 backup.py + 局部名放行这一处）。目录名是 stamp_ms
    （定长零垫前缀 ±序号）字典序即时间序。删除失败（占用/权限）的目录
    跳过留场，下轮再试——轮转绝不挡快照成功，返回本轮移除的目录名。"""
    keep = SNAPSHOT_KEEP
    try:
        kids = [d for d in sorted(host.iterdir()) if d.is_dir()]
    except OSError:
        return []
    removed: list[str] = []
    for old_snap_dir in kids[:-keep] if len(kids) > keep else []:
        try:
            shutil.rmtree(old_snap_dir)
        except OSError:
            continue
        removed.append(old_snap_dir.name)
    return removed


def snapshot(root) -> dict:
    """全根快照 → `<root>/.eco/backups/<stamp_ms>/`（manifest 最后写，撕裂
    快照 = manifest 缺席，restore 拒收）；成功后按 SNAPSHOT_KEEP 轮转宿主
    （见模块 docstring「快照保留/轮转」）。

    回执：{ok, dir, files, db, pruned?, degraded?}；被写者挡（另一班持
    「gate」）→ {ok:false, locked:true, ...} 零写入；中途 IO 失败 →
    {ok:false, reason:"snapshot-io-failed", dir:<撕裂目录>, ...} 收回执不冒
    栈（库内公开原语契约，drill 同款），撕裂目录（无 manifest）不清理、
    如实带路径上报，下一次成功快照的轮转把它按龄出局。快照是读操作，
    readonly 根照常可备（抢救损坏根正是它的用途）——自证失败不挡快照，
    只挡 restore。
    """
    root = _as_root(root)
    rp = root.path
    if not rp.is_dir():
        return {"ok": False, "reason": "root-missing", "root": str(rp)}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress"}
    dest: Path | None = None
    files: list[dict] = []
    try:
        import sqlite3
        stamp = paths.stamp_ms()   # 同毫秒连拍取序号后缀（不换戳——可预测）
        dest = rp / BACKUP_DIR / stamp
        seq = 0
        while dest.exists():
            seq += 1
            dest = rp / BACKUP_DIR / ("%s-%d" % (stamp, seq))
        db_tracked = False
        # ① db：backup API 一致页快照（持锁 rw 打开作源，独占写者槽内安全）。
        if root.db.is_file():
            dst_path = dest / DATA_DIR / DB_NAME
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            src = paths.connect(root.db)
            try:
                dst = sqlite3.connect(str(dst_path))
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
            db_tracked = True
        # ② 走查复制其余真相（db 已在 ① 处理，走查跳过它）。
        for f in _iter_root_files(rp, include_db=False):
            rel = f.relative_to(rp).as_posix()
            data = f.read_bytes()
            paths.write_atomic_bytes(dest / DATA_DIR / rel, data)
            files.append({"path": rel, "sha256": _sha256_bytes(data),
                          "bytes": len(data),
                          "mode": stat.S_IMODE(f.stat().st_mode)})
        if db_tracked:
            data = (dest / DATA_DIR / DB_NAME).read_bytes()
            files.append({"path": DB_NAME, "sha256": _sha256_bytes(data),
                          "bytes": len(data),
                          "mode": stat.S_IMODE((dest / DATA_DIR / DB_NAME)
                                               .stat().st_mode)})
        files.sort(key=lambda e: e["path"])
        # ③ manifest 自述元数据（root.json 只作 info 读，解析失败不挡快照）。
        try:
            meta = json.loads(paths.read_text(root.meta_path) or "{}")
            if not isinstance(meta, dict):
                meta = {}
        except (ValueError, TypeError):
            meta = {}
        man = {"schema": MANIFEST_SCHEMA, "created_at": paths.now(),
               "root_id": meta.get("root_id"),
               "root_schema_version": meta.get("schema_version"),
               "db": DB_NAME if db_tracked else None,
               "excluded": {"dirs": list(EXCLUDE_REL_DIRS),
                            "suffixes": list(EXCLUDE_SUFFIXES),
                            "names": list(EXCLUDE_EXACT)},
               "files": files}
        paths.write_atomic(dest / MANIFEST_NAME,
                           json.dumps(man, ensure_ascii=False, indent=2))
        # manifest 必须是快照内最后落盘的写（屏障后回执才成立）：撕裂快照的
        # 形态 = manifest 缺席/残缺 → restore 的 manifest-missing/corrupt 拒收。
        paths.sync_writes()
        # ④ 轮转（只删 .eco/backups/ 副本目录——本模块唯一物理删除点）。
        pruned = _prune_snapshots(rp / BACKUP_DIR)
        out = {"ok": True, "dir": str(dest), "files": len(files),
               "db": db_tracked, "root_id": meta.get("root_id")}
        if pruned:
            out["pruned"] = pruned
        if lock.get("degraded"):
            out["degraded"] = lock["degraded"]   # 锁降级放行必须可见
        return out
    except Exception as exc:  # noqa: BLE001 - 库内公开原语收回执不冒栈（drill 同款）
        # 失败面零清理：撕裂快照目录（无 manifest → restore 拒收）如实带
        # 路径上报，轮转（下一次成功快照）按龄出局——失败路径绝不引入删除。
        return {"ok": False, "reason": "snapshot-io-failed",
                "detail": "%s:%s" % (type(exc).__name__,
                                     str(exc)[:160] or "-"),
                "dir": str(dest) if dest is not None else None,
                "files": len(files)}
    finally:
        proclock.release(rp, "gate")


def verify_snapshot(snapshot_dir) -> dict:
    """快照完整性：manifest 逐文件重算 sha256。restore 写前必过这道闸。
    读失败（OSError）如实计 error 不抛——「读不了」是完整性不成立，不是
    验证通过。"""
    man, refuse = _load_manifest(snapshot_dir)
    if refuse:
        return dict(refuse, checked=0)
    errors = []
    for e in man["files"]:
        f = Path(snapshot_dir) / DATA_DIR / e["path"]
        if not f.is_file():
            errors.append({"path": e["path"], "status": "missing"})
            continue
        try:
            landed = f.read_bytes()
        except OSError as exc:
            errors.append({"path": e["path"],
                           "status": "unreadable:%s" % str(exc)[:80]})
            continue
        if _sha256_bytes(landed) != e["sha256"]:
            errors.append({"path": e["path"], "status": "hash-mismatch"})
    return {"ok": not errors, "checked": len(man["files"]), "errors": errors}


# ── 恢复 ──────────────────────────────────────────────────────────────

def _reparse_in_target(rp: Path, rel: str) -> str | None:
    """restore 第五道预检的本体：manifest 相对路径自根而下，中间分量任一
    symlink/junction（或叶子在场且是 reparse 项）→ 返回首个命中项的根内
    posix 路径；干净路径返回 None。写穿 reparse 项 = 根外覆写（junction 实测
    被 os.walk 跟进、is_file/read_bytes 跟随链接），快照面已排除 reparse，
    损伤期多出来的 reparse 项在这里拦成零写入。"""
    p = PurePosixPath(rel)
    cur = rp
    for seg in p.parts[:-1]:
        cur = cur / seg
        if _is_reparse(cur):
            return cur.relative_to(rp).as_posix()
    leaf = rp / Path(*p.parts)
    if os.path.lexists(leaf) and _is_reparse(leaf):
        return rel
    return None


def _zero_wal(root_path: Path) -> list[str]:
    """把已存在的 -wal/-shm 覆写为零字节（**不 unlink**，红线 1）。只动
    非空文件（空文件重覆写是纯浪费）；返回本轮清零的文件名。"""
    out = []
    for sfx in WAL_SUFFIXES:
        p = Path(root_path) / (DB_NAME + sfx)
        if p.is_file() and p.stat().st_size > 0:
            paths.write_atomic_bytes(p, b"")
            out.append(DB_NAME + sfx)
    return out


def restore(root, snapshot_dir) -> dict:
    """把快照逐文件写回根（字节真相，含 db）。写前五道预检（manifest →
    完整性 → schema guard → 根写自证 → 目标路径 reparse 拒收）任一拒绝即
    零写入；写全程持「gate」锁且锁面 fail-closed（语义分叉见模块
    docstring）。只覆写/新建，绝不 unlink（红线 1）；db 旁残留 -wal/-shm
    零字节覆写清掉（见模块 docstring「红线兑现」）。restore 幂等：对已恢复
    的根重跑 changed=0。多文件 restore 不是单事务（⑰ 的「多文件操作单事务
    化」是独立目标行，本批不越界）——中途 IO 失败收回执不冒栈（written/
    changed 记已写面，interrupted 如实标注），**重跑 restore 即收敛**（幂等
    + 写前预检重验），中断态不假装一致。"""
    root = _as_root(root)
    rp = root.path
    written = changed = 0
    try:
        man, refuse = _load_manifest(snapshot_dir)
        if refuse:
            return refuse
        ver = verify_snapshot(snapshot_dir)
        if not ver["ok"]:
            # verify 自身的拒绝（manifest 面已在上方拒过，这里是竞态兜底）也要
            # 带全原因，不给 errors 留 None。
            return dict(ver, reason=ver.get("reason", "snapshot-integrity"))
        # schema 版本 guard（⑰）：老 schema 快照回放到新代码必拒。root.json 损坏
        # 的快照（schema_version=None）不在此拒——恢复字节真相不猜 schema，
        # root.open 的自证仍会兜底。
        msv = man.get("root_schema_version")
        if msv is not None and msv != SCHEMA_VERSION:
            return {"ok": False, "reason": "schema-mismatch",
                    "snapshot": str(msv), "root": SCHEMA_VERSION}
        if not rp.is_dir():
            return {"ok": False, "reason": "root-missing", "root": str(rp)}
        cert = Root(rp).open()
        if cert.readonly:
            return {"ok": False, "readonly": True, "reason": cert.reason,
                    "root": str(rp)}
        # 第五道预检（reparse 面）：目标路径上的中间分量与叶子在场的
        # symlink/junction 一律拒——写穿它们 = 根外覆写（security 加固，
        # 评审必改 2026-11-21）。零写入预检，与 manifest 面同层 fail-closed。
        for e in man["files"]:
            bad = _reparse_in_target(rp, str(e["path"]))
            if bad:
                return {"ok": False, "reason": "reparse-in-target-path",
                        "path": bad}
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {"ok": False, "locked": True, "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress"}
        if lock.get("degraded"):
            # restore 的 fail-closed：锁降级 = 无法与写者互斥，整根覆写宁可拒。
            proclock.release(rp, "gate")
            return {"ok": False, "reason": "lock-degraded",
                    "degraded": lock["degraded"]}
        try:
            # db 旁瞬态清零（覆写不 unlink）——**写回之前**（清零在 db 字节写
            # 回之前是唯一任一时刻盘面自洽的序：旧 db+空 wal → 新 db+空 wal，
            # 两个盘面 ro 读者都读得通；清晚了就开出「新 db+旧 wal」窗口，并
            # 发 ro 读者会把旧帧回放到新库页上——本注释是此窗唯一风险登记，
            # 2026-11-21 评审必改改正（原注释把机理写反）。restore 持 gate 锁，
            # 窗口内无其他写者，清早不会引入新帧。quick_check 的 ro 打开会
            # 重建 -shm（实测 131KB 索引）——shm 清零做两遍（check 前后各一遍），
            # 最终盘面归零；quick_check 只读不写库字节，diff 口径不破。
            neutralized: list[str] = []
            neutralized += _zero_wal(rp)
            unchanged = []
            warnings = []
            for e in man["files"]:
                data = (Path(snapshot_dir) / DATA_DIR / e["path"]).read_bytes()
                tgt = rp / Path(e["path"])
                if tgt.is_file():
                    if tgt.read_bytes() == data:
                        unchanged.append(e["path"])
                    else:
                        changed += 1
                else:
                    changed += 1
                paths.write_atomic_bytes(tgt, data)
                written += 1
                # POSIX 权限复原（vault.key 0600 等）：write_atomic 落盘是宽权限
                # 644，覆写密钥文件等于放宽——manifest 登记的 mode 必须复原。
                # Windows chmod 只碰只读位，语义不同（vault 同款分平台如实登记），
                # 跳过；复原失败入 warnings 不静默。
                if os.name == "posix":
                    try:
                        os.chmod(tgt, int(e.get("mode", 0o644)))
                    except OSError as exc:
                        warnings.append({"path": e["path"],
                                         "why": "chmod:%s" % str(exc)[:80]})
            paths.sync_writes()   # 整根覆写的持久化屏障（合批 fsync 语义见 paths）
            # 恢复后库自证：ro 打开跑 quick_check。打不开如实报 skipped，不假装通过；
            # skipped 档升 degraded 旗标、quick_check 实测损坏串折叠进 ok——
            # ok 不再恒 True（评审必改 2026-11-21：与 drill 的 ok 口径对齐）。
            quick = "skipped-no-db" if man.get("db") is None else None
            if man.get("db") is not None:
                conn = paths.connect_ro(rp / DB_NAME)
                if conn is None:
                    quick = "skipped-ro-open-failed"
                else:
                    try:
                        row = conn.execute("PRAGMA quick_check").fetchone()
                        quick = str(row[0]) if row else "skipped-empty-result"
                    finally:
                        conn.close()
                for name in _zero_wal(rp):   # check 的 ro 打开重建的 shm 归零
                    if name not in neutralized:
                        neutralized.append(name)
                paths.sync_writes()
            out = {"ok": True, "written": written, "changed": changed,
                   "unchanged": len(unchanged), "wal_neutralized": neutralized,
                   "quick_check": quick, "root_id": man.get("root_id"),
                   "snapshot": str(snapshot_dir)}
            if quick != "ok" and quick != "skipped-no-db":
                # skipped-*（ro 打不开/PRAGMA 空结果）= 不可验证，degraded 旗标
                # 如实登记不假装通过；其余（损坏串）= 恢复后库自证实测不成立，
                # ok 折叠为 False——字节写回已完成，重跑 restore + 排查根因。
                if isinstance(quick, str) and quick.startswith("skipped"):
                    out["degraded"] = "quick-check-unavailable:%s" % quick
                else:
                    out["ok"] = False
                    out["reason"] = "quick-check-failed"
            if warnings:
                out["warnings"] = warnings
            return out
        finally:
            proclock.release(rp, "gate")
    except Exception as exc:  # noqa: BLE001 - 库内公开原语收回执不冒栈（snapshot 同款）
        # 中途失败（预检面读不了/写面 IO 异常）收回执：已写面如实计数、
        # interrupted 标注——restore 非单事务，中断态不假装一致，幂等收敛 =
        # 重跑 restore（写前预检重验）。锁的释放由内层 finally 承担（已 acquire
        # 的窗口内异常仍走那里），这里只补回执。
        return {"ok": False, "reason": "restore-io-failed",
                "detail": "%s:%s" % (type(exc).__name__,
                                     str(exc)[:160] or "-"),
                "written": written, "changed": changed,
                "interrupted": True}


def diff(snapshot_dir, root) -> dict:
    """快照 ↔ 根 的逐字节对账（**恢复演练的判定口径**）。

    `empty=True` ⇔ manifest 全部路径在根下逐字节全等 ∧ 根下无快照外多余文件
    （extras）。对活跃根先 diff：db 可能如实报 differ（未 checkpoint 的帧在
    wal 里，见模块 docstring「diff 口径」），restore 后才达成为空。
    """
    root = _as_root(root)
    man, refuse = _load_manifest(snapshot_dir)
    if refuse:
        return dict(refuse, empty=False)
    tracked = {}
    for e in man["files"]:
        tracked[e["path"]] = e["sha256"]
    current = {}
    for f in _iter_root_files(root.path, include_db=True):
        current[f.relative_to(root.path).as_posix()] = \
            _sha256_bytes(f.read_bytes())
    mismatches = []
    identical = 0
    for rel, sha in sorted(tracked.items()):
        if rel not in current:
            mismatches.append({"path": rel, "status": "missing"})
        elif current[rel] == sha:
            identical += 1
        else:
            mismatches.append({"path": rel, "status": "differ"})
    extras = sorted(set(current) - set(tracked))
    return {"ok": True, "empty": not mismatches and not extras,
            "identical": identical, "mismatches": mismatches,
            "extras": extras, "total": len(tracked)}


# ── 恢复演练（上限表 ⑰：「恢复演练 diff 为空」）────────────────────────

def _sandbox_ignore(src_root: Path):
    """copytree ignore：排除口径（与快照同一谓词，含 reparse 项——copytree
    缺省跟进链接，根内 junction 指根外会把外部字节拷进沙盒）+ db（沙盒 db
    走 backup API，不靠文件级复制——与 snapshot 同口径，不双份真相）。"""
    def _ig(dirpath, names):
        rel = Path(dirpath).relative_to(src_root)
        parts = rel.parts if str(rel) != "." else ()
        out = []
        for n in names:
            if _excluded_file(n):
                out.append(n)
            elif _is_reparse(Path(dirpath) / n):
                out.append(n)
            elif (Path(dirpath) / n).is_dir() and _excluded_dir(parts + (n,)):
                out.append(n)
            elif n == DB_NAME and str(rel) == ".":
                out.append(n)
        return out
    return _ig


def drill(root, work_dir=None) -> dict:
    """恢复演练：真根只读复制沙盒 → snapshot → 三形损伤 → restore → diff。

    三形损伤覆盖三类真实写坏形态：文本损坏（md 追加标记）、db 字节损坏
    （首 16 字节改写）、文件缺失（os.replace 迁出沙盒根到沙盒宿主的
    damaged/ 暂存点——**迁移不是删除**，字节仍在、回执带 moved_to 可对账；
    红线 1 在本模块是机制性质：全函数零 unlink/rmtree/os.remove，见模块
    docstring「演练自身也零删除」）。真根零写入：只读复制持「gate」锁
    （一致态），其余动作全在沙盒。

    沙盒宿主：缺省系统临时目录，`work_dir=` 指定；**一律保留不清理**（清理
    归调用方——快照「绝不删除」纪律的同源兑现），回执永远带 sandbox 路径。
    回执 {ok, sandbox, snapshot, mutated, restored, diff, quick_check,
    duration_ms}；ok=True 即上限表 ⑰「恢复演练 diff 为空」达成。
    """
    import tempfile
    import time
    root = _as_root(root)
    rp = root.path
    if not rp.is_dir():
        return {"ok": False, "reason": "root-missing", "root": str(rp)}
    t0 = time.monotonic()
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress"}
    degraded = lock.get("degraded")   # 复制期锁降级（fail-open 放行）如实随回执
    try:
        if work_dir:
            host = Path(work_dir)
            host.mkdir(parents=True, exist_ok=True)
            base = host / ("drill-%s" % paths.stamp_ms())
            base.mkdir(parents=True)
        else:
            base = Path(tempfile.mkdtemp(prefix="eco-drill-"))
        sb_root = base / "root"
        damaged = base / "damaged"    # 「缺失」损伤的迁出点（sb_root 之外，
                                      # 不进 diff 的根内走查；字节保留可对账）
        damaged.mkdir(parents=True, exist_ok=True)
        shutil.copytree(rp, sb_root, ignore=_sandbox_ignore(rp))
        # 沙盒 db 与 snapshot() 同口径经 backup API 出一致页快照。
        import sqlite3
        if (rp / DB_NAME).is_file():
            src = paths.connect(rp / DB_NAME)
            try:
                dst = sqlite3.connect(str(sb_root / DB_NAME))
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
    finally:
        proclock.release(rp, "gate")

    def _finish(receipt: dict) -> dict:
        receipt["duration_ms"] = round((time.monotonic() - t0) * 1000, 1)
        receipt["sandbox"] = str(base)   # 沙盒一律保留，路径必须可寻址
        return receipt

    try:
        s = snapshot(sb_root)
        if not s.get("ok"):
            return _finish(dict(s, stage="snapshot"))
        # 三形损伤（确定性选点：字典序首/尾的 md + db）。
        mds = sorted(e["path"] for e in json.loads(
            paths.read_text(Path(s["dir"]) / MANIFEST_NAME) or "{}"
        ).get("files", []) if str(e["path"]).endswith(".md"))
        mutated = []
        if mds:
            f = sb_root / Path(mds[0])
            paths.write_atomic_bytes(f, f.read_bytes() + CORRUPT_MARKER)
            mutated.append({"path": mds[0], "shape": "corrupt-text"})
        if len(mds) >= 2:
            f = sb_root / Path(mds[-1])
            os.replace(f, damaged / f.name)   # 迁出=缺失形态（不删，字节保留）
            mutated.append({"path": mds[-1], "shape": "missing",
                            "moved_to": str(damaged / f.name)})
        dbf = sb_root / DB_NAME
        if dbf.is_file():
            data = dbf.read_bytes()
            # 首 16 字节改写（页头损坏形态）；标记恰 16 字节，总长不变。
            paths.write_atomic_bytes(dbf, b"DRILL-CORRUPTED--"[:16] + data[16:])
            mutated.append({"path": DB_NAME, "shape": "corrupt-db"})
        if not mutated:
            return _finish({"ok": False, "stage": "mutate",
                            "reason": "nothing-to-drill-empty-root"})
        r = restore(sb_root, s["dir"])
        if not r.get("ok"):
            return _finish(dict(r, stage="restore"))
        d = diff(s["dir"], sb_root)
        out = {"ok": bool(d.get("empty")) and r.get("quick_check") == "ok",
               "snapshot": s["dir"], "snapshot_files": s["files"],
               "mutated": mutated, "restored": r.get("written"),
               "changed": r.get("changed"), "diff": d,
               "quick_check": r.get("quick_check")}
        if degraded:
            out["degraded"] = degraded   # 复制期锁降级（沙盒可能非一致态）必须可见
        return _finish(out)
    except Exception as exc:  # noqa: BLE001 - 演练面收回执不冒栈（脚本面契约）
        return _finish({"ok": False, "stage": "drill",
                        "reason": "%s:%s" % (type(exc).__name__,
                                             str(exc)[:160] or "-")})


# ── 脚本面 ────────────────────────────────────────────────────────────

def _main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(
        prog="python -m memory_ecology.backup",
        description="eco 恢复演练（蓝图 ⑰：restore 后 diff 为空；真根零写入）")
    ap.add_argument("--root", required=True, help="数据根路径（只读，不写入）")
    ap.add_argument("--work-dir", default=None,
                    help="沙盒宿主目录（缺省系统临时目录；沙盒一律保留，"
                         "清理归调用方）")
    a = ap.parse_args(argv)
    receipt = drill(a.root, work_dir=a.work_dir)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0 if receipt.get("ok") else 1


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv[1:]))
