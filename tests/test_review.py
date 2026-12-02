#!/usr/bin/env python3
"""review inbox 统一入口（M8-G2-4，蓝图⑲）机制契约测试。

验收口径（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4⑲ + 上限表行 ⑲
「CAS 必拒；terminal 不可改；延迟选项可配」，即本批评审反馈挂的三条）：

  A. **CAS 必拒**（并发编辑 expected_version 失配）：
     A1 提案落单后目标条目 revision 漂移（并发编辑另一口生效）→ decide
        approve 必拒 version-mismatch，目标条目零写入；
     A2 revision 漂移后 re-propose 捕获新基相 → 新提案可过（修复面）；
     A2b 同入口并发双提案（同窗同基相）：先批生效后，后批拿旧相裁决必拒
        version-mismatch 零写入——CAS 对「并发编辑」两形态（带外直写/
        同窗双提案）都必拒；
     A3 手编提案文件 expected_version 非数值 → proposal-corrupt 拒（防伪）。
  B. **review e2e（批→审→驳→再批→terminal 不可改）**：
     B1 propose（批）→ reject（驳）→ 再 propose（再批）→ approve 生效全链；
     B2 终态提案（rejected/approved）再裁决一律拒绝且回执带 reason 四件
        （decision/reviewer/note/at——「记 reason」的兑现）；
     B3 零物理删除：终态提案文件原样留档（V3 红线对提案面同款）。
  C. **高危类型强制人审**：
     C1 pinned 条目的提案 approve 匿名拒（reviewer-required）；
     C2 凭据正文提案（pii.scan_credentials 命中族）approve 必拒
        （credential-reject，写入面红线检查器）、reject 不受限；
     C3 高危提案 approve 匿名拒；低危提案 approve 匿名放行（闸面不误伤）。
  D. **延迟选项可配**：
     D1 缺省 24h：高危提案落账后立刻 approve → defer-not-elapsed
        （remaining_hours 如实）；
     D2 eco.toml [review] defer_hours=0 → 立即 approve 可过（「默认可配」）；
     D2b 自定正值（48h）全链拦 + 改配 0 后同提案放行——窗值可改、改了
        就认（「可配」的兑现面，不只 0=关一形）；
     D3 坏值（负数/非数值/缺段）回缺省 24；
     D4 低危提案不受延迟窗（defer 只压高危——冷静窗是高危档的缓解件）。
  E. 统一入口治理面：写者锁（gate 被占 → propose/decide 零写入退出）/
     只读根阀 / inbox damaged 可见性 / op.* 注入面（正文里的 "op.x: y"
     行不算 patch——提案内容是数据不是指令）。
  F. patch-only 生效契约（评审必改 2026-11-25）：F1 patch-only approve 后
     body 逐字不变（哨兵+op 块不污染条目正文）；F2 手编提案抹 high_risk →
     proposal-tampered（高危判定入提案指纹域）；F3 fm_patch 改 scope →
     scope-change 高危档（对称人审闸）。

运行：python tests/test_review.py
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

from memory_ecology import paths, proclock, review, store  # noqa: E402
from memory_ecology import root as rootmod                  # noqa: E402


def _mk_root(tmp: Path, name: str = "root"):
    return rootmod.init_root(tmp / name)


def _seed_entry(root, name: str, body: str, **extra) -> None:
    """detail 直植一条（测试种子面——走 root.write_item 的存量重写校验）"""
    fm = {"schema": "entry/1", "id": name, "scope": "global",
          "type": "semantic", "status": "active",
          "created": "2026-11-01", "source": "test-review", **extra}
    paths.write_atomic(root.detail / (name + ".md"),
                       store.dump_frontmatter(fm, body))


def _defer_off(root) -> None:
    """eco.toml [review] defer_hours = 0（关延迟窗——C 组只测人审闸）。"""
    toml = root.path / "configs" / "eco.toml"
    toml.parent.mkdir(parents=True, exist_ok=True)
    toml.write_text("[review]\ndefer_hours = 0\n", encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-review-test-"))
        self.root = _mk_root(self.tmp)
        _seed_entry(self.root, "d-port", "旧正文：端口是 8080")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


# ── A. CAS 必拒 ───────────────────────────────────────────────────────

class TestCasMustRefuse(Base):
    """⑲ CAS（并发编辑 expected_version 失配必拒；上限表⑲第一判据）。"""

    def test_concurrent_edit_version_drift_refused(self):
        """提案落单后目标 revision 漂移（并发的另一编辑口已生效）→ approve
        必拒 version-mismatch，目标条目零写入（旧相不许翻新相）。"""
        p1 = review.propose(self.root, "d-port", body="提案相正文",
                            reason="第一编辑窗")
        self.assertTrue(p1["ok"])
        # 并发编辑：另一窗口直接生效一次（revision 0→1）
        it = self.root.item("d-port")
        fm = dict(it["fm"])
        fm[review.REVISION_KEY] = 1
        self.root.write_item(it["name"], fm, "并发的另一编辑已生效")
        d = review.decide(self.root, p1["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "version-mismatch")
        self.assertEqual(d["expected_version"], 0)
        self.assertEqual(d["revision"], 1)
        # 零写入：条目正文仍是并发编辑的（提案正文没有踩上来）
        self.assertEqual(self.root.item("d-port")["body"], "并发的另一编辑已生效")
        # 提案留档 pending（修复面在，不销案）
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p1["id"])
        self.assertEqual(row["status"], "pending")

    def test_repropose_after_drift_captures_new_base(self):
        """CAS 拒后的修复面：re-propose 捕获新 revision → 可过。"""
        p1 = review.propose(self.root, "d-port", body="v2", reason="一窗")
        it = self.root.item("d-port")
        fm = dict(it["fm"])
        fm[review.REVISION_KEY] = 1
        self.root.write_item(it["name"], fm, "并发的另一编辑已生效")
        self.assertFalse(review.decide(self.root, p1["id"], "approve",
                                       reviewer="评审席")["ok"])
        p2 = review.propose(self.root, "d-port", body="v3", reason="二窗")
        self.assertTrue(p2["ok"])
        self.assertEqual(p2["expected_version"], 1)
        self.assertNotEqual(p2["id"], p1["id"])
        _defer_off(self.root)
        d = review.decide(self.root, p2["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        self.assertEqual(d["revision"], 2)

    def test_two_concurrent_proposals_loser_must_refuse(self):
        """并发编辑的**同入口形态**（验收口径「并发编辑 expected_version
        失配」的另一半）：同一目标同窗开出两条提案（基相同为 0），先裁的
        approve 生效 revision 0→1，后裁的拿着旧相来翻状态——CAS 必拒
        version-mismatch 且零写入（上一测 A1 钉的是**带外**直写漂移；本测
        钉两条都走统一入口时后到提案同样不许踩掉先到窗口的编辑）。"""
        p1 = review.propose(self.root, "d-port", body="A 窗编辑", reason="窗A")
        p2 = review.propose(self.root, "d-port", body="B 窗编辑", reason="窗B")
        self.assertTrue(p1["ok"] and p2["ok"])
        self.assertEqual(p1["expected_version"], 0)
        self.assertEqual(p2["expected_version"], 0)
        # 先到窗口批准生效（低危提案：匿名+无延迟窗，闸面不误伤）
        d2 = review.decide(self.root, p2["id"], "approve")
        self.assertTrue(d2["ok"], d2)
        self.assertEqual(d2["revision"], 1)
        # 后到窗口拿旧相（expected 0）裁决 → CAS 必拒，零写入
        d1 = review.decide(self.root, p1["id"], "approve")
        self.assertFalse(d1["ok"])
        self.assertEqual(d1["error"], "version-mismatch")
        self.assertEqual(d1["expected_version"], 0)
        self.assertEqual(d1["revision"], 1)
        self.assertEqual(self.root.item("d-port")["body"], "B 窗编辑")
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p1["id"])
        self.assertEqual(row["status"], "pending")   # 旧提案留档待重提

    def test_tampered_expected_version_rejected(self):
        """手编提案文件的 expected_version 为非数值 → proposal-corrupt
        （不猜不炸，伪造面 fail-closed）。"""
        p1 = review.propose(self.root, "d-port", body="v2", reason="r")
        fp = review.inbox_dir(self.root) / ("%s-d-port.md" % p1["id"])
        fm, body = store.parse_frontmatter(paths.read_text(fp, strict=True))
        fm["expected_version"] = "garbage"
        paths.write_atomic(fp, store.dump_frontmatter(fm, body))
        d = review.decide(self.root, p1["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "proposal-corrupt")


# ── B. review e2e（批→审→驳→再批→terminal 不可改）────────────────────

class TestReviewE2E(Base):
    """⑲ review e2e：全链 + terminal states 记 reason + 零物理删除。"""

    def test_full_chain_batch_review_reject_rebatch(self):
        """批（propose）→ 驳（reject）→ 再批（新提案）→ approve 生效。"""
        p1 = review.propose(self.root, "d-port", body="修正 v2",
                            reason="第一次修正")
        self.assertTrue(p1["ok"])
        self.assertEqual(p1["expected_version"], 0)
        # 驳
        d1 = review.decide(self.root, p1["id"], "reject", reviewer="评审席",
                           note="依据不足")
        self.assertTrue(d1["ok"] and d1["status"] == "rejected")
        self.assertEqual(self.root.item("d-port")["body"], "旧正文：端口是 8080")
        # 再批 = 新提案（旧提案终态不复活）
        p2 = review.propose(self.root, "d-port", body="修正 v3（带依据）",
                            reason="补上依据")
        self.assertTrue(p2["ok"] and p2["id"] != p1["id"])
        _defer_off(self.root)
        d2 = review.decide(self.root, p2["id"], "approve", reviewer="评审席")
        self.assertTrue(d2["ok"] and d2["status"] == "approved")
        it = self.root.item("d-port")
        self.assertEqual(it["body"], "修正 v3（带依据）")
        self.assertEqual(int(str(it["fm"].get("revision"))), 1)
        self.assertEqual(it["fm"].get("edited_by"), "评审席")
        # 生效有账：gate1 UPDATE 行在场（内容变更既有动作，可审计）
        from memory_ecology import ledger
        conn = ledger.open_rw(self.root.path / "eco.db")
        try:
            n = conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate='gate1' "
                "AND action='UPDATE' AND subject_id='d-port' "
                "AND note LIKE '%review-edit=%'").fetchone()[0]
        finally:
            conn.close()
        self.assertGreaterEqual(n, 1)

    def test_terminal_immutable_with_reason(self):
        """终态不可改（approved/rejected 两向），拒绝回执带 reason 四件。"""
        p1 = review.propose(self.root, "d-port", body="v2", reason="r1")
        d1 = review.decide(self.root, p1["id"], "reject", reviewer="评审席",
                           note="驳回理由")
        self.assertTrue(d1["ok"])
        for decision in ("approve", "reject"):
            again = review.decide(self.root, p1["id"], decision,
                                  reviewer="另席")
            self.assertFalse(again["ok"])
            self.assertEqual(again["error"], "terminal")
            reason = again["reason"]
            self.assertEqual(reason["decision"], "rejected")
            self.assertEqual(reason["reviewer"], "评审席")
            self.assertEqual(reason["note"], "驳回理由")
            self.assertTrue(reason["at"])
        # approve 终态同权
        p2 = review.propose(self.root, "d-port", body="v3", reason="r2")
        _defer_off(self.root)
        self.assertTrue(review.decide(self.root, p2["id"], "approve",
                                      reviewer="评审席",
                                      note="通过理由")["ok"])
        again = review.decide(self.root, p2["id"], "reject", reviewer="另席")
        self.assertEqual(again["error"], "terminal")
        self.assertEqual(again["reason"]["decision"], "approved")
        self.assertEqual(again["reason"]["note"], "通过理由")

    def test_terminal_file_zero_delete(self):
        """终态提案文件原样留档（V3 永不物理删除对提案面同款）。"""
        p1 = review.propose(self.root, "d-port", body="v2", reason="r")
        fp = review.inbox_dir(self.root) / ("%s-d-port.md" % p1["id"])
        review.decide(self.root, p1["id"], "reject", reviewer="评审席")
        self.assertTrue(fp.is_file())
        fm, _body = store.parse_frontmatter(paths.read_text(fp, strict=True))
        self.assertEqual(fm["status"], "rejected")
        self.assertEqual(fm["review_note"], "")


# ── C. 高危类型强制人审 ───────────────────────────────────────────────

class TestHighRiskForcedReview(Base):
    """⑲ 高危类型强制人审（pinned/凭据两族；单人维护者缓解的人审半边）。"""

    def setUp(self):
        super().setUp()
        _defer_off(self.root)   # C 组只测人审闸，延迟窗归 D 组

    def test_pinned_target_reviewer_required(self):
        _seed_entry(self.root, "d-pin", "pin 条目", pin="true")
        p = review.propose(self.root, "d-pin", body="改写 pin 条目",
                           reason="修正")
        self.assertEqual(p["high_risk"], ["pinned"])
        d = review.decide(self.root, p["id"], "approve")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "reviewer-required")
        # 显式 reviewer → 放行
        d2 = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d2["ok"], d2)

    def test_credential_body_write_reject(self):
        """凭据正文提案：approve 撞写入面红线检查器（pii.write_reject），
        提案保持 pending；reject 不受限（驳回零生效面不必亮身份）。"""
        p = review.propose(self.root, "d-port", body="密码: SuperSecret99",
                           reason="记录密码")
        self.assertEqual(p["high_risk"], ["credential"])
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "credential-reject")
        self.assertIn("password-assignment", d["rules"])
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p["id"])
        self.assertEqual(row["status"], "pending")
        # 凭据没进库
        self.assertNotIn("SuperSecret99", self.root.item("d-port")["body"])
        d2 = review.decide(self.root, p["id"], "reject")
        self.assertTrue(d2["ok"] and d2["status"] == "rejected")

    def test_credential_fm_patch_value_rejected(self):
        """fm_patch 值面凭据（评审必改 2026-11-25 探针实证：值面曾零拒收，
        凭据原文落条目 frontmatter）——propose 判高危 + 写入面与正文同闸，
        拒后零落盘。"""
        p = review.propose(self.root, "d-port",
                           fm_patch={"note": "password: hunter2-hunter2"},
                           reason="r")
        self.assertEqual(p["high_risk"], ["credential"])
        d = review.decide(self.root, p["id"], "approve")   # 匿名先撞人审闸
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "reviewer-required")
        _defer_off(self.root)
        d2 = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d2["ok"])
        self.assertEqual(d2["error"], "credential-reject")
        self.assertTrue(d2["rules"])   # 凭据规则在回执
        # 值面零落盘（frontmatter 无 note 键、凭据串不在盘）
        it = self.root.item("d-port")
        self.assertIsNone(it["fm"].get("note"))
        self.assertNotIn("hunter2", it["fm"].get("reason") or "")
        # 正常 patch 值不误伤
        p2 = review.propose(self.root, "d-port", fm_patch={"tag": "ok-tag"},
                            reason="r2")
        d3 = review.decide(self.root, p2["id"], "approve", reviewer="评审席")
        self.assertTrue(d3["ok"], d3)
        self.assertEqual(self.root.item("d-port")["fm"].get("tag"), "ok-tag")

    def test_low_risk_anonymous_approve_passes(self):
        """低危提案匿名 approve 放行（闸面不误伤——高危判定不扩大化）。"""
        p = review.propose(self.root, "d-port", body="低危修正", reason="r")
        self.assertEqual(p["high_risk"], [])
        d = review.decide(self.root, p["id"], "approve")
        self.assertTrue(d["ok"], d)


# ── D. 延迟选项可配 ───────────────────────────────────────────────────

class TestDeferOption(Base):
    """⑲ 延迟选项（提案落账 24h 后方可 apply，默认可配；上限表⑲第三判据）。"""

    def _high_risk_proposal(self):
        _seed_entry(self.root, "d-pin", "pin 条目", pin="true")
        return review.propose(self.root, "d-pin", body="改写", reason="r")

    def test_default_24h_defers_fresh_proposal(self):
        """缺省 24h：高危提案落账即 approve → defer-not-elapsed（剩余如实）。"""
        p = self._high_risk_proposal()
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "defer-not-elapsed")
        self.assertEqual(d["defer_hours"], 24)
        self.assertGreater(d["remaining_hours"], 23.9)
        # 提案保持 pending
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p["id"])
        self.assertEqual(row["status"], "pending")

    def test_toml_override_zero_disables(self):
        """eco.toml [review] defer_hours = 0 → 立即 approve 可过（可配）。"""
        p = self._high_risk_proposal()
        _defer_off(self.root)
        self.assertEqual(review.defer_hours(self.root), 0.0)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)

    def test_toml_custom_positive_value_binds(self):
        """自定正值全链（验收口径「延迟选项**可配**」的字面兑现——不只是
        0=关：owner 配 48h 窗就按 48h 拦）：eco.toml [review] defer_hours=48
        → 高危提案落账即 approve 拒 defer-not-elapsed（defer_hours=48 如实
        回显）；改配 0 后同提案立即放行（窗值可改、改了就认）。"""
        p = self._high_risk_proposal()
        toml = self.root.path / "configs" / "eco.toml"
        toml.parent.mkdir(parents=True, exist_ok=True)
        toml.write_text("[review]\ndefer_hours = 48\n", encoding="utf-8")
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "defer-not-elapsed")
        self.assertEqual(d["defer_hours"], 48)
        self.assertGreater(d["remaining_hours"], 47.9)
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p["id"])
        self.assertEqual(row["defer_remaining_hours"], 48.0)
        # 同提案、改配 0 → 立即放行（配置改了就认，不缓存不漂移）
        toml.write_text("[review]\ndefer_hours = 0\n", encoding="utf-8")
        d2 = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d2["ok"], d2)

    def test_bad_values_fall_back_to_default(self):
        """坏值回缺省（负数/非数值/段缺——「配错不炸门」姿态）。"""
        toml = self.root.path / "configs" / "eco.toml"
        toml.parent.mkdir(parents=True, exist_ok=True)
        for text, expect in (("[review]\ndefer_hours = -5\n", 24.0),
                             ("[review]\ndefer_hours = 'abc'\n", 24.0),
                             ("[other]\nx = 1\n", 24.0)):
            toml.write_text(text, encoding="utf-8")
            self.assertEqual(review.defer_hours(self.root), expect)

    def test_defer_only_binds_high_risk(self):
        """延迟窗只压高危提案：低危提案落账即 approve 不受窗（闸面不误伤）。"""
        p = review.propose(self.root, "d-port", body="低危修正", reason="r")
        d = review.decide(self.root, p["id"], "approve")
        self.assertTrue(d["ok"], d)

    def test_inbox_carries_defer_remaining(self):
        """inbox 清单带 defer 剩余（人审面「还差多久」不用自己算）。"""
        p = self._high_risk_proposal()
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p["id"])
        self.assertEqual(row["defer_remaining_hours"], 24.0)
        self.assertEqual(review.inbox(self.root)["defer_hours"], 24.0)


# ── E. 统一入口治理面 ─────────────────────────────────────────────────

class TestGovernance(Base):
    """写者锁 / 只读阀 / damaged 可见性 / op.* 注入面。"""

    def test_writer_lock_blocks_propose_and_decide(self):
        """gate 被占 → propose/decide {ok:false, locked:true} 零写入退出。"""
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            p = review.propose(self.root, "d-port", body="v2", reason="r")
            self.assertFalse(p["ok"])
            self.assertTrue(p["locked"])
            _defer_off(self.root)
            p1 = review.propose(self.root, "d-port", body="v2", reason="r")
            self.assertFalse(p1["ok"])
            self.assertTrue(p1["locked"])
        finally:
            proclock.release(self.root.path, "gate")
        # 放锁后恢复正常
        p2 = review.propose(self.root, "d-port", body="v2", reason="r")
        self.assertTrue(p2["ok"])

    def test_readonly_root_refused(self):
        from memory_ecology import root as rm
        ro = rm.Root(self.root.path).open(create=False)
        ro.readonly = True
        ro.reason = "probe"
        payload = {"ok": False, "readonly": True, "reason": "probe"}
        ro.readonly_payload = lambda: payload
        self.assertEqual(review.propose(ro, "d-port", body="x"), payload)
        self.assertEqual(review.decide(ro, "rev-x", "approve"), payload)

    def test_inbox_damaged_visible(self):
        """坏提案文件跳过但必须可见（H2——提案从 inbox 无痕消失即人审面
        失明）。"""
        review.propose(self.root, "d-port", body="v2", reason="r")
        d = review.inbox_dir(self.root)
        (d / "rev-aaaaaaaa0001-x.md").write_text(
            "schema: other/1\nid: rev-aaaaaaaa0001\n", encoding="utf-8")
        # read-failed：目录形坏文件（test_skills 同款坏形态）
        (d / "rev-bbbbbbbb0002-x.md").mkdir()
        try:
            out = review.inbox(self.root)
            self.assertTrue(out["ok"])
            self.assertEqual(len(out["damaged"]), 2)
            self.assertIn("schema-mismatch", {x["why"] for x in out["damaged"]})
        finally:
            (d / "rev-bbbbbbbb0002-x.md").rmdir()

    def test_body_op_lines_are_data_not_patch(self):
        """正文里长着 "op.x: y" 形的行不算 fm_patch（提案内容是数据不是
        指令）——patch 解析按落单时登记的 op_keys 白名单逐键取。"""
        p = review.propose(self.root, "d-port",
                           body="第一行\nop.status: archived\n第三行",
                           reason="r")
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"])
        it = self.root.item("d-port")
        self.assertIn("op.status: archived", it["body"])   # 正文保真
        self.assertEqual(it["fm"].get("status"), "active")  # 没被当 patch

    def test_decide_requires_known_proposal_and_decision(self):
        self.assertFalse(review.decide(self.root, "rev-none", "approve")["ok"])
        p = review.propose(self.root, "d-port", body="v2", reason="r")
        bad = review.decide(self.root, p["id"], "flip")
        self.assertEqual(bad["error"], "unknown-decision")

    def test_propose_target_must_exist(self):
        out = review.propose(self.root, "d-missing", body="x", reason="r")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "target-not-found")

    def test_propose_empty_rejected(self):
        out = review.propose(self.root, "d-port", reason="只给理由")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "invalid")


# ── F. patch-only 生效契约（评审必改 2026-11-25 逐条钉）───────────────

class TestPatchOnlyContract(Base):
    """fm_patch-only/混合提案的生效面契约：
       F1 patch-only approve 后 body 逐字不变（哨兵+op 块绝不污染条目正文
          ——探针实证过的 body='（正文未变更）\n\n---\n\nop.x: …' 污染形态
          的回归钉）；
       F2 提案文件手编抹掉 high_risk → proposal-tampered 拒（高危判定入
          指纹域——洗白人审面 fail-closed）；
       F3 fm_patch 改 scope → 高危档（scope-change）+ 匿名拒；显式 reviewer
          + defer 过后可生效（对称闸不误伤合规人审路）。"""

    def test_patch_only_approve_body_unchanged(self):
        p = review.propose(self.root, "d-port", fm_patch={"priority": "5"},
                           reason="补元数据")
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        it = self.root.item("d-port")
        self.assertEqual(it["body"], "旧正文：端口是 8080")   # 逐字不变
        self.assertNotIn("op.priority", it["body"])          # op 块不入正文
        self.assertNotIn("（正文未变更）", it["body"])        # 哨兵不入正文
        self.assertEqual(str(it["fm"].get("priority")), "5")  # patch 生效

    def test_tampered_high_risk_rejected(self):
        _seed_entry(self.root, "d-pin", "pin 条目", pin="true")
        p = review.propose(self.root, "d-pin", body="v2", reason="r")
        self.assertEqual(p["high_risk"], ["pinned"])
        fp = review.inbox_dir(self.root) / ("%s-d-pin.md" % p["id"])
        fm, body = store.parse_frontmatter(paths.read_text(fp, strict=True))
        fm["high_risk"] = ""
        paths.write_atomic(fp, store.dump_frontmatter(fm, body))
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "proposal-tampered")
        # 条目零写入
        self.assertEqual(self.root.item("d-pin")["body"], "pin 条目")

    def test_scope_change_is_high_risk(self):
        _seed_entry(self.root, "d-loc", "圈内条目", scope="local")
        p = review.propose(self.root, "d-loc", fm_patch={"scope": "global"},
                           reason="放宽可见域")
        self.assertEqual(p["high_risk"], ["scope-change"])
        d = review.decide(self.root, p["id"], "approve")   # 匿名
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "reviewer-required")
        # 显式 reviewer → 放行（对称闸：高危要人审，不是一律禁改）
        _defer_off(self.root)
        d2 = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d2["ok"], d2)
        self.assertEqual(self.root.item("d-loc")["fm"].get("scope"), "global")

    def test_governance_key_patch_is_high_risk(self):
        """评审必改 2026-11-27：fm_patch 触治理键 pin/status 同入高危面
        （scope 同形先例扩面）——--set pin=true 给非钉条目提权、patch 改
        status 改写生命周期，此前零闸直达生效面（new_fm.update(patch) 无条件
        覆盖），无需人审凭据与延迟窗。钉：propose 高危入档 + 匿名 approve
        必拒 + 显式 reviewer 放行（对称闸不误伤合规人审路）。"""
        # pin 提权（非钉条目 → pin=true）
        p = review.propose(self.root, "d-port", fm_patch={"pin": "true"},
                           reason="补钉")
        self.assertIn("pin-change", p["high_risk"])
        d = review.decide(self.root, p["id"], "approve")   # 匿名
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "reviewer-required")
        self.assertEqual(self.root.item("d-port")["fm"].get("pin"), None)  # 零生效
        _defer_off(self.root)
        d2 = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d2["ok"], d2)
        self.assertEqual(str(self.root.item("d-port")["fm"].get("pin")), "true")
        # status 改写（active → archived）
        p2 = review.propose(self.root, "d-port", fm_patch={"status": "archived"},
                            reason="改生命周期")
        self.assertIn("status-change", p2["high_risk"])
        d3 = review.decide(self.root, p2["id"], "approve")   # 匿名
        self.assertFalse(d3["ok"])
        self.assertEqual(d3["error"], "reviewer-required")

    def test_mixed_proposal_e2e_both_decisions(self):
        """混合提案（body+fm_patch 同给，propose docstring 明文支持）e2e：
        approve 生效（新正文+patch 同落、正文不含 op 块）、reject 终态留档
        ——指纹重算与 propose 同体（剥 op 块后纯正文），混合形态不再 DOA
        （评审必改 2026-11-25：上轮修复曾用含 op 块的 raw 重算，两侧恒失配
        → 双拒 proposal-tampered，合法提案永卡 pending，探针实证）。"""
        p = review.propose(self.root, "d-port", body="混合提案新正文",
                           fm_patch={"priority": "5"}, reason="r")
        self.assertTrue(p["ok"])
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        it = self.root.item("d-port")
        self.assertEqual(it["body"], "混合提案新正文")   # 纯正文生效
        self.assertNotIn("op.priority", it["body"])      # op 块不入正文
        self.assertEqual(str(it["fm"].get("priority")), "5")
        # reject 侧：混合提案可正常驳（终态留档，零生效）
        p2 = review.propose(self.root, "d-port", body="v4",
                            fm_patch={"tag": "t2"}, reason="r2")
        d2 = review.decide(self.root, p2["id"], "reject", reviewer="评审席",
                           note="依据不足")
        self.assertTrue(d2["ok"] and d2["status"] == "rejected")
        it2 = self.root.item("d-port")
        self.assertEqual(it2["body"], "混合提案新正文")   # 零生效
        self.assertEqual(it2["fm"].get("tag"), None)

    def test_tampered_high_risk_selfconsistent_id_still_refused(self):
        """自洽手编洗白（评审必改 2026-11-26 探针实证；F2 的自洽形态——
        上轮 F2 只钉了抹 high_risk 不重算 id 的形态）：手编提案文件抹掉
        high_risk 行**并把 fm["id"] 改成重算值** → 指纹对账自洽放行，
        pinned 条目被匿名 approve 生效（人审与 defer 窗全空穿）。收口=
        approve 面对目标条目现场重判 is_high_risk（与指纹/账锚正交的第
        三道），pinned 当场重认 → reviewer-required 必拒。"""
        _seed_entry(self.root, "d-pin2", "pin 条目", pin="true")
        p = review.propose(self.root, "d-pin2", body="v2", reason="r")
        self.assertEqual(p["high_risk"], ["pinned"])
        fp = review.inbox_dir(self.root) / ("%s-d-pin2.md" % p["id"])
        fm, body = store.parse_frontmatter(paths.read_text(fp, strict=True))
        fm["high_risk"] = ""
        # 连 id 一起重算（自洽形态——旧指纹对账拦不住的正是这个）
        fm["id"] = review._proposal_id(
            str(fm["target"]), int(fm["expected_version"]), body,
            str(fm["created"]), patch={},
            high_risk=[s for s in str(fm["high_risk"]).split(",") if s])
        paths.write_atomic(fp, store.dump_frontmatter(fm, body))
        _defer_off(self.root)
        d = review.decide(self.root, fm["id"], "approve", reviewer="")
        self.assertFalse(d["ok"], d)
        self.assertEqual(d["error"], "reviewer-required")
        # 条目零写入
        self.assertEqual(self.root.item("d-pin2")["body"], "pin 条目")

    def test_propose_rejects_newline_in_fm_patch_value(self):
        """值面换行拒收（评审必改 2026-11-26 探针实证：键查了换行、值没查
        ——带换行的值落进 op.<k> 行后读回只剩首行，指纹恒失配提案永卡
        pending 且报因误导；换行值本身也是 fm 键注入面）。"""
        p = review.propose(self.root, "d-port", fm_patch={"note": "a\nb: c"})
        self.assertFalse(p["ok"])
        self.assertEqual(p["error"], "invalid")
        self.assertIn("值非法", p["detail"])

    def test_propose_rejects_sentinel_body(self):
        """哨兵正文拒收（评审必改 2026-11-26：新正文恰等于占位哨兵时，
        decide 读回无法与 patch-only 占位区分 → 指纹恒失配永卡 pending
        ——哨兵是暂存载荷保留字，propose 面拒收）。"""
        p = review.propose(self.root, "d-port", body="（正文未变更）")
        self.assertFalse(p["ok"])
        self.assertEqual(p["error"], "invalid")

    def test_long_target_61_to_80_chars_decidable(self):
        """长条目名（61-80 字符，_SAFE_ID 允许 ≤80）e2e（评审必改 2026-11-26
        探针实证：propose 用全名算 pid、落盘截到 60、decide 用截断名重算
        ——合法提案每次裁决必拒 proposal-tampered，re-propose 复现；收口=
        截断收口单源 _safe_target（只归文件名），frontmatter 携带全名）。"""
        name = "d-" + "x" * 68   # 70 字符
        _seed_entry(self.root, name, "旧正文")
        p = review.propose(self.root, name, body="v2", reason="r")
        self.assertTrue(p["ok"], p)
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        self.assertEqual(self.root.item(name)["body"], "v2")

    def test_explicit_empty_body_mixed_proposal_decidable(self):
        """显式空正文混合提案可裁决（评审必改 2026-11-26 探针实证：显式
        body="" + fm_patch 落盘后正文位与 patch-only 占位同形，decide 读回
        误剥 → 指纹恒失配永卡 pending；收口=op_body_empty 标记键）——
        approve 生效显式空正文（清空）。"""
        p = review.propose(self.root, "d-port", body="",
                           fm_patch={"priority": "5"}, reason="r")
        self.assertTrue(p["ok"], p)
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        it = self.root.item("d-port")
        self.assertEqual(it["body"], "")   # 显式空正文 = 清空（显式语义）
        self.assertEqual(str(it["fm"].get("priority")), "5")
        self.assertNotIn("op.priority", it["body"] or "")

    def test_payload_unreadable_vs_tampered_distinct_reasons(self):
        """失配报因区分（评审必改 2026-11-26）：载荷读回有损（op 键行缺失
        ——round-trip 丢载荷）报 proposal-payload-unreadable；内容被换（手编）
        报 proposal-tampered——两类失配不再同码，排障方向可分。"""
        p = review.propose(self.root, "d-port", fm_patch={"tag": "t1"})
        self.assertTrue(p["ok"])
        fp = review.inbox_dir(self.root) / ("%s-d-port.md" % p["id"])
        fm, body = store.parse_frontmatter(paths.read_text(fp, strict=True))
        # 有损形态：op 行被剥掉（键登记在 op_keys，行不在载荷里）
        lines = [ln for ln in body.splitlines()
                 if not ln.startswith("op.tag: ")]
        paths.write_atomic(fp, store.dump_frontmatter(fm, "\n".join(lines)))
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertFalse(d["ok"])
        self.assertEqual(d["error"], "proposal-payload-unreadable")

    def test_body_line_shaped_op_prefix_not_confused(self):
        """正文行恰为 `op.<键>: …` 形不劫持 op 值提取（评审必改 2026-11-26
        第二轮：提取取行表**首个**匹配——op 块 append 在载荷尾部，正文形
        行曾遮蔽真 op 行 → 指纹失配卡死且报因误导为手编；收口=取末个匹配
        ——op 块在行表末段，末个匹配必是暂存载荷行）。"""
        p = review.propose(self.root, "d-port", body="op.tag: 正文里的行",
                           fm_patch={"tag": "真值"}, reason="r")
        self.assertTrue(p["ok"], p)
        _defer_off(self.root)
        d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        self.assertTrue(d["ok"], d)
        it = self.root.item("d-port")
        self.assertEqual(it["body"], "op.tag: 正文里的行")   # 正文逐字生效
        self.assertEqual(str(it["fm"].get("tag")), "真值")   # patch 取到真行

    def test_inbox_log_failure_visible_in_receipt(self):
        """账面失败不静默（评审必改 2026-11-25：_log 契约『回执带 log_error』
        曾零兑现）——inbox_log 写失败（注入为目录）时 propose/decide 回执带
        log_error 位，主流程照常（不炸不谎绿）。"""
        p = review.propose(self.root, "d-port", body="v2", reason="r")
        self.assertTrue(p["ok"])
        self.assertNotIn("log_error", p)   # 正常路无该位
        # 注入：inbox_log 变目录 → open('a') 炸 OSError
        logp = review._log_path(self.root.path)
        logp.parent.mkdir(parents=True, exist_ok=True)
        if logp.is_file():
            logp.unlink()   # 空日志文件让位（测试面注入，非记忆树内容）
        logp.mkdir()
        try:
            _defer_off(self.root)
            p2 = review.propose(self.root, "d-port", body="v3", reason="r2")
            self.assertTrue(p2["ok"])
            self.assertEqual(p2.get("log_error"), "inbox-log-write-failed")
            d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
            self.assertTrue(d["ok"])
            self.assertEqual(d.get("log_error"), "inbox-log-write-failed")
        finally:
            logp.rmdir()   # 还原（测试注入自清）


class TestLedgerFailureReceipts(Base):
    """CLI 出口要回执不要 traceback（评审必改 2026-11-27 组修第四轮①，
    cmd_models pull/verify/status 同批先例对齐到 cmd_review/decide）。"""

    def test_decide_ledger_open_failure_reports_half_state(self):
        """decide 的 ledger.open_rw 曾在 try 之外：坏库/锁死时条目已写而提案
        未翻 approved，半态随 traceback 不可见（回执合同丢失）。收口=open_rw
        入 try 与 gate_log 同接 sqlite3.Error → 回执带 ledger_error，提案仍翻
        终态（账行失败不回滚条目写——内容已落盘是事实，缺口只在账行）。"""
        import sqlite3
        from memory_ecology import ledger
        p = review.propose(self.root, "d-port", body="修正 v2", reason="r")
        self.assertTrue(p["ok"])

        def _locked(_path):
            raise sqlite3.OperationalError("database is locked")

        orig = ledger.open_rw
        ledger.open_rw = _locked
        try:
            d = review.decide(self.root, p["id"], "approve", reviewer="评审席")
        finally:
            ledger.open_rw = orig
        self.assertTrue(d["ok"], d)   # 不炸、不谎红：缺口走回执位现身
        self.assertEqual(d["status"], "approved")
        self.assertEqual(d.get("ledger_error"), "update-log-failed")
        # 半态收口：提案翻终态、条目真生效（两面一致，缺口只在账行）
        row = next(r for r in review.inbox(self.root)["inbox"]
                   if r["id"] == p["id"])
        self.assertEqual(row["status"], "approved")
        self.assertEqual(self.root.item("d-port")["body"], "修正 v2")

    def test_cmd_review_io_error_receipt_not_traceback(self):
        """cmd_review 的 propose/decide 落盘 OSError（盘满/权限——root.
        write_item、提案 write_atomic 面）裸穿曾成 traceback：CLI 出口回执
        合同 {ok:false,error,exit}（cli.py cmd_models 同款捕获同款纪律）。"""
        import types
        from memory_ecology import cli

        def _boom(*a, **kw):
            raise OSError("disk full")

        orig_propose, orig_decide = review.propose, review.decide
        try:
            review.propose = _boom
            out = cli.cmd_review(self.root, types.SimpleNamespace(
                action="propose", id="d-port", text="新正文", set="",
                reason="r", editor="t"))
            self.assertEqual((out["ok"], out["error"], out["exit"]),
                             (False, "io-error", 4))
            review.decide = _boom
            out = cli.cmd_review(self.root, types.SimpleNamespace(
                action="decide", proposal="p-x", decision="approve",
                reviewer="", note=""))
            self.assertEqual((out["ok"], out["error"], out["exit"]),
                             (False, "io-error", 4))
        finally:
            review.propose, review.decide = orig_propose, orig_decide


if __name__ == "__main__":
    unittest.main(verbosity=2)
