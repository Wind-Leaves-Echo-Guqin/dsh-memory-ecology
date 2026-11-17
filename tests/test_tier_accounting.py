#!/usr/bin/env python3
"""tier-accounting 曲线复验 + 睡眠派生发布门测试（M3-G1-3）——蓝图 §4㉚
机制行「abstract/overview=睡眠引擎派生（hash 稳定才发布）；两通道组装」+
上限表 ㉚（判据 `evals/tier-accounting`+前缀测试：曲线入库；prefix 逐字节
相等）的单元级可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md）。上一轮
评审验收口径：内容变更前 hash 不变 → 不发布 + tier-accounting 曲线复验
——派生源挂上限表 ㉚ 四档披露。

验收口径 ↔ 分组对应（逐条落地，不冒充冻结题集评测）：
  G1 发布门（内容寻址）  首发后复跑：hash 不变 → 不发布（文件逐字节不动）；
              内容变更 → hash 变 → 重发布且新旧 hash 可辨；发布物坏损
              → 视同未发布，重发自愈且字节与原发布逐字节相等
  G2 hash 稳定门        派生不稳（双推导核对可注入模拟）→ fail-closed
              整条不出盘 + 已发布物一个字节不动
  G3 派生源同口         发布物 text/hash 与 inject 当席派生逐字节同值
              （曲线换源不漂的根基）；id/name 双身份可达
  G4 曲线复验（㉚）     从发布物取数的 faithfulness 曲线沿档位单调不减、
              abstract ≥0.95、overview/full=1.0；tokens 同一把 //2 尺、
              与 inject 当席派生的四档账逐档相等
  G5 边界               readonly 根零写面；宇宙过滤（dormant/superseded/
              archived 不进）；孤儿发布物只报告不删除；空根零写面

**不冒充评测**：G4 用合成语料钉机制口径（同 tests/test_inject_tiers.py G4
的纪律）；冻结题集的 tier-accounting 曲线入库属 evals/tier-accounting 工作项
（registry ㉚）。

运行：
    python tests/test_tier_accounting.py    # 全部（core 档实跑，无 extra 依赖）
    python tests/test_tier_accounting.py -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import distill_md, inject, paths, store          # noqa: E402
from memory_ecology import root as rootmod                           # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-distill-"))
        self.root = rootmod.Root(self.tmp / "root").open(create=True)
        self.root.detail.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_entry(self, eid, body, scope="work", created="2026-11-16T10:00:00",
                    kind="semantic", status=None, fate=None):
        """写一条 detail 真相文件（frontmatter 键与 store/retrieve 同源）。"""
        fm = {"id": eid, "type": kind, "scope": scope, "created": created}
        if status:
            fm["status"] = status
        if fate:
            fm["fate"] = fate
        (self.root.detail / (eid + ".md")).write_text(
            store.dump_frontmatter(fm, body), encoding="utf-8")

    def run_distill(self):
        return distill_md.run(self.root)

    def pub_file(self, name) -> Path:
        return distill_md.tiers_dir(self.root) / (name + ".json")

    def pub_bytes(self, name) -> bytes:
        return self.pub_file(name).read_bytes()


def bodies_of(n_chars: int, mark: str) -> str:
    """n_chars 字的多句正文（tests/test_inject_tiers.py 同款合成语料——
    每句带 mark，供内容变更测试点名）。"""
    out = []
    while sum(len(s) for s in out) < n_chars:
        out.append("%s第%d句：记忆内容样例，用于睡眠派生与披露分账的合成语料填充。"
                   % (mark, len(out) + 1))
    return "".join(out)


# ── G1 发布门：内容寻址，hash 不变不发布 ─────────────────────────────

class TestPublishGate(Base):
    """㉚ 机制行「hash 稳定才发布」的发布门半边 + 评审验收口径「内容变更前
    hash 不变 → 不发布」。"""

    def seed(self):
        self.write_entry("m-a", bodies_of(300, "甲"), created="2026-11-16T09:00:00")
        self.write_entry("m-b", bodies_of(200, "乙"), created="2026-11-16T10:00:00")

    def test_first_run_publishes_second_run_publishes_nothing(self):
        """首发后复跑（内容零变更）：published 空、unchanged 全覆盖、文件
        逐字节不动——「不发布」是可断言的文件系统事实，不是日志措辞。"""
        self.seed()
        r1 = self.run_distill()
        self.assertEqual(sorted(r1["published"]), ["m-a", "m-b"])
        self.assertTrue(r1["ok"])
        snap = {n: self.pub_bytes(n) for n in ("m-a", "m-b")}
        r2 = self.run_distill()
        self.assertEqual(r2["published"], [], "hash 不变却重发布")
        self.assertEqual(r2["unchanged"], 2)
        for n, data in snap.items():
            self.assertEqual(self.pub_bytes(n), data, "%s 的发布物字节漂了" % n)
        # 发布物内容寻址（无时间戳）：披露身份与派生档都在，独缺易变态
        doc = json.loads(snap["m-a"].decode("utf-8"))
        self.assertEqual(doc["id"], "m-a")
        self.assertEqual(sorted(doc["tiers"]), sorted(distill_md.TIERS))
        self.assertNotIn("published_at", doc)

    def test_content_change_republishes_with_new_hash(self):
        """正文变更 → 派生 hash 变 → 该条重发布（未变条目照旧不发布）；
        新发布物可见新内容、hash 与旧发布物可辨。"""
        self.seed()
        self.run_distill()
        old = json.loads(self.pub_bytes("m-a").decode("utf-8"))
        self.write_entry("m-a", bodies_of(300, "甲改"),
                         created="2026-11-16T09:00:00")
        r2 = self.run_distill()
        self.assertEqual(r2["published"], ["m-a"])
        self.assertEqual(r2["unchanged"], 1)
        new = json.loads(self.pub_bytes("m-a").decode("utf-8"))
        for t in distill_md.TIERS:
            self.assertNotEqual(new["tiers"][t]["hash"], old["tiers"][t]["hash"],
                                "%s 档内容变了 hash 没变" % t)
        self.assertIn("甲改", new["tiers"]["abstract"]["text"])

    def test_corrupt_published_self_heals_byte_identical(self):
        """发布物坏损（截断/坏 JSON）→ 视同未发布 → 重发自愈，且字节与
        原发布逐字节相等（发布是内容寻址的，自愈不引入第二形态）。"""
        self.seed()
        self.run_distill()
        pristine = {n: self.pub_bytes(n) for n in ("m-a", "m-b")}
        self.pub_file("m-a").write_text("{oops", encoding="utf-8")
        r = self.run_distill()
        self.assertIn("m-a", r["published"])
        self.assertEqual(self.pub_bytes("m-a"), pristine["m-a"], "自愈字节漂移")
        # 结构坏损（合法 JSON 但不是发布物形状）同口径
        self.pub_file("m-b").write_text('{"nope": 1}', encoding="utf-8")
        r2 = self.run_distill()
        self.assertIn("m-b", r2["published"])
        self.assertEqual(self.pub_bytes("m-b"), pristine["m-b"])


# ── G2 hash 稳定门：不稳 fail-closed ─────────────────────────────────

class TestStabilityGate(Base):
    def test_unstable_derivation_fail_closed(self):
        """派生不稳（注入模拟：双推导两次结果不同）→ 整条不发布 + unstable
        旗；已发布物一个字节不动，未发布条目不出盘。fail-closed 的"红"可
        观测（当前派生确定性纯函数，此门由构造恒过——机制在场防派生面换血）。"""
        self.write_entry("m-a", bodies_of(200, "甲"))
        r1 = self.run_distill()
        self.assertEqual(r1["published"], ["m-a"])
        snap = self.pub_bytes("m-a")
        real = inject.tier_payload
        calls = {"n": 0}

        def flaky(ident, tier, body, full_cap=0):
            calls["n"] += 1
            p = real(ident, tier, body, full_cap)
            if calls["n"] % 2 == 0:      # 第二次派生被扰动 → 双推导失配
                return {**p, "text": p["text"] + "！", "hash": "deadbeef"}
            return p

        inject.tier_payload = flaky
        try:
            r2 = self.run_distill()
        finally:
            inject.tier_payload = real
        self.assertEqual(r2["unstable"], ["m-a"])
        self.assertEqual(r2["published"], [], "不稳的派生溜进了发布面")
        self.assertEqual(r2["tiers"]["abstract"]["items"], 0, "不稳条目入曲线")
        self.assertEqual(self.pub_bytes("m-a"), snap, "已发布物被动了")
        # 新条目在不稳档下不出盘
        self.write_entry("m-new", bodies_of(150, "新"))
        inject.tier_payload = flaky
        try:
            r3 = self.run_distill()
        finally:
            inject.tier_payload = real
        self.assertIn("m-new", r3["unstable"])
        self.assertFalse(self.pub_file("m-new").exists(), "不稳条目出了盘")


# ── G3 派生源同口：发布物 = inject 当席派生（曲线换源不漂的根基）─────

class TestSourceParity(Base):
    def test_published_matches_inject_derivation(self):
        """发布物 text/hash 与 inject.tier_payload 当席派生逐字节同值——
        后继接线把组装取数源换成发布物时，披露载荷与 tier-accounting 曲线
        一个字节都不漂（本条就是那个承诺的机制钉子）。"""
        self.write_entry("s1", bodies_of(300, "长"))    # 装不下就截（…尾巴）
        self.write_entry("s2", bodies_of(60, "短"))     # 帽内完整
        self.run_distill()
        items = {it["fm"].get("id") or it["name"]: it for it in self.root.items()}
        for ident, it in items.items():
            for t in distill_md.TIERS:
                pub = distill_md.load(self.root, ident)[t]
                live = inject.tier_payload(ident, t, it["body"])
                self.assertEqual(pub["text"], live["text"],
                                 "%s %s 档发布物与当席派生不同文" % (ident, t))
                self.assertEqual(pub["hash"], live["hash"],
                                 "%s %s 档发布物与当席派生不同 hash" % (ident, t))
                self.assertEqual(pub["tokens"], live["tokens"])

    def test_load_dual_identity_and_fail_open(self):
        """load()：fm.id 与条目名双身份可达（发布文件按条目名寻址，披露身份
        携带 fm.id——与 inject._universe 的取身份口径一致）；条目不在/未发布
        → None（fail-open，调用方退回当席派生，绝不拿半截结构）。"""
        fm = {"id": "m-fm-id", "type": "semantic", "scope": "work",
              "created": "2026-11-16T10:00:00"}
        (self.root.detail / "m-file.md").write_text(
            store.dump_frontmatter(fm, bodies_of(200, "双")), encoding="utf-8")
        self.assertIsNone(distill_md.load(self.root, "m-fm-id"), "未发布却给了载荷")
        self.run_distill()
        by_id = distill_md.load(self.root, "m-fm-id")
        by_name = distill_md.load(self.root, "m-file")
        self.assertIsNotNone(by_id)
        self.assertEqual(by_id, by_name, "双身份取到的发布物不一致")
        self.assertEqual(by_id["abstract"]["id"], "m-fm-id")
        self.assertIsNone(distill_md.load(self.root, "no-such"))
        self.assertIsNone(distill_md.load(self.root, "../../secret"))


# ── G4 tier-accounting 曲线复验（挂上限表 ㉚ 派生源）─────────────────

class TestTierAccountingCurve(Base):
    # 4 字符事实串（norm_key 口径下唯一、互不为子串）——tests/test_inject_tiers.py
    # G4 同款合成语料，曲线阶梯由构造给出（s1/s2 装进 abstract，s3 只有 overview 装得下）
    FACTS = ["F%02dx" % i for i in range(1, 20)] + ["F20z"]

    def corpus(self):
        s1 = "。".join(self.FACTS[:10]) + "。"
        s2 = "。".join(self.FACTS[10:19]) + "。"
        s3 = "补" * 20 + "F20z。"
        return s1 + s2 + s3

    def curve_from_published(self, ident, body):
        """从发布物取数的四档保真曲线（catalog/full 无派生面，走当席算子
        ——与接线后的组装取数形态一致：中间两档读发布物，首尾两档本来就不派生）。"""
        pub = distill_md.load(self.root, ident)
        return {t: inject.faithfulness(self.FACTS, pub[t]["text"]
                                       if t in pub else inject.derive_tier(body, t))
                for t in inject.TIERS}

    def test_curve_from_published_state_monotone(self):
        """曲线复验：从睡眠派生的发布物取数，曲线与 test_inject_tiers G4 的
        当席派生曲线同判据——单调不减、abstract ≥0.95、overview/full=1.0。
        换源曲线漂了就是派生源挂错了账。"""
        self.write_entry("e1", self.corpus(), created="2026-11-16T10:00:00")
        r = self.run_distill()
        self.assertEqual(r["published"], ["e1"])
        it = self.root.items()[0]
        curve = self.curve_from_published("e1", it["body"])
        seq = [curve[t] for t in inject.TIERS]
        self.assertEqual(seq, sorted(seq), "发布物曲线不单调：%r" % curve)
        self.assertLess(curve["catalog"], 0.95, "构造失效：catalog 档应披露不全")
        self.assertGreaterEqual(curve["abstract"], 0.95, "abstract 档保真下限 0.95")
        self.assertEqual(curve["overview"], 1.0)
        self.assertEqual(curve["full"], 1.0)

    def test_tier_tokens_same_ruler_as_inject(self):
        """tokens 同一把 //2 尺（inject.TOKEN_CHARS）：run 报告的逐档 tokens
        == 逐条 inject.tier_payload tokens 之和（当席派生四档账能逐档对上）；
        复跑（不发布）后曲线取数不变——分账只看派生状态，不看发布动作。"""
        self.write_entry("m-a", bodies_of(300, "甲"), created="2026-11-16T09:00:00")
        self.write_entry("m-b", bodies_of(150, "乙"), created="2026-11-16T10:00:00")
        r1 = self.run_distill()
        items = self.root.items()
        for t in distill_md.TIERS:
            want = sum(inject.tier_payload(it["fm"]["id"], t, it["body"])["tokens"]
                       for it in items)
            acc = r1["tiers"][t]
            self.assertEqual(acc["tokens"], want, "%s 档 tokens 与当席派生对不上" % t)
            # 尺在单条 payload 上（tokens = chars // 2，逐条取整后求和）——
            # 聚合的 chars//2 因取整余数可差 1，不与单条尺同断言（inject
            # _account 同口径：逐段 //2 后合计）
            self.assertEqual(acc["items"], len(items))
            self.assertGreater(acc["tokens"], 0)
        r2 = self.run_distill()
        self.assertEqual(r2["tiers"], r1["tiers"], "复跑后分账漂了")


# ── G5 边界 ──────────────────────────────────────────────────────────

class TestBoundaries(Base):
    def test_readonly_root_zero_writes(self):
        """readonly 根：ok=False + readonly 旗，零写面（.eco/tiers/ 不出现）。"""
        ro = rootmod.Root(self.tmp / "ro").open()   # 未初始化 → 只读降级
        self.assertTrue(ro.readonly)
        r = distill_md.run(ro)
        self.assertFalse(r["ok"])
        self.assertTrue(r["readonly"])
        self.assertEqual(r["published"], [])
        self.assertFalse(distill_md.tiers_dir(ro).exists(), "只读根出了盘")

    def test_universe_filter_excludes_non_active(self):
        """宇宙过滤与 inject._universe 同款：dormant / fate=superseded /
        fate=archived 不进派生面（scanned 只数 active 未被取代条目）。"""
        self.write_entry("m-live", bodies_of(120, "活"))
        self.write_entry("m-dorm", bodies_of(120, "眠"), status="dormant")
        self.write_entry("m-sup", bodies_of(120, "废"), fate="superseded")
        self.write_entry("m-arc", bodies_of(120, "档"), fate="archived")
        r = self.run_distill()
        self.assertEqual(r["scanned"], 1)
        self.assertEqual(r["published"], ["m-live"])

    def test_orphan_reported_never_deleted(self):
        """孤儿发布物（无名无主的 .json）：进 stale 名单，文件原样在（物理
        删除是红线，处置留后继项裁决——不静默清场）。"""
        self.write_entry("m-a", bodies_of(120, "甲"))
        self.run_distill()
        ghost = distill_md.tiers_dir(self.root) / "ghost.json"
        ghost.write_text('{"schema": 1}', encoding="utf-8")
        r = self.run_distill()
        self.assertIn("ghost.json", r["stale"])
        self.assertNotIn("m-a.json", r["stale"], "在场条目被误报孤儿")
        self.assertTrue(ghost.exists(), "孤儿发布物被删了")
        self.assertEqual(r["published"], [])

    def test_orphan_after_supersede(self):
        """真孤儿路径：先发布、后被取代 → 下轮该条目出宇宙，发布物进 stale
        且不删除（取代不等于销毁——归档语义的可见性由 stale 披露）。"""
        self.write_entry("m-old", bodies_of(120, "旧"))
        self.run_distill()
        self.assertTrue(self.pub_file("m-old").exists())
        self.write_entry("m-old", bodies_of(120, "旧"), fate="superseded")
        r = self.run_distill()
        self.assertEqual(r["scanned"], 0)
        self.assertIn("m-old.json", r["stale"])
        self.assertTrue(self.pub_file("m-old").exists())

    def test_empty_root_no_writes(self):
        """空根：零扫描零发布，.eco/tiers/ 目录都不建（零写面常态，不留空壳）。"""
        r = self.run_distill()
        self.assertEqual(r["scanned"], 0)
        self.assertEqual(r["published"], [])
        self.assertEqual(r["tiers"], {"abstract": {"items": 0, "chars": 0,
                                                   "tokens": 0},
                                      "overview": {"items": 0, "chars": 0,
                                                   "tokens": 0}})
        self.assertFalse(distill_md.tiers_dir(self.root).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
