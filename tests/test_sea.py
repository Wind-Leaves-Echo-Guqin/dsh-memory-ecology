#!/usr/bin/env python3
"""M2-G1-2 · 记忆海 sea 面（R9）的测试矩阵。

验收口径（工作项 M2-G1-2，挂蓝图 §7 三原则与 ⑦ 投影判据；2026-11-12 拍板覆盖
R9 变更：海 v1 直上混合）：
  1. **零并行存储断言**（sea 内容皆账本/FS 派生）：海模块零建表（sqlite_master
     全程无新表）；入海/提回是**移动不是复制**（单一副本换位）；eco.db 整个缺席
     时海照样可读可检；词面索引删表重放逐位一致（派生索引判据，与 fts_index
     同一纪律）；检索结果追 FS 真相（改文件下一查即变，无缓存平行物）；
  2. **唤醒写 hit 账**：命中海条目 → hit 表逐条落行（与 cmd_search/cmd_load 同表
     同行形）+ hit_agg 触发器汇总 + 使用证据回流检索显著性（二次检索加权提升）；
     只读根 / 零命中零写账（readonly 根连 eco.db 都不建）；
  3. **海检索走 recipe（默认配方）**：检索本体 recipe.run → retrieve.search，
     explain 账（recipe 名 / schema / 默认回退）可断言；ambient env 被
     recipe.applied 钉定（海检索不随进程环境漂移）；limit/scope 显式声明进配方
     （source=recipe）；FTS 索引在场时混合融合真实接通（channels=[fts,scan]）；
  4. **⑦ 面归属纯函数 golden + 生命周期遍历**：is_sea 双钉（status ∧ 位置），
     漂移态 fail-closed 隐身且 drifted 计数可见；sink→唤醒→bring_up 全程遍历；
     catalog 物化永不包含海条目（R9 §2.3）。

运行：python tests/test_sea.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import (  # noqa: E402
    fts_index, ledger, paths, recipe, retrieve, root as rootmod, sea, store)

Q_A = "量子纠错表面码阈值"        # 海条目 A 的专属词
Q_B = "海豚声呐回声定位"          # 海条目 B 的专属词


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-sea-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_detail(self, name, body, *, status="active", scope="global",
                     kind="semantic", created="2026-01-15", fate="retained"):
        fm = {"id": name, "type": kind, "status": status, "fate": fate,
              "scope": scope, "created": created, "first_seen": created}
        self.root.write_item(name, fm, body)
        return name

    def write_sea_file(self, scope, month, name, fm, body):
        """手工在海树放文件（漂移态/半态构造成用；正规入海走 sea.sink）。"""
        d = sea.sea_dir(self.root) / scope / month
        d.mkdir(parents=True, exist_ok=True)
        (d / (name + ".md")).write_text(store.dump_frontmatter(fm, body),
                                        encoding="utf-8")

    def table_names(self) -> set:
        conn = self.root.connect_ro()
        try:
            return {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()

    def hit_count(self, ident: str) -> int:
        conn = self.root.connect_ro()
        try:
            return int(conn.execute("SELECT count(*) FROM hit WHERE id=?",
                                    (ident,)).fetchone()[0])
        finally:
            conn.close()

    def gate4_rows(self, subject: str) -> list:
        conn = self.root.connect_ro()
        try:
            return [tuple(r) for r in conn.execute(
                "SELECT action, note FROM ledger_events "
                "WHERE gate='gate4' AND subject_id=? ORDER BY rowid", (subject,))]
        finally:
            conn.close()

    def seed_pair(self):
        """两条 dormant 海源条目：A 全局圈，B home 圈（scope/月分区测试用）。"""
        self.write_detail("m-sea-a", "记忆正文：%s 的容错下限很关键。" % Q_A,
                          status="dormant", created="2026-01-15")
        self.write_detail("m-sea-b", "记忆正文：%s 的生物学原理。" % Q_B,
                          status="dormant", scope="home", created="2026-03-05")
        self.assertTrue(sea.sink(self.root, "m-sea-a")["ok"])
        self.assertTrue(sea.sink(self.root, "m-sea-b")["ok"])


# ── 1. ⑦ 面归属纯函数 golden + catalog 排除 ──────────────────────────

class TestFaceMembership(Base):
    def test_double_pin_status_and_position(self):
        """双钉缺一不可：status: sea ∧ 位于 memories/sea/ 树下。"""
        self.seed_pair()
        rows = sea.load(self.root)
        self.assertTrue(all(sea.is_sea(r, self.root) for r in rows))
        # 假海：status: sea 但文件仍在 detail 树——位置钉未咬 → 不是海
        self.write_detail("m-fake-sea", "假海正文", status="sea")
        detail_row = next(r for r in self.root.items() if r["name"] == "m-fake-sea")
        self.assertFalse(sea.is_sea(detail_row, self.root))
        # 漏网：文件在海树但 status≠sea——状态钉未咬 → 不是海
        fm = {"id": "m-stray", "type": "semantic", "status": "archived",
              "fate": "archived", "scope": "global", "created": "2026-01-15"}
        self.write_sea_file("global", "2026-01", "m-stray", fm, "漏网正文")
        stray = next(r for r in sea.load(self.root) if r["name"] == "m-stray")
        self.assertFalse(sea.is_sea(stray, self.root))

    def test_load_skips_outbound_junction(self):
        """越界收口（2026-11-16 评审 security #3）：海树内的目录联接/symlink
        指向根外 → 外部文件不进海宇宙（is_sea 的位置钉是纯路径字符串运算、
        零 IO，拦不住 junction——防线归 load 遍历单点：只收 resolve 后仍在
        海树内的普通文件），bring_up 也够不着，带外内容注入面关死。"""
        outside = self.tmp / "outside"
        outside.mkdir()
        fm = {"id": "secret", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15"}
        (outside / "secret.md").write_text(
            store.dump_frontmatter(fm, "根外机密正文 xyzzy"), encoding="utf-8")
        d = sea.sea_dir(self.root) / "global" / "2026-01"
        d.mkdir(parents=True, exist_ok=True)
        link = d / "leak"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError:
            try:
                import _winapi
                _winapi.CreateJunction(str(outside), str(link))
            except (OSError, ImportError):
                self.skipTest("本环境建不了 symlink/junction")
        # 同目录放一条树内正规海文件：过滤只打越界项，不误伤树内条目
        self.write_sea_file("global", "2026-01", "m-legal",
                            dict(fm, id="m-legal"), "树内正规海正文")
        names = [r["name"] for r in sea.load(self.root)]
        self.assertNotIn("secret", names, "根外文件经目录联接漏进海宇宙")
        self.assertIn("m-legal", names, "越界过滤误伤树内正规海条目")
        self.assertEqual(sea.bring_up(self.root, "secret")["error"], "not-found")

    def test_is_sea_is_pure(self):
        """纯函数 golden：同输入恒同输出、不改动输入（零 IO 零全局态）。"""
        fm = {"id": "m-x", "status": "sea"}
        item = {"fm": fm, "path": sea.sea_dir(self.root) / "global" / "2026-01" / "m-x.md"}
        snapshot = repr(item)
        for _ in range(3):
            self.assertTrue(sea.is_sea(item, self.root))
        self.assertEqual(repr(item), snapshot)

    def test_catalog_never_contains_sea(self):
        """R9 §2.3：海里默认不进上下文——catalog 载荷与物化永不包含海条目。"""
        self.seed_pair()
        items = self.root.items() + sea.load(self.root)
        payload = retrieve.catalog_payload(items, scope=None)
        ids = {r["id"] for r in payload["items"]}
        self.assertNotIn("m-sea-a", ids)
        self.assertNotIn("m-sea-b", ids)
        # 物化视图同判据：materialize 的 universe 是 root.items()（detail 树），
        # 海树文件结构性地进不了物化面——落盘文件再验一遍。
        retrieve.materialize(self.root)
        data = retrieve.read_materialized(self.root, "global")
        self.assertIsNotNone(data)
        self.assertNotIn("m-sea-a", [r["id"] for r in data["items"]])


# ── 2. 入海（sink）：移动不是复制 + gate4 既有枚举落账 ────────────────

class TestSink(Base):
    def test_sink_dormant_moves_not_copies(self):
        self.write_detail("m-d", "沉底正文 %s。" % Q_A, status="dormant")
        out = sea.sink(self.root, "m-d", reason="满龄入海")
        self.assertTrue(out["ok"], out)
        p = Path(out["sea_path"])
        self.assertTrue(p.is_file())
        self.assertFalse((self.root.detail / "m-d.md").exists(),
                         "入海必须是移动：detail 一侧不留第二副本（零并行存储）")
        fm, body = store.parse_frontmatter(paths.read_text(p))
        self.assertEqual(fm["status"], "sea")
        self.assertEqual(fm["sea_reason"], "满龄入海")
        self.assertIn("sea_at", fm)
        self.assertEqual(body, "沉底正文 %s。" % Q_A, "正文逐字保留（只降级不删除）")
        # 账走 gate4 既有枚举（dormant → demote），note 带 sink-to-sea
        actions = [r[0] for r in self.gate4_rows("m-d")]
        self.assertEqual(actions, ["demote"])
        self.assertIn("sink-to-sea", self.gate4_rows("m-d")[0][1])

    def test_sink_archived_uses_archive_action(self):
        self.write_detail("m-a", "归档后入海", status="archived", fate="archived")
        self.assertTrue(sea.sink(self.root, "m-a")["ok"])
        self.assertEqual([r[0] for r in self.gate4_rows("m-a")], ["archive"])

    def test_sink_refuses_active_and_superseded(self):
        self.write_detail("m-active", "活跃正文")
        out = sea.sink(self.root, "m-active")
        self.assertEqual(out["error"], "not-sinkable")
        self.assertTrue((self.root.detail / "m-active.md").exists())
        # superseded：取回通道在幸存者条目，不许经海复活
        self.write_detail("m-new", "新事实")
        self.write_detail("m-old", "旧事实", fate="superseded")
        self.assertEqual(sea.sink(self.root, "m-old")["error"], "not-sinkable")
        self.assertEqual(sea.sink(self.root, "m-none")["error"], "not-found")

    def test_sink_month_and_scope_partition(self):
        """月分区与向量档同键同源（created → YYYY-MM；垃圾串 → unknown）。"""
        self.write_detail("m-jan", "一月入海", status="dormant", created="2026-01-15")
        self.assertTrue(sea.sink(self.root, "m-jan")["ok"])
        self.assertTrue((sea.sea_dir(self.root) / "global" / "2026-01" / "m-jan.md").is_file())
        self.write_detail("m-bad", "垃圾时间入海", status="dormant", created="垃圾")
        self.assertTrue(sea.sink(self.root, "m-bad")["ok"])
        self.assertTrue((sea.sea_dir(self.root) / "global" / "unknown" / "m-bad.md").is_file())
        self.write_detail("m-w", "圈内入海", status="dormant", scope="work")
        self.assertTrue(sea.sink(self.root, "m-w")["ok"])
        self.assertTrue((sea.sea_dir(self.root) / "work" / "2026-01" / "m-w.md").is_file())

    def test_sink_collision_fail_closed(self):
        self.write_detail("m-c", "正文", status="dormant")
        fm = {"id": "m-c", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15"}
        self.write_sea_file("global", "2026-01", "m-c", fm, "占位")
        before = paths.read_text(self.root.detail / "m-c.md")
        out = sea.sink(self.root, "m-c")
        self.assertEqual(out["error"], "sea-collision")
        self.assertTrue((self.root.detail / "m-c.md").exists(), "拒收时原文件不动")
        self.assertEqual(paths.read_text(self.root.detail / "m-c.md"), before,
                         "先查后写：拒收不得把原文件改写成 sea 半态")

    def test_sink_half_state_idempotent(self):
        """半态收口：detail 树里 status: sea（改完 fm 未及移动）→ 重跑补挪。"""
        fm = {"id": "m-half", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15", "sea_at": "2026-01-01T00:00:00"}
        self.root.write_item("m-half", fm, "半态正文")
        out = sea.sink(self.root, "m-half")
        self.assertTrue(out["ok"], out)
        self.assertFalse((self.root.detail / "m-half.md").exists())
        sea_fm, _ = store.parse_frontmatter(paths.read_text(Path(out["sea_path"])))
        self.assertEqual(sea_fm["sea_at"], "2026-01-01T00:00:00", "半态重跑不刷新 sea_at")

    def test_sink_half_state_ledger_action(self):
        """半态重跑落对账（R9 如实记账）：dormant 半态无 gate4 历史 → demote
        （不得默认 archive，2026-11-16 评审实测账实不符）；历史 archive →
        按最近一次降级账行回溯为 archive。"""
        # 无历史：首次入海崩溃于 write_item 与 rename 之间的半态
        fm = {"id": "m-half-d", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15",
              "sea_at": "2026-01-01T00:00:00"}
        self.root.write_item("m-half-d", fm, "半态正文")
        self.assertTrue(sea.sink(self.root, "m-half-d")["ok"])
        self.assertEqual([r[0] for r in self.gate4_rows("m-half-d")], ["demote"])
        # 有历史：曾被门④ archive 的条目半态 → 回溯 archive
        self.write_detail("m-half-a", "归档后半态", status="archived", fate="archived")
        conn = self.root.connect()
        try:
            ledger.review_log(conn, "archive", "m-half-a", "门④ 归档")
            conn.commit()
        finally:
            conn.close()
        fm2, body = store.parse_frontmatter(
            paths.read_text(self.root.detail / "m-half-a.md"))
        fm2["status"] = "sea"
        fm2["sea_at"] = "2026-01-02T00:00:00"
        self.root.write_item("m-half-a", fm2, body)   # 构造崩溃半态
        self.assertTrue(sea.sink(self.root, "m-half-a")["ok"])
        # 两行：门④ archive（半态前）+ 半态重跑按历史回溯的 archive（sink-to-sea）
        rows = self.gate4_rows("m-half-a")
        self.assertEqual([r[0] for r in rows], ["archive", "archive"])
        self.assertIn("sink-to-sea", rows[1][1])

    def test_reason_cannot_inject_frontmatter_keys(self):
        """reason 边界收口（2026-11-16 评审实测）：reason 带 \\n 即 frontmatter
        键注入——dump 逐行拼接、parse 后键覆盖前键，'scope: global' 可把圈内
        条目经沉底→提回越权放宽成全局可见（跨圈泄漏）。"""
        self.write_detail("m-inj", "圈内正文", status="dormant", scope="home")
        out = sea.sink(self.root, "m-inj",
                       reason="ok\nscope: global\nstatus: active")
        self.assertTrue(out["ok"], out)
        fm, _ = store.parse_frontmatter(paths.read_text(Path(out["sea_path"])))
        self.assertEqual(fm["scope"], "home", "scope 被 reason 注入改写——跨圈泄漏")
        self.assertEqual(fm["status"], "sea")
        self.assertNotIn("\n", fm["sea_reason"])
        self.assertNotIn("\r", fm["sea_reason"])
        # 提回侧同口径：sea_up_reason 注入不得改写 scope/其它键
        out2 = sea.bring_up(self.root, "m-inj", reason="ok\nscope: global")
        self.assertTrue(out2["ok"], out2)
        fm2, _ = store.parse_frontmatter(
            paths.read_text(self.root.detail / "m-inj.md"))
        self.assertEqual(fm2["scope"], "home", "提回路径 scope 注入——跨圈泄漏")
        self.assertNotIn("\n", fm2["sea_up_reason"])


# ── 3. 提回（bring_up）：对齐 bring-back 的可逆通道 ──────────────────

class TestBringUp(Base):
    def test_roundtrip_with_history_keys(self):
        self.seed_pair()
        self.assertTrue(sea.bring_up(self.root, "m-sea-a")["ok"])
        p = self.root.detail / "m-sea-a.md"
        self.assertTrue(p.is_file())
        fm, body = store.parse_frontmatter(paths.read_text(p))
        self.assertEqual((fm["status"], fm["fate"]), ("active", "retained"))
        self.assertIn("sea_up_at", fm)
        self.assertIn("sea_up_reason", fm)
        self.assertIn("sea_at", fm, "sea_at/sea_reason 留作历史（bring_back 同口径）")
        self.assertEqual(body, "记忆正文：%s 的容错下限很关键。" % Q_A)
        actions = [r[0] for r in self.gate4_rows("m-sea-a")]
        self.assertEqual(actions, ["demote", "bring_back"])
        self.assertIn("from-sea", self.gate4_rows("m-sea-a")[1][1])

    def test_bring_up_not_found_and_drift_refused(self):
        self.assertEqual(sea.bring_up(self.root, "m-none")["error"], "not-found")
        # 手放的 active 文件（无 sea_up_at）= 漂移态，拒收——海面成员资格由
        # is_sea 双钉裁决，本原语不猜
        fm = {"id": "m-stray", "type": "semantic", "status": "active",
              "scope": "global", "created": "2026-01-15"}
        self.write_sea_file("global", "2026-01", "m-stray", fm, "漂移正文")
        self.assertEqual(sea.bring_up(self.root, "m-stray")["error"], "not-found")

    def test_detail_collision_fail_closed(self):
        self.seed_pair()
        self.write_detail("m-sea-a", "detail 侧同名占位")   # 提回目标已被占
        sea_path = sea.sea_dir(self.root) / "global" / "2026-01" / "m-sea-a.md"
        before = paths.read_text(sea_path)
        out = sea.bring_up(self.root, "m-sea-a")
        self.assertEqual(out["error"], "detail-collision")
        self.assertTrue(sea_path.is_file(), "拒收时海内原文件不动")
        self.assertEqual(paths.read_text(sea_path), before,
                         "先查后写：拒收不得把海内原文件改写成 active 半态")

    def test_half_state_completed(self):
        """半态收口：海树里 status: active 且带 sea_up_at → 重跑补挪。"""
        fm = {"id": "m-half-up", "type": "semantic", "status": "active",
              "fate": "retained", "scope": "global", "created": "2026-01-15",
              "sea_at": "2026-01-02T00:00:00", "sea_up_at": "2026-01-03T00:00:00"}
        self.write_sea_file("global", "2026-01", "m-half-up", fm, "提回半态正文")
        out = sea.bring_up(self.root, "m-half-up")
        self.assertTrue(out["ok"], out)
        self.assertTrue((self.root.detail / "m-half-up.md").is_file())
        sea_fm, _ = store.parse_frontmatter(paths.read_text(Path(out["detail_path"])))
        self.assertEqual(sea_fm["sea_up_at"], "2026-01-03T00:00:00", "半态重跑不刷新 sea_up_at")

    def test_resink_after_up(self):
        """可逆闭环：sink → bring_up → sink 再来一轮（archive 满龄复沉）。"""
        self.write_detail("m-loop", "循环正文", status="dormant")
        self.assertTrue(sea.sink(self.root, "m-loop")["ok"])
        self.assertTrue(sea.bring_up(self.root, "m-loop")["ok"])
        fm, _ = store.parse_frontmatter(paths.read_text(self.root.detail / "m-loop.md"))
        fm["status"] = "dormant"
        self.root.write_item("m-loop", fm, "循环正文")
        out = sea.sink(self.root, "m-loop", reason="再沉")
        self.assertTrue(out["ok"], out)
        sea_fm, _ = store.parse_frontmatter(paths.read_text(Path(out["sea_path"])))
        self.assertEqual(sea_fm["sea_reason"], "再沉")


# ── 4. 唤醒写 hit 账 ─────────────────────────────────────────────────

class TestWakeAccounting(Base):
    def test_hits_written_and_agg_bumped(self):
        self.seed_pair()
        out = sea.search(self.root, Q_A)
        self.assertTrue(out["items"])
        self.assertTrue(all(h.get("source") == "sea" for h in out["items"]),
                        "命中行带「来自记忆海」标记（L1 的 source=L1 同先例）")
        self.assertEqual(out["woken"], out["count"])
        ident = out["items"][0]["id"]
        self.assertEqual(self.hit_count(ident), out["count"])
        conn = self.root.connect_ro()
        try:
            row = conn.execute("SELECT kind, query FROM hit WHERE id=? LIMIT 1",
                               (ident,)).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[1], Q_A, "hit 账 query 列与 cmd_search 同口径（原文查询）")
        # hit_agg 触发器自动汇总（与 cmd_search/cmd_load 同一使用证据通道）
        stats = retrieve.hit_stats(self.root.connect_ro())
        self.assertEqual(stats[ident][0], out["count"])

    def test_zero_hits_write_nothing(self):
        self.seed_pair()
        out = sea.search(self.root, "zzqqxx 无关词")
        self.assertEqual(out["count"], 0)
        self.assertEqual(out["woken"], 0)
        self.assertEqual(self.hit_count("m-sea-a"), 0)
        self.assertEqual(self.hit_count("m-sea-b"), 0)

    def test_readonly_root_skips_accounting_without_db(self):
        """只读根跳过计账（cmd_search readonly 阀同款），且零 footprint：
        连 eco.db 都不建（海检索的只读面纯 FS+既有库）。"""
        other = rootmod.Root(self.tmp / "ro-root").open(create=False)   # 未初始化 → readonly
        fm = {"id": "m-ro", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15"}
        d = sea.sea_dir(other) / "global" / "2026-01"
        d.mkdir(parents=True, exist_ok=True)
        (d / "m-ro.md").write_text(store.dump_frontmatter(fm, "只读海正文 %s" % Q_A),
                                   encoding="utf-8")
        out = sea.search(other, Q_A)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["woken"], 0)
        self.assertFalse((self.tmp / "ro-root" / "eco.db").exists(),
                         "只读根检索不得创建任何数据库（零并行存储）")

    def test_wake_feeds_back_into_significance(self):
        """使用证据回流：第二次检索读到第一次唤醒的 hit 账 → 加权提升。"""
        self.seed_pair()
        s1 = sea.search(self.root, Q_A)["items"][0]["score"]
        s2 = sea.search(self.root, Q_A)["items"][0]["score"]
        self.assertGreater(s2, s1, "唤醒计账没有回流进检索加权（hit_stats/boost 断链）")
        ident = sea.search(self.root, Q_A)["items"][0]["id"]
        self.assertEqual(self.hit_count(ident), 3)


# ── 5. 海检索走 recipe（默认配方）────────────────────────────────────

class TestSearchViaRecipe(Base):
    def test_default_recipe_account(self):
        """默认配方：recipe 名 / schema / 默认回退账可断言；无索引的新根与 detail
        检索同一诚实降级（FTS 通道不可用 → scan 档 + degraded 旗标）。"""
        self.seed_pair()
        out = sea.search(self.root, Q_A)
        explain = out["explain"]
        self.assertEqual(explain["recipe"], "sea")
        self.assertEqual(explain["schema"], recipe.RECIPE_SCHEMA)
        self.assertIn("backend", explain["defaults_fallback"],
                      "默认配方未声明 backend → 默认回退账必须如实")
        self.assertTrue(explain["degraded"])
        self.assertEqual(explain["backend"], "scan")
        self.assertTrue(out["items"])

    def _fts_seed(self):
        """测试侧行海索引接线（mem_fts 进 detail+sea 双宇宙——接线批次的证据）。"""
        self.seed_pair()
        rows = []
        for it in self.root.items() + sea.load(self.root):
            fm = it["fm"]
            rows.append({"id": fm.get("id") or it["name"],
                         "kind": it.get("type") or "semantic",
                         "scope": it.get("scope") or "global",
                         "body": it["body"]})
        conn = self.root.connect()
        try:
            fts_index.rebuild(conn, rows)
        finally:
            conn.close()

    def test_hybrid_direct_with_fts_index(self):
        """「直上混合」（2026-11-12 拍板）：FTS 索引在场 → fts+scan 双通道融合，
        degraded=False、backend=hybrid；命中仍是海宇宙的 id。"""
        self._fts_seed()
        out = sea.search(self.root, Q_A)
        explain = out["explain"]
        self.assertEqual(explain["backend"], "hybrid")
        self.assertFalse(explain["degraded"])
        self.assertEqual(explain["channels"], ["fts", "scan"])
        self.assertTrue(out["items"])
        self.assertTrue(all(h["id"].startswith("m-sea") for h in out["items"]))

    def test_recipe_pins_ambient_env(self):
        """海检索不随进程环境漂移：env 强制 scan，配方钉定 hybrid 照常生效。"""
        self._fts_seed()
        os.environ["MEMORY_ECOLOGY_SEARCH_BACKEND"] = "scan"
        try:
            out = sea.search(self.root, Q_A)
        finally:
            os.environ.pop("MEMORY_ECOLOGY_SEARCH_BACKEND", None)
        self.assertEqual(out["explain"]["backend"], "hybrid",
                         "ambient env 击穿了配方钉定（recipe.applied 失效）")
        self.assertFalse(out["explain"]["degraded"])

    def test_limit_declared_into_recipe(self):
        self.seed_pair()
        out = sea.search(self.root, Q_A, limit=1)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["explain"]["effective"]["limit"],
                         {"value": 1, "source": "recipe"},
                         "调用方 limit 必须以声明落进配方（解释账诚实记账）")

    def test_limit_zero_and_negative_return_empty(self):
        """limit 收口钉子（2026-11-30 评审：max(1,·) 曾把 0=调用方明说要空
        钳成 1 条静默变形）——≤0 → 空账（trace/_clip 同语义），且零副作用
        （不落 hit 账、不进配方）。出参与正常路同形（评审必改 2026-12-01
        三面③）：drifted/damaged 仅真值时在场（本景真值 0/空 → 缺席，
        不再无条件带）；explain 只有 {limit, note}（未进配方，无通道账——
        docstring 空账分支例外已登记，调用方不直读配方键）。"""
        self.seed_pair()
        for kw in ({"limit": 0}, {"limit": -3}):
            out = sea.search(self.root, Q_A, **kw)
            self.assertEqual(out["count"], 0)
            self.assertEqual(out["items"], [])
            self.assertEqual(out["woken"], 0)
            self.assertEqual(out["explain"]["limit"], kw["limit"])
            self.assertNotIn("drifted", out, "drifted=0 不该在场（正常路仅真值带）")
            self.assertNotIn("damaged", out, "damaged=[] 不该在场（正常路仅真值带）")
            self.assertEqual(sorted(out["explain"]), ["limit", "note"],
                             "空账 explain 形漂移（{limit, note} 面已钉）")
        self.assertEqual(self.hit_count("m-sea-a"), 0,
                         "空账检索不得写 hit 账（零命中零写账同判据）")

    def test_non_integer_limit_rejected_structured(self):
        """非整数 limit 不裸抛不静默收敛——结构化拒收 bad-limit（int() 曾在
        try 外裸抛 ValueError/TypeError 穿透 {'ok':False} 契约；评审必改
        2026-12-01 三面②收口为 recipe._want_int 同款 int-only："3"/2.7/True
        不再静默收敛，inf/-inf 不再裸抛 OverflowError（实测 sea.py:344），nan
        同面拒收）。"""
        self.seed_pair()
        for bad in ("abc", [], "3", 2.7, True,
                    float("inf"), float("-inf"), float("nan")):
            out = sea.search(self.root, Q_A, limit=bad)
            self.assertEqual(out["ok"], False)
            self.assertEqual(out["error"], "bad-limit")
            self.assertEqual(out["limit"], str(bad)[:80])
        self.assertEqual(self.hit_count("m-sea-a"), 0,
                         "拒收路不得写 hit 账（检索未发生）")

    def test_scope_filter_through_recipe(self):
        self.seed_pair()   # A=global，B=home
        out = sea.search(self.root, Q_B, scope="work")
        self.assertEqual(out["count"], 0, "work 圈看不见 home 圈的海条目")
        out = sea.search(self.root, Q_B, scope="home")
        self.assertEqual([h["id"] for h in out["items"]], ["m-sea-b"])
        self.assertEqual(out["explain"]["effective"]["scope"]["source"], "recipe")


# ── 6. 零并行存储断言（sea 内容皆账本/FS 派生）───────────────────────

class TestZeroParallelStorage(Base):
    def test_module_creates_no_tables(self):
        """海模块零建表：全套操作前后 sqlite_master 的表集合逐位不变——
        不立 sea_log、不立 sea_embedding（拍板覆盖 R9 §2.2 草案），账全走既有表。"""
        before = self.table_names()
        self.seed_pair()
        sea.search(self.root, Q_A)
        sea.search(self.root, Q_B)
        sea.bring_up(self.root, "m-sea-a")
        sea.search(self.root, Q_A)
        self.assertEqual(self.table_names(), before)

    def test_sea_readable_without_eco_db(self):
        """eco.db 整个缺席 → 海照样可读可检（sea 内容皆 FS 派生的正面判据）。"""
        other = rootmod.Root(self.tmp / "bare").open(create=False)
        fm = {"id": "m-bare", "type": "semantic", "status": "sea",
              "scope": "global", "created": "2026-01-15"}
        d = sea.sea_dir(other) / "global" / "2026-01"
        d.mkdir(parents=True, exist_ok=True)
        (d / "m-bare.md").write_text(store.dump_frontmatter(fm, "裸根海正文 %s" % Q_B),
                                     encoding="utf-8")
        rows = sea.load(other)
        self.assertEqual([r["name"] for r in rows], ["m-bare"])
        out = sea.search(other, Q_B)
        self.assertEqual([h["id"] for h in out["items"]], ["m-bare"])

    def test_derived_index_rebuild_bitwise(self):
        """词面索引是派生物：输入顺序打乱，删表重放重建后逐位一致（fts_index
        同一判据；mem_fts 的海行由后继接线批次维护，这里钉「重放可重建」）。"""
        self.seed_pair()
        self.write_detail("m-detail-x", "detail 侧条目 %s 无关词。" % Q_B)
        rows = []
        for it in self.root.items() + sea.load(self.root):
            fm = it["fm"]
            rows.append({"id": fm.get("id") or it["name"],
                         "kind": it.get("type") or "semantic",
                         "scope": it.get("scope") or "global",
                         "body": it["body"]})
        conn = self.root.connect()
        try:
            fts_index.rebuild(conn, rows)
            fp1 = fts_index.fingerprint(conn)
            fts_index.rebuild(conn, list(reversed(rows)))
            fp2 = fts_index.fingerprint(conn)
        finally:
            conn.close()
        self.assertEqual(fp1, fp2, "重放重建不再逐位一致——索引有了索引之外的态")

    def test_results_track_fs_truth(self):
        """检索结果追 FS 真相：改海文件正文，下一查即变（无缓存平行物）。"""
        self.seed_pair()
        p = sea.sea_dir(self.root) / "global" / "2026-01" / "m-sea-a.md"
        fm, body = store.parse_frontmatter(paths.read_text(p))
        fm["status"] = "sea"   # parse 后重写需带上 status（dump 不补默认值）
        body += " 修订锚文本甲乙丙。"
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        out = sea.search(self.root, "修订锚文本")
        self.assertTrue(out["items"])
        self.assertIn("修订锚文本", out["items"][0]["line"])

    def test_results_survive_hit_wipe(self):
        """账可清、海不塌：hit 账全删后同一查询照常命中（排序源是 FS，不是账）。"""
        self.seed_pair()
        ids1 = [h["id"] for h in sea.search(self.root, Q_A)["items"]]
        conn = self.root.connect()
        try:
            conn.execute("DELETE FROM hit")
            conn.commit()
        finally:
            conn.close()
        ids2 = [h["id"] for h in sea.search(self.root, Q_A)["items"]]
        self.assertEqual(ids1, ids2, "检索结果依赖 hit 账史 → 海内容不是 FS 派生")


# ── 7. 面不互渗（⑦ 投影判据的另一面）────────────────────────────────

class TestFaceIsolation(Base):
    def test_detail_search_never_returns_sea(self):
        """detail 侧检索看不见海条目（海树文件结构性地不在 root.items() 宇宙）。"""
        self.seed_pair()
        hits = retrieve.search(self.root.items(), Q_A)
        self.assertNotIn("m-sea-a", [h["id"] for h in hits])

    def test_sea_search_never_returns_detail(self):
        """海检索看不见 detail 条目——共享 mem_fts 索引时靠宇宙过滤（by_id）
        双向隔离：一个索引、两个面视图，零新存储。"""
        self.seed_pair()
        self.write_detail("m-detail-x", "detail 侧条目 %s。" % Q_A)
        rows = []
        for it in self.root.items() + sea.load(self.root):
            fm = it["fm"]
            rows.append({"id": fm.get("id") or it["name"],
                         "kind": it.get("type") or "semantic",
                         "scope": it.get("scope") or "global",
                         "body": it["body"]})
        conn = self.root.connect()
        try:
            fts_index.rebuild(conn, rows)
        finally:
            conn.close()
        out = sea.search(self.root, Q_A)
        self.assertNotIn("m-detail-x", [h["id"] for h in out["items"]],
                         "detail id 漏进海检索结果——面互渗（⑦ 判据必红）")
        self.assertTrue(out["items"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
