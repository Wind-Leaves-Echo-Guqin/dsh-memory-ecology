#!/usr/bin/env python3
"""root registry / per-root ACL / fail-closed 启动校验器 测试（⑮/⑥，M5-G4-1）
——蓝图验收口径的单元级可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md
§4⑮「启动校验器四项（fail-closed）/损毁配置四类必拒启」+ §4⑥「损坏
fail-closed」+ §9 证明口径行 ⑮ 校验器 / ⑥ fail-closed）。

验收口径 ↔ 分组对应（上一轮反馈原文逐条落地）：
  四类损毁拒绝测试    TestStartupValidatorFourClasses：类 1 解析损坏 / 类 2
              形态畸形 / 类 3 schema 漂移 / 类 4 交叉自证不符（身份对不上 +
              锚身份缺失/空串的不可证实形态——重做轮实测补口，手植无
              root_id 的锚曾静默跳过类 4 放行任意 registry；registry/acl
              两文件逐类），拒启=readonly 阀+reason+damage 明细；存量根
              （文件缺席）零影响
  circles 损坏
    fail-closed       TestCirclesFailClosed：load_circles 损坏路径全带
              damaged 标记（解析失败/顶层非对象/坏条目丢弃/circles 非数组
              ——旧口径「损坏回落空圈」的洞逐个钉死），circle_readonly 对
              damaged 一律 True → deposit 拒（管线阀+cli exit 3 同载荷），
              缺文件=合法初态不受影响，修复通道 circles-write 保持开放
  damage 标记        readonly_payload.damage（仅拒启根出现，健康根载荷
              逐字节不动）+ load_circles damaged/error/warn
  拒启阀全覆盖        拒启根上 `eco wal-replay` 与 deposit 投递/补执行执行器
              fail-closed（M5-G4 评审必改 2026-11-21：补执行曾绕过只读阀把
              手植在途意图真写进 pending——沙盒实证的绕过面，本文件钉死）
  schema 等值洞        四类判定的 schema_version 严格 int 判型（M5-G4 评审
              必改：JSON true（bool==1）/1.0（float==1.0）判等放行曾让
              类 3 漂移对非整数形态失守）——registry/acl/root.json 三面
  health 红灯        TestDamageVisibility：拒启根 `eco health` 照常出快照且
              readonly 旗标亮起（health 不得被拒启炸掉）；circles 损坏经
              `eco circles` 的 error/warn 透传可见

**本批边界（如实钉住）**：操作面 ACL 强制已随接线批落库（评审必改②接线
批 cli.main 消费 `_ACL_FACES`、拒在 dispatch 之前；四轮评审必改①收口
serve 第二入口——两入口同一张表同一语义）——本批交付
registry/ACL 数据面+四类启动校验器+acl_allows 判定原语，TestAclEvaluation
把评估语义（deny 优先/默认拒绝/损坏全拒/缺席全放行）单源钉死；矩阵侧
ACL 格扩面随接线批（test_isolation_matrix/test_leak_matrix）；视图层按
owner 过滤仍未落（显式留账）。

运行：
    python tests/test_root_registry.py             # 全部
    python tests/test_root_registry.py -v
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import paths, root as rootmod                 # noqa: E402
from memory_ecology import store                                  # noqa: E402
from memory_ecology.cli import main as cli_main, _deposit_effect  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.rootp = self.tmp / "root"

    def init(self) -> rootmod.Root:
        """init 一个健康根并返回 open 后的 Root（registry/acl 缺席=存量形态）。"""
        rootmod.init_root(self.rootp)
        return rootmod.Root(self.rootp).open()

    def cli(self, *argv) -> tuple[int, dict]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.rootp), *argv])
        lines = buf.getvalue().strip().splitlines()
        return code, (json.loads(lines[-1]) if lines else {})


class TestStartupValidatorFourClasses(Base):
    """四类损毁必拒启（挂上限表 ⑮）：逐类断言 reason 令牌+类号+damage 明细。"""

    def _meta(self) -> dict:
        return json.loads((self.rootp / ".eco" / "root.json").read_text(encoding="utf-8"))

    def test_class1_registry_parse_corrupt(self):
        self.init()
        (self.rootp / ".eco" / "registry.json").write_text("{坏 json", encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertTrue(r.readonly)
        self.assertEqual(r.reason, "registry-corrupt")
        self.assertEqual(r.damage, [{"file": "registry.json", "cls": 1,
                                     "why": "registry-corrupt"}])

    def test_class1_acl_parse_corrupt(self):
        self.init()
        (self.rootp / ".eco" / "acl.json").write_text("[[[", encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertTrue(r.readonly)
        self.assertEqual(r.reason, "acl-corrupt")
        self.assertEqual(r.damage, [{"file": "acl.json", "cls": 1, "why": "acl-corrupt"}])

    def test_class2_registry_shape_variants(self):
        self.init()
        rid = self._meta()["root_id"]
        cases = [   # (文件内容, 说明) —— 顶层非对象/键缺失/类型错全部归类 2
            ("[]", "顶层非对象"),
            ("{}", "必需键全缺"),
            (json.dumps({"schema_version": 1, "root_id": rid}), "owner 缺失"),
            (json.dumps({"schema_version": 1, "root_id": rid, "owner": ""}), "owner 空串"),
            (json.dumps({"schema_version": 1, "root_id": rid, "owner": 7}), "owner 非字符串"),
            (json.dumps({"schema_version": 1, "owner": "alice"}), "root_id 缺失"),
            (json.dumps({"schema_version": 1, "root_id": "", "owner": "alice"}), "root_id 空串"),
            (json.dumps({"schema_version": True, "root_id": rid, "owner": "alice"}),
             "schema true 等值洞（bool==1 曾判等通过）"),
            (json.dumps({"schema_version": 1.0, "root_id": rid, "owner": "alice"}),
             "schema 1.0 等值洞（float==1 曾判等通过）"),
        ]
        for raw, why in cases:
            (self.rootp / ".eco" / "registry.json").write_text(raw, encoding="utf-8")
            r = rootmod.Root(self.rootp).open()
            self.assertTrue(r.readonly, why)
            self.assertEqual(r.reason, "registry-invalid", why)
            self.assertEqual(r.damage[0]["cls"], 2, why)
        (self.rootp / ".eco" / "registry.json").unlink()

    def test_class2_acl_rule_variants(self):
        self.init()
        cases = [   # 规则畸形归类 2：shape/subject/effect/action 任一说不清即拒
            ("[]", "顶层非对象"),
            ("{}", "rules 缺失"),
            ('{"rules": {}}', "rules 非数组"),
            ('{"rules": [1]}', "规则非对象"),
            ('{"rules": [{"actions": ["read"], "effect": "allow"}]}', "subject 缺失"),
            ('{"rules": [{"subject": "", "actions": ["read"], "effect": "allow"}]}',
             "subject 空串"),
            ('{"rules": [{"subject": "alice", "actions": ["read"], "effect": "maybe"}]}',
             "effect 越白名单"),
            ('{"rules": [{"subject": "alice", "actions": ["exec"], "effect": "allow"}]}',
             "action 越白名单"),
            ('{"rules": [{"subject": "alice", "actions": [], "effect": "allow"}]}',
             "actions 空数组（无意义规则不许在场）"),
            ('{"schema_version": true, "rules": []}', "schema true 等值洞"),
            ('{"schema_version": 1.0, "rules": []}', "schema 1.0 等值洞"),
        ]
        for raw, why in cases:
            (self.rootp / ".eco" / "acl.json").write_text(raw, encoding="utf-8")
            r = rootmod.Root(self.rootp).open()
            self.assertTrue(r.readonly, why)
            self.assertEqual(r.reason, "acl-invalid", why)
            self.assertEqual(r.damage[0]["cls"], 2, why)
        (self.rootp / ".eco" / "acl.json").unlink()

    def test_class3_schema_drift(self):
        self.init()
        rid = self._meta()["root_id"]
        (self.rootp / ".eco" / "registry.json").write_text(json.dumps(
            {"schema_version": 2, "root_id": rid, "owner": "alice"}), encoding="utf-8")
        (self.rootp / ".eco" / "acl.json").write_text(
            '{"schema_version": 2, "rules": []}', encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertTrue(r.readonly)
        # registry 先判：两文件同损时 reason 取第一条（顺序确定性）
        self.assertEqual(r.reason, "registry-schema:2")
        self.assertEqual([d["cls"] for d in r.damage], [3, 3])
        self.assertEqual(r.damage[1]["why"], "acl-schema:2")

    def test_class4_registry_root_id_mismatch(self):
        """交叉自证：registry 声明的身份与 root.json 对不上（搬错根/手植）必拒。"""
        self.init()
        (self.rootp / ".eco" / "registry.json").write_text(json.dumps(
            {"schema_version": 1, "root_id": "0123456789abcdef",
             "owner": "alice"}), encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertTrue(r.readonly)
        self.assertEqual(r.reason, "registry-root-id-mismatch")
        self.assertEqual(r.damage[0]["cls"], 4)

    def test_class4_anchor_identity_unverifiable_refused(self):
        """类 4 补口（重做轮实测洞）：锚（root.json）拿不出可对表的身份时，
        registry 声明的"这是谁的根"无法证实——不许静默跳过类 4 当它健康
        （手植无 root_id 的锚 + 任意 registry 曾以可写根放行，校验器内部
        fail-open）。缺失与空串两种形态都拒；registry 自身畸形时仍按类 2
        先判（形态优先于身份，顺序确定）。"""
        for anchor_rid in (None, ""):
            self.init()
            meta = self._meta()
            if anchor_rid is None:
                del meta["root_id"]
            else:
                meta["root_id"] = anchor_rid
            (self.rootp / ".eco" / "root.json").write_text(
                json.dumps(meta), encoding="utf-8")
            (self.rootp / ".eco" / "registry.json").write_text(json.dumps(
                {"schema_version": 1, "root_id": "0123456789abcdef",
                 "owner": "attacker"}), encoding="utf-8")
            r = rootmod.Root(self.rootp).open()
            self.assertTrue(r.readonly, "anchor root_id=%r" % anchor_rid)
            self.assertEqual(r.reason, "registry-root-id-unverifiable")
            self.assertEqual(r.damage, [{"file": "registry.json", "cls": 4,
                                         "why": "registry-root-id-unverifiable"}])
            # 拒启阀同源：写命令 exit 3 且 damage 明细进载荷（health 同读数）
            code, out = self.cli("deposit", "--text", "x")
            self.assertEqual(code, 3)
            self.assertEqual(out["damage"][0]["why"],
                             "registry-root-id-unverifiable")
        # registry 自身畸形 + 锚身份缺失：类 2 形态先判（不并报、不漂序）
        self.init()
        meta = self._meta()
        del meta["root_id"]
        (self.rootp / ".eco" / "root.json").write_text(json.dumps(meta), encoding="utf-8")
        (self.rootp / ".eco" / "registry.json").write_text("{坏", encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertEqual(r.reason, "registry-corrupt")
        self.assertEqual(r.damage[0]["cls"], 1)

    def test_class4_anchor_damage_without_registry_legacy(self):
        """边界如实钉住：锚身份缺失但 registry/acl **缺席** = 存量形态，四类
        只对在场文件判定——零损伤、照常打开（向后兼容硬要求不被补口波及）。"""
        self.init()
        meta = self._meta()
        del meta["root_id"]
        (self.rootp / ".eco" / "root.json").write_text(json.dumps(meta), encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        self.assertFalse(r.readonly)
        self.assertEqual(r.damage, [])

    def test_legacy_root_without_files_unaffected(self):
        """文件缺席 = 存量根：零损伤、零行为变化（向后兼容硬要求）。"""
        r = self.init()
        self.assertFalse(r.readonly)
        self.assertEqual(r.damage, [])
        r2 = rootmod.Root(self.rootp).open()
        self.assertFalse(r2.readonly)
        self.assertEqual(r2.damage, [])

    def test_refused_root_rejects_writes_like_cli(self):
        """拒启语义 = 既有只读阀：写命令 exit 3、载荷带 damage 明细、零写入。"""
        self.init()
        (self.rootp / ".eco" / "registry.json").write_text("{坏", encoding="utf-8")
        code, out = self.cli("deposit", "--text", "拒启根不收行")
        self.assertEqual(code, 3)
        self.assertTrue(out["readonly"])
        self.assertEqual(out["reason"], "registry-corrupt")
        self.assertEqual(out["damage"][0]["cls"], 1)

    def test_refused_root_wal_replay_and_executor_fail_closed(self):
        """拒启阀全覆盖（M5-G4 评审必改）：wal-replay 与 deposit 执行器在拒启
        根上一律 fail-closed——手植在途意图（trust 边界同 manifest 面）不得
        经补执行真写 pending（评审沙盒实证：曾 replayed=1、pending 落盘、
        exit 0，root.py「写命令 exit 3 绝不抛」与零写入主张被此面打破）。"""
        self.init()
        (self.rootp / ".eco" / "registry.json").write_text("{坏", encoding="utf-8")
        walp = self.rootp / ".eco" / "wal" / "log.jsonl"
        walp.parent.mkdir(parents=True, exist_ok=True)
        walp.write_text(json.dumps(
            {"t": "i", "id": "wal-bypass-1", "ts": paths.now(),
             "action": "deposit", "psha": "0" * 64,
             "payload": {"file": "memories/pending/cand-bypass.md",
                         "line": "- [semantic] bypass\n"}},
            ensure_ascii=False) + "\n", encoding="utf-8")
        pend = self.rootp / "memories" / "pending" / "cand-bypass.md"
        code, out = self.cli("wal-replay")
        self.assertEqual(code, 3, out)
        self.assertTrue(out["readonly"])
        self.assertEqual(out["reason"], "registry-corrupt")
        self.assertFalse(pend.exists(), "拒启根上补执行零写入")
        # 库内直调 wal.replay（绕过 CLI 入口阀的调用方）：执行器复验拒启，
        # fail 终结行落账（不静默、绝不写成）
        from memory_ecology import wal
        refused = rootmod.Root(self.rootp).open()
        self.assertTrue(refused.readonly)
        rep = wal.replay(self.rootp, {"deposit": _deposit_effect(refused)})
        self.assertEqual(rep["replayed"], 0)
        self.assertEqual(rep["failed"], 1)
        self.assertTrue(any("root-refused" in str(e.get("error", ""))
                            for e in rep["errors"]))
        self.assertFalse(pend.exists(), "执行器复验后同样零写入")

    def test_root_json_schema_non_int_refused(self):
        """root.json 自证的同款等值洞（M5-G4 评审必改同族扩展，如实登记）：
        schema true/1.0 判等放行曾绕过 schema 守卫——非整数形态一律只读降级。"""
        self.init()
        meta = self._meta()
        for bad in (True, 1.0):
            meta["schema_version"] = bad
            (self.rootp / ".eco" / "root.json").write_text(
                json.dumps(meta), encoding="utf-8")
            r = rootmod.Root(self.rootp).open()
            self.assertTrue(r.readonly)
            self.assertEqual(r.reason, "schema-mismatch:%s" % bad)

    def test_open_twice_damage_not_accumulated(self):
        """open 可重复（cmd_init/health 都会重开）：损伤记录每次重算不累加。"""
        self.init()
        (self.rootp / ".eco" / "acl.json").write_text("{坏", encoding="utf-8")
        r = rootmod.Root(self.rootp).open()
        r = rootmod.Root(self.rootp).open()
        self.assertEqual(len(r.damage), 1)


class TestRegistryAclWriters(Base):
    """写入口：先自证后注册 / 整份校验不写半对 / 改前备份（save_circles 同款纪律）。"""

    def test_write_registry_requires_owner_and_attestation(self):
        root = rootmod.Root(self.rootp)
        with self.assertRaises(ValueError):
            rootmod.write_registry(root, "alice")       # 未自证（meta 空）
        root = self.init()
        with self.assertRaises(ValueError):
            rootmod.write_registry(root, "")            # 匿名注册拒收
        with self.assertRaises(ValueError):
            rootmod.write_registry(root, "   ")
        self.assertFalse(rootmod.registry_path(root).exists(), "拒收即不落盘")

    def test_write_registry_happy_path(self):
        root = self.init()
        p = rootmod.write_registry(root, "alice")
        self.assertTrue(p.is_file())
        reg = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(reg["schema_version"], rootmod.REGISTRY_SCHEMA)
        self.assertEqual(reg["root_id"],
                         json.loads((self.rootp / ".eco" / "root.json")
                                    .read_text(encoding="utf-8"))["root_id"])
        self.assertEqual(reg["owner"], "alice")
        r2 = rootmod.Root(self.rootp).open()
        self.assertFalse(r2.readonly, "合法 registry 不拒启")
        self.assertEqual(r2.damage, [])

    def test_write_registry_rewrite_keeps_backup(self):
        root = self.init()
        rootmod.write_registry(root, "alice")
        rootmod.write_registry(root, "bob")
        baks = list(self.rootp.glob(".eco/registry.json.bak-*"))
        self.assertEqual(len(baks), 1, "改前备份恰好一份")
        self.assertEqual(json.loads(baks[0].read_text(encoding="utf-8"))["owner"], "alice")

    def test_write_acl_validates_whole(self):
        """任何非法规则整份拒绝、不落盘——不写「半对」的 ACL（拒启没有修复窗口）。"""
        root = self.init()
        good = {"subject": "alice", "actions": ["read"], "effect": "allow"}
        bad = {"subject": "bob", "actions": ["exec"], "effect": "allow"}
        with self.assertRaises(ValueError):
            rootmod.write_acl(root, [good, bad])
        self.assertFalse(rootmod.acl_path(root).exists(), "整份拒绝：合法半份也不许落")
        rootmod.write_acl(root, [good, dict(good, subject="bob")])
        self.assertTrue(rootmod.acl_path(root).is_file())
        r2 = rootmod.Root(self.rootp).open()
        self.assertFalse(r2.readonly)

    def test_write_acl_rewrite_keeps_backup(self):
        root = self.init()
        rule = {"subject": "alice", "actions": ["read"], "effect": "allow"}
        rootmod.write_acl(root, [rule])
        rootmod.write_acl(root, [rule, dict(rule, subject="bob")])
        baks = list(self.rootp.glob(".eco/acl.json.bak-*"))
        self.assertEqual(len(baks), 1)
        self.assertEqual(json.loads(baks[0].read_text(encoding="utf-8"))["rules"], [rule])


class TestAclEvaluation(Base):
    """acl_allows 评估语义单源钉死（操作面强制已接线——cli.main/serve 两入口
    消费同一语义，接线不许让语义漂）。"""

    RULE = {"subject": "alice", "actions": ["read", "write"], "effect": "allow"}

    def test_absent_acl_allows(self):
        """ACL 缺席 = 存量根全放行（向后兼容硬要求）。"""
        root = self.init()
        self.assertTrue(rootmod.acl_allows(root, "alice", "read"))
        self.assertTrue(rootmod.acl_allows(root, None, "admin"))

    def test_corrupt_or_malformed_acl_denies_everything(self):
        """损坏/畸形 ACL 一律拒——说不清的授权语义不许被当成「空 ACL=全放行」。"""
        root = self.init()
        for raw in ("{坏 json", "[[["):
            (self.rootp / ".eco" / "acl.json").write_text(raw, encoding="utf-8")
            self.assertFalse(rootmod.acl_allows(root, "alice", "read"))
        (self.rootp / ".eco" / "acl.json").write_text(
            '{"rules": [{"subject": "alice", "actions": ["exec"], "effect": "allow"}]}',
            encoding="utf-8")
        self.assertFalse(rootmod.acl_allows(root, "alice", "read"), "畸形规则全拒")

    def test_deny_overrides_allow(self):
        root = self.init()
        rootmod.write_acl(root, [self.RULE,
                                 {"subject": "alice", "actions": ["read"],
                                  "effect": "deny"}])
        self.assertFalse(rootmod.acl_allows(root, "alice", "read"), "deny 优先")
        self.assertTrue(rootmod.acl_allows(root, "alice", "write"), "deny 只压它声明的面")
        # 顺序无关：deny 在前同样终局
        rootmod.write_acl(root, [{"subject": "alice", "actions": ["read"],
                                  "effect": "deny"}, self.RULE])
        self.assertFalse(rootmod.acl_allows(root, "alice", "read"))

    def test_default_deny_without_matching_allow(self):
        root = self.init()
        rootmod.write_acl(root, [dict(self.RULE, subject="bob")])
        self.assertFalse(rootmod.acl_allows(root, "alice", "read"), "默认拒绝")
        self.assertTrue(rootmod.acl_allows(root, "bob", "read"))

    def test_anonymous_denied_when_acl_present(self):
        """ACL 在场即显式声明模式：subject=None（匿名/旧调用方）落默认拒绝，
        不吃 legacy 全放行——否则带 ACL 的根对匿名调用方等于没配。"""
        root = self.init()
        rootmod.write_acl(root, [self.RULE])
        self.assertFalse(rootmod.acl_allows(root, None, "read"))

    def test_unknown_action_denied(self):
        root = self.init()
        rootmod.write_acl(root, [self.RULE])
        self.assertFalse(rootmod.acl_allows(root, "alice", "exec"), "白名单外拒")
        self.assertFalse(rootmod.acl_allows(root, "alice", ""))


class TestCirclesFailClosed(Base):
    """circles 损坏 fail-closed（⑥）：损坏标记 + 写阀全拒 + 修复通道保持开放。"""

    GOOD_CFG = {"schema_version": 1, "global_budget_chars": 600,
                "circles": [{"id": "plan", "display_name": "plan",
                             "budget_chars": 600, "catalog_limit": 20}]}

    def _damage(self, raw: str) -> dict:
        self.rootp.mkdir(parents=True, exist_ok=True)   # 裸路径用例（load_circles 不需要 root.json）
        (self.rootp / "circles.json").write_text(raw, encoding="utf-8")
        return store.load_circles(self.rootp)

    def test_parse_corrupt_marks_damage_and_denies_writes(self):
        root = self.init()
        cfg = self._damage("{坏 json")
        self.assertIsInstance(cfg, dict)
        self.assertTrue(cfg.get("damaged"))
        self.assertEqual(cfg["error"], "corrupt")
        self.assertEqual(cfg["circles"], [])
        # 路由对损坏配置不崩、塌回 global（test_compat 逐字保留的既有口径）；
        # 泄漏面由写阀收口：damaged 配置一律按只读拒投
        self.assertEqual(store.route_circle(self.rootp, "D:/x"), "global")
        self.assertTrue(store.circle_readonly(self.rootp, "global"))
        self.assertTrue(store.circle_readonly(self.rootp, "plan"))
        p = store.WritePipeline(self.rootp)
        r = p.deposit("plan", "semantic", "损坏圈配置不收行")
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "circle-readonly:plan")
        p.close()

    def test_write_valve_matches_cli_payload(self):
        """管线阀↔cli 阀同一拒绝（damaged circles 场景 exit 3）。"""
        self.init()
        self._damage("{坏 json")
        code, out = self.cli("deposit", "--text", "损坏圈配置不收行")
        self.assertEqual(code, 3)
        self.assertTrue(out["readonly"])
        self.assertEqual(out["reason"], "circle-readonly:global")

    def test_top_level_not_object_marks_damage(self):
        """旧实现顶层非对象无声回落空圈且无标记——洞的第二半。"""
        cfg = self._damage("[]")
        self.assertTrue(cfg.get("damaged"))
        self.assertEqual(cfg["error"], "not-object")

    def test_all_bad_entries_marks_damage(self):
        """蓝图⑥点名的洞：`{"circles":[1,2,3]}` 全部丢弃 → 空圈不再伪装健康。"""
        cfg = self._damage(json.dumps({"circles": [1, 2, 3]}))
        self.assertTrue(cfg.get("damaged"))
        self.assertIn("非对象条目", cfg.get("warn", ""))
        self.assertEqual(cfg["circles"], [])
        self.assertTrue(store.circle_readonly(self.rootp, "global"))

    def test_mixed_entries_keep_good_and_mark_damage(self):
        """部分损坏：好条目照常读出，损伤照样标（不静默、也不整份丢弃好数据）。"""
        cfg = self._damage(json.dumps({"circles": [self.GOOD_CFG["circles"][0], 3]}))
        self.assertTrue(cfg.get("damaged"))
        self.assertEqual([c["id"] for c in cfg["circles"]], ["plan"])

    def test_circles_key_wrong_type_marks_damage(self):
        cfg = self._damage(json.dumps({"circles": 3}))
        self.assertTrue(cfg.get("damaged"))
        self.assertEqual(cfg["error"], "circles-not-array")

    def test_missing_file_is_legal_initial_state(self):
        """缺文件 = 合法初态（fresh 根零影响）：无 damage 标记、照常收行。"""
        root = self.init()
        cfg = store.load_circles(self.rootp)
        self.assertNotIn("damaged", cfg)
        self.assertNotIn("error", cfg)
        p = store.WritePipeline(self.rootp)
        r = p.deposit("global", "semantic", "初态根照常收行")
        self.assertTrue(r["ok"], r)
        p.close()

    def test_empty_declaration_not_damage(self):
        """显式空声明（circles: []）不是损坏：healthy 空配置不亮灯。"""
        cfg = self._damage(json.dumps(self.GOOD_CFG | {"circles": []}))
        self.assertNotIn("damaged", cfg)
        self.assertFalse(store.circle_readonly(self.rootp, "global"))

    def test_repair_channel_open_on_damaged(self):
        """修复通道不受写阀影响：damaged 配置下 circles-write 照常整份重写。"""
        self.init()
        self._damage("{坏 json")
        code, out = self.cli("circles-write", "--json", json.dumps(self.GOOD_CFG))
        self.assertEqual(code, 0, out)
        cfg = store.load_circles(self.rootp)
        self.assertNotIn("damaged", cfg)
        self.assertEqual([c["id"] for c in cfg["circles"]], ["plan"])
        self.assertFalse(store.circle_readonly(self.rootp, "global"), "修复后阀解除")

    def test_declared_readonly_still_enforced(self):
        """回归钉子：damage 规则不改变健康配置的只读圈语义。"""
        self.init()
        cfg = dict(self.GOOD_CFG, circles=[dict(self.GOOD_CFG["circles"][0],
                                                readonly=True)])
        (self.rootp / "circles.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertTrue(store.circle_readonly(self.rootp, "plan"))
        self.assertFalse(store.circle_readonly(self.rootp, "global"))
        # 损伤标记只属于损坏路径：健康文件不标
        self.assertNotIn("damaged", store.load_circles(self.rootp))


class TestDamageVisibility(Base):
    """damage 必须可见（H2 同则）：health 红灯（M5-G4-1 授权 dwfq-4bd60d02-1
    的条件式追加，健康根逐字节冻结）+ readonly 阀联动；circles 损坏经既有
    error/warn 透传出现在 `eco circles`。"""

    def test_refused_root_health_red_light_with_detail(self):
        """拒启根上 health 不得炸（快照照出）且亮红灯：status=warn、损伤明细
        （file:why）进 notes、结构化 damage 键在场——GUI 红灯读数。"""
        self.init()
        (self.rootp / ".eco" / "registry.json").write_text("{坏", encoding="utf-8")
        code, out = self.cli("health")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["status"], "warn")
        self.assertTrue(out["readonly"])
        self.assertEqual(out["damage"], [{"file": "registry.json", "cls": 1,
                                          "why": "registry-corrupt"}])
        self.assertTrue(any("registry.json:registry-corrupt" in n for n in out["notes"]))

    def test_readonly_valve_and_health_red_light_linked(self):
        """联动：同一拒启根，写阀拒绝（exit 3+damage 载荷）与 health 红灯
        同源同现——damage 单源 root.damage，两出口各取所需。"""
        self.init()
        (self.rootp / ".eco" / "acl.json").write_text("{坏", encoding="utf-8")
        code, out = self.cli("deposit", "--text", "x")
        self.assertEqual(code, 3)
        self.assertEqual(out["reason"], "acl-corrupt")
        self.assertEqual(out["damage"][0]["file"], "acl.json")
        code, out = self.cli("health")
        self.assertEqual(out["status"], "warn")
        self.assertTrue(any("acl.json:acl-corrupt" in n for n in out["notes"]))

    def test_circles_damage_health_red_light(self):
        """⑥ circles 损坏 → health 红灯：damaged 标记进 damage 键（cls=0 标记
        非启动校验四类、是 load_circles 损伤旗）+ notes 带原因。"""
        self.init()
        (self.rootp / "circles.json").write_text("{坏 json", encoding="utf-8")
        code, out = self.cli("health")
        self.assertEqual(out["status"], "warn", out)
        self.assertEqual(out["damage"], [{"file": "circles.json", "cls": 0,
                                          "why": "corrupt"}])
        self.assertTrue(any("circles.json:corrupt" in n for n in out["notes"]))
        # 与写阀联动：同一损坏根 deposit 被拒（fail-closed 出口）
        code, out = self.cli("deposit", "--text", "x")
        self.assertEqual(code, 3)
        self.assertEqual(out["reason"], "circle-readonly:global")

    def test_circles_damage_surfaces_in_eco_circles(self):
        self.init()
        (self.rootp / "circles.json").write_text("{坏 json", encoding="utf-8")
        code, out = self.cli("circles")
        self.assertEqual(code, 0)
        self.assertEqual(out.get("error"), "corrupt")
        (self.rootp / "circles.json").write_text(
            json.dumps({"circles": [1, 2, 3]}), encoding="utf-8")
        code, out = self.cli("circles")
        self.assertIn("非对象条目", out.get("warn", ""))

    def test_healthy_roots_keep_payloads_clean(self):
        """健康根零新键：readonly_payload 无 damage、load_circles 无 damaged、
        health 无 damage 键/无根配置损伤 note、circles 命令无 error/warn——
        存量输出逐字节不动（字节级等价由 tests/test_sa_contract.py 的 health
        golden 重放钉死，本批实跑全绿）。"""
        self.init()
        r = rootmod.Root(self.rootp).open()
        self.assertNotIn("damage", r.readonly_payload())
        self.assertNotIn("damaged", store.load_circles(self.rootp))
        code, out = self.cli("health")
        self.assertEqual(code, 0)
        # 初生根的 warn 来自「四门空转」（先旧行为，与本批无关）；本批条件块
        # 的冻结不变式：无 damage 键、无根配置损伤 note——增量零输出
        self.assertNotIn("damage", out)
        self.assertFalse(any("根配置损伤" in n for n in out["notes"]))
        code, out = self.cli("circles")
        self.assertNotIn("error", out)
        self.assertNotIn("warn", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
