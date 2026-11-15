#!/usr/bin/env python3
"""M1-G2-1 · FTS5 词面索引层（蓝图 §5 M1·㉑/㉒：「FTS5 承接词面」）的形态断言。

验收口径（M1-G2-1）：
  1. **删表重放重建逐位一致**：DROP 虚表后从同一批条目重放 rebuild，
     五张影子表逐字节一致（fts_index.fingerprint），且输入顺序打乱不影响结果
     ——重建是纯函数（bench ②「重建逐位一致」的判据函数同源）；
  2. **FTS 查询绿**：中文 2-gram / 拉丁整词命中、行形与 retrieve.search
     逐键一致、scope 口径（本圈 + global）一致、limit 与确定性排序；
  3. **fail-open 分界**：读侧（search/count/fingerprint）失败一律空值不抛，
     rebuild 是显式重建动作、失败向上抛。

bench fts_ingest@279k <500s 由 M1-G4-3 的 bench target 出数（tools/bench.py
bench_fts_ingest），本文件只钉层级行为——20k 行同口径（800 字符/条）节奏实测
~2.2s，279k 线性外推 ~31s，对 <500s 验收与「≥2× 于 ai-memory 1,031s」均有
~16× 量级余量（本机实测的外推佐证，非 bench 口径）。

运行：python tests/test_fts_index.py
"""
from __future__ import annotations

import random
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

from memory_ecology import fts_index, ledger, paths, retrieve  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-fts-"))
        self.conn = ledger.open_rw(self.tmp / "eco.db")

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    @staticmethod
    def corpus(n: int = 500) -> list:
        """确定性混合语料（中文/拉丁/多圈）——重放一致性的输入。"""
        out = []
        for i in range(n):
            body = ("条目%d 这是第%d条记忆正文，检索词面走 FTS5；"
                    "latin words alpha-%d memory-load。" % (i, i, i % 97))
            out.append({"id": "mem-%05d" % i, "body": body,
                        "kind": "semantic" if i % 2 else "procedure",
                        "scope": ("work" if i % 3 else "global")})
        return out


