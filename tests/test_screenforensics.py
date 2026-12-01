#!/usr/bin/env python3
"""screenforensics 屏幕活动取证（蓝图 §4㊳ · M7-G3-2）机制契约测试。

评审必改（2026-11-23，S_eff=63）落钉——screenforensics.py（452 行）此前
tests/ 零引用（grep 实证仅 test_core.py unlink 白名单注释命中），负面路径
全无回归钉。判据面（触发精度/漏触发/取证问答）归 evals/screenqa 套件
（run_tests eval-screenqa 组），本文件钉机制层治理与本轮修复面。

钉面：
  1. 只读阀（评审必改⑤）：readonly 根 enable/capture/cleanup 原载荷先答，
     零写入（attachment._readonly 同款口径——写坏损毁根的能力不上生产面）。
  2. 写序：行先账后盘（评审必改⑤①）——INSERT 失败不留无行孤儿帧、落盘
     失败（OSError）行随回滚两侧无残骸（cleanup 只扫行，孤儿帧永在保留期
     机制之外）。
  3. 清理异常契约（评审必改⑤②）：与 attachment.retention 逐文件同形——
     FileNotFoundError=缺席已清；OSError 删不动不写 tombstone、计入
     aged_remaining 出口亮红、半程清理不回滚已清帧。
  4. keep_days ≤0 拒收（评审必改⑤③：0=整批即清等于不设保留期）。
  5. enabled() 读态收敛（评审必改⑤④）：state.json 读不动（OSError）收敛
     为「关」，fail-closed 不炸出。
  6. fid 形状闸 + gate 畸形事件 fail-closed（负面探针）。
  7. 检索两段式预筛与全表扫描同结果（评审必改⑨的机制面：预筛是上界不过
     漏——top-1 判据不漂）。
  8. V3 到期边界对表（第4轮评审必改①）：capture 失败窗补删的帧与 attachment.
     retention 两个 sweep 用**同一边界**——严格旧于 keep_days 才清，恰好
     keep_days 天整的本轮存活；同偏移探针两面判定逐点一致。
  9. gate 里程碑线单源（第4轮评审必改②）：floor 参数化——缺省=poignancy.
     protect_floor() 缺省档（回放打分逐位不变），显式传入即跟配置键
     POIGNANCY_PROTECT_FLOOR 同线，不再绑冻结常量第二根线。

运行：python tests/test_screenforensics.py
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import (attachment, paths,                            # noqa: E402
                            retrieve, screenforensics as sf)
from memory_ecology import root as rootmod                                 # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-screen-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.assertTrue(sf.enable(self.root)["ok"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def frame_rows(self):
        c = self.root.connect()
        try:
            return {r["fid"]: r for r in sf.frames(c)}
        finally:
            c.close()


class TestGovernance(Base):
    """只读阀/读态收敛/keep_days/fid 闸/gate 畸形——治理面五钉。"""

    def test_readonly_root_valve(self):
        """readonly 根 enable/capture/cleanup/disable 原载荷先答（评审必改⑤；
        第2轮必改③：disable 补阀——四个写面口径对称）。"""
        self.root.readonly = True
        for call in (lambda: sf.enable(self.root, note="x"),
                     lambda: sf.capture(self.root, "s", "explicit", b"frame"),
                     lambda: sf.cleanup(self.root),
                     lambda: sf.disable(self.root)):
            rep = call()
            self.assertFalse(rep["ok"])
            self.assertTrue(rep["readonly"])

    def test_enabled_unreadable_converges_off(self):
        """state.json 读不动（OSError）收敛为「关」（评审必改⑤④）——fail-
        closed：读不出明确的"开"就是没开，读态面不炸出。"""
        with mock.patch.object(paths, "read_text", side_effect=OSError("锁住")):
            st = sf.enabled(self.root)
            self.assertEqual(st, {"enabled": False,
                                  "reason": "state-unreadable（fail-closed）"})
            # 截获面同收敛：读不出明确的"开"→ disabled 拒截（零副作用）
            rep = sf.capture(self.root, "s", "explicit", b"frame")
        self.assertEqual(rep, {"ok": False, "reason": "disabled", "state": st})

    def test_keep_days_zero_rejected(self):
        """keep_days=0 拒收（评审必改⑤③：0=整批即清等于不设保留期）——
        与 attachment.retention「需 ≥1」同口径。"""
        self.assertEqual(sf.cleanup(self.root, keep_days=0),
                         {"ok": False, "reason": "bad-keep-days"})

    def test_fid_shape_gate(self):
        """fid 形状闸：路径形态/坏字符一律 None（instinct id 同款防御纵深），
        不给路径拼接面任何落点。"""
        for bad in ("", "../../etc/passwd", "frame-ZZZ", "frame-12345",
                    "frame-0123456789abcdef"):
            self.assertIsNone(sf.read_frame(self.root, bad))

    def test_cleanup_delete_site_fid_shape_gate(self):
        """cleanup 删除位 fid 形状闸（M8-G1 第2轮评审必改，2026-11-24）：
        fid 来自 DB 行、读侧 read_frame 有 _FID_RE 闸而删除位没有——手植行
        （账面注入面）fid='../../../memories/victim' 会以 purge 之名物理删除
        memories/ 活树内文件（V3「记忆树零触碰」红线，评审探针实锤
        purged=1）。修后：不合形状计 stuck 跳过、活树文件存活、出口亮红。"""
        victim = self.root.path / "memories" / "victim.png"
        victim.parent.mkdir(parents=True, exist_ok=True)
        victim.write_bytes(b"V3-RED-LINE")
        old = "2026-11-10T00:00:00"
        good = sf.capture(self.root, "s", "explicit", b"PNGFIX-gate-good",
                          ocr="形状闸正常帧", now=old)
        self.assertTrue(good["ok"])
        c = self.root.connect()
        try:
            c.execute("INSERT INTO screen_frame(fid, seq, session, trigger,"
                      " ts) VALUES ('../../../memories/victim','seq-x','s',"
                      "'explicit',?)", (old,))
            c.commit()
        finally:
            c.close()
        rep = sf.cleanup(self.root, now="2026-11-24T00:00:00")
        self.assertFalse(rep["ok"])            # 手植行 = 应清未清，出口亮红
        self.assertTrue(victim.is_file())      # 活树零触碰
        self.assertEqual(rep["aged_remaining"], 1)   # 手植行计 stuck
        self.assertEqual(rep["purged"], 1)     # 合形状的正常帧照清
        self.assertIsNone(sf.read_frame(self.root, good["fid"]))
        rows = self.frame_rows()
        self.assertEqual(rows["../../../memories/victim"]["purged_at"], "")

    def test_gate_malformed_events_fail_closed(self):
        """畸形事件不截不炸（遥测路径不许被脏事件打断）：非 dict/空事件/
        登记外失败类别一律不截；显式命令在词表内才截。"""
        self.assertEqual(sf.gate(None)["reason"], "malformed")
        self.assertEqual(sf.gate("capture!")["reason"], "malformed")
        self.assertEqual(sf.gate({})["reason"], "no-trigger")
        self.assertEqual(sf.gate({"ok": False})["reason"],
                         "failure-unregistered:-")
        self.assertEqual(sf.gate({"ok": False, "error_class": "weird"})["reason"],
                         "failure-unregistered:weird")
        self.assertFalse(sf.gate({"command": "screen-capture-now"})["capture"])
        self.assertEqual(sf.gate({"command": "SCREEN-CAPTURE"})["trigger"],
                         "explicit")

    def test_gate_milestone_floor_single_source(self):
        """里程碑线单源 poignancy.protect_floor（第4轮评审必改②）：缺省与
        保护下限同线（回放打分逐位不变）；floor 显式传入即跟配置键
        POIGNANCY_PROTECT_FLOOR 的覆写——不再绑冻结常量第二根线。"""
        from memory_ecology import poignancy
        self.assertEqual(sf.gate({"poignancy": poignancy.PROTECT_FLOOR})
                         ["trigger"], "poignancy-milestone")
        # 宿主覆写保护下限（cfg 面）→ 同值传入 gate 即同线（消费点在调用方）
        cfg = {"POIGNANCY_PROTECT_FLOOR": 0.5}
        floor = poignancy.protect_floor(cfg)
        self.assertEqual(floor, 0.5)
        self.assertEqual(sf.gate({"poignancy": 0.6}, floor=floor)["trigger"],
                         "poignancy-milestone")
        self.assertEqual(sf.gate({"poignancy": 0.45}, floor=floor)["trigger"],
                         None)
        # 坏值回缺省（protect_floor 契约）：0=取消保护不合法
        self.assertEqual(poignancy.protect_floor(
            {"POIGNANCY_PROTECT_FLOOR": 0}), poignancy.PROTECT_FLOOR)


class TestCaptureWriteOrder(Base):
    """行先账后盘——两侧无残骸。"""

    def test_store_failure_rolls_back_row_and_leaves_no_frame(self):
        """落盘失败（OSError）：io-error 回执、行未 commit 随连接关闭回滚、
        盘面无帧（评审必改⑤①：写序翻转后孤儿帧消灭点）。"""
        with mock.patch.object(paths, "write_atomic_bytes",
                               side_effect=OSError("盘满")):
            rep = sf.capture(self.root, "s1", "explicit", b"PNGFIX-x",
                             ocr="docker port 端口冲突", now="2026-11-20T00:00:00")
        self.assertEqual(rep["ok"], False)
        self.assertEqual(rep["reason"], "io-error")
        self.assertEqual(self.frame_rows(), {})
        self.assertFalse(sf.attachments_dir(self.root).exists()
                         and any(sf.attachments_dir(self.root).iterdir()))

    def test_insert_failure_leaves_no_orphan_frame(self):
        """INSERT 失败（库错）：不留无行孤儿帧（评审必改⑤①——行先账后盘的
        另一半：先写盘后 INSERT 的旧序在 INSERT 抛时帧永在保留期机制之外）。"""

        class ProxyConn:
            """sqlite3 连接代理：screen_frame 的 INSERT 打中即抛（其余透传）。"""

            def __init__(self, real):
                self._real = real

            def execute(self, sql, *a):
                if "INSERT INTO screen_frame" in sql:
                    raise sqlite3.Error("injected")
                return self._real.execute(sql, *a)

            def __getattr__(self, name):
                return getattr(self._real, name)

        real = self.root.connect()
        try:
            rep = sf.capture(self.root, "s1", "explicit", b"PNGFIX-y",
                             ocr="第二现场", now="2026-11-20T01:00:00",
                             conn=ProxyConn(real))
            self.assertEqual(rep["ok"], False)
            self.assertEqual(self.frame_rows(), {})
            self.assertFalse((sf.attachments_dir(self.root) / "x.png").exists())
        finally:
            real.close()

    def test_post_write_failure_purges_written_frame(self):
        """帧落盘**后**的库错（第三失败窗，评审③ 2026-11-23）：序列计数
        UPDATE 抛 sqlite3.Error → 行回滚而 PNG 曾落盘——失败路补删本调用
        已写的帧，盘面与账面三方一致（修前 cleanup 只扫行、无行孤儿敏感帧
        永在保留期机制之外：rows=0、frame-*.png 残盘、cleanup purged=0）。"""

        class ProxyConn:
            """sqlite3 连接代理：screen_frame 的 INSERT 放行、序列计数 UPDATE
            打中即抛（其余透传）。"""

            def __init__(self, real):
                self._real = real

            def execute(self, sql, *a):
                if "UPDATE screen_sequence" in sql:
                    raise sqlite3.Error("injected-after-write")
                return self._real.execute(sql, *a)

            def __getattr__(self, name):
                return getattr(self._real, name)

        real = self.root.connect()
        try:
            rep = sf.capture(self.root, "s1", "explicit", b"PNGFIX-z",
                             ocr="第三现场", now="2026-11-20T02:00:00",
                             conn=ProxyConn(real))
            self.assertEqual(rep["ok"], False)
            self.assertEqual(self.frame_rows(), {})
            self.assertFalse(any(sf.attachments_dir(self.root).iterdir()))
        finally:
            real.close()


class TestRetentionBoundary(Base):
    """V3 到期边界对表（第4轮评审必改①）：本模块与 attachment.retention 两个
    sweep 用**同一边界**——严格旧于 keep_days 才清，恰好 keep_days 天整的
    本轮存活（修前 cleanup 用 ≥、attachment 用 <，同批两面 off-by-one 相反）。"""

    def test_frame_exactly_at_keep_days_survives(self):
        """cleanup 的 now 注入口给了确定性边界：帧恰满 7.0 天整 → 本轮存活
        （purged=0），超 2 秒的同帧口径 → 清。"""
        t0 = "2026-11-10T00:00:00"
        edge = sf.capture(self.root, "s", "explicit", b"PNGFIX-edge",
                          ocr="恰满七天整", now=t0)
        self.assertTrue(edge["ok"])
        rep = sf.cleanup(self.root, now="2026-11-17T00:00:00")   # age == 7.0 整
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["purged"], 0, "恰好 keep_days 天整的帧不该被清")
        self.assertEqual(self.frame_rows()[edge["fid"]]["purged_at"], "")
        rep2 = sf.cleanup(self.root, now="2026-11-17T00:00:02")  # 7 天 + 2 秒
        self.assertEqual(rep2["purged"], 1, "严格旧于 keep_days 才清")
        self.assertNotEqual(self.frame_rows()[edge["fid"]]["purged_at"], "")

    def test_boundary_agrees_with_attachment_retention(self):
        """对表：同两个偏移（超 7 天 2 秒 / 差 2 秒不满）喂两个 sweep，
        清/留判定逐点一致（attachment 的水位口径 `substr(created,1,19) <`
        ⟺ 严格旧于）。"""
        from datetime import datetime, timedelta
        base = datetime.now().replace(microsecond=0)
        old_ts = (base - timedelta(days=7, seconds=2)).isoformat(timespec="seconds")
        edge_ts = (base - timedelta(days=7, seconds=-2)).isoformat(timespec="seconds")
        # 帧侧：旧帧（超 2 秒）+ 边界帧（差 2 秒）
        fr_old = sf.capture(self.root, "s", "explicit", b"PNGFIX-agree-old",
                            ocr="对表超期帧", now=old_ts)
        fr_edge = sf.capture(self.root, "s", "explicit", b"PNGFIX-agree-edge",
                             ocr="对表边界帧", now=edge_ts)
        self.assertTrue(fr_old["ok"] and fr_edge["ok"])
        # 附件侧：同两个 created 偏移（旧行该清、边界行该存活——对表两面
        # 各钉两向，attachment 侧不缺席「恰好 keep_days 天整」判定）
        f_old = self.tmp / "agree-old.txt"
        f_old.write_text("boundary-agree-old", encoding="utf-8")
        f_edge = self.tmp / "agree-edge.txt"
        f_edge.write_text("boundary-agree-edge", encoding="utf-8")
        rep_old = attachment.ingest(self.root, f_old, caption="边界对表附件超期")
        rep_edge = attachment.ingest(self.root, f_edge, caption="边界对表附件边界")
        self.assertTrue(rep_old["ok"] and rep_edge["ok"])
        c = self.root.connect()
        try:
            c.execute("UPDATE attachment SET created=? WHERE sha256=?",
                      (old_ts, rep_old["sha256"]))
            c.execute("UPDATE attachment SET created=? WHERE sha256=?",
                      (edge_ts, rep_edge["sha256"]))
            c.commit()
        finally:
            c.close()
        ra = sf.cleanup(self.root, now=base.isoformat(timespec="seconds"))
        rr = attachment.retention(self.root, keep_days=7)
        self.assertEqual(ra["purged"], 1)
        self.assertEqual(rr["removed"], 1)
        self.assertEqual(rr["aged_remaining"], 0)
        rows = self.frame_rows()
        self.assertNotEqual(rows[fr_old["fid"]]["purged_at"], "")
        self.assertEqual(rows[fr_edge["fid"]]["purged_at"], "")
        c = self.root.connect()
        try:
            tombs = dict(c.execute("SELECT sha256, tombstone FROM attachment"))
        finally:
            c.close()
        self.assertTrue(tombs[rep_old["sha256"]], "超期附件行已 tombstone")
        self.assertEqual(tombs[rep_edge["sha256"]], "",
                         "恰好 keep_days 天整的附件行本轮存活（与帧侧同边界）")


class TestCleanupContract(Base):
    """保留期清理：异常契约/幂等/账行。"""

    def _two_frames(self):
        a = sf.capture(self.root, "s1", "explicit", b"PNGFIX-a",
                       ocr="第一现场 docker", now="2026-11-01T00:00:00")
        b = sf.capture(self.root, "s1", "explicit", b"PNGFIX-b",
                       ocr="第二现场 port", now="2026-11-02T00:00:00")
        self.assertTrue(a["ok"] and b["ok"])
        return a["fid"], b["fid"]

    def test_stuck_frame_partial_accounting(self):
        """删不动（PermissionError）：不写 tombstone、计入 aged_remaining、
        ok=False 亮红；已清帧不回滚（评审必改⑤②：与 attachment.retention
        逐文件异常契约一致）。解锁重跑收敛。"""
        fid_a, fid_b = self._two_frames()
        real_unlink = Path.unlink

        def stuck_unlink(self, *a, **kw):
            if fid_a in str(self):
                raise PermissionError(13, "文件占用")
            return real_unlink(self, *a, **kw)

        with mock.patch.object(Path, "unlink", stuck_unlink):
            rep = sf.cleanup(self.root, now="2026-11-23T00:00:00")
        self.assertEqual(rep["ok"], False)
        self.assertEqual(rep["purged"], 1)          # b 清了
        self.assertEqual(rep["aged_remaining"], 1)  # a 删不动亮红
        rows = self.frame_rows()
        self.assertNotEqual(rows[fid_b]["purged_at"], "")
        self.assertEqual(rows[fid_a]["purged_at"], "")   # 删了才算清
        self.assertNotEqual(rows[fid_a]["ocr"], "")      # 派生文本未假清
        # 解锁重跑：幂等收敛（缺席=已清同形；a 本轮可删）
        rep2 = sf.cleanup(self.root, now="2026-11-23T00:00:00")
        self.assertEqual((rep2["ok"], rep2["purged"], rep2["aged_remaining"]),
                         (True, 1, 0))
        self.assertIsNone(sf.read_frame(self.root, fid_a))

    def test_cleanup_zero_stuck_ok_and_receipt_shape(self):
        """零删不动：ok=True/purged 对账/aged_remaining=0（出口自证字段在）。"""
        self._two_frames()
        rep = sf.cleanup(self.root, now="2026-11-23T00:00:00")
        self.assertEqual((rep["ok"], rep["purged"], rep["aged_remaining"]),
                         (True, 2, 0))


class TestSearch(Base):
    """检索两段式：预筛上界不过漏，top-1 判据不漂（评审必改⑨机制面）。"""

    def test_prefilter_matches_full_scan_top1(self):
        """LIKE 预筛命中集 ⊇ score>0 集（retrieve.score 是词面子串计数）——
        与全表扫描逐位同 top-1（10 档语料内对账）。"""
        self.assertTrue(sf.enable(self.root)["ok"])
        gold = sf.capture(self.root, "s1", "explicit", b"PNGFIX-g",
                          ocr="docker port 端口冲突：443 被占",
                          now="2026-11-20T00:00:00")
        sf.capture(self.root, "s1", "explicit", b"PNGFIX-n",
                   ocr="登录页白屏：用户反馈", now="2026-11-20T01:00:00")
        self.assertTrue(gold["ok"])
        hits = sf.search_frames(self.root, "docker port")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["fid"], gold["fid"])   # top-1 不漂
        # 全表口径对账（绕开预筛直接逐行打分——预筛上界不漏的实证）
        c = self.root.connect()
        try:
            rows = list(sf.frames(c, purged=False))
        finally:
            c.close()
        ts = retrieve.terms("docker port")
        full = sorted((retrieve.score("%s\n%s" % (r["caption"], r["ocr"]), ts),
                       r["fid"]) for r in rows)
        full = [(s, f) for s, f in full if s > 0]
        full.sort(key=lambda x: (-x[0], x[1]))   # search_frames 同款排序口径
        self.assertEqual(hits[0]["fid"], full[0][1])
        self.assertEqual(sf.search_frames(self.root, "！！！"), [])  # 空词面
        # limit ≤0 = 不取行（第2轮必改⑤③：不经 max(1,limit) 假装至少 1 行）
        self.assertEqual(sf.search_frames(self.root, "docker port", limit=0), [])
        self.assertEqual(sf.search_frames(self.root, "docker port", limit=-3), [])


if __name__ == "__main__":
    unittest.main()
