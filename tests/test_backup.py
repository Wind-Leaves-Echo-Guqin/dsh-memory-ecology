#!/usr/bin/env python3
"""backup/restore 恢复演练测试（⑰ · M5-G3-3）——蓝图验收口径的单元级可执行
化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4⑰ 目标行「eco backup/restore
演练」+ 上限表 ⑰ 证明口径「**恢复演练 diff 为空**」）。

验收口径 ↔ 分组对应（上一轮反馈原文逐条落地）：
  B1 restore 后 diff 为空   snapshot→三形损伤（文本损坏/文件缺失/账外行）
              →restore→diff 全等（mismatches/extras 双空）+ changed 计数恰
              + 第二遍 restore changed=0（幂等）+ quick_check ok + db 内容
              面回到快照时刻（账外行消失）
  B2 diff 先红后绿 + extras  损伤期 diff 如实报 differ/missing；快照外多出的
              文件进 extras 且 restore **不动手**（红线 1：restore 只覆写/
              新建，绝不 unlink——extras 留场是契约不是缺陷）
  B3 快照完整性 fail-closed 篡改/缺快照文件 → verify 红；restore 拒绝且
              根零写入（写前预检不过不动第一笔）
  B4 manifest 撕裂面        manifest 缺失/损坏/路径越界（.. 逃逸 + Windows
              盘符段/保留设备名段——PurePosixPath 判非绝对而 Windows 拼接
              语义整体越界，评审必改）→ restore fail-closed；零写入
  B4b reparse 目标面        目标路径中间分量/叶子的 symlink/junction → 第五
              道预检拒收（写穿 = 根外覆写）；快照面同口径不跟进 junction
              （os.walk 实测跟进）、reparse 文件不收录
  B4c IO 失败回执/轮转      snapshot/restore 中途 IO 失败收回执不冒栈（撕裂
              目录如实上报、失败面零清理、restore 已写面计数 + 幂等收敛）；
              SNAPSHOT_KEEP 轮转：宿主只留最新 N 份、撕裂残骸按龄出局
              （唯一物理删除点 = .eco/backups/ 副本目录，活树零变化）
  B5 schema 版本 guard      老 schema 快照 restore 必拒（⑰「guard 降版本必
              拒」的本面兑现）；root.json 损坏快照（schema_version=None）
              不在此拒——恢复字节真相不猜 schema，restore 照常成立
  B6 WAL 残留清零           restore 后旧 -wal/-shm 零字节覆写（不 unlink，
              红线 1）——残留旧帧会在下次打开时回放旧页影，必须主动清；
              清零后的瞬态也不进 extras 口径（EXCLUDE_EXACT）
  B7 排除口径与不嵌套       appendlock/locks/write-probe/tmp/瞬态 wal 不进
              快照；连拍两份快照，第二份不含 .eco/backups（防嵌套）且
              计数不涨（快照宿主自排除）
  B8 readonly 根拒绝        自证只读的根 restore 拒绝且零写入（与写命令
              readonly 口径一致）；快照（读操作）不受自证影响照常可备
  B9 演练端到端             drill()：真根零写入（复制前后哈希清单逐字节对
              账）+ 沙盒三形损伤全修复 + diff 为空 + quick_check ok；
              `python -m memory_ecology.backup --root` 脚本面 exit 0 +
              回执 ok（恢复演练脚本的可执行面，上限表 ⑰）

运行：
    python tests/test_backup.py             # 全部
    python tests/test_backup.py -v
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import backup, ledger, paths            # noqa: E402
from memory_ecology.root import init_root                   # noqa: E402

FM = {"id": "", "type": "semantic", "status": "active", "fate": "retained",
      "scope": "global", "occurrences": "1", "session_count": "1",
      "fp": "", "source": ""}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-backup-"))
        self.root_path = self.tmp / "root"
        self.root = init_root(self.root_path)
        for i, body in enumerate(("alpha body one", "beta body two",
                                  "gamma body three"), 1):
            fm = dict(FM, id="m%d" % i, created=paths.now(),
                      first_seen=paths.today(), last_seen=paths.today(),
                      last_verified=paths.today())
            self.root.write_item("m%d" % i, fm, body)
        paths.write_atomic(self.root.memories / "MEMORY.md",
                           "## Memory\n- [x] seed\n")
        conn = self.root.connect()
        try:
            ledger.event(conn, "init", "seed", "rows=1")
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 对账助手 ----

    def tree_state(self, root_path: Path) -> dict:
        """根内全部（快照口径同源遍历）文件的 sha256 清单——「零写入」断言
        与演练真根不动用。返回 {rel_posix: sha256}。"""
        out = {}
        for f in backup._iter_root_files(root_path, include_db=True):
            out[f.relative_to(root_path).as_posix()] = \
                backup._sha256_bytes(f.read_bytes())
        return out

    def manifest(self, snap_dir: str) -> dict:
        return json.loads((Path(snap_dir) / "manifest.json")
                          .read_text(encoding="utf-8"))

    def edit_manifest(self, snap_dir: str, mutate) -> None:
        """改快照 manifest（manifest 本体不做自证哈希——被改的各字段由
        restore 的各道预检分别拦，见 B4/B5）。"""
        man = self.manifest(snap_dir)
        mutate(man)
        paths.write_atomic(Path(snap_dir) / "manifest.json",
                           json.dumps(man, ensure_ascii=False, indent=2))

    def ledger_rows(self) -> int:
        conn = self.root.connect_ro()
        try:
            return int(conn.execute(
                "SELECT count(*) FROM ledger_events").fetchone()[0])
        finally:
            conn.close()


class TestRestoreDiffEmpty(Base):
    def test_restore_roundtrip_diff_empty(self):
        """B1（上限表 ⑰ 判定口径）：restore 后 diff 为空——三形损伤（文本
        损坏 / 文件缺失 / 账外行）全修复，changed 计数恰 3，第二遍幂等，
        db 内容面回到快照时刻。"""
        s = backup.snapshot(self.root)
        self.assertTrue(s["ok"], s)
        self.assertTrue(s["db"])
        n0 = self.ledger_rows()
        # 三形损伤（在真根上——restore 的用途就是把它们修回来）
        m1 = self.root.detail / "m1.md"
        paths.write_atomic_bytes(m1, m1.read_bytes() + b"\ncorrupted\n")
        (self.root.detail / "m2.md").unlink()
        conn = self.root.connect()
        try:
            ledger.event(conn, "prune", "drill", "extra row after snapshot")
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(self.ledger_rows(), n0 + 1)
        pre = backup.diff(s["dir"], self.root)
        self.assertFalse(pre["empty"], "损伤期 diff 必须如实报红")
        r = backup.restore(self.root, s["dir"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["changed"], 3, r)      # m1 改写 + m2 缺失 + db
        self.assertEqual(r["quick_check"], "ok", r)
        d = backup.diff(s["dir"], self.root)
        self.assertTrue(d["empty"], d)            # ← 上限表 ⑰「restore 后 diff 为空」
        self.assertEqual(d["mismatches"], [], d)
        self.assertEqual(d["extras"], [], d)
        self.assertEqual(self.ledger_rows(), n0, "账外行必须随 db 字节回滚")
        self.assertEqual(m1.read_bytes().endswith(b"corrupted\n"), False)
        # 幂等：对已恢复的根重跑 changed=0，diff 仍为空
        r2 = backup.restore(self.root, s["dir"])
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["changed"], 0, r2)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"])

    def test_diff_reports_extra_and_restore_never_deletes(self):
        """B2（红线 1 钉子）：快照外多出的文件进 extras、restore **不动手**
        ——extras 留场，restore 只覆写/新建，绝不 unlink。"""
        s = backup.snapshot(self.root)
        foreign = self.root.detail / "zz-foreign.md"
        paths.write_atomic(foreign, "损伤期多出的文件")
        d = backup.diff(s["dir"], self.root)
        self.assertEqual(d["extras"], ["memories/detail/zz-foreign.md"], d)
        self.assertFalse(d["empty"])
        r = backup.restore(self.root, s["dir"])
        self.assertTrue(r["ok"], r)
        self.assertTrue(foreign.is_file(), "restore 不得物理删除 extras")
        self.assertEqual(backup.diff(s["dir"], self.root)["extras"],
                         ["memories/detail/zz-foreign.md"])


class TestRestoreFailClosed(Base):
    def test_snapshot_integrity_refuses_with_zero_writes(self):
        """B3：篡改/缺失快照文件 → verify 红 → restore 拒绝且根零写入。"""
        s = backup.snapshot(self.root)
        before = self.tree_state(self.root_path)
        tampered = Path(s["dir"]) / "data" / "memories" / "detail" / "m1.md"
        paths.write_atomic_bytes(tampered, b"tampered payload")
        ver = backup.verify_snapshot(s["dir"])
        self.assertFalse(ver["ok"])
        self.assertEqual(ver["errors"][0]["status"], "hash-mismatch", ver)
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "snapshot-integrity", r)
        self.assertEqual(self.tree_state(self.root_path), before,
                         "拒绝路径必须零写入")
        # 缺失形态：删快照文件（快照目录是演练脚手架，测试内删除自担）
        tampered.unlink()
        r2 = backup.restore(self.root, s["dir"])
        self.assertFalse(r2["ok"], r2)
        self.assertEqual(self.tree_state(self.root_path), before)

    def test_manifest_missing_corrupt_and_path_escape(self):
        """B4：manifest 缺失 / 非 JSON / 路径越界（.. 逃逸）→ restore 逐个
        fail-closed，零写入。同一快照逐形态推进：每形态先复原上一形态改坏
        的字节（撕裂形态是测试自己注入的，不互相遮蔽）。"""
        s = backup.snapshot(self.root)
        before = self.tree_state(self.root_path)
        mp = Path(s["dir"]) / "manifest.json"
        raw = mp.read_bytes()
        # ① 撕裂形态：manifest 缺席
        mp.unlink()
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "manifest-missing", r)
        self.assertEqual(self.tree_state(self.root_path), before)
        # ② 损坏形态：非 JSON
        paths.write_atomic_bytes(mp, b"not-json{")
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "manifest-corrupt", r)
        self.assertEqual(self.tree_state(self.root_path), before)
        # ③ 越界形态：合法 manifest 里把首条路径改成 .. 逃逸
        paths.write_atomic_bytes(mp, raw)
        self.edit_manifest(s["dir"], lambda m: m["files"][0].update(
            path="../../outside.md"))
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "bad-manifest-path", r)
        self.assertEqual(self.tree_state(self.root_path), before)

    def test_schema_version_guard(self):
        """B5（⑰「guard 降版本必拒」的本面兑现）：老 schema 快照必拒；
        schema_version=None（root.json 损坏时的快照）不在此拒——恢复字节
        真相不猜 schema，restore 照常成立。"""
        s = backup.snapshot(self.root)
        before = self.tree_state(self.root_path)
        self.edit_manifest(s["dir"], lambda m: m.update(root_schema_version=999))
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "schema-mismatch", r)
        self.assertEqual(self.tree_state(self.root_path), before)
        self.edit_manifest(s["dir"], lambda m: m.update(root_schema_version=None))
        r2 = backup.restore(self.root, s["dir"])
        self.assertTrue(r2["ok"], r2)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"])

    def test_restore_refuses_readonly_root(self):
        """B8：自证只读的根（root.json 损坏）restore 拒绝零写入；快照是读
        操作，自证失败不挡快照（抢救损坏根正是快照的用途——本测先损坏再
        备，manifest 的 root_id/schema_version 如实为 None）。"""
        paths.write_atomic_bytes(self.root.meta_path, b"junk-not-json")
        s = backup.snapshot(self.root)
        self.assertTrue(s["ok"], s)
        self.assertIsNone(s["root_id"], s)
        before = self.tree_state(self.root_path)
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertTrue(r.get("readonly"), r)
        self.assertEqual(self.tree_state(self.root_path), before)

    def test_manifest_drive_letter_and_device_segments(self):
        """B4 补钉（评审必改 2026-11-21）：Windows 盘符段在 PurePosixPath 语义
        判非绝对、校验全过，而 Windows 拼接语义整体替换基底（实测
        Path('root')/'C:/x.md' → 'C:/x.md'）——手植 manifest 即可让 restore
        覆写根外任意路径。两种盘符形态（盘符绝对/盘符相对）与保留设备名段
        一律 bad-manifest-path，零写入（校验与平台无关 fail-closed）。"""
        s = backup.snapshot(self.root)
        before = self.tree_state(self.root_path)
        for evil in ("C:/evil.md", "C:evil.md", "CON.md", "memories/COM1/x.md"):
            self.edit_manifest(s["dir"],
                               lambda m, ev=evil: m["files"][0].update(path=ev))
            r = backup.restore(self.root, s["dir"])
            self.assertFalse(r["ok"], r)
            self.assertEqual(r["reason"], "bad-manifest-path", r)
            self.assertEqual(r["path"], evil, r)
            self.assertEqual(self.tree_state(self.root_path), before,
                             "盘符/设备名段拒绝路径必须零写入")

    def test_reparse_target_path_refused_zero_writes(self):
        """第五道预检（评审必改 2026-11-21 security 加固）：目标路径中间分量
        在场的 symlink/junction 拒收（写穿 = 根外覆写）。快照后把 detail 换成
        指向根外的 junction（Windows mklink /J 无需特权；POSIX os.symlink），
        restore 必 reparse-in-target-path 且零写入。链接造不出（特权/平台）
        如实 skipTest——不是合法跳过噪音，本面在 POSIX 档由 symlink 覆盖。"""
        s = backup.snapshot(self.root)
        outside = self.tmp / "outside-detail"
        outside.mkdir()
        (outside / "secret.md").write_text("根外", encoding="utf-8")
        detail = self.root_path / "memories" / "detail"
        shutil.move(str(detail), str(self.tmp / "detail-orig"))
        made = False
        try:
            os.symlink(str(outside), str(detail), target_is_directory=True)
            made = True
        except OSError:
            if os.name == "nt":
                r = subprocess.run(["cmd", "/c", "mklink", "/J", str(detail),
                                    str(outside)], capture_output=True)
                made = r.returncode == 0
        if not made:
            self.skipTest("无符号链接/junction 创建特权（本机形态），reparse "
                          "预检由可造链接的档位钉住")
        before = self.tree_state(self.root_path)
        r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "reparse-in-target-path", r)
        self.assertEqual(r["path"], "memories/detail", r)
        self.assertEqual(self.tree_state(self.root_path), before,
                         "reparse 拒绝路径必须零写入")


class TestRestoreMechanics(Base):
    def test_restore_neutralizes_stale_wal(self):
        """B6：恢复后旧 -wal/-shm 零字节覆写（**不 unlink**，红线 1）——
        残留旧帧会在下次打开时回放旧页影盖回新库；清零后的瞬态也不进
        extras 口径（EXCLUDE_EXACT），diff 仍为空。"""
        s = backup.snapshot(self.root)
        paths.write_atomic_bytes(self.root_path / "eco.db-wal", b"STALE" * 64)
        paths.write_atomic_bytes(self.root_path / "eco.db-shm", b"STALE" * 64)
        r = backup.restore(self.root, s["dir"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(sorted(r["wal_neutralized"]),
                         ["eco.db-shm", "eco.db-wal"], r)
        self.assertEqual((self.root_path / "eco.db-wal").read_bytes(), b"")
        self.assertEqual((self.root_path / "eco.db-shm").read_bytes(), b"")
        self.assertEqual(r["quick_check"], "ok", r)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"], r)

    def test_restore_quick_check_fold_and_degraded(self):
        """quick_check 不再恒 ok（评审必改 2026-11-21）：ro 打不开 → degraded
        旗标（不可验证不冒充通过）；实测损坏串 → ok 折叠 False（与 drill 的
        ok 口径 :686 对齐）。字节面已恢复（diff 为空），红的是自证。"""
        s = backup.snapshot(self.root)
        self.assertTrue(s["ok"], s)
        with mock.patch.object(backup.paths, "connect_ro", return_value=None):
            r = backup.restore(self.root, s["dir"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["quick_check"], "skipped-ro-open-failed", r)
        self.assertEqual(r.get("degraded"),
                         "quick-check-unavailable:skipped-ro-open-failed", r)

        class _StubCur:
            def fetchone(self):
                return ("*** in database ***",)

        class _StubConn:
            def execute(self, q):
                return _StubCur()

            def close(self):
                pass

        with mock.patch.object(backup.paths, "connect_ro",
                               return_value=_StubConn()):
            r2 = backup.restore(self.root, s["dir"])
        self.assertFalse(r2["ok"], r2)
        self.assertEqual(r2["reason"], "quick-check-failed", r2)
        self.assertEqual(r2["quick_check"], "*** in database ***", r2)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"],
                        "字节面已收敛——红的是恢复后自证，不是字节")

    def test_exclusions_and_no_nesting(self):
        """B7：协调物与瞬态不进快照；连拍两份，第二份不含 .eco/backups
        （防嵌套）且计数不涨（快照宿主自排除）。"""
        locks = self.root_path / ".eco" / "locks"
        locks.mkdir(parents=True, exist_ok=True)
        (locks / "gate.guard").write_bytes(b"\x00")
        (locks / "gate.lock").write_bytes(b"{}")
        paths.write_atomic_bytes(self.root_path / ".eco" / ".write-probe.999",
                                 b"1")
        paths.write_atomic_bytes(self.root.memories / "MEMORY.md.appendlock",
                                 b"\x00")
        paths.write_atomic_bytes(self.root.detail / "junk.md.tmp", b"\x00")
        paths.write_atomic_bytes(self.root_path / "eco.db-wal", b"STALE")
        s1 = backup.snapshot(self.root)
        self.assertTrue(s1["ok"], s1)
        paths1 = {e["path"] for e in self.manifest(s1["dir"])["files"]}
        for banned in (".eco/locks/gate.guard", ".eco/locks/gate.lock",
                       ".eco/.write-probe.999", "memories/MEMORY.md.appendlock",
                       "memories/detail/junk.md.tmp", "eco.db-wal"):
            self.assertNotIn(banned, paths1, banned)
        for required in ("eco.db", ".eco/root.json", "memories/MEMORY.md",
                         "memories/detail/m1.md"):
            self.assertIn(required, paths1, required)
        s2 = backup.snapshot(self.root)
        self.assertTrue(s2["ok"], s2)
        paths2 = {e["path"] for e in self.manifest(s2["dir"])["files"]}
        self.assertEqual(len(paths2), len(paths1), "快照宿主必须自排除")
        self.assertFalse(any(p.startswith(".eco/backups/") for p in paths2),
                         "快照不得嵌套快照")


class TestSnapshotRotationAndIoReceipts(Base):
    """轮转定界与 IO 失败回执（评审必改 2026-11-21）：snapshot/restore 是库内
    公开原语，中途 IO 失败收回执不冒栈；快照面按 SNAPSHOT_KEEP 轮转定保留
    边界（唯一物理删除点 = .eco/backups/ 副本目录，失败面零清理）。"""

    def _snap_dirs(self) -> list[str]:
        b = self.root_path / ".eco" / "backups"
        return sorted(d.name for d in b.iterdir()) if b.is_dir() else []

    def test_snapshot_io_failure_receipts_torn_dir(self):
        """中途 IO 失败：收回执（ok:False/snapshot-io-failed/撕裂目录带路径）
        不冒栈；撕裂目录不清理（无 manifest），下一次成功快照的轮转把它按龄
        出局。"""
        real_read = Path.read_bytes

        def boom(self, *a, **kw):
            if self.suffix == ".md" and self.parent.name == "detail":
                raise PermissionError("mocked io failure mid-walk")
            return real_read(self, *a, **kw)

        with mock.patch.object(Path, "read_bytes", boom):
            s = backup.snapshot(self.root)
        self.assertFalse(s["ok"], s)
        self.assertEqual(s["reason"], "snapshot-io-failed", s)
        self.assertIn("PermissionError", s["detail"], s)
        self.assertIsNotNone(s["dir"], s)
        self.assertEqual(len(self._snap_dirs()), 1, "失败面零清理：撕裂目录留场")
        self.assertFalse((Path(s["dir"]) / "manifest.json").is_file(),
                         "撕裂形态 = manifest 缺席（restore 拒收）")
        # 下一次成功快照（keep=1）把撕裂残骸按龄出局
        with mock.patch.object(backup, "SNAPSHOT_KEEP", 1):
            s2 = backup.snapshot(self.root)
        self.assertTrue(s2["ok"], s2)
        self.assertEqual(len(self._snap_dirs()), 1, s2)
        self.assertEqual(self._snap_dirs(),
                         [Path(s2["dir"]).name], "只剩最新一份")
        self.assertIn(Path(s["dir"]).name, s2.get("pruned", []),
                      "撕裂残骸进轮移清单")
        r = backup.restore(self.root, s2["dir"])
        self.assertTrue(r["ok"], r)
        self.assertTrue(backup.diff(s2["dir"], self.root)["empty"])

    def test_restore_io_failure_receipts_then_converges(self):
        """写面中途 IO 失败：收回执（written/changed 记已写面 + interrupted）
        不冒栈；重跑 restore 幂等收敛（diff 为空）——中断态不假装一致。
        按目标文件名触发（m1.md = manifest 字典序第 4 项；按调用序数会误伤
        proclock/guard 等走同一 paths.write_atomic 的协调物写面）。"""
        s = backup.snapshot(self.root)
        self.assertTrue(s["ok"], s)
        paths.write_atomic_bytes(self.root.detail / "m1.md",
                                 b"damage during window\n")
        real_write = backup.paths.write_atomic_bytes

        def flaky(tgt, data):
            if Path(tgt).name == "m1.md":
                raise OSError("mocked write failure mid-restore")
            real_write(tgt, data)

        with mock.patch.object(backup.paths, "write_atomic_bytes", flaky):
            r = backup.restore(self.root, s["dir"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "restore-io-failed", r)
        self.assertIn("OSError", r["detail"], r)
        self.assertTrue(r["interrupted"], r)
        self.assertEqual(r["written"], 3, "m1.md 前的三个文件已写 %s" % r)
        self.assertEqual(r["changed"], 2, "m1.md（损伤）+ eco.db（活库字节与快"
                         "照页可差 checkpoint 相位，模块 docstring「diff 口径」）"
                         "%s" % r)
        r2 = backup.restore(self.root, s["dir"])
        self.assertTrue(r2["ok"], r2)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"], r2)

    def test_rotation_keeps_newest_and_receipt_lists_pruned(self):
        """轮转（keep=3）：第 5 份落定后宿主恰 3 份、最旧 2 份出回执 pruned
        清单；字典序 = 时间序（stamp 定长前缀），memories 活树零变化。"""
        before = self.tree_state(self.root_path)
        with mock.patch.object(backup, "SNAPSHOT_KEEP", 3):
            receipts = [backup.snapshot(self.root) for _ in range(5)]
        self.assertTrue(all(r["ok"] for r in receipts), receipts)
        self.assertEqual(len(self._snap_dirs()), 3, receipts)
        self.assertEqual(self._snap_dirs(),
                         [Path(r["dir"]).name for r in receipts[-3:]],
                         "留的是最新三份")
        pruned_all = [p for r in receipts for p in r.get("pruned", [])]
        self.assertEqual(sorted(pruned_all),
                         [Path(r["dir"]).name for r in receipts[:2]],
                         "被移除的恰是最旧两份")
        self.assertEqual(self.tree_state(self.root_path), before,
                         "轮转只删 .eco/backups/ 副本，活树零变化")

    def test_rotation_ages_out_torn_dir_and_no_reparse_content(self):
        """轮转不豁免撕裂目录（老 stamp 名）+ 快照面 reparse 排除：根内
        junction 目录（指向根外）不跟进、不收录——os.walk 的 followlinks
        False 只挡 symlink 不挡 junction（实测跟进），三面排除口径把快照面
        越界读封死。"""
        b = self.root_path / ".eco" / "backups"
        torn = b / "20261121-000000-000-0"
        torn.mkdir(parents=True)          # 老名撕裂残骸（无 manifest）
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "leak.md").write_text("根外字节", encoding="utf-8")
        junc = self.root_path / "memories" / "link-junc"
        made = False
        try:
            os.symlink(str(outside), str(junc), target_is_directory=True)
            made = True
        except OSError:
            if os.name == "nt":
                r = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc),
                                    str(outside)], capture_output=True)
                made = r.returncode == 0
        if not made:
            self.skipTest("无符号链接/junction 创建特权（本机形态）")
        with mock.patch.object(backup, "SNAPSHOT_KEEP", 1):
            s = backup.snapshot(self.root)
        self.assertTrue(s["ok"], s)
        rels = {e["path"] for e in self.manifest(s["dir"])["files"]}
        self.assertFalse(any(p.startswith("memories/link-junc/") for p in rels),
                         "junction 目录不跟进（快照面不收根外字节）")
        self.assertNotIn("20261121-000000-000-0", self._snap_dirs(),
                         "撕裂残骸按龄出局")
        self.assertEqual(sorted(s.get("pruned", [])),
                         ["20261121-000000-000-0"], s)


class TestDrill(Base):
    def test_drill_end_to_end_prod_untouched(self):
        """B9（上限表 ⑰「恢复演练 diff 为空」+ 演练纪律）：真根零写入
        （复制前后哈希清单逐字节对账）；沙盒三形损伤全修复；diff 为空；
        quick_check ok；回执如实带三形损伤清单；「缺失」损伤是 os.replace
        迁出不是删除（damaged/ 暂存点字节仍在——演练自身也零删除，红线 1）。"""
        before = self.tree_state(self.root_path)
        r = backup.drill(self.root_path)
        self.assertTrue(r["ok"], r)
        self.assertEqual(sorted(m["shape"] for m in r["mutated"]),
                         ["corrupt-db", "corrupt-text", "missing"], r)
        self.assertTrue(r["diff"]["empty"], r)
        self.assertEqual(r["diff"]["extras"], [], r)
        self.assertEqual(r["quick_check"], "ok", r)
        self.assertEqual(self.tree_state(self.root_path), before,
                         "演练必须对真根零写入")
        # 沙盒一律保留（核心包零删除调用的同源纪律），路径必须可寻址
        self.assertTrue(Path(r["sandbox"]).is_dir(), r)
        moved = next(m for m in r["mutated"] if m["shape"] == "missing")
        self.assertTrue(Path(moved["moved_to"]).is_file(),
                        "迁出的文件字节必须还在（迁移不是删除）")

    def test_drill_script_face(self):
        """B9（脚本面）：`python -m memory_ecology.backup --root` exit 0 +
        回执 JSON ok——恢复演练作为**脚本**可独立执行（work-dir 档沙盒留场
        归调用方管）。"""
        out_dir = self.tmp / "drillwork"
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "memory_ecology.backup",
             "--root", str(self.root_path), "--work-dir", str(out_dir)],
            capture_output=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONPATH": str(REPO / "src")},
            cwd=str(self.tmp), timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        receipt = json.loads(proc.stdout)
        self.assertTrue(receipt["ok"], receipt)
        self.assertTrue(receipt["diff"]["empty"], receipt)
        self.assertTrue(Path(receipt["sandbox"]).is_dir(),
                        "work-dir 档沙盒留场（归调用方管）")


class TestCliFace(Base):
    """M5-G3 接线批：`eco backup` / `eco restore` / `eco backup --drill` 的
    CLI 出口（OPS_FACE，不占工具面计数口径）。机制单源 backup.py，这里钉
    出口形状与退出码（ok=False → exit 4 的 main 映射）。"""

    def _run(self, argv):
        import contextlib
        import io
        from memory_ecology import cli
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(argv)
        return rc, json.loads(buf.getvalue() or "{}")

    def test_backup_restore_drill_cli(self):
        """快照→损伤→CLI restore 收敛（蓝图⑰「restore 后 diff 为空」的命令
        面）+ `eco backup --drill` 演练出口（真根零写入、沙盒保留可寻址）。"""
        before = self.tree_state(self.root_path)
        rc, s = self._run(["--root", str(self.root_path), "backup"])
        self.assertEqual((rc, s["ok"]), (0, True), s)
        self.assertTrue(s["db"], s)
        m1 = self.root.detail / "m1.md"
        paths.write_atomic_bytes(m1, m1.read_bytes() + b"\ncorrupted\n")
        rc2, r = self._run(["--root", str(self.root_path), "restore", s["dir"]])
        self.assertEqual(rc2, 0, r)
        self.assertEqual(r["quick_check"], "ok", r)
        self.assertTrue(backup.diff(s["dir"], self.root)["empty"], r)
        rc3, d = self._run(["--root", str(self.root_path), "backup", "--drill"])
        self.assertEqual(rc3, 0, d)
        self.assertTrue(d["diff"]["empty"], d)
        self.assertEqual(d["quick_check"], "ok", d)
        self.assertTrue(Path(d["sandbox"]).is_dir(), d)
        # eco.db 的活库字节与快照页可差 checkpoint 相位（模块 docstring「diff
        # 口径」如实登记，restore 后 diff 为空已单独断言）；其余文件逐字节等。
        strip_db = lambda d: {k: v for k, v in d.items() if k != "eco.db"}  # noqa: E731
        self.assertEqual(strip_db(self.tree_state(self.root_path)), strip_db(before),
                         "restore 收敛回快照字节 + 演练对真根零写入")

    def test_restore_cli_refusal_exit_code(self):
        """手植越界 manifest（盘符段）→ restore fail-closed → 回执 bad-manifest
        -path、exit 4、根零写入（评审①修复的命令面出口）。"""
        rc, s = self._run(["--root", str(self.root_path), "backup"])
        self.assertEqual(rc, 0, s)
        before = self.tree_state(self.root_path)
        man = self.manifest(s["dir"])
        man["files"][0]["path"] = "C:/evil.md"
        paths.write_atomic(Path(s["dir"]) / "manifest.json",
                           json.dumps(man, ensure_ascii=False))
        rc2, r = self._run(["--root", str(self.root_path), "restore", s["dir"]])
        self.assertEqual(rc2, 4, r)
        self.assertEqual(r["reason"], "bad-manifest-path", r)
        self.assertEqual(r["path"], "C:/evil.md", r)
        self.assertEqual(self.tree_state(self.root_path), before, "拒绝零写入")


if __name__ == "__main__":
    unittest.main(verbosity=2)
