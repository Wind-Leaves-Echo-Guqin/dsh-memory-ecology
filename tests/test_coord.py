#!/usr/bin/env python3
"""coord 多 agent 协调原语（M4-G2-1，蓝图㉟ / 上限表·㉟）契约测试。

验收口径（工作项 M4-G2-1 / 上一轮反馈原文——上限表㉟判据·四场景套）：
  1. **争用互斥恰一成功**：同资源并发立租（含真线程争用）恰一成功，其余
     {ok:False}；锁 fail-open 降级时条件 UPDATE 的 rowcount（SQLite 写锁序）
     与 PRIMARY KEY 在库层兜底——双主到不了「都成功」（跨进程同样成立）。
  2. **送达**：signal 落账 sent，回执 claim-once（第二份 receive 被
     WHERE state='sent' 的条件 UPDATE 拒收）；重复 send 幂等拒收；
     跨会话（发送方不再在场）照常送达。
  3. **过期接管**：TTL 到期后另一方立租接管成功（chain 留 takeover 链与
     前主——状态账一行一真相）；旧主持旧 token 释放被拒（stale-token）；
     TTL 未到不接管。
  4. **崩溃回收**：持有者崩溃（无 release）后 reclaim 显式回收；检查点跨
     连接读回断点续跑；TTL 未到时 reclaim 不误伤活主。崩溃用**真进程
     os._exit 注入**（tests/test_concurrency.py MERGE_CRASH_WORKER 同一
     纪律：注入的是「崩溃」，不是「模拟忘 release」）。

内部回归层口径：㉟ 的多 agent 大规模实测（agentmemory 54 tools 同力面对照）
属评测批；本套件是机制层契约（冻结于本仓测试）。

运行：python tests/test_coord.py
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import coord  # noqa: E402
from memory_ecology import root as rootmod  # noqa: E402

PY = sys.executable

# 崩溃注入 worker（模块级——Windows spawn / -c 起进程，局部闭包不可达；
# test_concurrency.py MERGE_CRASH_WORKER 同一纪律）。argv: src, root, name
# ——真进程立租 + 存检查点（各自 _mutate 内已 commit），随后 os._exit(67)
# 跳过一切收尾：账面只剩「在期 granted 行 + 断点」，父进程回收/续跑。
CRASH_WORKER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import coord
from memory_ecology.root import Root
r = Root(sys.argv[2])
a = coord.lease_acquire(r, sys.argv[3], "agent-crash", ttl_s=1)
assert a["ok"], a
assert coord.checkpoint_save(r, sys.argv[3], data='{"done": 7}',
                             owner="agent-crash")["ok"]
os._exit(67)
"""


def _coord_env() -> dict:
    e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    e.pop("MEMORY_ECOLOGY_ROOT", None)
    return e


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-coord-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def connect(self):
        """一个「会话」一个连接（root.connect=open_rw；协调账随库文件在位）。"""
        return self.root.connect()

    def conn_ro(self):
        conn = self.root.connect_ro()
        self.assertIsNotNone(conn)
        self.addCleanup(conn.close)   # 内联取连接也零泄漏（自审：GC 报 ResourceWarning）
        return conn


class TestSchema(Base):
    """共享账本在位：一张 coord 表（状态账，每 (kind,name) 一行，PRIMARY KEY
    即实例身份与 INSERT 撞名的兜底裁判）；ensure 幂等。"""

    def test_ensure_idempotent_and_pk_present(self):
        conn = self.connect()
        try:
            self.assertTrue(coord.ensure(conn))
            self.assertTrue(coord.ensure(conn))   # 幂等：二次 ensure 零异常
            sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' "
                "AND name='coord'").fetchone()[0]
            self.assertIn("PRIMARY KEY(kind, name)", sql)
        finally:
            conn.close()

    def test_pk_backstop_rejects_double_rows(self):
        """锁 fail-open 时的库层裁判（无历史首租竞态）：直接裸 SQL 也插不进
        同名第二行（跨进程成立，与写路径无关）——恰一在库层兜住。"""
        conn = self.connect()
        try:
            self.assertTrue(coord.ensure(conn))
            coord._grant(conn, "lease", "r", "granted", owner="a", token="t1")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO coord(kind, name, state, owner, token, ts) "
                    "VALUES ('lease', 'r', 'granted', 'b', 't2', 't')")
            coord._grant(conn, "signal", "s", "sent", owner="a")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO coord(kind, name, state, owner, ts) "
                    "VALUES ('signal', 's', 'sent', 'b', 't')")
        finally:
            conn.close()


