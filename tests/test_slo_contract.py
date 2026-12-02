#!/usr/bin/env python3
"""记忆生命周期 SLO 契约测试（M8-G1-4，蓝图 ⑪）。

验收口径（上限表 ⑪「SLO 注入+遍历→sla-violated 必红」，上一轮反馈原文）：
  全链遍历绿 + SLO 违反注入必红（sla-violated 档）+ 各段 p50/p95 落 receipts。

钉面：
  T-Contract  九态/段表契约：九态不自造同义词（store.py 词汇）、每段预算键
              都在 config（eco.toml `[slo]` 可覆盖）、段的 from/to 都是九态、
              除 candidate 外每态都有入边（全链可达）。
  T-Traversal 全链遍历绿：投递→门① 整合→同源合并→门③→门② 提升→挤出
              （evicted-extractive 压缩为持久事实）→取代→隔离→门④ 降级
              +归档→fresh 候选——九态全达、survey 零违反，receipts 各段
              p50/p95 落盘（merged 态计数走显式标记面：核心合并走
              occurrences 吸收时 fate 不动——见 slo 模块 docstring）。
  T-Inject    违反注入必红：候选驻留超预算（gate1）、promote 延迟超预算
              （gate2）、挤出持久事实缺失（gate2，幽灵账行）、dormant 驻留
              超预算（gate4）——逐段注入 → survey sla-violated → overlay
              后该门 kind=="sla-violated"（gate 活着；dead 门保持 dead，
              更红一档优先——见 slo.overlay docstring）。
  T-Receipts  p50/p95 落盘：schema 键集、样本为空时段位为 null（如实缺证
              ≠ 造数）、maintain 收尾自动落 receipts（green/红都落）。
  T-Wiring    gates.maintain 接线：无违反零新增键（sa 契约 golden[6] 逐字节
              前提）、有违反带 `sla-violated` 键、dry-run 零副作用。

运行：python tests/test_slo_contract.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import gates, ledger, paths, slo, store  # noqa: E402
from memory_ecology import root as rootmod                    # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-slo-test-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ── 通用种子 ──
    def deposit(self, text: str, session: str = "s1") -> dict:
        pipe = store.WritePipeline(self.root.path)
        try:
            out = pipe.deposit_durable("global", "semantic", text, session=session)
        finally:
            pipe.close()
        self.assertTrue(out.get("ok"), out)
        return out

    def gate1(self) -> dict:
        return gates.integrate(self.root)

    def gate2(self) -> dict:
        return gates.quota(self.root)

    def ids(self) -> list:
        return [it["name"] for it in self.root.items()]

    def seed_detail(self, eid: str, body: str, extra: dict | None = None) -> None:
        fm = {"schema": "entry/1", "id": eid, "scope": "global",
              "type": "semantic", "status": "active", "fate": "retained",
              "created": paths.today(), "first_seen": paths.today(),
              "last_verified": paths.today(), "occurrences": "1",
              "session_count": "1", "source": "test-slo"}
        fm.update(extra or {})
        paths.write_atomic(self.root.detail / (eid + ".md"),
                           store.dump_frontmatter(fm, body))

    def age_detail(self, ident: str, days: int, fields=("created", "first_seen",
                                                        "last_verified")) -> None:
        """回填 frontmatter 时间字段（test_core._age 同款口径）。"""
        p = self.root.detail / (ident + ".md")
        fm, body = store.parse_frontmatter(paths.read_text(p))
        old = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        for f in fields:
            fm[f] = old
        paths.write_atomic(p, store.dump_frontmatter(fm, body))

    def set_cfg(self, text: str) -> None:
        (self.root.path / "configs").mkdir(exist_ok=True)
        (self.root.path / "configs" / "eco.toml").write_text(
            text, encoding="utf-8")

    def gate_status(self) -> dict:
        conn = self.root.connect_ro()
        try:
            return ledger.gate_status(conn, stale_days=3.0)
        finally:
            conn.close()

    def read_receipts(self) -> dict:
        return json.loads(paths.read_text(slo.receipts_path(self.root)))


class TestContract(Base):
    """T-Contract：九态/段表/预算键的机器可查契约。"""

    def test_nine_states_from_existing_vocabulary(self):
        """九态 = 3（status）+2（fate 分立）+候选/隔离/L1/挤出账面，不自造。"""
        self.assertEqual(len(slo.STATES), 9)
        for st in ("active", "dormant", "archived"):      # store.STATUSES
            self.assertIn(st, slo.STATES)
        for ft in ("superseded", "merged", "archived"):   # store.FATES
            self.assertIn(ft, slo.STATES)

    def test_segments_cover_all_states(self):
        """段的 from/to 都是九态；除 candidate 外每态都有入边（全链可达）。"""
        heads = set()
        for seg in slo.SEGMENTS:
            self.assertIn(seg["from"], slo.STATES, seg)
            self.assertIn(seg["to"], slo.STATES, seg)
            self.assertIn(seg["gate"], ("gate1", "gate2", "gate4"), seg)
            heads.add(seg["to"])
        self.assertEqual(heads, set(slo.STATES) - {"candidate"})

    def test_every_segment_budget_in_config(self):
        """每段 SLO 进 eco.toml：预算键在 config 常量里且现读生效（消费者
        = slo._budget，坏值回缺省——config 的死配置教训不许复刻）。"""
        for seg in slo.SEGMENTS:
            self.assertTrue(hasattr(config_ref(), seg["slo_key"]), seg)
        self.set_cfg("[slo]\nslo_integrate_days = 2\n")
        self.assertEqual(slo._budget(self.root, "SLO_INTEGRATE_DAYS"), 2.0)
        self.set_cfg("[slo]\nslo_integrate_days = 'oops'\n")
        self.assertEqual(slo._budget(self.root, "SLO_INTEGRATE_DAYS"),
                         float(config_ref().SLO_INTEGRATE_DAYS))

    def test_budget_nonfinite_falls_back_to_default(self):
        """非有限预算回缺省（M8-G1 第4轮评审必改，2026-11-25）：修前负值
        回缺省而 +inf 不回是不对称——`days > budget` 对 inf 恒 False，该段
        SLO 违反被坏配置静默永久关闭（判据中毒）。1e400（溢出浮点上界）、
        NaN、-inf 全部回缺省。"""
        d = float(config_ref().SLO_INTEGRATE_DAYS)
        for bad in ("1e400", "nan", "-inf"):
            self.set_cfg("[slo]\nslo_integrate_days = %s\n" % bad)
            got = slo._budget(self.root, "SLO_INTEGRATE_DAYS")
            self.assertEqual(got, d, (bad, got))
            self.assertTrue(got > 0)


def config_ref():
    from memory_ecology import config
    return config


class TestTraversal(Base):
    """T-Traversal：全链遍历绿 + 各段 p50/p95 落 receipts。"""

    def test_full_chain_traversal_green(self):
        r = self.root
        # ① 写入 → 门① 整合：candidate → active（两条）
        self.deposit("A 条目：工具 schema 是最大常驻支出，加工具等于每次请求都付")
        self.deposit("B 条目：部署脚本统一走 infra 仓库的 deploy 流水线")
        g1 = self.gate1()
        self.assertEqual(len(g1["ids"]), 2, g1)
        # 门③（画像蒸馏，链 coverage：无画像候选 → idle）
        self.assertTrue(gates.distill(r)["ok"])
        # ② 门② 提升：active → promoted（occ/session 判据，test_core 同款）
        ida, idb = self.ids()
        p = r.detail / (ida + ".md")
        fm, body = store.parse_frontmatter(paths.read_text(p))
        fm.update({"occurrences": "3", "session_count": "2"})
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        out = self.gate2()
        self.assertEqual(len(out["promoted"]), 1, out)
        # ③ 挤出（evicted-extractive）：压小配额 + 撤掉高价值判据 → 被挤回
        # detail（promoted → extruded，压缩为持久事实）
        self.set_cfg("[quota]\nmemory_quota = 400\n")   # 触发线 340
        fm, body = store.parse_frontmatter(paths.read_text(p))
        fm["occurrences"] = "1"
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        entries, _nl = gates._read_l1(r.memory_md)
        entries += ["填充条目 %02d %s" % (i, "填充" * 30) for i in range(6)]
        paths.write_atomic(r.memory_md, store.serialize_l1(entries, _nl))
        out2 = self.gate2()
        self.assertGreaterEqual(len(out2["extruded"]), 2, out2)
        extruded_keys = {paths.norm_key(e["preview"])[:30] for e in out2["extruded"]}
        self.assertIn(paths.norm_key(body)[:30], extruded_keys, "A 没被挤出")
        # ④ 取代 + 隔离：active → superseded / quarantined
        self.deposit("C 条目：取代 B 的新事实")
        g1b = self.gate1()
        idc = [i for i in g1b["ids"] if i not in (ida, idb)][0]
        self.assertTrue(gates.supersede(r, idb, idc, "测试取代")["ok"])
        self.assertTrue(gates.quarantine_copy(r, idc, "测试隔离")["ok"])
        # ⑤ 同源合并：active→merged 段的真实触发面（吸收进旧条目 occ+1、
        # 不产生第 2 条——test_core 同款措辞级变体）+ merged 态计账面
        # （核心合并走 occurrences 吸收时 fate 不动，本态计数留给显式标记
        # 与 importers/sync 合并面——见 slo 模块 docstring「merged」条；
        # seed 与休眠面同款约定）
        self.deposit("A 条目：工具 schema 是最大常驻支出，加工具等于每次请求都付清")
        g1c = self.gate1()
        self.assertEqual(g1c["merged"], 1, g1c)
        self.seed_detail("mem-absorbed", "显式合并标记条目：fate=merged 计账面",
                         {"fate": "merged"})
        # ⑥ 门④ 降级 + 归档：超期 semantic → dormant（active → dormant）；
        # 休眠再超期 → archived（dormant → archived，真实门④ 路径同轮跑出）
        self.seed_detail("mem-done", "休眠超期条目：复核直接归档", {"status": "dormant"})
        self.age_detail("mem-done", 200)
        self.age_detail("mem-done", 200, fields=("dormant_at",))
        self.seed_detail("mem-old", "超期条目：早该降级了")
        self.age_detail("mem-old", 100)
        g4 = gates.review(r)
        self.assertIn("mem-old", [d["id"] for d in g4["demoted"]], g4)
        self.assertIn("mem-done", [a["id"] for a in g4["archived"]], g4)
        # ⑦ fresh 候选（candidate 态在场的正常运营形态：等下一轮门①）
        self.deposit("E 条目：尚未整合的候选")
        # ── 实测：全链遍历绿 ──
        rep = slo.survey(r)
        self.assertEqual(rep["status"], "ok", rep)
        self.assertEqual(rep["violations"], 0, rep)
        self.assertEqual(rep["states"]["superseded"], 1, rep["states"])
        self.assertGreaterEqual(rep["states"]["extruded"], 2, rep["states"])
        self.assertEqual(rep["states"]["dormant"], 1, rep["states"])
        self.assertEqual(rep["states"]["quarantined"], 1, rep["states"])
        self.assertEqual(rep["states"]["merged"], 1, rep["states"])
        # archived=2：门④ 真归档的 mem-done + 被取代的 B（supersede 落
        # fate=superseded 时 status 同置 archived——gates.supersede 既有
        # 口径；九态按 status/fate 两轴分轴计数，不是互斥分划）
        self.assertEqual(rep["states"]["archived"], 2, rep["states"])
        # ── receipts：各段 p50/p95 落盘 ──
        wr = slo.write_receipts(r, rep)
        self.assertTrue(wr["ok"], wr)
        rec = self.read_receipts()
        self.assertEqual(rec["schema_version"], slo.RECEIPTS_SCHEMA_VERSION)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(len(rec["segments"]), len(slo.SEGMENTS))
        by = {s["segment"]: s for s in rec["segments"]}
        for name in ("integrate", "promote", "extrude", "archive"):
            self.assertGreaterEqual(by[name]["samples"], 1, by[name])
            self.assertIsNotNone(by[name]["p50"], by[name])
            self.assertIsNotNone(by[name]["p95"], by[name])
        for name in ("quarantine", "supersede", "merged", "demote"):
            self.assertIsNone(by[name]["p50"], name)   # structural 段如实缺证
            self.assertFalse(by[name]["violated"], name)


class TestInject(Base):
    """T-Inject：SLO 违反注入必红（sla-violated 档）。"""

    def _alive_gates(self, *gates_needed):
        """让门"活着"（sla-violated 档只升级活门——dead 优先，见 overlay）。"""
        if "gate1" in gates_needed or "gate2" in gates_needed:
            self.deposit("保活条目：门① ADD + 门② promote 判据")
            self.gate1()
            mid = self.ids()[0]
            p = self.root.detail / (mid + ".md")
            fm, body = store.parse_frontmatter(paths.read_text(p))
            fm.update({"occurrences": "3", "session_count": "2"})
            paths.write_atomic(p, store.dump_frontmatter(fm, body))
            out = self.gate2()
            self.assertEqual(len(out["promoted"]), 1, out)

    def _assert_gate_red(self, rep, gate_key: str, segment: str) -> dict:
        gate = self.gate_status()
        ov = slo.overlay(gate, rep)
        self.assertEqual(ov["sla_violated_count"], rep["violations"])
        g = next(x for x in ov["gates"] if x["gate"] == gate_key)
        self.assertTrue(g["sla_violated"], g)
        self.assertEqual(g["kind"], "sla-violated", g)   # 活门 → 第三档红灯
        self.assertTrue(any(v["segment"] == segment
                            for v in g["sla_violations"]), g)
        return ov

    def test_inject_stale_pending_red_integrate(self):
        """候选驻留超预算 → gate1 sla-violated。"""
        self._alive_gates("gate1")
        self.deposit("陈年未整合候选：投递后门① 一直没跑", session="stale")
        f = sorted(p for p in self.root.pending.rglob("*.md")
                   if store.is_pending_active(p.name))[-1]
        f.rename(f.with_name("cand-20261001-stale.md"))   # 回填投递日（文件名契约）
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "sla-violated", rep)
        seg = next(s for s in rep["segments"] if s["segment"] == "integrate")
        self.assertTrue(seg["violated"], seg)
        self.assertEqual(seg["violations"][0]["kind"], "dwell", seg)
        self._assert_gate_red(rep, "gate1", "integrate")

    def test_inject_promote_latency_red(self):
        """promote 延迟超预算（驻留 60 天才被提升）→ gate2 sla-violated。"""
        self.deposit("延迟提升条目：驻留 60 天才进 L1")
        self.gate1()
        mid = self.ids()[0]
        self.age_detail(mid, 60)
        p = self.root.detail / (mid + ".md")
        fm, body = store.parse_frontmatter(paths.read_text(p))
        fm.update({"occurrences": "3", "session_count": "2"})
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        out = self.gate2()
        self.assertEqual(len(out["promoted"]), 1, out)
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "sla-violated", rep)
        seg = next(s for s in rep["segments"] if s["segment"] == "promote")
        self.assertTrue(seg["violated"], seg)
        self.assertEqual(seg["violations"][0]["kind"], "latency", seg)
        self.assertGreater(seg["p95"], seg["slo_days"], seg)
        self._assert_gate_red(rep, "gate2", "promote")

    def test_inject_ghost_extrude_red_persistence(self):
        """挤出账行无持久事实（evicted-extractive 压缩落空）→ gate2 必红。"""
        self._alive_gates("gate2")
        conn = self.root.connect()
        try:
            ledger.quota_log(conn, "extrude", "ghost-slug",
                             "幽灵挤出行：从不存在的持久事实内容", "injected")
            conn.commit()
        finally:
            conn.close()
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "sla-violated", rep)
        seg = next(s for s in rep["segments"] if s["segment"] == "extrude")
        self.assertTrue(seg["violated"], seg)
        self.assertEqual(seg["violations"][0]["kind"], "persistence", seg)
        self.assertEqual(seg["violations"][0]["slug"], "ghost-slug", seg)
        self._assert_gate_red(rep, "gate2", "extrude")

    def test_inject_dormant_stall_red_archive(self):
        """dormant 驻留超预算（门④ 复核停滞）→ gate4 sla-violated。"""
        self.seed_detail("mem-d1", "先把门④跑活：超期降级")
        self.age_detail("mem-d1", 100)
        g4 = gates.review(self.root)
        self.assertEqual(len(g4["demoted"]), 1, g4)   # gate4 真实 demote（alive）
        self.seed_detail("mem-d2", "停滞休眠：降级后再没人复核",
                         {"status": "dormant"})
        self.age_detail("mem-d2", 200, fields=("dormant_at",))
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "sla-violated", rep)
        seg = next(s for s in rep["segments"] if s["segment"] == "archive")
        self.assertTrue(seg["violated"], seg)
        self.assertEqual(seg["violations"][0]["kind"], "dwell", seg)
        self._assert_gate_red(rep, "gate4", "archive")

    def test_budget_override_makes_violation_appear_and_disappear(self):
        """eco.toml `[slo]` 覆盖即生效：收紧预算变红、放宽复绿（同根同数据）。"""
        self.seed_detail("mem-s", "休眠 5 天的条目", {"status": "dormant"})
        self.age_detail("mem-s", 5, fields=("dormant_at",))
        self.set_cfg("[slo]\nslo_archive_days = 1\n")
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "sla-violated", rep)
        self.set_cfg("[slo]\nslo_archive_days = 365\n")
        rep2 = slo.survey(self.root)
        self.assertEqual(rep2["status"], "ok", rep2)

    def test_dead_gate_keeps_dead_kind_but_carries_violations(self):
        """dead 门保持 dead（更红一档优先），违反证据仍随行带出。"""
        self.deposit("陈年候选：门① 从未跑过", session="stale")
        f = sorted(p for p in self.root.pending.rglob("*.md")
                   if store.is_pending_active(p.name))[-1]
        f.rename(f.with_name("cand-20261001-stale.md"))
        rep = slo.survey(self.root)
        gate = self.gate_status()
        ov = slo.overlay(gate, rep)
        g1 = next(x for x in ov["gates"] if x["gate"] == "gate1")
        self.assertTrue(g1["dead"], g1)          # 账本零行 → dead 优先
        self.assertNotEqual(g1["kind"], "sla-violated", g1)
        self.assertTrue(g1["sla_violated"], g1)  # 违反不因 dead 被吞


class TestReceiptsAndWiring(Base):
    """T-Receipts / T-Wiring：落盘契约 + maintain 接线。"""

    def test_receipts_null_when_no_samples(self):
        """空根 receipts：样本为空 → p50/p95 null（如实缺证，不造数）。"""
        rep = slo.survey(self.root)
        self.assertEqual(rep["status"], "ok", rep)
        wr = slo.write_receipts(self.root, rep)
        self.assertTrue(wr["ok"], wr)
        rec = self.read_receipts()
        self.assertEqual(rec["states"]["candidate"], 0, rec["states"])
        for s in rec["segments"]:
            if s["metric"] is not None:
                self.assertIsNone(s["p50"], s)

    def test_overlay_without_violation_is_identity(self):
        """无违反 → overlay 原样返回（零新增键——sa golden 逐字节前提）。"""
        rep = slo.survey(self.root)
        gate = self.gate_status()
        self.assertEqual(slo.overlay(gate, rep), gate)

    def test_maintain_green_writes_receipts_no_sla_key(self):
        """健康根：maintain 落 receipts，但不带 sla-violated/sla-error 键
        （gate all 输出与 3.4.2 golden 逐字节同形）。"""
        out = gates.maintain(self.root)
        self.assertNotIn("sla-violated", out, out)
        self.assertNotIn("sla-error", out, out)
        self.assertTrue(slo.receipts_path(self.root).is_file())
        self.assertEqual(self.read_receipts()["status"], "ok")

    def test_maintain_reports_sla_violated(self):
        """违反根：maintain 带 `sla-violated` 键（health 实测汇报违反的
        接线面；cmd_health 透传随 cli 接线批，cli.py 不在本工作项 files[]）。
        幽灵挤出账行是 maintain 无法自愈的违反（四门跑完仍红）。"""
        self.deposit("保活条目：门① ADD + 门② promote 判据")
        self.gate1()
        mid = self.ids()[0]
        p = self.root.detail / (mid + ".md")
        fm, body = store.parse_frontmatter(paths.read_text(p))
        fm.update({"occurrences": "3", "session_count": "2"})
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        self.gate2()
        conn = self.root.connect()
        try:
            ledger.quota_log(conn, "extrude", "ghost-slug",
                             "幽灵挤出行：从不存在的持久事实内容", "injected")
            conn.commit()
        finally:
            conn.close()
        out = gates.maintain(self.root)
        self.assertIn("sla-violated", out, out)
        self.assertEqual(out["sla-violated"]["status"], "sla-violated")
        self.assertIn("extrude", out["sla-violated"]["segments"], out)
        self.assertEqual(self.read_receipts()["status"], "sla-violated")

    def test_maintain_dry_run_has_no_side_effect(self):
        """dry-run：零实测零落盘（receipts 不写——副作用面收口）。"""
        out = gates.maintain(self.root, dry_run=True)
        self.assertNotIn("sla-violated", out, out)
        self.assertFalse(slo.receipts_path(self.root).is_file())

    def test_maintain_receipts_write_failure_visible(self):
        """证明物写盘失败必须可见（M8-G1 第3轮评审必改，2026-11-25）：
        write_receipts 是 fail-open 回执不外抛，maintain 忽略返回值时失败路
        零痕迹（只有异常路带 sla-error）——与 routes.recorded / evolve_config.
        ledger_error 的失败可见面同款纪律。注入写盘失败 → maintain 带
        sla-error 键（receipts-write-failed 前缀指认失败面）。"""
        with mock.patch.object(
                slo, "write_receipts",
                return_value={"ok": False, "error": "disk-full (probe)"}):
            out = gates.maintain(self.root)
        self.assertIn("sla-error", out, out)
        self.assertTrue(out["sla-error"].startswith("receipts-write-failed:"),
                        out)
        self.assertIn("disk-full (probe)", out["sla-error"])
        # 四门本体不受证明物失败牵连（fail-open 立场不变）
        self.assertTrue(out["ok"], out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
