#!/usr/bin/env python3
"""两级图检索（M2-G2-1，蓝图 §4③「两级图检索」/ 上限表·③延迟判据）契约测试。

验收口径（工作项 M2-G2-1 / 上一轮反馈原文）：
  **PPR <300ms + 默认模式 hybrid p50 <30ms 回归不破——挂上限表 ③ 两级图检索
  的延迟判据**。落成三组钉子：
    G1 两级语义   默认 hop=种子邻域（局部，不含远端）；配方 deep=PPR 全网扩散
                 （多跳可达即入排名）——两级分野是机器不是参数；排名逐位确定、
                  limit/圈/宇宙过滤、失效边不走、读侧 fail-open。
    G2 缓存与隔离 查询种子缓存配方专属：deep miss→hit、语料变形失配、有界 FIFO、
                  cache_clear；**hop 不碰缓存、不跑 PPR 机器**；本模块 import
                  零副作用（不注册通道、不改引擎旋钮）——默认路径回归不破的
                  结构保证（retrieve.py 本批零改动 + 本组钉子双重钉住）。
    G3 延迟判据   迭代段硬闸 + 装载有界（与 graphsearch docstring 延迟口径同步，
                  2026-11-16 评审：闸只约束装载后的迭代段，<300ms 非端到端
                  机械保证）：deadline_ms=0 → deadline_hit 出旗、无异常、
                  ms<300；合成图实测 deep 全收敛 <300ms、hop <30ms（混合
                  p50 预算内）；装载有界（edge_cap 生效出账）。

  性能断言的口径（test_vec_tier「不钉性能」同款自觉，但本项验收**点名**延迟
  判据，故钉）：不拼 p50 精细基线、不进 bench 护栏（那是 M1-G4-3 bench target
  的职责）；只钉预算上界一次不破 + 机制保证（deadline/cap），图取小、余量放宽
  ——3k 边全收敛实测 ~10ms 量级对 300ms 判据、12k 边 hop 实测 ~10ms 量级对
  30ms 判据，慢机上也到不了红线。

运行：python tests/test_graph_deep.py
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import fts_index, graphsearch, rel, retrieve     # noqa: E402
from memory_ecology import root as rootmod                           # noqa: E402


def _item(name: str, body: str, scope: str = "global") -> dict:
    """合成条目（root.items() 行形的内存版：name/fm/body/type/status/scope）。"""
    return {"name": name, "fm": {"id": name, "fate": "retained"}, "body": body,
            "type": "semantic", "status": "active", "scope": scope}


class Base(unittest.TestCase):
    """:memory: 图 + 合成宇宙——graphsearch 只吃 (items, conn)，不起真根
    （通道探测路径 _conn_of 另有专测走真根）。"""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        # rel 的产边触发器 DDL 要求 ledger_events 已在场（rel.ensure 的前提，
        # 模块 docstring「触发器 DDL 要求 ledger_events 已在场」）——建一张
        # 同名列的最小替身（不落账行，测试只走 rel 表直插）。
        self.conn.execute(
            "CREATE TABLE ledger_events(ts TEXT NOT NULL, gate TEXT NOT NULL,"
            " action TEXT NOT NULL, target TEXT NOT NULL DEFAULT '',"
            " subject_id TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',"
            " evidence TEXT NOT NULL DEFAULT '', chain TEXT NOT NULL DEFAULT '')")
        self.assertTrue(rel.ensure(self.conn))
        graphsearch.cache_clear()

    def tearDown(self):
        self.conn.close()
        graphsearch.cache_clear()

    def chain_items(self, n: int) -> list[dict]:
        """n 条链式条目：n1 正文含唯一种子词「锚点核」，其余正文互异且不含它。"""
        items = [_item("n1", "锚点核 唯一标记词 出发点")]
        for i in range(2, n + 1):
            items.append(_item("n%d" % i, "条目%d 的互异正文 填充词%d" % (i, i)))
        return items

    def chain_edges(self, n: int) -> None:
        """链式 derived_from 边：n_{i+1} → n_i（src=新、dst=来源，rel 五边语义）。"""
        self.conn.executemany(
            "INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, invalid_at,"
            " evidence) VALUES ('derived_from', ?, ?, '2026-01-01T00:00:00',"
            " '2026-01-01', '', '测试链')",
            [("n%d" % (i + 1), "n%d" % i) for i in range(1, n)])
        self.conn.commit()


class TestTwoLevelSemantics(Base):
    """G1 两级分野：hop 局部 vs deep 全网；共同契约（确定性/宇宙/fail-open）。"""

    def test_hop_stays_local_deep_reaches_far(self):
        """hop 只到 HOP_DEPTH 层（链上 n4 起不出现）；deep 的 PPR 扩散到链尾
        ——两级是两台机器，不是同一台的两档参数。"""
        items = self.chain_items(6)
        self.chain_edges(6)
        hop = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertIn("n1", hop)
        self.assertIn("n2", hop)
        self.assertIn("n3", hop)
        self.assertNotIn("n4", hop, "hop 越过了 HOP_DEPTH 层（默认路径在跑全图）")
        deep = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        for i in range(1, 7):
            self.assertIn("n%d" % i, deep,
                          "PPR 扩散没把 %d 跳可达条目举进排名" % (i - 1))

    def test_ranking_deterministic_and_sorted(self):
        """同参重跑逐位一致；按 (-score, id) 序——并列时 id 升序（与混合融合
        路径的并列口径一致）。hop 里种子 dist=0 恒居首（衰减单调）。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        a = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        b = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(a, b)
        c = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(c[:1], ["n1"])
        self.assertEqual(len(c), len(set(c)), "排名里出现重复 id")

    def test_limit_respected(self):
        items = self.chain_items(6)
        self.chain_edges(6)
        self.assertEqual(len(graphsearch.deep(items, "锚点核", 3, None,
                                              conn=self.conn)), 3)
        self.assertEqual(len(graphsearch.hop(items, "锚点核", 1, None,
                                             conn=self.conn)), 1)

    def test_scope_filters_universe(self):
        """scope 真值时只留 scope+global（与通道预滤/融合输出侧同一谓词）：
        圈内条目作种子、global 条目可见、他圈条目既不作种子也不出现在排名。"""
        items = self.chain_items(3) + [
            _item("c1", "锚点核 圈内条目", scope="routed"),
            _item("c2", "锚点核 他圈条目", scope="other")]
        self.chain_edges(3)
        hop = graphsearch.hop(items, "锚点核", 10, "routed", conn=self.conn)
        self.assertIn("c1", hop, "圈内种子没进排名")
        self.assertIn("n1", hop, "global 条目在圈内应可见")
        self.assertNotIn("c2", hop, "他圈条目越过了圈过滤")
        deep = graphsearch.deep(items, "锚点核", 20, "routed", conn=self.conn)
        self.assertNotIn("c2", deep)

    def test_invalid_superseded_edge_not_traversed(self):
        """RESTORE 回滚后的 superseded_by 边（invalid_at 非空）已失效——不走；
        未失效的同 kind 边照常走（rel 双时态语义在图检索侧的兑现）。"""
        items = self.chain_items(3)
        self.conn.executemany(
            "INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, invalid_at,"
            " evidence) VALUES ('superseded_by', ?, ?, '2026-01-02T00:00:00',"
            " '2026-01-01', ?, '测试取代边')",
            [("n2", "n1", ""),          # 仍然成立的取代关系：走
             ("n3", "n2", "2026-06-01")])  # 已被 RESTORE 回滚：不走
        self.conn.commit()
        hop = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertIn("n2", hop)
        self.assertNotIn("n3", hop, "失效的取代边被走了")

    def test_fail_open_no_conn_and_no_table(self):
        """读侧 fail-open（rel 同款）：items 无 path（探不出根）→ 空排名+出账
        不抛；conn 可用但 rel 表不在场 → 同样空排名+reason。"""
        items = self.chain_items(3)
        self.chain_edges(3)
        for fn in (graphsearch.hop, graphsearch.deep):
            out = fn([_item("x", "锚点核")], "锚点核", 10, None)  # 无 path → 无 conn
            self.assertEqual(out, [])
            self.assertTrue(graphsearch.LAST["reason"])
            bare = sqlite3.connect(":memory:")   # 无 rel 表
            try:
                out = fn(items, "锚点核", 10, None, conn=bare)
                self.assertEqual(out, [])
                self.assertIn("rel", graphsearch.LAST["reason"])
            finally:
                bare.close()

    def test_no_seeds_empty_ranking(self):
        """查询与宇宙零词面交集 → 空排名（合法零命中，reason 说明），两级一致；
        空种子不入缓存（2026-11-16 评审 R1：reason 文案「缓存不记空种子」与
        行为对齐收口——deep 的 no-seeds 走 miss 且不占 FIFO 位）。"""
        items = self.chain_items(3)
        self.chain_edges(3)
        for fn in (graphsearch.hop, graphsearch.deep):
            self.assertEqual(fn(items, "qwertyzxq", 10, None, conn=self.conn), [])
            self.assertTrue(graphsearch.LAST["reason"])
        self.assertEqual(graphsearch._SEED_CACHE, {},
                         "空种子被写进了缓存（reason 文案与行为不一致）")

    def test_limit_zero_and_negative_return_empty(self):
        """limit≤0 → 空排名（0=调用方明说要空，钳成 1 条是静默变形；
        2026-11-16 评审：hop/deep limit=0/-5 均曾返回 ['n1']）。"""
        items = self.chain_items(3)
        self.chain_edges(3)
        for fn in (graphsearch.hop, graphsearch.deep):
            self.assertEqual(fn(items, "锚点核", 0, None, conn=self.conn), [])
            self.assertEqual(fn(items, "锚点核", -5, None, conn=self.conn), [])

    def test_fail_open_account_reports_truth(self):
        """rel 读侧失败时账面透传真值（2026-11-16 评审：except 分支恒报
        seeds=0/seed_cache=bypass，但种子提取已真跑且 deep 可能已写缓存——
        失败态账面与真实状态不一致，排障时 LAST 不可信）。"""
        items = self.chain_items(3)
        self.chain_edges(3)
        bare = sqlite3.connect(":memory:")   # rel 表不在场 → _load_rows 抛
        try:
            out = graphsearch.deep(items, "锚点核", 10, None, conn=bare)
            self.assertEqual(out, [])
            self.assertEqual(graphsearch.LAST["seeds"], 1,
                             "失败态账面丢了真实种子数（n1 是真种子）")
            self.assertEqual(graphsearch.LAST["seed_cache"], "miss",
                             "种子提取已真跑且写缓存，账面却报 bypass")
            self.assertEqual(len(graphsearch._SEED_CACHE), 1,
                             "缓存确实已写——账面必须承认")
            out = graphsearch.hop(items, "锚点核", 10, None, conn=bare)
            self.assertEqual(out, [])
            self.assertEqual(graphsearch.LAST["seeds"], 1,
                             "hop 失败态同样透传真值")
        finally:
            bare.close()

    def test_channel_shape_and_foreign_nodes_dropped(self):
        """通道契约形（items, query, limit, scope）→ list[str]；rel 边指向
        宇宙外的节点（别名表映射不到）被舍弃——图在宇宙内闭合。"""
        items = self.chain_items(3)
        self.chain_edges(3)
        self.conn.execute(
            "INSERT OR IGNORE INTO rel(kind, src, dst, ts) "
            "VALUES ('derived_from', 'n1', 'ghost-not-in-universe', 'ts')")
        self.conn.commit()
        out = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertIsInstance(out, list)
        self.assertTrue(all(isinstance(i, str) for i in out))
        self.assertNotIn("ghost-not-in-universe", out)
        deep = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertNotIn("ghost-not-in-universe", deep)
        # PPR 的 stationary 质量序与跳距序不必一致（n2 居首是无向链上的合法
        # 扩散形态）——这里只钉宇宙闭合：宇宙内全集在场、外点不在。
        self.assertEqual({i for i in deep if i.startswith("n")},
                         {"n1", "n2", "n3"})