class TestScenarioContention(Base):
    """场景 1 争用互斥恰一成功（上限表㉟判据之一）。"""

    def test_sequential_contention_exactly_one_holder(self):
        a = coord.lease_acquire(self.root, "res-1", "agent-a", ttl_s=30)
        self.assertTrue(a["ok"])
        self.assertTrue(a["token"])
        b = coord.lease_acquire(self.root, "res-1", "agent-b", ttl_s=30)
        self.assertFalse(b["ok"])
        self.assertTrue(b.get("held"))
        self.assertEqual(b.get("owner"), "agent-a")
        # 释放后可复租（状态账：同一行 released→granted 原位迁移，token 换新）。
        self.assertTrue(coord.lease_release(self.root, "res-1", a["token"])["ok"])
        c = coord.lease_acquire(self.root, "res-1", "agent-b", ttl_s=30)
        self.assertTrue(c["ok"])
        self.assertNotEqual(c["token"], a["token"])   # 每租新凭据

    def test_threaded_contention_exactly_one_wins(self):
        """真线程争用：4 个 agent 同时立租——恰一 ok，其余全败（败因是
        locked（临界区被占）或 held（租约已在）两种之一，但**恰一**不变）。
        败形断言收紧（自审：只查恰一不查败形，「都 ok」之外的任何形态都
        可能被静默放过）：每个败者必须带 reason，且 held/locked 两轴自洽
        （held:False ↔ locked:True，held:True ↔ another-holder）。"""
        barrier = threading.Barrier(4)
        results = []

        def contend(i):
            barrier.wait(timeout=30)
            results.append(("agent-%d" % i, coord.lease_acquire(
                self.root, "contended", "agent-%d" % i, ttl_s=30)))

        threads = [threading.Thread(target=contend, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        self.assertEqual(len(results), 4,
                         "有线程未在时限内返回（争用面挂起即红，不假绿）")
        winners = [who for who, r in results if r["ok"]]
        self.assertEqual(len(winners), 1)   # 恰一成功，其余全败
        for who, r in results:
            if r["ok"]:
                continue
            self.assertTrue(r.get("reason"), (who, r))
            if r.get("held"):
                self.assertIn(r["reason"],
                              ("another-holder", "coord-unique-backstop"))
            else:
                self.assertTrue(r.get("locked"), (who, r))
        peek = coord.lease_peek(self.conn_ro(), "contended")
        self.assertTrue(peek["held"])
        self.assertEqual(peek["owner"], winners[0])   # 胜者即当前持有者

    def test_bad_callers_fail_closed(self):
        with self.assertRaises(ValueError):
            coord.lease_acquire(self.root, "", "a")
        with self.assertRaises(ValueError):
            coord.lease_acquire(self.root, "r", "  ")
        with self.assertRaises(ValueError):
            coord.lease_acquire(self.root, "r", "a", ttl_s=0)
        with self.assertRaises(ValueError):
            coord.lease_acquire(self.root, "r", "a", ttl_s=-1)
        # 未持有者的 release：not-held，不落账。
        self.assertEqual(coord.lease_release(self.root, "nope", "t")["reason"],
                         "not-held")


class TestScenarioDelivery(Base):
    """场景 2 送达（上限表㉟判据之二）：signal 落账 + 回执 claim-once。"""

    def test_send_receive_receipt_once(self):
        self.assertTrue(coord.signal_send(
            self.root, "sig-1", payload="交接物清单", sender="agent-a")["ok"])
        # 重复投递幂等拒收（不覆盖、不落第二行）。
        again = coord.signal_send(self.root, "sig-1", payload="改版", sender="agent-a")
        self.assertFalse(again["ok"])
        self.assertEqual(again["reason"], "already-sent")
        # 领取：回执带回 payload 与发送者。
        got = coord.signal_receive(self.root, "sig-1", receiver="agent-b")
        self.assertTrue(got["ok"])
        self.assertEqual(got["data"], "交接物清单")
        self.assertEqual(got["sender"], "agent-a")
        # 第二份回执 claim-once 拒收。
        dup = coord.signal_receive(self.root, "sig-1", receiver="agent-c")
        self.assertFalse(dup["ok"])
        self.assertEqual(dup["reason"], "already-received")
        ro = self.conn_ro()
        try:
            pk = coord.signal_peek(ro, "sig-1")
            self.assertEqual((pk["state"], pk["receiver"], pk["payload"]),
                             ("received", "agent-b", "交接物清单"))
            n = ro.execute("SELECT count(*) FROM coord WHERE kind='signal' "
                           "AND state='received' AND name='sig-1'").fetchone()[0]
            self.assertEqual(n, 1)   # 回执恰一份
        finally:
            ro.close()

    def test_receive_before_send_fails(self):
        out = coord.signal_receive(self.root, "ghost", receiver="agent-b")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "no-signal")

    def test_delivery_across_sessions(self):
        """送达跨会话：发送方落账后不再在场（无进程内状态），接收方的
        receive 自开新连接照常拿到信号与 payload——协调账零会话内状态。"""
        self.assertTrue(coord.signal_send(self.root, "sig-x",
                                          payload="跨会话 payload",
                                          sender="agent-a")["ok"])
        got = coord.signal_receive(self.root, "sig-x", receiver="agent-b")
        self.assertTrue(got["ok"])
        self.assertEqual(got["data"], "跨会话 payload")
        # 回执对第三方（全新只读连接）可见。
        pk = coord.signal_peek(self.conn_ro(), "sig-x")
        self.assertEqual((pk["state"], pk["receiver"]), ("received", "agent-b"))

    def test_payload_cap(self):
        """payload 截断口径（_DATA_MAX=2000；全文归调用方工件）。"""
        self.assertTrue(coord.signal_send(self.root, "sig-big",
                                          payload="x" * 9999,
                                          sender="a")["ok"])
        pk = coord.signal_peek(self.conn_ro(), "sig-big")
        self.assertEqual(len(pk["payload"]), 2000)

    def test_checkpoint_oversize_rejected_not_truncated(self):
        """checkpoint 超限 fail-closed（评审必改）：断点是「崩溃后靠它续跑」
        的主存储，静默截断 = 读回残缺状态照常续跑——超 _DATA_MAX 拒绝
        {ok:False}，绝不截断落账（signal 的截断口径不适用，见上测）。"""
        big = "x" * 3001
        out = coord.checkpoint_save(self.root, "cp-big", big, owner="a")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "checkpoint-too-large")
        self.assertEqual((out["max"], out["size"]), (2000, 3001))
        # 拒绝即零落账：读回无历史，不是截断后的 2000 字节残行
        self.assertEqual(coord.checkpoint_load(self.conn_ro(), "cp-big"),
                         {"found": False})
        # 恰在限内（_DATA_MAX）照常落读往返，不误伤
        self.assertTrue(coord.checkpoint_save(self.root, "cp-ok",
                                              "y" * 2000, owner="a")["ok"])
        loaded = coord.checkpoint_load(self.conn_ro(), "cp-ok")
        self.assertEqual(len(loaded["data"]), 2000)


