#!/usr/bin/env python3
"""向量档测试（M1-G2-4）——sqlite-vec 虚表（精确 KNN+元数据预过滤+按圈/月分区）
与睡眠引擎后台填充挂点的可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4②
「机制/证明口径」与 §5.1 全局硬约束 V5「extra 缺席=能力流关闭旗标，不假装等价」）。

分组：
  F0 旗标关闭  core 档（无 sqlite-vec）：vec_status 报 closed 并指名 eco[vec]、
              vec_query/vec_backfill 抛 VecUnavailable、零文件 footprint——
              **本组机器无关，永远实跑**（有 extra 的机器用 import 阻断模拟缺席，
              走的是同一个探测分支）
  F1 探测/分区派生  vec_probe 形状 + vec_month_of 的确定性口径（内容派生，不碰 mtime）
  F2 backfill  内容寻址增量（幂等/只重嵌改动条目/批切块）+ 视野摘除 +
              dim 钉死与违约拒收
  F3 vec_query 精确 KNN（与纯 Python 余弦暴力扫对照）+ 圈/月/元数据预过滤 +
              分区挪移
  F4 重放重建  删档→重放→近邻**逐位**一致（V1 派生索引口径）

**不钉性能**：bench `vec_query@50k_partitioned` p50 <50ms 与 `vec_backfill_rate`
≥30/s（上限表② eco[vec] 档判据）由 M1-G4-3 的 bench target 出数并进护栏基线——
合成小库上断言性能只会是噪声，本文件只钉语义与机制。

运行：
    python tests/test_vec_tier.py          # 全部（F2-F4 依赖 eco[vec]，缺席自动 skip）
    python tests/test_vec_tier.py -v
"""
from __future__ import annotations

import contextlib
import math
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import similarity, store                     # noqa: E402
from memory_ecology import root as rootmod                       # noqa: E402

_PROBE = similarity.vec_probe()
HAVE_VEC = _PROBE["available"]
SKIP_WHY = "eco[vec] extra（sqlite-vec）缺席——功能组 skip，F0 旗标组仍实跑"