class TestSeedCacheRecipeOwn(Base):
    """G2 查询种子缓存（配方专属）与默认路径隔离。"""

    def test_deep_cache_miss_then_hit(self):
        """同查询同语料：首跑 miss、二跑 hit；换查询 miss；语料变形（条目增删
        改变指纹）失配重算。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "miss")
        graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "hit")
        graphsearch.deep(items, "另一查询词", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "miss")
        grown = items + [_item("n9", "新增条目 锚点核 变体——语料指纹变形")]
        graphsearch.deep(grown, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "miss",
                         "语料变了还命中旧种子（缓存成了第二真相源）")
        self.assertIn("n9", graphsearch._SEED_CACHE[
            (tuple(retrieve.terms("锚点核")), "",
             graphsearch._corpus_stamp(grown))],
            "重算后的新种子没按新指纹入缓存")

    def test_corpus_fingerprint_detects_equal_count_rewrite(self):
        """等量重写（条目数、首末 id 都不变，中段 body 改写）必须失配重算
        （2026-11-16 评审：旧指纹 (len, 首末 id) 识别不了该形态 → 缓存 hit 旧
        种子、错种子静默改变配方排名）。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "miss")
        rewritten = list(items)
        rewritten[1] = _item("n2", "重写后含种子词 锚点核——等量重写形态")
        # 前三位 (len, 首末 id) 相同：正是旧指纹认不出的盲区形态（本测试钉的
        # 就是它——内容摘要位必须把两种指纹分开）。
        self.assertEqual(graphsearch._corpus_stamp(items)[:3],
                         graphsearch._corpus_stamp(rewritten)[:3])
        self.assertNotEqual(graphsearch._corpus_stamp(items),
                            graphsearch._corpus_stamp(rewritten),
                            "内容摘要没识别出等量重写")
        graphsearch.deep(rewritten, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch.LAST["seed_cache"], "miss",
                         "等量重写后仍 hit 旧种子（缓存成了第二真相源）")
        self.assertEqual(graphsearch.LAST["seeds"], 2,
                         "重算后 n2 应凭新 body 进种子集（旧种子静默在场的形"
                         "态是 seeds=1）")

    def test_cache_bounded_fifo(self):
        """缓存有界：超 SEED_CACHE_MAX 后最旧被逐出，条数不越界。"""
        items = self.chain_items(2)
        self.chain_edges(2)
        for i in range(graphsearch.SEED_CACHE_MAX + 4):
            graphsearch.deep(items, "查询词%d" % i, 10, None, conn=self.conn)
        self.assertLessEqual(len(graphsearch._SEED_CACHE),
                             graphsearch.SEED_CACHE_MAX)

    def test_cache_clear(self):
        items = self.chain_items(2)
        self.chain_edges(2)
        graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
        self.assertTrue(graphsearch._SEED_CACHE)
        graphsearch.cache_clear()
        self.assertEqual(graphsearch._SEED_CACHE, {})

    def test_hop_never_touches_cache(self):
        """配方专属的字面执行：hop 调用前后缓存零变化、账面恒 bypass——
        默认路径不背缓存一致性的账。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)  # 先填缓存
        before = dict(graphsearch._SEED_CACHE)
        graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch._SEED_CACHE, before)
        self.assertEqual(graphsearch.LAST["seed_cache"], "bypass")
        graphsearch.cache_clear()
        graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
        self.assertEqual(graphsearch._SEED_CACHE, {},
                         "hop 把种子写进了缓存（配方专属被默认路径搭了便车）")

    def test_hop_never_runs_ppr_machine(self):
        """结构防线（§8「不做」清单「默认路径上的 PPR 全图迭代」）：hop 调用链
        摸不到 _ppr_scores——被调用即炸，炸不着 = 全图迭代结构上不在场。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        orig = graphsearch._ppr_scores

        def bomb(*a, **k):
            raise AssertionError("hop 调用了 PPR 机器（默认路径全图迭代）")

        graphsearch._ppr_scores = bomb
        try:
            out = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
            self.assertIn("n1", out)
        finally:
            graphsearch._ppr_scores = orig

    def test_import_registers_no_channel_and_touches_no_knobs(self):
        """import 零副作用（模块 docstring「接线属后继批次」）：本批不注册
        通道、不挂配方——retrieve._CHANNELS 没有图通道，源码里没有接线调用；
        默认模式回归不破由此双钉（retrieve.py 本批零改动 + 本钉）。"""
        src = (REPO / "src" / "memory_ecology" / "graphsearch.py").read_text(
            encoding="utf-8")
        self.assertNotIn("register_channel", src,
                         "graphsearch 自己接线了（本批文件清单只许两文件，"
                         "接线属后继批次）")
        self.assertNotIn(graphsearch.CHANNEL_NAME, retrieve._CHANNELS)
        self.assertEqual(retrieve.backend(), "hybrid",
                         "graphsearch import 动了引擎档位")

    def test_hybrid_default_path_unchanged(self):
        """默认模式回归不破的端到端钉（真根 + FTS）：检索通道面仍是 [fts, scan]
        ——graphsearch 在场与否不改变默认路径的任何行为。"""
        tmp = Path(tempfile.mkdtemp(prefix="eco-gdeep-"))
        try:
            root = rootmod.init_root(tmp / "root")
            root.write_item("s1", {"id": "s1", "type": "semantic",
                                   "status": "active", "fate": "retained",
                                   "scope": "global",
                                   "created": "2026-01-01"}, "固定内容 甲")
            root.write_item("s2", {"id": "s2", "type": "semantic",
                                   "status": "active", "fate": "retained",
                                   "scope": "global",
                                   "created": "2026-01-02"}, "无关内容 乙")
            conn = root.connect()
            try:
                self.assertTrue(rel.ensure(conn))
                conn.commit()
            finally:
                conn.close()
            items = root.items()
            rows = [{"id": it["fm"].get("id") or it["name"],
                     "kind": it.get("type") or "semantic",
                     "scope": it.get("scope") or "global",
                     "body": it["body"]} for it in items]
            conn = root.connect()
            try:
                fts_index.rebuild(conn, rows)
                conn.commit()
            finally:
                conn.close()
            ro = root.connect_ro()
            try:
                meta = {}
                hits = retrieve.search(items, "固定内容 甲", conn=ro, meta=meta)
            finally:
                ro.close()
            self.assertEqual(meta["backend"], "hybrid")
            self.assertEqual(meta["channels"], ["fts", "scan"],
                             "默认路径的通道面变了（graphsearch 搭了便车）")
            self.assertEqual(hits[0]["id"], "s1")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestLatencyBudget(Base):
    """G3 延迟判据（上限表·③）：deadline 硬闸机械保证 + 合成图实测上界 +
    装载有界。"""

    def test_deep_deadline_mechanism_hard_guarantee(self):
        """deadline_ms=0：装载后即触发——无异常、deadline_hit 出旗、ms<300
        （机械保证与机器快慢无关，这是 <300ms 判据的兜底闸）。"""
        items = self.chain_items(4)
        self.chain_edges(4)
        out = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn,
                               deadline_ms=0)
        self.assertIsInstance(out, list)
        self.assertTrue(graphsearch.LAST["deadline_hit"])
        self.assertLess(graphsearch.LAST["ms"], 300.0)
        self.assertTrue(graphsearch.LAST["reason"])

    def test_deep_converges_within_budget_on_synthetic(self):
        """3k 边合成图：deep 全收敛（deadline_hit=False）且每次实测 <300ms
        ——判据的实测面；小图 + 宽余量，慢机也到不了红线（docstring 口径）。"""
        items = self.chain_items(300)
        self.chain_edges(300)                      # 链干
        self.conn.executemany(                     # 交叉边：3000 条
            "INSERT OR IGNORE INTO rel(kind, src, dst, ts) VALUES "
            "('derived_from', ?, ?, '2026-01-01T00:00:00')",
            [("n%d" % ((i * 7) % 300 + 1), "n%d" % ((i * 13) % 300 + 1))
             for i in range(3000)])
        self.conn.commit()
        for _ in range(3):
            t0 = time.perf_counter()
            out = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn)
            wall = (time.perf_counter() - t0) * 1000
            self.assertIn("n1", out)
            self.assertFalse(graphsearch.LAST["deadline_hit"],
                             "3k 边小图就触了 300ms 硬闸——预算机制误伤正常路径")
            self.assertLess(wall, 300.0)

    def test_hop_within_hybrid_budget(self):
        """12k 边合成图：hop 实测 <30ms（混合 p50 预算内）+ 装载有界——
        edge_cap 收紧后 edges_loaded 出账、邻域只认已装载的边（结构性证明：
        hop 的代价由 cap 界定，不由全表行数界定）。"""
        items = self.chain_items(300)
        self.chain_edges(300)
        self.conn.executemany(                     # 12000 条交叉边
            "INSERT OR IGNORE INTO rel(kind, src, dst, ts) VALUES "
            "('derived_from', ?, ?, '2026-01-01T00:00:00')",
            [("n%d" % ((i * 7) % 300 + 1), "n%d" % ((i * 13) % 300 + 1))
             for i in range(12000)])
        self.conn.commit()
        best = float("inf")
        for _ in range(3):
            t0 = time.perf_counter()
            out = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn)
            best = min(best, (time.perf_counter() - t0) * 1000)
            self.assertIn("n1", out)
        self.assertLess(best, 30.0, "hop 超出混合 p50 <30ms 预算")
        out = graphsearch.hop(items, "锚点核", 10, None, conn=self.conn,
                              edge_cap=5)
        self.assertEqual(graphsearch.LAST["edges_loaded"], 5)
        self.assertTrue(graphsearch.LAST["truncated"], "截断没出旗")
        # 装载的前 5 行 = 链干边 n2→n1 … n6→n5（rowid 序）：可达集 = {n1,n2,n3}
        # （HOP_DEPTH=2）；12000 条交叉边全部在闸外——返回里一个都不许出现。
        self.assertEqual(out, ["n1", "n2", "n3"],
                         "cap 截断后返回了已装载边之外的可达节点（有界装载是假的）")

    def test_deep_edge_cap_bounded_load(self):
        """deep 的装载闸同口径：edge_cap=5 → edges_loaded=5 + truncated 出旗，
        迭代只在已装载子图上跑（PPR_MAX_EDGES 是同机制的全量默认）。"""
        items = self.chain_items(8)
        self.chain_edges(8)   # 7 条链干边 > cap=5：探截断才会出旗
        out = graphsearch.deep(items, "锚点核", 10, None, conn=self.conn,
                               edge_cap=5)
        self.assertEqual(graphsearch.LAST["edges_loaded"], 5)
        self.assertTrue(graphsearch.LAST["truncated"])
        self.assertIsInstance(out, list)
        self.assertTrue(out, "截断装载下 PPR 仍应给出部分排名")


if __name__ == "__main__":
    unittest.main(verbosity=2)