class TestScenarioExpiry(Base):
    """场景 3 过期接管（上限表㉟判据之三）。"""

    def test_not_expired_not_taken(self):
        self.assertTrue(coord.lease_acquire(self.root, "res", "agent-a",
                                            ttl_s=30)["ok"])
        b = coord.lease_acquire(self.root, "res", "agent-b", ttl_s=30)
        self.assertFalse(b["ok"])   # TTL 未到：不误伤活主

    def test_expired_takeover_and_stale_token(self):
        a = coord.lease_acquire(self.root, "res", "agent-a", ttl_s=1)
        self.assertTrue(a["ok"])
        time.sleep(1.2)   # TTL 到期（秒精度口径，>1s 余量）
        b = coord.lease_acquire(self.root, "res", "agent-b", ttl_s=30)
        self.assertTrue(b["ok"])
        self.assertTrue(b["took_over"])
        # 账面接管凭据：同一行迁移为 granted，chain 留 takeover 链与前主
        # （状态账一行一真相，最近一次迁移的凭据在 chain/ts）。
        ro = self.conn_ro()
        try:
            state, owner, chain = ro.execute(
                "SELECT state, owner, chain FROM coord "
                "WHERE kind='lease' AND name='res'").fetchone()
            self.assertEqual((state, owner), ("granted", "agent-b"))
            self.assertEqual(chain, "takeover:agent-a")
        finally:
            ro.close()
        # 旧主持陈旧 token 释放被拒——接管后旧主管不了新主的租约。
        stale = coord.lease_release(self.root, "res", a["token"])
        self.assertFalse(stale["ok"])
        self.assertEqual(stale["reason"], "stale-token")
        # 新主正常释放。
        self.assertTrue(coord.lease_release(self.root, "res", b["token"])["ok"])

    def test_peek_reports_expiry(self):
        self.assertTrue(coord.lease_acquire(self.root, "res", "agent-a",
                                            ttl_s=1)["ok"])
        ro = self.conn_ro()
        try:
            self.assertTrue(coord.lease_peek(ro, "res")["held"])
            self.assertFalse(coord.lease_peek(ro, "res")["expired"])
        finally:
            ro.close()
        time.sleep(1.2)
        ro = self.conn_ro()
        try:
            pk = coord.lease_peek(ro, "res")
            self.assertFalse(pk["held"])    # 到期即不可再算「在持」
            self.assertTrue(pk["expired"])
        finally:
            ro.close()