class TestSchemaAndFill(Base):
    """建表 + 填充：幂等建表、去重排序、行数与行号确定。"""

    def test_ensure_idempotent(self):
        self.assertTrue(fts_index.ensure(self.conn))
        self.assertTrue(fts_index.ensure(self.conn))   # 幂等：二次不抛不重建
        objs = {r[0]: r[1] for r in self.conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name='mem_fts'")}
        self.assertEqual(objs, {"mem_fts": "table"})

    def test_rebuild_dedup_sorts_and_counts(self):
        items = self.corpus(50)
        dup = dict(items[7]); dup["body"] = "重复 id 后写覆盖 " + dup["body"]
        n = fts_index.rebuild(self.conn, items + [dup])
        self.conn.commit()
        self.assertEqual((n, fts_index.count(self.conn)), (50, 50))
        # 去重取后写 + 按 id 排序插入 → rowid 1..N 确定（重建逐位一致的地基）
        rows = self.conn.execute(
            "SELECT rowid, id FROM mem_fts ORDER BY rowid").fetchall()
        self.assertEqual([r[0] for r in rows], list(range(1, 51)))
        self.assertEqual([r[1] for r in rows],
                         ["mem-%05d" % i for i in range(50)])
        body = self.conn.execute(
            "SELECT body FROM mem_fts WHERE id='mem-00007'").fetchone()[0]
        # body 是预分词词面（run 整串 + 2-gram），断言按 token 切分
        toks = body.split()
        self.assertIn("重复", toks)
        self.assertIn("后写覆盖", toks)

    def test_row_defaults_match_retrieve_search(self):
        """缺键回落与 retrieve.search 同一口径（kind=semantic / scope=global）。"""
        fts_index.rebuild(self.conn, [{"id": "m1", "body": "正文记忆"}])
        self.conn.commit()
        r = fts_index.search(self.conn, "正文")[0]
        self.assertEqual((r["kind"], r["scope"], r["chars"]),
                         ("semantic", "global", len("正文记忆")))

    def test_indexed_body_is_pretokenized(self):
        """索引存的是预分词词面（分词单源 retrieve.terms）——中文 2-gram 可查的根据。"""
        fts_index.rebuild(self.conn, [{"id": "m1", "body": "记忆海"}])
        self.conn.commit()
        body = self.conn.execute("SELECT body FROM mem_fts").fetchone()[0]
        self.assertEqual(body, " ".join(retrieve.terms("记忆海")))


class TestSearch(Base):
    """FTS 查询：命中口径、行形、scope、limit、确定性。"""

    def setUp(self):
        super().setUp()
        self.items = [
            {"id": "mem-002", "body": "记忆海与知识网设计：检索走 FTS5 词面索引",
             "kind": "semantic", "scope": "work"},
            {"id": "mem-001", "body": "alpha beta gamma 记忆整理引擎 memory load",
             "kind": "semantic", "scope": "global"},
            {"id": "mem-003", "body": "纯标点条目没有检索价值", "kind": "semantic",
             "scope": "work"},
            {"id": "mem-004", "body": "另一圈的记忆条目", "kind": "semantic",
             "scope": "other"},
        ]
        fts_index.rebuild(self.conn, self.items)
        self.conn.commit()

    def test_chinese_2gram_and_latin_hits(self):
        ids = [r["id"] for r in fts_index.search(self.conn, "记忆")]
        self.assertEqual(set(ids), {"mem-002", "mem-001", "mem-004"})
        self.assertEqual([r["id"] for r in fts_index.search(self.conn, "alpha")],
                         ["mem-001"])

    def test_row_shape_matches_retrieve_search(self):
        r = fts_index.search(self.conn, "记忆")[0]
        self.assertEqual(set(r), {"id", "kind", "scope", "score", "line", "chars"})
        it = [x for x in self.items if x["id"] == r["id"]][0]
        self.assertEqual(r["line"],
                         paths.norm_text(it["body"])[:retrieve.CATALOG_LINE_MAX])
        self.assertEqual(r["chars"], len(it["body"]))

    def test_scope_includes_global_excludes_others(self):
        """scope 口径与 retrieve.search 逐字对齐：本圈 + global 可见。

        断言取集合（排序见 TestReplayBitIdentical 的确定性口径）——bm25 的
        短文档占先随 k1/b 常数走，不在这条测试里钉死。
        """
        self.assertEqual(sorted(r["id"] for r in
                                fts_index.search(self.conn, "记忆", scope="work")),
                         ["mem-001", "mem-002"])
        self.assertEqual([r["id"] for r in
                          fts_index.search(self.conn, "记忆", scope="nothing")],
                         ["mem-001"])
        self.assertEqual(sorted(r["id"] for r in
                                fts_index.search(self.conn, "记忆", scope="other")),
                         ["mem-001", "mem-004"])

    def test_limit_and_empty_and_punctuation(self):
        self.assertEqual(len(fts_index.search(self.conn, "记忆", limit=2)), 2)
        self.assertEqual(fts_index.search(self.conn, "xyzzy"), [])   # 全库无此词面
        self.assertEqual(fts_index.search(self.conn, "+.#-"), [])   # 零 token 查询
        self.assertEqual(fts_index.search(None, "记忆"), [])

    def test_match_expr_escapes_quotes(self):
        """引号翻倍加固（评审必改钉子）：分词单源未来若切 tokenize.terms（jieba
        档只经 _keep 过滤，不保证无引号），含引号 token 不得把 MATCH 打成语法
        错 → search 捕 sqlite3.Error 静默返 [] 的假空。mock terms 注入带引号
        token 模拟未来单源：带引号 token 降级为查不到，正文词照常命中。"""
        with mock.patch.object(retrieve, "terms", lambda q: ['a"b', "记忆"]):
            self.assertEqual(fts_index._match_expr("whatever"),
                             '"a""b" OR "记忆"')
            ids = [r["id"] for r in fts_index.search(self.conn, 'a"b 记忆')]
        self.assertEqual(set(ids), {"mem-001", "mem-002", "mem-004"},
                         "引号 token 未拖垮整个查询（修复前 MATCH 语法错 → 假空）")

    def test_upsert_and_remove(self):
        fts_index.upsert(self.conn, {"id": "mem-005", "body": "增量记忆 unique-token-xyz",
                                     "scope": "work"})
        fts_index.upsert(self.conn, {"id": "mem-001", "body": "改写后换成 gamma 词",
                                     "scope": "global"})
        self.conn.commit()
        self.assertEqual(fts_index.count(self.conn), 5)   # 4 原有 + 新 1；同 id 覆盖不重复
        self.assertEqual([r["id"] for r in
                          fts_index.search(self.conn, "unique-token-xyz")], ["mem-005"])
        self.assertEqual(fts_index.search(self.conn, "alpha"), [])
        fts_index.remove(self.conn, "mem-005")
        fts_index.remove(self.conn, "mem-005")            # 幂等
        self.conn.commit()
        self.assertEqual((fts_index.count(self.conn),
                          fts_index.search(self.conn, "unique-token-xyz")), (4, []))


class TestTxnBoundary(Base):
    """M1-G4-3 接线契约（robustness 收口）：upsert/remove **不 commit**——
    增量留在调用方事务里，第二连接不可见，调用方 commit 后才对库可见。
    把「调过 upsert = 已持久」的误读钉死（契约文本见两函数 docstring）。"""

    def test_upsert_remove_stay_in_caller_txn(self):
        self.assertTrue(fts_index.ensure(self.conn))
        fts_index.upsert(self.conn, {"id": "t1", "body": "事务边界钉子 token-q",
                                     "scope": "global"})
        self.assertTrue(self.conn.in_transaction,
                        "upsert 后不在事务里 = 有人代管了提交点（契约漂移）")
        other = ledger.open_ro(self.tmp / "eco.db")   # 第二连接：未提交不可见
        try:
            self.assertEqual(fts_index.count(other), 0)
        finally:
            other.close()
        self.conn.commit()
        other = ledger.open_ro(self.tmp / "eco.db")
        try:
            self.assertEqual([r["id"] for r in
                              fts_index.search(other, "token-q")], ["t1"])
        finally:
            other.close()
        fts_index.remove(self.conn, "t1")
        self.assertTrue(self.conn.in_transaction)     # remove 同契约
        self.conn.commit()
        other = ledger.open_ro(self.tmp / "eco.db")
        try:
            self.assertEqual(fts_index.count(other), 0)
        finally:
            other.close()


class TestReplayBitIdentical(Base):
    """验收 1：删表重放重建逐位一致（输入打乱也不影响——rebuild 内部排序）。"""

    def test_drop_and_rebuild_is_bit_identical(self):
        items = self.corpus(500)
        fts_index.rebuild(self.conn, items)
        self.conn.commit()
        fp1 = fts_index.fingerprint(self.conn)
        self.assertNotEqual(fp1, "")
        hits1 = [(r["id"], r["score"]) for r in fts_index.search(self.conn, "记忆 检索")]

        # fingerprint 幂等：同一状态两次同值
        self.assertEqual(fts_index.fingerprint(self.conn), fp1)

        # 删表（重放窗口：索引彻底不存在）→ 重放（输入顺序打乱）
        self.conn.execute("DROP TABLE mem_fts")
        self.conn.commit()
        self.assertEqual((fts_index.count(self.conn), fts_index.fingerprint(self.conn)),
                         (0, ""))
        shuffled = list(items)
        random.Random(2026).shuffle(shuffled)
        fts_index.rebuild(self.conn, shuffled)
        self.conn.commit()

        self.assertEqual(fts_index.fingerprint(self.conn), fp1,
                         "删表重放后影子表逐位不一致")
        hits2 = [(r["id"], r["score"]) for r in fts_index.search(self.conn, "记忆 检索")]
        self.assertEqual(hits2, hits1, "重放后查询结果（含得分）不一致")

    def test_replay_in_fresh_connection_is_bit_identical(self):
        """跨连接重放一致（bench 重建跑在新连接/新进程上）。"""
        items = self.corpus(200)
        fts_index.rebuild(self.conn, items)
        self.conn.commit()
        fp1 = fts_index.fingerprint(self.conn)
        self.conn.close()
        self.conn = ledger.open_rw(self.tmp / "eco.db")
        fts_index.rebuild(self.conn, items)
        self.conn.commit()
        self.assertEqual(fts_index.fingerprint(self.conn), fp1)


class TestFailOpen(Base):
    """读侧空值不抛；写侧显式动作抛。"""

    def test_none_conn_returns_empty(self):
        self.assertFalse(fts_index.ensure(None))
        self.assertEqual((fts_index.count(None), fts_index.search(None, "x"),
                          fts_index.fingerprint(None)), (0, [], ""))
        fts_index.upsert(None, {"id": "x", "body": "y"})   # 不抛
        fts_index.remove(None, "x")                        # 不抛

    def test_missing_table_and_readonly(self):
        # 从未建过索引的库：读侧空值、写侧 ensure 返回 False（不建出索引）
        raw = sqlite3.connect(str(self.tmp / "plain.db"))
        raw.commit(); raw.close()
        ro = ledger.open_ro(self.tmp / "plain.db")
        try:
            self.assertEqual((fts_index.count(ro), fts_index.search(ro, "x"),
                              fts_index.fingerprint(ro)), (0, [], ""))
            self.assertFalse(fts_index.ensure(ro))
        finally:
            ro.close()
        # 已有索引的库只读打开：查询照常工作（FTS 读侧服务 GUI/体检的口径）
        fts_index.rebuild(self.conn, [{"id": "m1", "body": "只读记忆"}])
        self.conn.commit(); self.conn.close()
        ro = ledger.open_ro(self.tmp / "eco.db")
        try:
            self.assertEqual([r["id"] for r in fts_index.search(ro, "只读")], ["m1"])
            self.assertNotEqual(fts_index.fingerprint(ro), "")
        finally:
            ro.close()

    def test_rebuild_raises_on_failure(self):
        """rebuild 是显式重建动作：失败向上抛，绝不静默 no-op（bench 假绿防线）。"""
        # 只读连接 + 索引不存在 → DROP/CREATE 失败必须抛出
        raw = sqlite3.connect(str(self.tmp / "plain.db"))
        raw.commit(); raw.close()
        ro = ledger.open_ro(self.tmp / "plain.db")
        try:
            with self.assertRaises(sqlite3.Error):
                fts_index.rebuild(ro, [{"id": "m1", "body": "x"}])
        finally:
            ro.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
