#!/usr/bin/env python3
"""persona 工作区画像（M7-G2-1，蓝图⑭）机制契约测试。

评审必改（2026-11-23，S_eff=68）落钉——tests/ 对 persona 零引用（S18-a
「契约测试必须入组」同族敞口；GROUPS 注册=本批评审必改条目）。判据面
（p50 ≤50ms/provenance 100%/QA ≥0.9）归 evals/persona 套件（run_tests
eval-persona 组），本文件只钉机制层治理与边界契约。

钉面：
  1. review 写者锁（评审必改④）：schema.json 是读-改-写增量面——gate 锁
     被占 → {ok:false, locked:true} 零消费（提案留队不被 claim）；锁释放
     后同人审正常生效。两个并发 review 的后写者整文件覆盖前写者、已批准
     扩展字段静默丢失的竞态由此串行化。
  2. review 幂等判据（评审必改⑤低危）：判同按 trait 全文精确相等（不再
     title==trait[:40] 前缀误判）——前 40 字符相同的不同 trait 各自成槽。
  3. 增量 rebuild 的 gate1 UPDATE 归属变更通道（评审必改⑤）：distill 之后
     改 peer（gate1 UPDATE 账行），增量 rebuild 新旧两键都重装（旧键摘除、
     新键落值）——盲区形态（idle/旧键永驻/新键 no-profile）必红。
  4. 冷重建时间线（评审必改⑤连带）：缓存在场（full=True）时 timeline 照
     携带；缓存 unlink 后 timeline 不可再生、如实从零（docstring 例外项）。
  5. _promote_row_for 前缀边界（评审必改⑤低危）：只挂 .promoted[.<stamp>]
     终态改名后缀——同名候选先 promoted 后 rejected 时，rejected 文件不挂
     前次晋升账。

运行：python tests/test_persona.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import (dream, gates, ledger, paths, persona,  # noqa: E402
                            proclock, store)
from memory_ecology import root as rootmod                         # noqa: E402
from memory_ecology.store import WritePipeline                     # noqa: E402

REVIEWER = "test-reviewer"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-persona-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed_entry(self, eid: str, body: str) -> None:
        fm = {"schema": "entry/1", "id": eid, "scope": "global",
              "type": "fact", "status": "active", "created": "2026-11-01",
              "source": "test-persona"}
        paths.write_atomic(self.root.detail / (eid + ".md"),
                           store.dump_frontmatter(fm, body))

    def _deposit_distill(self, peer: str, project: str, text: str) -> None:
        """一条事实走真管线到蒸馏晋升（两会话判稳 → 当轮交叉印证）。"""
        pipe = WritePipeline(self.root.path)
        try:
            for s in ("t-s1", "t-s2"):
                r = pipe.deposit_durable(project, "semantic", text, session=s)
                self.assertTrue(r.get("ok"), r)
        finally:
            pipe.close()
        self.assertTrue(gates.integrate(self.root).get("ok"))
        wanted = paths.norm_text(text)[:40]     # evals/persona._stamp_peer 同款对号
        for it in self.root.items():        # peer 打标（gate1 UPDATE 账行）
            if paths.norm_text(it["body"])[:40] == wanted:
                fm = dict(it["fm"])
                fm["peer"] = peer
                self.root.write_item(it["name"], fm, it["body"])
                ledger.gate_log(self.conn, "UPDATE", it["name"],
                                "peer-stamp=%s" % peer)
        self.conn.commit()
        for _ in range(6):
            if not gates.distill(self.root).get("promoted"):
                break
        else:
            self.fail("门③ 6 轮未收敛")


class TestReviewGovernance(Base):
    """review 写者锁 + 幂等判据。"""

    def _emit_profile_proposal(self, key: str, subject_id: str) -> None:
        self.assertTrue(dream.ensure(self.conn))
        n = dream._emit(self.conn, "profile", [{
            "key": key, "kind": "profile-slot", "subject_id": subject_id,
            "target": "", "evidence": "test-proposal"}])
        self.assertEqual(n, 1)
        self.conn.commit()

    def test_review_writer_lock_blocked_zero_consume(self):
        """gate 锁被占 → 零消费退出，提案留队（评审必改④）。"""
        self.seed_entry("d-lock", "锁面事实")
        self._emit_profile_proposal("k-lock", "d-lock")
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            rv = persona.review(self.root, "approve", reviewer=REVIEWER)
            self.assertFalse(rv["ok"])
            self.assertTrue(rv["locked"])
        finally:
            proclock.release(self.root.path, "gate")
        n = self.conn.execute(
            "SELECT COUNT(*) FROM dream_queue WHERE job='profile' "
            "AND status='pending'").fetchone()[0]
        self.assertEqual(n, 1)                  # 提案留队，未被 claim
        self.assertFalse(persona.schema_path(self.root).is_file())
        rv2 = persona.review(self.root, "approve", reviewer=REVIEWER)
        self.assertTrue(rv2["ok"] and rv2["processed"] == 1)  # 释放后正常

    def test_review_idempotency_full_text_not_prefix(self):
        """前 40 字符相同的不同 trait 各自成槽（title==trait[:40] 误判不再）。"""
        t1 = "A" * 45 + "-甲偏好"
        t2 = "A" * 45 + "-乙偏好"
        self.seed_entry("d-p1", t1)
        self.seed_entry("d-p2", t2)
        self._emit_profile_proposal("k-p1", "d-p1")
        self._emit_profile_proposal("k-p2", "d-p2")
        rv1 = persona.review(self.root, "approve", reviewer=REVIEWER)
        self.assertTrue(rv1["ok"] and rv1["applied"])
        rv2 = persona.review(self.root, "approve", reviewer=REVIEWER)
        self.assertTrue(rv2["ok"] and rv2["applied"],
                        "前缀同形的第二条 trait 被误判成既有槽：%s" % rv2)
        self.assertNotEqual(rv1["field"], rv2["field"])
        doc = json.loads(paths.read_text(persona.schema_path(self.root)))
        self.assertEqual({doc["fields"][rv1["field"]]["trait"],
                          doc["fields"][rv2["field"]]["trait"]}, {t1, t2})


class TestRebuildAttribution(Base):
    """增量 rebuild 的 gate1 UPDATE 归属变更通道 + 冷重建时间线。"""

    def test_incremental_covers_gate1_update_attribution(self):
        """distill 后改 peer（gate1 UPDATE 账行）→ 新旧两键都重装。"""
        text = "归属变更探针：测试用户偏好深色主题的编辑器配色"
        self._deposit_distill("alice", "proj-x", text)
        r_cold = persona.rebuild(self.root)
        self.assertTrue(r_cold["ok"] and r_cold["cold"])
        # distill **之后**的归属变更（gate1 UPDATE 账行——此前水位对它全盲）
        wanted = paths.norm_text(text)[:40]
        for it in self.root.items():
            if paths.norm_text(it["body"])[:40] == wanted:
                fm = dict(it["fm"])
                fm["peer"] = "alice2"
                self.root.write_item(it["name"], fm, it["body"])
                ledger.gate_log(self.conn, "UPDATE", it["name"],
                                "peer-stamp=alice2")
        self.conn.commit()
        r_inc = persona.rebuild(self.root)
        self.assertTrue(r_inc["ok"] and not r_inc.get("idle"),
                        "归属变更后增量班 idle=盲区复现：%s" % r_inc)
        self.assertIn("alice|proj-x", r_inc["rebuilt"])    # 旧键摘除
        self.assertIn("alice2|proj-x", r_inc["rebuilt"])   # 新键落值
        moved = paths.norm_text(text)
        old_ok = persona.assemble(self.root, "alice", "proj-x")
        new_ok = persona.assemble(self.root, "alice2", "proj-x")
        self.assertFalse(any(v.get("value") == moved
                             for f in (old_ok.get("fields") or {}).values()
                             for v in f.get("values") or []))
        self.assertTrue(any(v.get("value") == moved
                            for f in (new_ok.get("fields") or {}).values()
                            for v in f.get("values") or []))

    def test_cold_rebuild_carries_timeline_when_cache_present(self):
        """full=True 冷重建（缓存在场）：timeline 由 diff 再生、照携带不丢。"""
        text = "时间线延续探针：测试用户每天先跑全量测试再提交"
        self._deposit_distill("alice", "proj-x", text)
        r1 = persona.rebuild(self.root)
        self.assertTrue(r1["ok"])
        t1 = persona.assemble(self.root, "alice", "proj-x").get("timeline") or []
        self.assertEqual(len(t1), 1)            # 冷档首条 diff
        r2 = persona.rebuild(self.root, full=True)   # 缓存在场的冷重建
        self.assertTrue(r2["ok"] and r2["cold"])
        t2 = persona.assemble(self.root, "alice", "proj-x").get("timeline") or []
        self.assertEqual(len(t2), 1, "缓存在场的冷重建丢了 timeline：%s" % t2)
        # 第二笔增量事件 → timeline 2 条；缓存 unlink 后历史不可再生：
        # 重建只回得出「现存值 add」1 条（2 条→1 条，docstring 例外项实证）
        text2 = "时间线延续探针之二：测试用户总是把周会压缩到十五分钟以内"
        self._deposit_distill("alice", "proj-x", text2)
        r_inc = persona.rebuild(self.root)
        self.assertTrue(r_inc["ok"] and not r_inc.get("cold"))
        t_inc = persona.assemble(self.root, "alice", "proj-x").get("timeline") or []
        self.assertEqual(len(t_inc), 2)
        persona.profile_path(self.root).unlink()
        r3 = persona.rebuild(self.root, full=True)
        self.assertTrue(r3["ok"] and r3["cold"])
        t3 = persona.assemble(self.root, "alice", "proj-x").get("timeline") or []
        self.assertEqual(len(t3), 1, "unlink 后历史本应不可再生，实得：%s" % t3)
        self.assertEqual(
            len([c for e in t3 for c in e.get("changes") or []]), 2)


class TestPromoteRowMatch(unittest.TestCase):
    """_promote_row_for 前缀边界（纯函数面）。"""

    ROWS = [{"rowid": 7, "stem": "cand-20261120-s1", "ts": "t7"}]

    def test_promoted_forms_match(self):
        for stem in ("cand-20261120-s1",                    # 改名失败的兜底形态
                     "cand-20261120-s1.promoted",
                     "cand-20261120-s1.promoted.1730000000000"):
            self.assertIsNotNone(persona._promote_row_for(stem, self.ROWS), stem)

    def test_non_promoted_prefixes_do_not_hang(self):
        """.rejected 终态/别的候选前缀不挂前次晋升账（错挂=provenance 失真）。"""
        for stem in ("cand-20261120-s1.rejected",
                     "cand-20261120-s1.approved",
                     "cand-20261120-s1-extra",
                     "cand-20261120-s1x"):
            self.assertIsNone(persona._promote_row_for(stem, self.ROWS), stem)


if __name__ == "__main__":
    unittest.main(verbosity=2)