class TestScenarioCrash(Base):
    """场景 4 崩溃回收（上限表㉟判据之四）：无 release 的死主 + 断点续跑。"""

    def test_crash_then_reclaim_then_takeover(self):
        # agent-a 立租、存检查点，然后「崩溃」：不 release、进程即逝——
        # 账面只剩在期 granted 行（真崩溃连 rollback 都没有，落账即真相）。
        # 时刻全走显式 now 测试缝（coord 模块 docstring 登记的缝，生产不传）：
        # ttl=1s 是秒精度串，立租落在秒尾时「未到期」判定的墙钟余量最坏
        # 不足 1ms——2026-11-17 全量门内 early reclaim 误伤活主翻红一次
        # （隔离复跑恒绿）。判据改由显式时刻驱动，四步验收本身不变。
        a = coord.lease_acquire(self.root, "job-1", "agent-a", ttl_s=1,
                                now="2026-01-01T00:00:00")
        self.assertTrue(a["ok"])
        self.assertTrue(coord.checkpoint_save(
            self.root, "job-1", data='{"done": 3, "next": 4}',
            owner="agent-a")["ok"])
        # TTL 未到：回收不误伤（活主保护）。
        early = coord.reclaim(self.root, now="2026-01-01T00:00:00")
        self.assertEqual(early["reclaimed"], [])
        # TTL 到期：显式回收落账，资源让位。
        rec = coord.reclaim(self.root, now="2026-01-01T00:00:02")
        self.assertEqual(rec["reclaimed"], ["job-1"])
        ro = self.conn_ro()
        try:
            self.assertEqual(coord.lease_peek(ro, "job-1")["state"], "reclaimed")
        finally:
            ro.close()
        # 接管者拿回资源；旧 token 已成陈旧凭据。
        b = coord.lease_acquire(self.root, "job-1", "agent-b", ttl_s=30)
        self.assertTrue(b["ok"])
        self.assertFalse(coord.lease_release(self.root, "job-1",
                                             a["token"])["ok"])
        # 断点续跑：全新连接读回崩溃者最后的检查点。
        cp = coord.checkpoint_load(self.conn_ro(), "job-1")
        self.assertTrue(cp["found"])
        self.assertEqual(cp["data"], '{"done": 3, "next": 4}')
        self.assertEqual(cp["owner"], "agent-a")

    def test_real_process_crash_reclaimed_and_resumed(self):
        """真进程崩溃注入（os._exit(67) 跳过一切收尾）：子进程立租 + 存
        断点后进程即逝，无 release 无 rollback——回收与续跑都必须从账面
        （不是测试进程内状态）救回来。"""
        root = rootmod.init_root(self.tmp / "crash-root")
        r = subprocess.run(
            [PY, "-c", CRASH_WORKER, str(SRC), str(root.path), "job-crash"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120, env=_coord_env())
        self.assertEqual(r.returncode, 67,
                         "worker 应死在崩溃注入点（os._exit 67），实得 %s / %s"
                         % (r.returncode, (r.stderr or "")[-300:]))
        # 崩溃现场：租约在期 granted（无 release）、断点已落账可读。
        ro = root.connect_ro()
        try:
            pk = coord.lease_peek(ro, "job-crash")
            self.assertEqual((pk["state"], pk["owner"]),
                             ("granted", "agent-crash"))
            cp = coord.checkpoint_load(ro, "job-crash")
        finally:
            ro.close()
        self.assertEqual((cp["found"], cp["data"], cp["owner"]),
                         (True, '{"done": 7}', "agent-crash"))
        # TTL 到期：reclaim 显式回收死主，资源让位；接管者立租成功。
        time.sleep(1.2)
        rec = coord.reclaim(root)
        self.assertEqual(rec["reclaimed"], ["job-crash"])
        b = coord.lease_acquire(root, "job-crash", "agent-b", ttl_s=30)
        self.assertTrue(b["ok"])
        # 断点续跑：接管者（全新连接）读回崩溃者最后的检查点。
        ro = root.connect_ro()
        try:
            cp2 = coord.checkpoint_load(ro, "job-crash")
        finally:
            ro.close()
        self.assertEqual((cp2["found"], cp2["data"]), (True, '{"done": 7}'))

    def test_reclaim_idempotent_and_empty(self):
        out = coord.reclaim(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["reclaimed"], [])
        # released 租约不是回收对象（已还）。
        a = coord.lease_acquire(self.root, "r", "a", ttl_s=1)
        coord.lease_release(self.root, "r", a["token"])
        time.sleep(1.2)
        self.assertEqual(coord.reclaim(self.root)["reclaimed"], [])

    def test_checkpoint_latest_wins(self):
        self.assertTrue(coord.checkpoint_save(self.root, "j", "v1")["ok"])
        self.assertTrue(coord.checkpoint_save(self.root, "j", "v2",
                                              owner="a")["ok"])
        cp = coord.checkpoint_load(self.conn_ro(), "j")
        self.assertEqual(cp["data"], "v2")   # 最新行即当前快照


class TestWatcher(Base):
    """watcher(mtime 签名) —— 基线/比对/删除/ack 生命周期。"""

    def test_watch_changed_ack_cycle(self):
        f = self.tmp / "watched.txt"
        f.write_text("v1", encoding="utf-8")
        w = coord.watcher_watch(self.root, "cfg", f)
        self.assertTrue(w["ok"])
        size_s, _, ns_s = w["sig"].partition(":")   # 签名口径 size:mtime_ns
        self.assertTrue(size_s.isdigit() and ns_s.isdigit(), w["sig"])
        ro = self.conn_ro()
        try:
            self.assertFalse(coord.watcher_changed(ro, "cfg", f)["changed"])
        finally:
            ro.close()
        # 字节级追加必可见（size 并入签名——部分 FS mtime 粒度粗）。
        with open(f, "a", encoding="utf-8") as fh:
            fh.write("-appended")
        ro = self.conn_ro()
        try:
            ch = coord.watcher_changed(ro, "cfg", f)
            self.assertTrue(ch["changed"])
            self.assertFalse(ch["gone"])
            self.assertNotEqual(ch["sig"], ch["prev"])
        finally:
            ro.close()
        # ack = 重挂基线（变更处理后刷新），基线后恢复「没变」。
        self.assertTrue(coord.watcher_watch(self.root, "cfg", f)["ok"])
        ro = self.conn_ro()
        try:
            self.assertFalse(coord.watcher_changed(ro, "cfg", f)["changed"])
        finally:
            ro.close()

    def test_deleted_file_is_a_change(self):
        f = self.tmp / "gone.txt"
        f.write_text("x", encoding="utf-8")
        coord.watcher_watch(self.root, "w", f)
        f.unlink()
        ch = coord.watcher_changed(self.conn_ro(), "w", f)
        self.assertTrue(ch["changed"])
        self.assertTrue(ch["gone"])

    def test_fail_closed_without_baseline_or_file(self):
        # 未立基线：比对拒绝作答（「没变」是假答案）。
        with self.assertRaises(ValueError):
            coord.watcher_changed(self.conn_ro(), "never-watched",
                                  self.tmp / "any.txt")
        # 目标不在场：立基线是调用方错误（与「被删」语义不可混）。
        with self.assertRaises(ValueError):
            coord.watcher_watch(self.root, "w", self.tmp / "missing.txt")
        with self.assertRaises(ValueError):
            coord.watcher_watch(self.root, "", self.tmp / "missing.txt")


class TestFailOpenAndReadonly(Base):
    """读侧 fail-open / 只读根，与手写投影纪律对齐。"""

    def test_projections_fail_open_on_bare_db(self):
        bare = sqlite3.connect(":memory:")
        try:
            self.assertEqual(coord.lease_peek(bare, "r"),
                             {"found": False, "held": False})
            self.assertEqual(coord.signal_peek(bare, "s"), {"found": False})
            self.assertEqual(coord.checkpoint_load(bare, "c"), {"found": False})
        finally:
            bare.close()

    def test_mutations_refuse_readonly_root(self):
        ro_root = rootmod.Root(self.tmp / "not-a-root").open()   # 未初始化根
        self.assertTrue(ro_root.readonly)
        out = coord.lease_acquire(ro_root, "r", "a")
        self.assertFalse(out["ok"])
        self.assertTrue(out.get("readonly"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