DIM = 8
# 嵌入表：正文 → 向量（确定性假嵌入器，只供机制测试；质量判据在 evals，不在假向量）。
# 向量刻意正交/可分，让 KNN 序、预过滤语义、分区挪移都有唯一可断言的答案。
EMBED_TABLE = {
    "用户偏好简洁直接的回答风格":        [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "四道门按顺序运行写入整合配额":      [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "每天复核配额与蒸馏的节奏":          [0.6, 0.8, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "每天复核配额与蒸馏的节奏（修订）":  [0.58, 0.81, 0.05, 0.0, 0.0, 0.0, 0.0, 0.0],
    "海检索先词面后向量的混合策略":      [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
}
QUERY_A = EMBED_TABLE["用户偏好简洁直接的回答风格"]

# id → 嵌入表正文键（F3 暴力扫对照用；与 seed4 的写库顺序一一对应）
ID_TO_BODY = {
    "e-a": "用户偏好简洁直接的回答风格",
    "e-b": "四道门按顺序运行写入整合配额",
    "e-c": "每天复核配额与蒸馏的节奏",
    "e-d": "海检索先词面后向量的混合策略",
}


def table_embed(texts):
    """确定性假嵌入器：正文不在表里就 KeyError（大声失败，不静默编向量）。"""
    return [list(EMBED_TABLE[t]) for t in texts]


class Recorder:
    """包一层调用记录（批切块/增量只重嵌的断言用）。"""

    def __init__(self, base=table_embed):
        self.base = base
        self.calls: list[int] = []

    def __call__(self, texts):
        self.calls.append(len(texts))
        return self.base(texts)


@contextlib.contextmanager
def force_closed():
    """模拟 core 档：阻断 sqlite_vec 的 import 并刷新探测缓存，退出后复原。"""
    saved = sys.modules.get("sqlite_vec")
    sys.modules["sqlite_vec"] = None   # import 即抛 ImportError——探测走缺席分支
    try:
        similarity.vec_probe(refresh=True)
        yield
    finally:
        if saved is None:
            sys.modules.pop("sqlite_vec", None)
        else:
            sys.modules["sqlite_vec"] = saved
        similarity.vec_probe(refresh=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-vec-"))
        self.root = rootmod.Root(self.tmp / "root").open(create=True)
        self.root.detail.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_entry(self, eid, body, scope="work", month="2026-01",
                    kind="semantic", status=None, fate=None):
        """写一条 detail 真相文件（frontmatter 键与 retrieve.py:281 同源）。"""
        fm = {"id": eid, "type": kind, "scope": scope, "created": month + "-15"}
        if status:
            fm["status"] = status
        if fate:
            fm["fate"] = fate
        (self.root.detail / (eid + ".md")).write_text(
            store.dump_frontmatter(fm, body), encoding="utf-8")

    def seed4(self):
        self.write_entry("e-a", "用户偏好简洁直接的回答风格", scope="work", month="2026-01")
        self.write_entry("e-b", "四道门按顺序运行写入整合配额", scope="work", month="2026-02",
                         kind="procedural")
        self.write_entry("e-c", "每天复核配额与蒸馏的节奏", scope="home", month="2026-01",
                         kind="lesson")
        self.write_entry("e-d", "海检索先词面后向量的混合策略", scope="home", month="2026-03")


# ── F0 旗标关闭（core 档；机器无关，永远实跑）────────────────────────

class TestCoreFlagClosed(Base):
    def test_status_reports_closed_and_names_the_extra(self):
        with force_closed():
            st = similarity.vec_status(self.root)
        self.assertFalse(st["available"])
        self.assertEqual(st["flag"], "closed")
        self.assertIn("eco[vec]", st["reason"])   # 指名缺席的是哪个 extra，不是含糊其辞

    def test_query_raises_unavailable_without_extra(self):
        with force_closed():
            with self.assertRaises(similarity.VecUnavailable):
                similarity.vec_query(self.root, QUERY_A, k=3)

    def test_backfill_raises_unavailable_without_extra(self):
        with force_closed():
            with self.assertRaises(similarity.VecUnavailable):
                similarity.vec_backfill(self.root, table_embed)

    def test_closed_tier_leaves_no_file_footprint(self):
        db = similarity.vec_db_path(self.root)
        with force_closed():
            with self.assertRaises(similarity.VecUnavailable):
                similarity.vec_backfill(self.root, table_embed)
            with self.assertRaises(similarity.VecUnavailable):
                similarity.vec_query(self.root, QUERY_A, k=3)
        self.assertFalse(db.exists(),
                         "旗标关闭的档不得立任何文件（V5：不假装等价，也不留残迹）")


# ── F1 探测 / 分区派生（core 档也能跑的部分）─────────────────────────

class TestProbeAndPartition(Base):
    def test_probe_shape(self):
        p = similarity.vec_probe()
        self.assertIn("available", p)
        self.assertIn("reason", p)
        if HAVE_VEC:
            self.assertTrue(p["available"])
            self.assertEqual(p["reason"], "")

    def test_month_of_derives_from_content_not_mtime(self):
        # created 键 → YYYY-MM；缺失/垃圾串 → "unknown"。mtime 永不参与：
        # 重放/克隆间 mtime 会漂，账本派生物的逐位一致口径经不起它。
        self.assertEqual(similarity.vec_month_of({"created": "2026-03-05"}), "2026-03")
        self.assertEqual(similarity.vec_month_of({"first_seen": "2026-03-05 10:00:00"}),
                         "2026-03")
        self.assertEqual(similarity.vec_month_of({"created": "垃圾"}), "unknown")
        self.assertEqual(similarity.vec_month_of({}), "unknown")
        # created 优先于 first_seen（与 retrieve.py:281 的 updated 键序一致）
        self.assertEqual(similarity.vec_month_of(
            {"created": "2026-01-02", "first_seen": "2026-09-09"}), "2026-01")


# ── F2 backfill（内容寻址增量 / 睡眠引擎挂点语义）────────────────────

class TestBackfillHalfBuilt(unittest.TestCase):
    """prune-only 路径的半建库防御（评审必改钉子）——**机器无关，永远实跑**：
    不经 _connect_vec 直接测 _vec_backfill_conn，缺席分支恰好不碰虚表。

    场景：vec_content 有行、vec_entries 虚表缺席（_ensure_vec_table 崩溃停在
    半路）→ 摘除视野外条目只清 content 侧账，不 OperationalError（修复前
    prune-only 不 ensure 直接 DELETE vec_entries → no such table）。"""

    def test_prune_only_without_vec_table_clears_content_only(self):
        tmp = Path(tempfile.mkdtemp(prefix="eco-vec-half-"))
        try:
            conn = sqlite3.connect(tmp / "vec.db")
            try:
                conn.execute("CREATE TABLE vec_content(entry_id TEXT PRIMARY KEY, "
                             "content_hash TEXT, circle TEXT, month TEXT, "
                             "kind TEXT, embedded_at TEXT)")
                conn.execute("INSERT INTO vec_content VALUES "
                             "('gone', 'h', 'work', '2026-01', 'semantic', 't')")
                conn.commit()

                def _must_not_embed(texts):
                    raise AssertionError("prune-only 不得调用嵌入回调")

                out = similarity._vec_backfill_conn(conn, _must_not_embed, {},
                                                    tmp / "vec.db", 16)
                self.assertTrue(out["ok"], out)
                self.assertEqual((out["embedded"], out["pruned"]), (0, 1), out)
                self.assertEqual(conn.execute(
                    "SELECT count(*) FROM vec_content").fetchone()[0], 0,
                    "content 侧账已清（下次 backfill 不再视为在场）")
            finally:
                conn.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(HAVE_VEC, SKIP_WHY)
class TestVecBackfill(Base):
    def test_backfill_idempotent_by_content_address(self):
        self.seed4()
        rec = Recorder()
        st1 = similarity.vec_backfill(self.root, rec)
        self.assertTrue(st1["ok"])
        self.assertEqual((st1["embedded"], st1["skipped"], st1["pruned"]), (4, 0, 0))
        self.assertEqual(st1["dim"], DIM)
        st2 = similarity.vec_backfill(self.root, rec)
        self.assertEqual((st2["embedded"], st2["skipped"]), (0, 4))
        self.assertEqual(rec.calls, [4], "第二次跑必须零嵌入调用（内容寻址跳过）")

    def test_backfill_incremental_only_changed_entries(self):
        self.seed4()
        rec = Recorder()
        similarity.vec_backfill(self.root, rec, batch=2)
        self.assertEqual(rec.calls, [2, 2])   # 4 条 batch=2 → 两批
        self.write_entry("e-c", "每天复核配额与蒸馏的节奏", scope="home", month="2026-01",
                         kind="lesson")
        # 只改正文一个词 → 只重嵌那一条
        fm_body_changed = "每天复核配额与蒸馏的节奏（修订）"
        (self.root.detail / "e-c.md").unlink()
        rec2 = Recorder()
        st = similarity.vec_backfill(self.root, rec2)
        self.assertEqual((st["embedded"], st["skipped"]), (0, 3))  # e-c 已删 → 不再进 wanted
        self.write_entry("e-c", fm_body_changed, scope="home", month="2026-01", kind="lesson")
        st = similarity.vec_backfill(self.root, rec2)
        self.assertEqual((st["embedded"], st["skipped"]), (1, 3))
        self.assertEqual(rec2.calls, [1], "增量批只嵌改动的那一条")

    def test_backfill_prunes_out_of_view_entries(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        # archived 不进检索视野（retrieve.search 同口径）→ 摘除向量行
        self.write_entry("e-a", "用户偏好简洁直接的回答风格", scope="work", month="2026-01",
                         status="archived")
        st = similarity.vec_backfill(self.root, table_embed)
        self.assertEqual((st["embedded"], st["pruned"]), (0, 1))
        ids = {r["id"] for r in similarity.vec_query(self.root, QUERY_A, k=10)}
        self.assertNotIn("e-a", ids)
        self.assertEqual(len(ids), 3)
        # superseded 同口径摘除
        self.write_entry("e-b", "四道门按顺序运行写入整合配额", scope="work", month="2026-02",
                         kind="procedural", fate="superseded")
        st = similarity.vec_backfill(self.root, table_embed)
        self.assertEqual(st["pruned"], 1)

    def test_dim_pinned_once_and_mismatch_rejected(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)   # 钉死 dim=8
        self.write_entry("e-x", "新条目待嵌入", scope="work", month="2026-04")
        with self.assertRaises(similarity.VecError):
            similarity.vec_backfill(self.root, lambda ts: [[0.0] * 4 for _ in ts])
        # 拒收后原档完好：查询仍用原 dim 正常返回
        hits = similarity.vec_query(self.root, QUERY_A, k=1)
        self.assertEqual(hits[0]["id"], "e-a")
        # 查询向量维度不符同样 VecError，不静默截断/补零
        with self.assertRaises(similarity.VecError):
            similarity.vec_query(self.root, [0.0, 1.0], k=1)

    def test_backfill_stats_carry_rate_for_bench(self):
        # rate_per_s 是 bench vec_backfill_rate（≥30/s 判据，M1-G4-3 出数）的来源；
        # 这里只钉统计形状，不钉数值（假嵌入器毫秒级，数值无意义）。
        self.seed4()
        st = similarity.vec_backfill(self.root, table_embed)
        self.assertIn("rate_per_s", st)
        self.assertIn("elapsed_s", st)
        self.assertGreaterEqual(st["rate_per_s"], 0.0)

    def test_backfill_on_empty_root_creates_nothing(self):
        st = similarity.vec_backfill(self.root, table_embed, items=[])
        self.assertEqual(st["total"], 0)
        self.assertFalse(similarity.vec_db_path(self.root).exists())


# ── F3 vec_query（精确 KNN + 预过滤 + 分区）──────────────────────────

def cosine_dist(u, v) -> float:
    """纯 Python 余弦距离（float64）——F3 用来对照 sqlite-vec 的 float32 结果。"""
    dot = sum(a * b for a, b in zip(u, v))
    nu = math.sqrt(sum(a * a for a in u))
    nv = math.sqrt(sum(b * b for b in v))
    if not nu or not nv:
        return 1.0
    return 1.0 - dot / (nu * nv)


@unittest.skipUnless(HAVE_VEC, SKIP_WHY)
class TestVecQuery(Base):
    def test_exact_knn_matches_bruteforce(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        hits = similarity.vec_query(self.root, QUERY_A, k=4)
        # e-b/e-d 并列 1.0——并列序不钉（vec0 内部 rowid 序），只钉无歧义前三
        self.assertEqual([h["id"] for h in hits][:3], ["e-a", "e-c", "e-b"])
        self.assertEqual(len(hits), 4)
        self.assertEqual(hits[0]["distance"], 0.0)   # 自身精确 0，不是近似
        # 精确性对照：每个返回距离 = 纯 Python 余弦暴力扫（float32 容差）
        for h in hits:
            want = cosine_dist(QUERY_A, EMBED_TABLE[ID_TO_BODY[h["id"]]])
            self.assertLess(abs(h["distance"] - want), 1e-3,
                            "虚表距离与暴力扫不一致 → 不再是精确 KNN")

    def test_prefilter_by_circle_month_kind(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        # 圈分区：work 圈里 e-a 完胜，home 的 e-c（0.4）被分区隔离在外
        hits = similarity.vec_query(self.root, QUERY_A, k=4, circle="work")
        self.assertEqual([h["id"] for h in hits], ["e-a", "e-b"])
        # 月分区：2026-01 → e-a/e-c，2026-02 → 只有 e-b
        self.assertEqual([h["id"] for h in
                          similarity.vec_query(self.root, QUERY_A, k=4, month="2026-01")],
                         ["e-a", "e-c"])
        self.assertEqual([h["id"] for h in
                          similarity.vec_query(self.root, QUERY_A, k=4, month="2026-02")],
                         ["e-b"])
        # 元数据（METADATA 列，非分区键）：kind 过滤
        self.assertEqual([h["id"] for h in
                          similarity.vec_query(self.root, QUERY_A, k=4, kind="lesson")],
                         ["e-c"])
        # 预过滤+分区+元数据叠加
        hits = similarity.vec_query(self.root, QUERY_A, k=4, circle="home",
                                    month="2026-01", kind="lesson")
        self.assertEqual([h["id"] for h in hits], ["e-c"])

    def test_partition_move_via_rescope(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        # e-c 从 home 挪到 work：重嵌后旧分区必须空、新分区必须收
        self.write_entry("e-c", "每天复核配额与蒸馏的节奏", scope="work", month="2026-01",
                         kind="lesson")
        st = similarity.vec_backfill(self.root, table_embed)
        self.assertEqual(st["embedded"], 1)   # 分区值变了 = 内容寻址视为已变
        home_ids = {h["id"] for h in
                    similarity.vec_query(self.root, QUERY_A, k=4, circle="home")}
        self.assertNotIn("e-c", home_ids)     # 旧分区已摘
        self.assertEqual(home_ids, {"e-d"})   # home 分区只剩原本就在的 e-d
        self.assertIn("e-c", [h["id"] for h in
                              similarity.vec_query(self.root, QUERY_A, k=4, circle="work")])

    def test_query_on_missing_tier_returns_empty(self):
        self.seed4()
        self.assertEqual(similarity.vec_query(self.root, QUERY_A, k=3), [])
        self.assertEqual(similarity.vec_status(self.root)["flag"], "empty")


# ── F4 重放重建（V1：删派生索引→重放→逐位一致）───────────────────────

@unittest.skipUnless(HAVE_VEC, SKIP_WHY)
class TestReplayRebuild(Base):
    def test_rebuild_reproduces_identical_neighbors(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        before = [
            similarity.vec_query(self.root, QUERY_A, k=4),
            similarity.vec_query(self.root, QUERY_A, k=4, circle="work"),
            similarity.vec_query(self.root, QUERY_A, k=4, month="2026-01"),
            similarity.vec_query(self.root, QUERY_A, k=2, kind="lesson"),
        ]
        rb = similarity.vec_rebuild(self.root, table_embed)
        self.assertEqual(rb["embedded"], 4)
        after = [
            similarity.vec_query(self.root, QUERY_A, k=4),
            similarity.vec_query(self.root, QUERY_A, k=4, circle="work"),
            similarity.vec_query(self.root, QUERY_A, k=4, month="2026-01"),
            similarity.vec_query(self.root, QUERY_A, k=2, kind="lesson"),
        ]
        # 逐位一致：连 float32 距离都相等（同实现同数据，不是"近似重放"）
        self.assertEqual(before, after)
        # 重建幂等：再跑一次 backfill 零嵌入
        st = similarity.vec_backfill(self.root, table_embed)
        self.assertEqual((st["embedded"], st["skipped"]), (0, 4))


@unittest.skipUnless(HAVE_VEC, SKIP_WHY)
class TestVecStatus(Base):
    def test_status_open_reports_counts(self):
        self.seed4()
        similarity.vec_backfill(self.root, table_embed)
        st = similarity.vec_status(self.root)
        self.assertEqual(st["flag"], "open")
        self.assertTrue(st["available"])
        self.assertEqual(st["dim"], DIM)
        self.assertEqual(st["rows"], 4)
        self.assertEqual(st["embedded"], 4)
        self.assertEqual(st["db"], str(similarity.vec_db_path(self.root)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
