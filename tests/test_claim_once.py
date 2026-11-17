#!/usr/bin/env python3
"""M4-G1-2 · claim-once + tool-result 原生 kind（门① kind 注册）的测试矩阵。

验收口径（工作项 M4-G1-2；挂上限表 ⑱ claim-once 轴与 ⑫ tool-trace kind）：
  1. **ledger 唯一约束**：claim_ledger.key PRIMARY KEY——唯一约束在**库层**
     （直插同 key 的第二行必 IntegrityError），不在应用层；二次 claim 拒
     already-claimed 且持有者信息带回；done 终态后**永不复领**。
  2. **proclock 争用恰一成功**：N 个领班（进程内线程 + 真子进程两档）争用
     同一 key，恰一 ok；失败原因只落在锁层（locked）或账层（already-claimed），
     账面恰好一行。
  3. **tool-result e2e**：`- [tool-result] …` 候选行过门① 落 detail 时 kind
     不塌缩（type=tool-result 原样入库——⑯ V7 位置修订：路径/ID/错误 token
     保真，⑱ 不受损）；tool-trace 拼法经别名归一；回读 roundtrip 不退化；
     重复投递走 dup 印证不重复建条；门② 不把 tool-result 提进 L1；
     未注册的词照旧塌 semantic（词汇表只扩不乱）。

运行：python tests/test_claim_once.py
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import (  # noqa: E402
    gates, handoff, kinds, ledger, paths, proclock, rel,
    root as rootmod, store)

# 争用面规模（线程/进程数——恰一成功的"多"要够多才有说服力，但别拖测试时长）
CONTENDERS = 6


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-claim-"))
        self.root_path = self.tmp / "root"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def init(self) -> rootmod.Root:
        return rootmod.init_root(self.root_path)

    def rows(self, root, sql, args=()):
        conn = root.connect()
        try:
            return conn.execute(sql, args).fetchall()
        finally:
            conn.close()

    def child_env(self) -> dict:
        e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
             "PYTHONPATH": str(SRC)}
        e.pop("MEMORY_ECOLOGY_ROOT", None)
        return e


# ── 1. kind 注册表（门① 词汇表）─────────────────────────────────────

class TestKindRegistry(Base):
    def test_native_kind_registered_by_import(self):
        # import 副作用（门① 激活点在 gates 的 import 链上）：
        self.assertIn("tool-result", kinds.vocabulary())
        self.assertIn("tool-result", store.TYPES)
        # gates import kinds（注册点接线在门① 模块里，不是测试里手工调）
        self.assertTrue(hasattr(gates, "kinds"))

    def test_tool_trace_spelling_normalized(self):
        # ⑫ 的拼法与 ⑱ 的拼法是同一个 kind（词汇表不做双源）
        for raw in ("tool-trace", "tool_trace", "toolresult", "tool_result"):
            self.assertEqual(store.norm_type(raw), "tool-result", raw)

    def test_unregistered_word_still_collapses(self):
        # 门① 纪律不变：注册表只扩不乱，未知词照旧塌 semantic（不造新词）
        self.assertEqual(store.norm_type("widget-foo"), "semantic")
        self.assertEqual(store.norm_type(""), "semantic")

    def test_register_idempotent_and_strict(self):
        n0 = len(store.TYPES)
        self.assertFalse(kinds.register("tool-result"))      # 已注册 → False
        self.assertEqual(len(store.TYPES), n0)               # 词汇表不重复追加
        with self.assertRaises(ValueError):
            kinds.register("Bad Kind")                       # 非法名注册点就拒
        self.assertEqual(len(store.TYPES), n0)
        # 别名只补缺：注册不覆盖 store 既有别名指向
        self.assertEqual(store.TYPE_ALIASES.get("fact"), "semantic")

    def test_bypass_read_process_sees_registered_kind(self):
        # 评审必改（读侧覆盖）：仅 import root/store 的旁路进程（等价
        # eco load/catalog/l1/serve 的 import 面，不碰 gates/kinds）里词汇表
        # 也已在场——root import 即注册（root.item→store.norm_type 的读路径
        # 要求词汇表在读前就位）。必须真子进程：本套件自身已 import 过 kinds，
        # 进程内测不出「只有 root/store」的 import 面。
        code = (
            "import sys; sys.path.insert(0, sys.argv[1]); "
            "from memory_ecology import root, store; "   # 刻意不 import gates/kinds
            "assert 'tool-result' in store.TYPES, store.TYPES; "
            "assert store.norm_type('tool-trace') == 'tool-result'; "
            "print('registered')"
        )
        p = subprocess.run(
            [sys.executable, "-I", "-c", code, str(SRC)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120)
        self.assertEqual(p.returncode, 0, (p.stderr or "")[-400:])
        self.assertIn("registered", p.stdout)


# ── 2. tool-result e2e（候选行 → 门① → detail → 回读）────────────────

class TestToolResultE2E(Base):
    LINE = ("- [tool-result] cmd=pytest tests/test_x.py exit=2 "
            "log=build/pytest.log（工具失败现场原样入库）")

    def _deposit_line(self, root, sess: str, line: str) -> None:
        # 候选行形与 cli.cmd_deposit 同一格式（`- [kind] text`）；文件名走
        # deposit 的命名契约（cand-YYYYMMDD-<session>.md），session 由此推断。
        day = paths.today().replace("-", "")
        paths.write_atomic(root.pending / ("cand-%s-%s.md" % (day, sess)),
                           line + "\n")

    def test_tool_result_survives_gate1_and_roundtrip(self):
        root = self.init()
        self._deposit_line(root, "t1", self.LINE)
        out = gates.integrate(root)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["new"], 1, out)
        mid = out["ids"][0]
        # kind 不塌缩：type=tool-result 原样入库（路径/错误 token 在正文里保真）
        it = root.item(mid)
        self.assertEqual(it["type"], "tool-result")
        self.assertIn("exit=2", it["body"])
        self.assertIn("build/pytest.log", it["body"])
        # 回读 roundtrip：items() 重载后 type 不退化（注册进词汇表才做得到）
        self.assertTrue(any(i["name"] == mid and i["type"] == "tool-result"
                            for i in root.items()))
        # 门① 账：恰一 ADD 行
        n = self.rows(root, "SELECT count(*) FROM ledger_events "
                            "WHERE gate='gate1' AND action='ADD' AND subject_id=?",
                      (mid,))[0][0]
        self.assertEqual(n, 1)

    def test_tool_trace_alias_line_lands_as_tool_result(self):
        root = self.init()
        self._deposit_line(root, "t2", "- [tool-trace] cmd=deploy.sh exit=1")
        out = gates.integrate(root)
        self.assertEqual(out["new"], 1, out)
        it = root.item(out["ids"][0])
        self.assertEqual(it["type"], "tool-result")   # 别名归一到 canonical
        self.assertEqual(store.norm_type("tool-trace"), "tool-result")

    def test_redeposit_is_dup_corroboration_not_new_item(self):
        root = self.init()
        self._deposit_line(root, "t3", self.LINE)
        gates.integrate(root)
        self._deposit_line(root, "t4", self.LINE)   # 同内容再投（另一文件）
        out = gates.integrate(root)
        self.assertEqual(out["dups"], 1, out)
        self.assertEqual(out["new"], 0, out)

    def test_gate2_never_promotes_tool_result(self):
        # tool-result 不是 L1 素材：门② blocked type-not-promotable（原语面
        # 只进 detail/检索，不进记忆的"人读视图"——⑱ 任务记忆的分工）
        root = self.init()
        self._deposit_line(root, "t5", self.LINE)
        gates.integrate(root)
        q = gates.quota(root)
        self.assertTrue(q["ok"], q)
        self.assertTrue(any(b.get("why") == "type-not-promotable"
                            for b in q["blocked_sample"]), q["blocked_sample"])

    def test_unregistered_kind_line_still_collapses(self):
        # 未注册词的行形照旧塌 semantic（注册表没开旁门）
        root = self.init()
        self._deposit_line(root, "t6", "- [totally-new] 未知词的候选行")
        out = gates.integrate(root)
        self.assertEqual(out["new"], 1, out)
        self.assertEqual(root.item(out["ids"][0])["type"], "semantic")


# ── 3. ledger 唯一约束（⑱ 机制层第一层）─────────────────────────────

class TestClaimLedgerUnique(Base):
    KEY = "handoff:task-42"

    def test_unique_constraint_lives_in_the_db(self):
        root = self.init()
        conn = root.connect()
        try:
            self.assertTrue(kinds.ensure_claims(conn))
            conn.execute("INSERT INTO claim_ledger(key, claimer, claimed_at) "
                         "VALUES (?,?,?)", (self.KEY, "w1", paths.now()))
            conn.commit()
            with self.assertRaises(sqlite3.IntegrityError):
                # 约束不是应用层白名单：绕过 kinds.claim 直插同 key 必被库拒
                conn.execute("INSERT INTO claim_ledger(key, claimer, claimed_at) "
                             "VALUES (?,?,?)", (self.KEY, "w2", paths.now()))
        finally:
            conn.close()

    def test_second_claim_refused_with_holder(self):
        root = self.init()
        conn = root.connect()
        try:
            first = kinds.claim(self.root_path, self.KEY, "w1", conn)
            self.assertTrue(first["ok"], first)
            second = kinds.claim(self.root_path, self.KEY, "w2", conn)
        finally:
            conn.close()
        self.assertFalse(second["ok"], second)
        self.assertEqual(second["reason"], "already-claimed")
        self.assertEqual((second["holder"] or {}).get("claimer"), "w1")

    def test_done_is_terminal_never_reclaimed(self):
        root = self.init()
        conn = root.connect()
        try:
            self.assertTrue(kinds.claim(self.root_path, self.KEY, "w1", conn)["ok"])
            self.assertEqual(kinds.complete(conn, self.KEY)["status"], "done")
            again = kinds.claim(self.root_path, self.KEY, "w2", conn)
            self.assertEqual(again["reason"], "already-claimed", again)
            self.assertEqual((again["holder"] or {}).get("status"), "done")
            # 凭据史保留：done 行还在账上（claim-once 的账面依据）
            self.assertEqual(kinds.get(conn, self.KEY)["status"], "done")
            # complete 的边界态：重复 complete / 未领过的 key
            self.assertEqual(kinds.complete(conn, self.KEY)["reason"], "already-done")
            self.assertEqual(kinds.complete(conn, "handoff:nope")["reason"],
                             "not-found")
        finally:
            conn.close()

    def test_input_guards(self):
        root = self.init()
        conn = root.connect()
        try:
            self.assertEqual(kinds.claim(self.root_path, "  ", "w", conn)["reason"],
                             "empty-key")
            self.assertEqual(kinds.claim(self.root_path, self.KEY, "w")["reason"],
                             "no-ledger")
            self.assertIsNone(kinds.get(conn, "handoff:missing"))
            self.assertIsNone(kinds.get(None, self.KEY))
        finally:
            conn.close()

    def test_complete_never_raises_on_bare_or_readonly_ledger(self):
        # 评审必改（异常面三兄弟对齐）：claim 带 reason 返回、get 绝不抛——
        # complete 也不许向调用方抛裸 OperationalError（探针原样：内存裸库
        # 无表直调 complete）。裸库走 ensure_claims 惰性补建 → not-found；
        # 只读连接补建失败 → ledger-unavailable，两条都如实带 reason 返回。
        bare = sqlite3.connect(":memory:")
        try:
            self.assertEqual(kinds.complete(bare, "handoff:k")["reason"],
                             "not-found")
        finally:
            bare.close()
        ro_path = self.tmp / "ro-ledger.db"
        sqlite3.connect(str(ro_path)).close()   # 空库文件（无 claim_ledger）
        ro = sqlite3.connect("file:%s?mode=ro" % ro_path.as_posix(), uri=True)
        try:
            out = kinds.complete(ro, "handoff:k")
            self.assertEqual(out["reason"], "ledger-unavailable", out)
        finally:
            ro.close()


# ── 4. proclock 争用恰一成功（⑱ 机制层第二层）───────────────────────

CLAIMER_CODE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import kinds
from memory_ecology import root as rootmod
conn = rootmod.Root(sys.argv[2]).connect()
try:
    out = kinds.claim(sys.argv[2], sys.argv[3], "worker-" + sys.argv[4], conn)
finally:
    conn.close()
print(json.dumps(out, ensure_ascii=True))
"""


