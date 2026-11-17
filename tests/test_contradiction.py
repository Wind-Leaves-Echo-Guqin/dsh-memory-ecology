#!/usr/bin/env python3
"""M3-G3-1 · 矛盾参数化三档 contradiction（蓝图 §4⑤ / 上限表·⑤）的机制层钉子集。

验收口径（本轮反馈钉死，每条对应一个测试方法）：
  1. **审计模式零静默改写**：mode=audit 的裁决只立案（contradicts rel 边
     +receipt），detail 逐文件字节不变、零 SUPERSEDE 账行——机制断言，不是
     抽查（ApplyAuditTest 逐字节对拍）；
  2. **自动档 ≥2 独立来源印证前置**：赢家侧 sessions/session_count <2 →
     降级 review（corroboration<2），绝不静默放行（AutoGateTest）；
  3. **可逆**：auto 档 supersede 生效后 revert 走 gates.restore_superseded
     （RESTORE 账行+fate/status 复原）（AutoApplyTest）；
  4. **receipt**：裁决/生效/回滚全程 receipt 在场（route/winner/loser/
     pair_type/corroboration/edge/supersede 结果逐条可对账）；
  5. **类型化裁决**：identity/policy/convention 强制人审且 auto_types 配置
     剔不掉（AutoGateTest.test_forced_human_not_configurable）；未知
     claim_type fail-closed 归人审。

运行：python tests/test_contradiction.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import contradiction, paths, rel   # noqa: E402
from memory_ecology.root import Root                   # noqa: E402


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="contra-test-"))
        self.root_path = str(self.tmp / "rroot")
        r = Root(self.root_path).open(create=True)
        assert not r.readonly, r.reason
        Root(self.root_path).connect().close()   # eco.db 惰性创建
        # rel 表+产边触发器先在场（生产由 rel.ensure/reconcile 装库；测试同口径）
        conn = Root(self.root_path).connect()
        try:
            assert rel.ensure(conn)
        finally:
            conn.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _mk(self, ident: str, scope: str, body: str, *, claim_type: str = "",
            alias_type: str = "",
            sessions: str = "", session_count: int = 1,
            created: str = "2026-11-01T00:00:00", status: str = "active",
            fate: str = "retained") -> None:
        fm = {"id": ident, "type": "semantic", "status": status,
              "fate": fate, "scope": scope, "created": created,
              "first_seen": paths.today(), "last_seen": paths.today(),
              "last_verified": paths.today(), "occurrences": "1",
              "session_count": str(session_count), "fp": "", "source": ""}
        if sessions:
            fm["sessions"] = sessions
        if claim_type:
            fm["claim_type"] = claim_type
        if alias_type:
            # 冻结语料 contradictions_v1 的种入键（机制层 claim_type 的登记
            # 别名，2026-11-17 评审键位对齐）
            fm["contradiction_type"] = alias_type
        Root(self.root_path).write_item(ident, fm, body)

    def _rows(self, gate: str, action: str) -> int:
        conn = Root(self.root_path).connect_ro()
        try:
            # 账行真形（ledger.gate_log）：动作名在 action 列——按 gate='SUPERSEDE'
            # 计数恒 0，是假绿钉（test_dedup 评审三轮实测同款）。
            return int(conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate=? AND action=?",
                (gate, action)).fetchone()[0] or 0)
        finally:
            conn.close()

    def _edges(self, kind: str, src: str = "", dst: str = "") -> int:
        conn = Root(self.root_path).connect_ro()
        try:
            sql = "SELECT count(*) FROM rel WHERE kind=?"
            args = [kind]
            if src:
                sql += " AND src=?"
                args.append(src)
            if dst:
                sql += " AND dst=?"
                args.append(dst)
            return int(conn.execute(sql, args).fetchone()[0] or 0)
        finally:
            conn.close()

    def _detail_snapshot(self) -> dict[str, bytes]:
        d = Root(self.root_path).detail
        return {f.name: f.read_bytes() for f in sorted(d.glob("*.md"))}

    def _fate(self, ident: str) -> tuple[str, str]:
        it = Root(self.root_path).item(ident)
        assert it is not None, ident
        fm = it["fm"]
        return (str(fm.get("fate") or "").lower(),
                str(fm.get("status") or "").lower())


class DetectTest(Base):
    """零 LLM 候选带：值冲突与否定翻转两类确定性信号；scope 红线。"""

    def setUp(self) -> None:
        super().setUp()
        self._mk("a-port", "team-a", "部署端口: 8080", claim_type="fact",
                 created="2026-11-01T00:00:00")
        self._mk("b-port", "team-a", "部署端口: 9090", claim_type="fact",
                 created="2026-11-02T00:00:00")
        self._mk("x-port", "team-b", "部署端口: 7070", claim_type="fact")
        self._mk("neg-a", "team-a", "CI 部署在东京机房运行", claim_type="fact")
        self._mk("neg-b", "team-a", "CI 部署不在东京机房运行", claim_type="fact")
        self._mk("sim-a", "team-a", "CI 部署在东京机房运行", claim_type="fact")
        self._mk("sim-b", "team-a", "CI 部署在东京机房运行稳定", claim_type="fact")
        self.items = Root(self.root_path).items()
        self.cands = contradiction.detect(self.items)

    def _pair(self, a: str, b: str) -> dict | None:
        lo, hi = sorted((a, b))
        for c in self.cands:
            if (c["a"], c["b"]) == (lo, hi):
                return c
        return None

    def test_value_signal_pair(self):
        c = self._pair("a-port", "b-port")
        self.assertIsNotNone(c, "同键不同值应出 value 候选")
        self.assertEqual(c["signal"], "value")
        self.assertEqual(c["scope"], "team-a")
        self.assertIn("value=部署端口:8080!9090", c["evidence"])

    def test_negation_signal_pair(self):
        c = self._pair("neg-a", "neg-b")
        self.assertIsNotNone(c, "否定极性相反的近文对应出 negation 候选")
        self.assertEqual(c["signal"], "negation")

    def test_cross_scope_never_paired(self):
        self.assertIsNone(self._pair("a-port", "x-port"),
                          "跨圈同键不同值不枚举（scope 红线）")

    def test_same_parity_no_candidate(self):
        self.assertIsNone(self._pair("sim-a", "sim-b"),
                          "双方都无否定词的近文对不是矛盾候选（归 dedup 管）")


class LintTest(Base):
    """lint 门：候选带 → 裁决前的确定性闸，一候选一原因。"""

    def setUp(self) -> None:
        super().setUp()
        self._mk("a-port", "team-a", "部署端口: 8080", claim_type="fact")
        self._mk("b-port", "team-a", "部署端口: 9090", claim_type="fact")
        self._mk("d-port", "team-a", "部署端口: 8081", claim_type="fact")
        self._mk("dead-1", "team-a", "部署端口: 6000", claim_type="fact",
                 status="archived", fate="superseded")
        self._mk("live-1", "team-a", "部署端口: 6001", claim_type="fact")
        self._mk("g-1", "team-a", "网关地址: 10.0.0.1，机房在东京", claim_type="fact")
        self._mk("g-2", "team-a", "网关地址: 12.0.0.1，机房在大阪", claim_type="fact")
        self.items = Root(self.root_path).items()

    def test_value_conflict_survives_dedup_domain(self):
        # 2026-11-17 评审 P2：同模板改一个值的真值冲突是最常见真实矛盾形——
        # sim=0.882 ≥ merge 带且双方无否定词，旧版被 dedup-domain 静默吞掉
        # （审计漏采）；value 信号豁免 dedup-domain 分支，高 sim 不吞真值冲突
        cands = [{"a": "a-port", "b": "d-port", "scope": "team-a",
                  "signal": "value", "score": 0.9, "evidence": "value=部署端口:8080!8081"}]
        out = contradiction.lint(cands, self.items)
        self.assertEqual(out["dropped"], [])
        self.assertEqual(out["candidates"], cands,
                         "value 信号对过闸进裁决（改值的模板副本不是重复）")
        # 无值信号的近文对（sim-a/sim-b 形）依然不是矛盾候选——dedup 带的
        # 边界由 no-signal 挡（在当前两类信号下 dedup-domain 分支对 detect
        # 产物不再触发，保留为防御深度：手供候选/未来信号形）
        self._mk("dup-1", "team-a", "CI 部署在东京机房运行", claim_type="fact")
        self._mk("dup-2", "team-a", "CI 部署在东京机房运行稳定", claim_type="fact")
        items = Root(self.root_path).items()
        out2 = contradiction.lint(
            [{"a": "dup-1", "b": "dup-2", "scope": "team-a", "signal": "",
              "score": 0.96, "evidence": "near-dup"}], items)
        self.assertEqual([d["reason"] for d in out2["dropped"]], ["no-signal"])

    def test_not_active_drop(self):
        cands = [{"a": "dead-1", "b": "live-1", "scope": "team-a",
                  "signal": "value", "score": 0.5, "evidence": "value=部署端口:6000!6001"}]
        out = contradiction.lint(cands, self.items)
        self.assertEqual([d["reason"] for d in out["dropped"]], ["not-active"],
                         "已决矛盾（历史）不是新矛盾——历史全保留")

    def test_already_filed_drop(self):
        conn = Root(self.root_path).connect()
        try:
            assert rel.record(conn, "contradicts", "g-1", "g-2",
                              evidence="旧案")
            conn.commit()
        finally:
            conn.close()
        cands = [{"a": "g-1", "b": "g-2", "scope": "team-a",
                  "signal": "value", "score": 0.5, "evidence": "value=网关地址:10!12"}]
        out = contradiction.lint(cands, self.items, conn=Root(self.root_path).connect_ro())
        self.assertEqual([d["reason"] for d in out["dropped"]], ["already-filed"])
        self.assertTrue(out["rel_checked"])

    def test_no_signal_drop(self):
        # lint 不信上游：伪造候选进场必须能复现确定性信号
        cands = [{"a": "a-port", "b": "g-1", "scope": "team-a",
                  "signal": "value", "score": 0.5, "evidence": "fabricated"}]
        out = contradiction.lint(cands, self.items)
        self.assertEqual([d["reason"] for d in out["dropped"]], ["no-signal"])

    def test_conn_absent_rel_check_skipped(self):
        cands = [{"a": "g-1", "b": "g-2", "scope": "team-a",
                  "signal": "value", "score": 0.5, "evidence": "value=网关地址:10!12"}]
        out = contradiction.lint(cands, self.items, conn=None)
        self.assertEqual(out["candidates"], cands)
        self.assertFalse(out["rel_checked"], "conn 缺席：already-filed 检查如实登记未查")

    def test_cross_scope_drop(self):
        self._mk("y-port", "team-b", "部署端口: 6060", claim_type="fact")
        items = Root(self.root_path).items()
        cands = [{"a": "a-port", "b": "y-port", "scope": "team-a",
                  "signal": "value", "score": 0.5, "evidence": "value=部署端口:8080!6060"}]
        out = contradiction.lint(cands, items)
        self.assertEqual([d["reason"] for d in out["dropped"]], ["cross-scope"])


class AdjudicateTest(Base):
    """类型化三档路由：默认审计；auto 双前置；强制人审不可配掉。"""

    def setUp(self) -> None:
        super().setUp()
        self._mk("f1", "team-a", "部署端口: 8080", claim_type="fact",
                 sessions="h1h1h1h1h1", session_count=1,
                 created="2026-11-01T00:00:00")
        self._mk("f2", "team-a", "部署端口: 9090", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2,
                 created="2026-11-02T00:00:00")
        self._mk("i1", "team-a", "负责人是张三", claim_type="identity")
        self._mk("i2", "team-a", "负责人并不是张三", claim_type="identity")
        self.items = Root(self.root_path).items()
        self.cands = contradiction.detect(self.items)
        self.fact_cand = [c for c in self.cands if c["a"] == "f1"]
        self.id_cand = [c for c in self.cands if c["a"] == "i1"]
        self.assertTrue(self.fact_cand and self.id_cand)

    def test_default_mode_is_audit(self):
        vs = contradiction.adjudicate(self.fact_cand, self.items)
        self.assertEqual(vs[0]["route"], "record")
        self.assertEqual(vs[0]["mode"], "audit")
        self.assertEqual(vs[0]["pair_type"], "fact")
        self.assertFalse(vs[0]["reversible"])

    def test_audit_vs_human_routing(self):
        vs = contradiction.adjudicate(self.cands, self.items, mode="human")
        self.assertEqual({v["route"] for v in vs}, {"review"})
        vs = contradiction.adjudicate(self.cands, self.items, mode="audit")
        self.assertEqual({v["route"] for v in vs}, {"record"})

    def test_mode_invalid_fails_closed(self):
        with self.assertRaises(ValueError):
            contradiction.adjudicate(self.fact_cand, self.items, mode="yolo")

    def test_auto_needs_corroboration(self):
        # 双方都只有 1 个独立来源 → 降级 review，绝不静默放行
        self._mk("f3", "team-a", "部署端口: 7070", claim_type="fact",
                 sessions="h3h3h3h3h3", session_count=1)
        items = Root(self.root_path).items()
        cands = contradiction.detect([it for it in items
                                      if it["name"] in ("f1", "f3")])
        vs = contradiction.adjudicate(cands, [it for it in items
                                              if it["name"] in ("f1", "f3")],
                                      mode="auto")
        self.assertEqual(vs[0]["route"], "review")
        self.assertEqual(vs[0]["why"], "corroboration<2")

    def test_auto_supersede_winner_by_sources(self):
        vs = contradiction.adjudicate(self.fact_cand, self.items, mode="auto")
        v = vs[0]
        self.assertEqual(v["route"], "supersede")
        self.assertEqual((v["winner"], v["loser"]), ("f2", "f1"),
                         "赢家=独立来源多者（2>1）")
        self.assertEqual(v["winner_sources"]["count"], 2)
        self.assertTrue(v["reversible"])
        self.assertEqual(v["pair_type"], "fact")

    def test_forced_human_not_configurable(self):
        vs = contradiction.adjudicate(self.id_cand, self.items, mode="auto")
        self.assertEqual(vs[0]["route"], "review")
        self.assertEqual(vs[0]["why"], "type-forced-human")
        # auto_types 把 identity 配进去也无效——FORCED_HUMAN_TYPES 先剥再交集
        vs = contradiction.adjudicate(self.id_cand, self.items, mode="auto",
                                      auto_types=("identity", "fact"))
        self.assertEqual(vs[0]["route"], "review")

    def test_auto_types_configurable_off(self):
        vs = contradiction.adjudicate(self.fact_cand, self.items, mode="auto",
                                      auto_types=())
        self.assertEqual(vs[0]["route"], "review")
        self.assertEqual(vs[0]["why"], "type-not-auto")

    def test_unknown_claim_type_fails_closed(self):
        self._mk("u1", "team-a", "版本号: 2", claim_type="")
        self._mk("u2", "team-a", "版本号: 3", claim_type="fact")
        items = [it for it in Root(self.root_path).items()
                 if it["name"] in ("u1", "u2")]
        cands = contradiction.detect(items)
        self.assertTrue(cands)
        vs = contradiction.adjudicate(cands, items, mode="auto")
        self.assertEqual(vs[0]["route"], "review")
        self.assertEqual(vs[0]["pair_type"], "unknown",
                         "未知 claim_type fail-closed：按强制人审口径走")

    def test_contradiction_type_alias(self):
        # 2026-11-17 评审 P2 跨批契约对齐：冻结语料 contradictions_v1 按
        # `contradiction_type` 种入（recipe.md 已随语料 sha 冻结不可改）——
        # 机制层 claim_type 登记该键为别名，接真 adjudicate 时 108 场景不塌
        # 全 unknown（塌了 = RISK_ORDER 全强制人审 = auto 精确率归零）
        self._mk("c1", "team-a", "重试上限: 5", alias_type="identity")
        self._mk("c2", "team-a", "重试上限: 7", alias_type="identity")
        items = [it for it in Root(self.root_path).items()
                 if it["name"] in ("c1", "c2")]
        cands = contradiction.detect(items)
        vs = contradiction.adjudicate(cands, items, mode="auto")
        self.assertEqual({v["route"] for v in vs}, {"review"})
        self.assertEqual({v["pair_type"] for v in vs}, {"identity"},
                         "别名键读出类型：identity 仍强制人审")
        # 别名 fact 且印证 ≥2 → auto 档可达（路由语义与生产键完全同轨）
        self._mk("c3", "team-a", "重试上限: 5", alias_type="fact",
                 sessions="h1h1h1h1h1", session_count=1,
                 created="2026-11-01T00:00:00")
        self._mk("c4", "team-a", "重试上限: 9", alias_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2,
                 created="2026-11-02T00:00:00")
        items = [it for it in Root(self.root_path).items()
                 if it["name"] in ("c3", "c4")]
        cands = contradiction.detect(items)
        vs = contradiction.adjudicate(cands, items, mode="auto")
        self.assertEqual(vs[0]["route"], "supersede")
        self.assertEqual((vs[0]["winner"], vs[0]["loser"]), ("c4", "c3"))
        # 双键分歧注记（2026-11-17 评审 P3）：claim_type 与别名键同场且值
        # 不一致 = 数据完整性异常信号——receipt 留注记，claim_type 优先的
        # 裁定语义不变；单键/键位一致 → 空串
        self.assertEqual(vs[0]["claim_type_note"], "")
        self._mk("c5", "team-a", "超时上限: 5", claim_type="fact",
                 alias_type="identity", sessions="h1h1h1h1h1", session_count=1)
        self._mk("c6", "team-a", "超时上限: 9", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2)
        items = [it for it in Root(self.root_path).items()
                 if it["name"] in ("c5", "c6")]
        cands = contradiction.detect(items)
        vs = contradiction.adjudicate(cands, items, mode="auto")
        self.assertEqual(vs[0]["pair_type"], "fact",
                         "双键分歧时 claim_type 优先（裁定语义不变）")
        self.assertEqual(vs[0]["claim_type_note"],
                         "a: claim_type=fact 优先于 contradiction_type=identity")
        # 幂等重跑同值（确定性——重放恒同）
        vs2 = contradiction.adjudicate(cands, items, mode="auto")
        self.assertEqual(vs2[0]["claim_type_note"], vs[0]["claim_type_note"])


class ApplyAuditTest(Base):
    """验收判据 1：审计模式零静默改写（逐文件字节对拍 + 零 SUPERSEDE 账行）。"""

    def setUp(self) -> None:
        super().setUp()
        self._mk("f1", "team-a", "部署端口: 8080", claim_type="fact",
                 sessions="h1h1h1h1h1", session_count=1)
        self._mk("f2", "team-a", "部署端口: 9090", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2)
        self._mk("i1", "team-a", "负责人是张三", claim_type="identity")
        self._mk("i2", "team-a", "负责人并不是张三", claim_type="identity")

    def test_audit_zero_rewrite(self):
        root = Root(self.root_path)
        before = self._detail_snapshot()
        report = contradiction.run(root, mode="audit")
        self.assertEqual(report["candidates"], 2, "fact 对 + identity 对")
        self.assertEqual(report["rel_checked"], True)
        mid = self._detail_snapshot()
        self.assertEqual(mid, before, "run() 零写入")
        receipt = contradiction.apply(root, report["verdicts"])
        after = self._detail_snapshot()
        self.assertEqual(after, before,
                         "审计模式零静默改写：detail 逐文件字节不变")
        self.assertEqual(self._rows("gate1", "SUPERSEDE"), 0,
                         "审计模式零 SUPERSEDE 账行")
        self.assertEqual(len(receipt["recorded"]), 2)
        self.assertEqual(receipt["failed"], [])
        self.assertEqual(receipt["superseded"], [])
        self.assertEqual(self._edges("contradicts"), 2,
                         "审计模式每矛盾立案：contradicts rel 边+evidence")
        #立案边的 evidence 带 receipt 要素（mode/types 可溯源）
        conn = root.connect_ro()
        try:
            rows = conn.execute(
                "SELECT src, dst, evidence FROM rel WHERE kind='contradicts' "
                "ORDER BY src").fetchall()
        finally:
            conn.close()
        for _src, _dst, ev in rows:
            self.assertIn("mode=audit", ev)
            self.assertIn("types=", ev)

    def test_run_lints_history_out(self):
        self._mk("dead-1", "team-a", "备份保留: 7 天", claim_type="fact",
                 status="archived", fate="superseded")
        self._mk("live-1", "team-a", "备份保留: 90 天", claim_type="fact")
        root = Root(self.root_path)
        report = contradiction.run(root, mode="audit")
        self.assertIn("not-active", [d["reason"] for d in report["dropped"]],
                      "run() 不预过滤宇宙——lint 门把已决矛盾拦在裁决外")


class AutoApplyTest(Base):
    """验收判据 2/3/4：auto 档双前置生效、可逆、receipt 全程在场。"""

    def setUp(self) -> None:
        super().setUp()
        self._mk("f1", "team-a", "部署端口: 8080", claim_type="fact",
                 sessions="h1h1h1h1h1", session_count=1,
                 created="2026-11-01T00:00:00")
        self._mk("f2", "team-a", "部署端口: 9090", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2,
                 created="2026-11-02T00:00:00")
        self._mk("i1", "team-a", "负责人是张三", claim_type="identity")
        self._mk("i2", "team-a", "负责人并不是张三", claim_type="identity")

    def _apply_auto(self):
        root = Root(self.root_path)
        report = contradiction.run(root, mode="auto")
        receipt = contradiction.apply(root, report["verdicts"])
        return root, report, receipt

    def test_auto_supersede_then_revert(self):
        root, report, receipt = self._apply_auto()
        routes = report["stats"]["routes"]
        self.assertEqual(routes.get("supersede"), 1)
        self.assertEqual(routes.get("review"), 1, "identity 对强制人审")
        # 生效面：loser 被 supersede（不删文件），双行在场
        self.assertEqual(self._fate("f1"), ("superseded", "archived"))
        self.assertEqual(self._rows("gate1", "SUPERSEDE"), 1)
        self.assertEqual(self._edges("superseded_by", src="f1", dst="f2"), 1,
                         "裁决写 rel+账本双行（SUPERSEDE 账行+触发器边）")
        self.assertEqual(self._edges("contradicts", src="f1", dst="f2"), 1)
        # receipt 逐条在场（winner/loser 写进 receipt——revert 只认它）
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["superseded"], ["f1"])
        self.assertEqual(receipt["failed"], [])
        sup = [r for r in receipt["receipts"] if r["route"] == "supersede"]
        self.assertEqual(sup and sup[0]["edge"], "written")
        self.assertEqual((sup[0]["winner"], sup[0]["loser"]), ("f2", "f1"))
        self.assertTrue((sup[0]["supersede"] or {}).get("ok"))
        # 可逆：revert → RESTORE 账行 + fate/status 复原
        back = contradiction.revert(root, receipt["receipts"])
        self.assertEqual(back["restored"], ["f1"])
        self.assertEqual(back["failed"], [])
        self.assertEqual(self._rows("gate1", "RESTORE"), 1)
        self.assertEqual(self._fate("f1"), ("retained", "active"))
        self.assertEqual(self._edges("superseded_by", src="f1", dst="f2"), 1,
                         "RESTORE 后 superseded_by 边仍保留（invalid_at 已落）——历史全保留")

    def test_review_route_zero_write(self):
        root, _report, receipt = self._apply_auto()
        self.assertEqual(receipt["review"], 1)
        # identity 对未被改写（人审生效权不在机制层）
        it = root.item("i1")
        self.assertEqual(str((it["fm"] or {}).get("fate") or "").lower(), "retained")

    def test_apply_idempotent_replay(self):
        root, report, _receipt = self._apply_auto()
        self.assertEqual(self._edges("contradicts"), 1)
        receipt2 = contradiction.apply(root, report["verdicts"])
        self.assertIn("f1", receipt2["skipped"], "重放：loser 已 superseded → skipped")
        self.assertEqual(receipt2["superseded"], [], "重放零新账行")
        self.assertEqual(self._rows("gate1", "SUPERSEDE"), 1)
        self.assertEqual(self._edges("contradicts"), 1, "同日重放 OR IGNORE 幂等")

    def test_revert_skips_replayed_receipt(self):
        root, report, _receipt = self._apply_auto()
        receipt2 = contradiction.apply(root, report["verdicts"])
        back = contradiction.revert(root, receipt2["receipts"])
        self.assertEqual(back["restored"], [],
                         "幂等重放班的 receipt 不是本班生效——revert 不越权替历史班次翻案")
        self.assertEqual(self._fate("f1"), ("superseded", "archived"))

    def test_revert_chain_restores_receipt_loser(self):
        # 2026-11-17 评审 P1：链式取代（f1←f2←f3）下旧版按「先 b 后 a 的当前
        # fate」猜被取代侧——f2 被错记成本班回滚对象、f1 永久滞留 superseded
        # （apply superseded=[f1,f2] 而 revert 只 restored=[f2]）。receipt 带
        # winner/loser 后逐 receipt 按 loser 回滚，不漏不猜。
        self._mk("f2", "team-a", "部署端口: 9090；超时: 30", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2,
                 created="2026-11-02T00:00:00")   # 重写 f2：与 f3 共享「超时」键
        self._mk("f3", "team-a", "超时: 60", claim_type="fact",
                 sessions="h7h7h7h7h7,h6h6h6h6h6,h5h5h5h5h5", session_count=3,
                 created="2026-11-03T00:00:00")
        root = Root(self.root_path)
        report = contradiction.run(root, mode="auto")
        self.assertEqual(report["stats"]["routes"].get("supersede"), 2,
                         "链式两班 supersede：(f1,f2) 与 (f2,f3)；f1/f3 无共享键不成对")
        receipt = contradiction.apply(root, report["verdicts"])
        self.assertEqual(receipt["superseded"], ["f1", "f2"])
        back = contradiction.revert(root, receipt["receipts"])
        self.assertEqual(back["restored"], ["f1", "f2"], "链式取代逐侧回滚，零滞留")
        self.assertEqual(back["failed"], [])
        for eid in ("f1", "f2"):
            self.assertEqual(self._fate(eid), ("retained", "active"))

    def test_apply_cross_scope_verdict_rejected(self):
        # 2026-11-17 评审 P1（沙盒探针）：lint 的 cross-scope 闸可被直喂
        # apply 的跨圈 verdict 绕过——生效点同圈复核（dedup.apply 同款防御
        # 深度），跨圈 supersede/立案一律拒并计 failed，零账行零边
        self._mk("y-port", "team-b", "部署端口: 6060", claim_type="fact",
                 sessions="h9h9h9h9h9,h8h8h8h8h8", session_count=2)
        root = Root(self.root_path)
        v = {"a": "f1", "b": "y-port", "scope": "team-a", "signal": "value",
             "evidence": "value=部署端口:8080!6060", "pair_type": "fact",
             "types": ["fact", "fact"], "route": "supersede", "mode": "auto",
             "why": "auto-supersede", "winner": "y-port", "loser": "f1",
             "corroboration": {}, "winner_sources": {"count": 2},
             "reversible": True}
        receipt = contradiction.apply(root, [v])
        self.assertTrue(receipt["ok"], "班级执行面跑通（逐条失败计 failed 不抬班级）")
        self.assertEqual(receipt["superseded"], [])
        self.assertEqual([f["error"] for f in receipt["failed"]], ["scope-mismatch"])
        rec = receipt["receipts"][0]
        self.assertEqual(rec["error"], "scope-mismatch")
        self.assertIsNone(rec["edge"], "跨圈 supersede 零边")
        self.assertEqual(self._rows("gate1", "SUPERSEDE"), 0, "跨圈 supersede 零账行")
        self.assertEqual(self._fate("f1"), ("retained", "active"))
        # record 路由同闸
        receipt2 = contradiction.apply(root, [dict(v, route="record")])
        self.assertEqual(receipt2["recorded"], [])
        self.assertEqual([f["error"] for f in receipt2["failed"]], ["scope-mismatch"])
        self.assertEqual(self._edges("contradicts"), 0)

    def test_gate_failure_no_edge_and_ok_key(self):
        # 2026-11-17 评审：门失败语义钉明——gates.supersede 返回 ok=False
        # （此处 loser==winner 触发 self-reference）不落 contradicts 边、
        # receipt 不出现 edge=written ∧ supersede.ok=False 并存，revert 的
        # not-executed 跳过不会留下无主边；班级回执两路径键形一致（ok 恒在）
        root = Root(self.root_path)
        v = {"a": "f1", "b": "f1", "scope": "team-a", "signal": "value",
             "evidence": "fabricated", "pair_type": "fact",
             "types": ["fact", "fact"], "route": "supersede", "mode": "auto",
             "why": "auto-supersede", "winner": "f1", "loser": "f1",
             "corroboration": {}, "winner_sources": {"count": 2},
             "reversible": True}
        receipt = contradiction.apply(root, [v])
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["superseded"], [])
        self.assertEqual([f["error"] for f in receipt["failed"]], ["self-reference"])
        rec = receipt["receipts"][0]
        self.assertEqual((rec["winner"], rec["loser"]), ("f1", "f1"))
        self.assertIsNone(rec["edge"], "门失败不落边")
        self.assertTrue(str(rec["error"] or "").startswith("supersede-failed:"))
        self.assertEqual(self._rows("gate1", "SUPERSEDE"), 0)
        self.assertEqual(self._edges("contradicts"), 0)
        # 成功路径 ok 键在场（接线批消费方统一查 result["ok"] 不 KeyError）
        report = contradiction.run(root, mode="audit")
        receipt2 = contradiction.apply(root, report["verdicts"])
        self.assertIs(receipt2["ok"], True)
        self.assertEqual(receipt2["failed"], [])
        self.assertEqual(len(receipt2["recorded"]), 2)


if __name__ == "__main__":
    unittest.main()
