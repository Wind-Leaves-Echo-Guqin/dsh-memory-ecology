#!/usr/bin/env python3
"""poignancy 任务显著性三源赋值（M7-G2-3，蓝图㊻）机制契约测试。

评审必改（2026-11-23，S_eff=68）落钉——assign_root 此前无 _readonly 先答、
无 proclock「gate」写者锁（只读根被静默写穿 ok=True changed=1）、单条
write_item 抛错整班断裂无部分账（security:68/robustness:72 双高·探针实锤）；
tests/ 对 poignancy 零引用（S18-a「契约测试必须入组」同族敞口；GROUPS
注册=本批评审必改条目）。判据面（矩阵 golden/A/B/dream 优先级/敏感性扫描）
归 evals/poignancy 套件（run_tests eval-poignancy 组），本文件只钉机制层
治理契约。

钉面：
  1. 只读阀：readonly 根 assign_root 原载荷先答（ok:false/readonly:true），
     detail 零改写（poignancy 字段不落盘）。
  2. 写者锁：gate 锁被占 → {ok:false, locked:true, changed:0} 零写入；
     锁释放后同班正常落盘（懒取锁——纯读/试算班零锁）。
  3. 部分账：单条 write_item 抛错记入 errors 继续整班（changed 部分计数、
     ok=False），不再断裂；dry_run 零写零锁照常出数。
  4. 值面幂等：同账重算同输出（二遍班 changed=0）。

运行：python tests/test_poignancy.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import paths, poignancy, proclock, store  # noqa: E402
from memory_ecology import root as rootmod                    # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-poignancy-test-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed_entry(self, eid: str, body: str, extra: dict | None = None) -> None:
        fm = {"schema": "entry/1", "id": eid, "scope": "global",
              "type": "fact", "status": "active", "created": "2026-11-01",
              "source": "test-poignancy"}
        fm.update(extra or {})
        paths.write_atomic(self.root.detail / (eid + ".md"),
                           store.dump_frontmatter(fm, body))


class TestGovernance(Base):
    """assign_root 治理面：只读阀/写者锁/部分账。"""

    def test_readonly_root_valve(self):
        """只读根原载荷先答（评审必改①：此前 ok=True changed=1 静默写穿）。"""
        self.seed_entry("d-ro", "会被写穿吗")
        self.root.readonly = True
        rep = poignancy.assign_root(self.root)
        self.assertFalse(rep["ok"])
        self.assertTrue(rep["readonly"])
        self.root.readonly = False
        fm, _body = store.parse_frontmatter(paths.read_text(
            self.root.detail / "d-ro.md"))
        self.assertNotIn(poignancy.FM_KEY, fm)   # 零改写

    def test_writer_lock_blocked_zero_write(self):
        """gate 锁被占 → 零写入退出（评审必改②：与四门/dream 同位排队）。"""
        self.seed_entry("d-lock", "显著性条目", {poignancy.USER_FLAG: "true"})
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            rep = poignancy.assign_root(self.root)
            self.assertFalse(rep["ok"])
            self.assertTrue(rep["locked"])
            self.assertEqual(rep["changed"], 0)
            self.assertEqual(rep["assigned"], 1)   # 已算计数如实随回执
        finally:
            proclock.release(self.root.path, "gate")
        fm, _body = store.parse_frontmatter(paths.read_text(
            self.root.detail / "d-lock.md"))
        self.assertNotIn(poignancy.FM_KEY, fm)     # 被挡班零落盘
        rep2 = poignancy.assign_root(self.root)    # 锁释放后同班正常
        self.assertTrue(rep2["ok"])
        self.assertEqual(rep2["changed"], 1)

    def test_partial_receipt_on_write_failure(self):
        """单条 write_item 抛错 → errors 记账继续整班（部分回执，ok=False）。"""
        self.seed_entry("d-bad", "坏盘条目", {poignancy.USER_FLAG: "true"})
        self.seed_entry("d-good", "好盘条目", {poignancy.USER_FLAG: "true"})
        orig = self.root.write_item

        def flaky(name, fm, body):
            if name == "d-bad":
                raise OSError("注入的坏盘")
            return orig(name, fm, body)

        self.root.write_item = flaky
        try:
            rep = poignancy.assign_root(self.root)
        finally:
            self.root.write_item = orig
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["changed"], 1)        # 好条目照写（不断班）
        self.assertEqual(len(rep["errors"]), 1)
        self.assertEqual(rep["errors"][0]["name"], "d-bad")
        self.assertIn("OSError", rep["errors"][0]["error"])
        fm, _body = store.parse_frontmatter(paths.read_text(
            self.root.detail / "d-good.md"))
        self.assertEqual(fm.get(poignancy.FM_KEY), "1.00")   # 真落盘

    def test_dry_run_no_write_no_lock(self):
        """试算面：零写（字段不落盘）、不取锁（gate 被占照常出数）。"""
        self.seed_entry("d-dry", "试算条目", {poignancy.USER_FLAG: "true"})
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            rep = poignancy.assign_root(self.root, dry_run=True)
        finally:
            proclock.release(self.root.path, "gate")
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["dry_run"])
        self.assertEqual(rep["changed"], 0)
        self.assertEqual(rep["protected"], 1)
        fm, _body = store.parse_frontmatter(paths.read_text(
            self.root.detail / "d-dry.md"))
        self.assertNotIn(poignancy.FM_KEY, fm)

    def test_idempotent_rerun_zero_changed(self):
        """同账重算同输出：二遍班 changed=0（幂等面）。"""
        self.seed_entry("d-idem", "幂等条目", {poignancy.USER_FLAG: "true"})
        r1 = poignancy.assign_root(self.root)
        self.assertTrue(r1["ok"] and r1["changed"] == 1)
        r2 = poignancy.assign_root(self.root)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["changed"], 0)
        self.assertEqual(r2["assigned"], 1)
        self.assertEqual(r2["provenance_missing"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