class TestContentionExactlyOne(Base):
    def _assert_exactly_one(self, results, rows_expected=1):
        oks = [r for r in results if r.get("ok")]
        self.assertEqual(len(oks), 1,
                         "恰一成功被破坏：oks=%d 全量=%s" % (len(oks), results))
        for r in results:
            if not r.get("ok"):
                # 失败只落在两层机制上：锁层（locked）或账层（already-claimed）
                self.assertIn(r.get("reason"), ("locked", "already-claimed"), r)
                self.assertEqual(r.get("key"), self.KEY)
        return oks[0]

    KEY = "handoff:contended-task"

    def test_threads_contend_exactly_one_wins(self):
        # 进程内争用：proclock 同进程重复 acquire 直接拒（already-held-in-
        # process → reason=locked）——恰一成功在锁层成立
        root = self.init()
        results, barrier = [], threading.Barrier(CONTENDERS)
        lock = threading.Lock()

        def worker(i):
            conn = rootmod.Root(self.root_path).connect()
            try:
                barrier.wait()
                r = kinds.claim(self.root_path, self.KEY, "thread-%d" % i, conn)
            finally:
                conn.close()
            with lock:
                results.append(r)

        threads = [threading.Thread(target=worker, args=(i,))
                   for i in range(CONTENDERS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        winner = self._assert_exactly_one(results)
        self.assertTrue(winner["claimer"].startswith("thread-"), winner)
        # 账面恰好一行（唯一约束 + 串行化的合取）
        n = self.rows(root, "SELECT count(*) FROM claim_ledger "
                            "WHERE key=?", (self.KEY,))[0][0]
        self.assertEqual(n, 1)

    def test_processes_contend_exactly_one_wins(self):
        # 真子进程争用（为什么必须是真进程：线程共享 _HELD 句柄表，测不出
        # 跨进程 OS 字节锁的互斥——test_concurrency 同款口径）
        root = self.init()
        conn = root.connect()
        try:
            self.assertTrue(kinds.ensure_claims(conn))   # 表先在，争用只争行
        finally:
            conn.close()
        procs = [subprocess.Popen(
            [sys.executable, "-c", CLAIMER_CODE, str(SRC), str(self.root_path),
             self.KEY, str(i)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            env=self.child_env()) for i in range(CONTENDERS)]
        results = []
        for p in procs:
            out, err = p.communicate(timeout=180)
            self.assertEqual(p.returncode, 0,
                             "领班子进程非零退出：%s" % (err or "")[:300])
            results.append(json.loads(out.strip().splitlines()[-1]))
        winner = self._assert_exactly_one(results)
        self.assertTrue(winner["claimer"].startswith("worker-"), winner)
        n = self.rows(root, "SELECT count(*) FROM claim_ledger "
                            "WHERE key=?", (self.KEY,))[0][0]
        self.assertEqual(n, 1)

    def test_contention_leaves_no_lock_residue(self):
        # 争用过后锁不残留：release 走了 finally，status() 报未持有
        # （下一个领班不被僵尸证据挡在门外）
        root = self.init()
        conn = root.connect()
        try:
            self.assertTrue(kinds.claim(self.root_path, self.KEY, "w1", conn)["ok"])
        finally:
            conn.close()
        self.assertFalse(proclock.status(
            self.root_path, kinds._claim_lock_name(self.KEY))["held"])


# ── 5. 组合：claim 提交点 × handoff 四步不 commit（评审必改 4）───────

class TestClaimHandoffComposition(Base):
    """claim/complete 是调用方连接上的提交点（docstring 显式登记），handoff
    四步不 commit（handoff.py 事务边界归调用方）——组合次序的两条契约：
      · 成功：ack 账行落好（未提交）后 claim 成功 → claim 的提交点把账行与
        凭据一起固化（恰一语义要求放锁前行对其它进程可见）；
      · 拒收：claim 撞 already-claimed **不 commit**（ensure_claims 也不在
        调用方事务内抢提交）→ 调用方回滚后 ack 账行不残留，claim 不替
        调用方固化半落态协议。"""

    def _seed_pending(self, root, task: str):
        """A 会话落 contract+prepare（已提交）；返回连接，ack 由调用方落。"""
        conn = root.connect()
        self.assertTrue(rel.ensure(conn))
        handoff.contract(conn, task, "sess-A")
        handoff.prepare(conn, task, "sess-A")
        conn.commit()
        return conn

    def _ack_rows(self, root, task: str) -> int:
        return self.rows(root, "SELECT count(*) FROM ledger_events WHERE "
                                "gate='sys' AND action='handoff.ack' AND "
                                "subject_id=?", (task,))[0][0]

    def test_claim_success_commits_pending_handoff_rows(self):
        root = self.init()
        conn = self._seed_pending(root, "task-42")
        try:
            handoff.ack(conn, "task-42", "sess-B")   # 未提交（四步不 commit）
            out = kinds.claim(self.root_path, "handoff:task-42", "sess-B", conn)
            self.assertTrue(out["ok"], out)
        finally:
            conn.close()
        # 新连接核验：ack 账行随 claim 的提交点固化、凭据在账
        self.assertEqual(self._ack_rows(root, "task-42"), 1)
        other = root.connect()
        try:
            self.assertEqual(kinds.get(other, "handoff:task-42")["claimer"],
                             "sess-B")
        finally:
            other.close()

    def test_claim_refusal_leaves_caller_transaction_rollbackable(self):
        root = self.init()
        conn = self._seed_pending(root, "task-43")
        try:
            # C 先领走（已提交的凭据）
            other = root.connect()
            try:
                self.assertTrue(kinds.claim(self.root_path, "handoff:task-43",
                                            "sess-C", other)["ok"])
            finally:
                other.close()
            # B 落 ack（未提交）后 claim 撞 C 的凭据：拒收、不 commit
            handoff.ack(conn, "task-43", "sess-B")
            out = kinds.claim(self.root_path, "handoff:task-43", "sess-B", conn)
            self.assertEqual(out["reason"], "already-claimed", out)
            conn.rollback()
        finally:
            conn.close()
        # 回滚后：B 的 ack 账行不残留（拒收路径没有固化调用方事务）
        self.assertEqual(self._ack_rows(root, "task-43"), 0)
        # C 的凭据原样在账
        other = root.connect()
        try:
            self.assertEqual(kinds.get(other, "handoff:task-43")["claimer"],
                             "sess-C")
        finally:
            other.close()

    def test_complete_is_commit_point(self):
        # complete 同为提交点：回执落定即固化（调用方不再 commit，done 也
        # 必须对新连接可见——close 未提交即丢，能看到 done 就是 commit 过）。
        root = self.init()
        conn = root.connect()
        try:
            self.assertTrue(kinds.claim(self.root_path, "handoff:task-44",
                                        "sess-B", conn)["ok"])
            self.assertEqual(kinds.complete(conn, "handoff:task-44")["status"],
                             "done")
        finally:
            conn.close()
        other = root.connect()
        try:
            self.assertEqual(kinds.get(other, "handoff:task-44")["status"],
                             "done")
        finally:
            other.close()


if __name__ == "__main__":
    unittest.main(verbosity=1)
