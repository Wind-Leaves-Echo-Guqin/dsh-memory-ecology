#!/usr/bin/env python3
"""注入两通道/预算路由器/四档披露测试（M1-G3-2）——蓝图 V4「注入两通道」、
§4㉚「渐进式披露 / token 分层加载」、北极星表 ㉔「总注入账」验收判据的单元级
可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md）。

验收口径 ↔ 分组对应（逐条落地，不冒充冻结题集评测）：
  G1 前缀字节稳定（V4）  两跑逐字节相等 + hash 封存核对：内容中途变 / 新条目
              出现 → 该段降尾段并显式标注、**前缀整段 wire 文本逐字节不动**
              （含目录块头——库规模不进头，头漂了字节稳定性就是假的）
  G2 预算路由器        预算内升档（优先级高先升；各条差价不均时档位可沿优先
              序递增——反例钉死，不冒充单调承诺）/ 预算不足显式标注
              （标注行计入注入账）/ 路由器关闭档（≤0 显式传参）
  G3 四档披露出数      一次组装里 catalog/abstract/overview/full 四档 tokens
              同时出数（㉚ tier-accounting）；catalog 行口径与目录逐字一致
  G4 faithfulness 曲线 合成语料上曲线沿档位单调不减、abstract 档 ≥0.95 下限
              钉死、overview/full =1.0（㉔「faithfulness ≥95% 守卫按需层」）
  G5 总注入账分列（㉔） resident(常驻)+on_demand(按需)=total、tier+overhead
              对总账、常驻面 ≤200 内部目标 + `eco inject` CLI 接线与落账

**不冒充评测**：G4 用合成语料钉机制下限；冻结题集的 faithfulness 曲线与
tier-accounting 表属 evals/token-accounting 工作项（蓝图 ㉔ 行的 A 级判据）。

运行：
    python tests/test_inject_tiers.py       # 全部（core 档实跑，无 extra 依赖）
    python tests/test_inject_tiers.py -v
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import inject, paths, retrieve, store              # noqa: E402
from memory_ecology import root as rootmod                             # noqa: E402
from memory_ecology.cli import main as cli_main                        # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-inject-"))
        self.root = rootmod.Root(self.tmp / "root").open(create=True)
        self.root.detail.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_entry(self, eid, body, scope="work", created="2026-11-13T10:00:00",
                    kind="semantic", status=None, fate=None):
        """写一条 detail 真相文件（frontmatter 键与 retrieve/store 同源）。"""
        fm = {"id": eid, "type": kind, "scope": scope, "created": created}
        if status:
            fm["status"] = status
        if fate:
            fm["fate"] = fate
        (self.root.detail / (eid + ".md")).write_text(
            store.dump_frontmatter(fm, body), encoding="utf-8")

    def assemble(self, **kw):
        kw.setdefault("log_event", False)   # 机制测试默认零写面，落账在 G5 专测
        return inject.assemble(self.root, **kw)

    def costs(self) -> dict:
        """{id: {tier: tokens}}——预算阶梯测试的原材料（与路由同一把尺）。"""
        items = {it["fm"].get("id") or it["name"]: it for it in self.root.items()}
        return {eid: {t: inject.tier_payload(eid, t, it["body"])["tokens"]
                      for t in inject.TIERS}
                for eid, it in items.items()}

    def cat_only_budget(self) -> int:
        """恰好只够全员 catalog 行的预算（升档差价一分不剩）——让目录行留在
        前缀里做 V4 封存核对的原材料。"""
        return sum(c["catalog"] for c in self.costs().values())


def bodies_of(n_chars: int, mark: str) -> str:
    """n_chars 字的多句正文（每句 ~50 字 + 终止符，句子边界让 _pack 的装帽
    行为确定）。mark 进每一句，供查询排序测试点名。"""
    out = []
    while sum(len(s) for s in out) < n_chars:
        out.append("%s第%d句：记忆内容样例，用于四档披露与预算路由的合成语料填充。"
                   % (mark, len(out) + 1))
    return "".join(out)


# ── G1 两通道与前缀字节稳定（V4）─────────────────────────────────────

class TestPrefixStability(Base):
    """V4：前缀 hash 不稳即红——稳的内容才进前缀，变的一律降 append-only 尾段。"""

    def seed(self):
        self.write_entry("m-a", bodies_of(200, "甲"), created="2026-11-13T09:00:00")
        self.write_entry("m-b", bodies_of(200, "乙"), created="2026-11-13T10:00:00")

    def test_two_runs_prefix_byte_identical(self):
        """同状态两次组装：前缀逐字节相等 + 封存账一致（前缀缓存的根基）。"""
        self.seed()
        budget = self.cat_only_budget()
        a1 = self.assemble(budget_tokens=budget)
        a2 = self.assemble(budget_tokens=budget)
        self.assertEqual(a1["prefix"]["text"].encode("utf-8"),
                         a2["prefix"]["text"].encode("utf-8"), "前缀字节漂移")
        self.assertEqual(a1["prefix"]["hash"], a2["prefix"]["hash"])
        self.assertEqual(inject.seal(a1), inject.seal(a2))
        # charter 在前缀里（两通道的常驻层定义）
        self.assertIn("· ", a1["prefix"]["text"])
        self.assertTrue(any(s["key"] == "charter"
                            for s in a1["prefix"]["segments"]))

    def test_content_drift_demoted_to_tail(self):
        """hash 不稳即红：条目正文在前缀封存后变了 → 该行出前缀（未变的段与
        charter 保持封存时的字节）、降尾段并显式标注。"""
        self.seed()
        budget = self.cat_only_budget()
        a1 = self.assemble(budget_tokens=budget)
        self.assertTrue(any(s["key"] == "cat:m-a"      # 前置：目录行确实在前缀里
                            for s in a1["prefix"]["segments"]), "构造失效")
        manifest = inject.seal(a1)
        old_segs = {s["key"]: s["text"] for s in a1["prefix"]["segments"]}
        # 同一条目 m-a 正文中途被改（门①整合、人工修订都会走这条形态）
        self.write_entry("m-a", bodies_of(200, "甲改"), created="2026-11-13T09:00:00")
        a2 = self.assemble(budget_tokens=budget, prefix_manifest=manifest)
        self.assertIn("cat:m-a", a2["prefix"]["unstable"])
        # 变了的行不许带着新内容溜进前缀
        self.assertNotIn("cat:m-a", inject.seal(a2))
        self.assertNotIn("甲改", a2["prefix"]["text"])
        # 未变的前缀段逐字节保持封存时的原文（charter + m-b 行）
        new_segs = {s["key"]: s["text"] for s in a2["prefix"]["segments"]}
        for key, text in old_segs.items():
            if key == "cat:m-a":
                self.assertNotIn(key, new_segs)
            else:
                self.assertEqual(new_segs.get(key), text,
                                 "未变段 %s 的字节漂了" % key)
        # 降段进尾段 + 显式标注（V4 的"红"在这里是可观测的）
        self.assertIn("前缀隔离", a2["tail"]["text"])
        moved = [s for s in a2["tail"]["segments"] if s.get("why") == "unstable"]
        self.assertTrue(moved, "降段不在尾段")
        self.assertIn("甲改", moved[0]["text"])

    def test_library_growth_keeps_prefix_bytes(self):
        """封存后**新落库条目**不得让前缀漂一个字节——含目录块头。

        这条钉的是 V4 的硬承诺（append-only）：未封存的新段降尾段，前缀整段
        wire 文本（charter + 目录块含头）与封存时逐字节相等。头的条数只数
        封存段（inject.py「目录块头不含库规模」口径），库规模混进头里这条必红。"""
        self.seed()
        a1 = self.assemble(budget_tokens=self.cat_only_budget())
        manifest = inject.seal(a1)
        sealed_text = a1["prefix"]["text"]
        self.write_entry("m-new", bodies_of(120, "新"), created="2026-11-13T11:00:00")
        a2 = self.assemble(budget_tokens=self.cat_only_budget(),
                           prefix_manifest=manifest)
        self.assertIn("cat:m-new", a2["prefix"]["unstable"])
        self.assertNotIn("cat:m-new", inject.seal(a2))
        # 硬判据：前缀整段逐字节不动（编码比较，不做任何归一）
        self.assertEqual(a2["prefix"]["text"].encode("utf-8"),
                         sealed_text.encode("utf-8"),
                         "新条目让封存前缀漂了字节")
        # 新内容只在尾段，且显式标注为什么降段
        self.assertIn("m-new", a2["tail"]["text"])
        self.assertIn("前缀隔离", a2["tail"]["text"])

    def test_budget_change_leaving_prefix_is_flagged(self):
        """预算变更维度（评审 V4 观测洞）：上次封存于前缀的段本次因升档离开
        前缀——既非 hash 不一致也非未封存，必须出旗 + 尾段标注（否则宿主以
        seal→manifest 维护前缀缓存时，改预算 = 缓存全 miss 且不可观测）。"""
        self.seed()
        budget = self.cat_only_budget()
        a1 = self.assemble(budget_tokens=budget)
        manifest = inject.seal(a1)
        self.assertTrue(any(s["key"] == "cat:m-a"       # 前置：确实在前缀里
                            for s in a1["prefix"]["segments"]), "构造失效")
        a2 = self.assemble(budget_tokens=0, prefix_manifest=manifest)  # 关路由器=全升满
        self.assertEqual(a2["prefix"]["unstable"], [])  # 内容未变，非前缀隔离
        self.assertNotIn("cat:m-a", inject.seal(a2))    # 但确实离开了前缀
        self.assertEqual(sorted(a2["accounting"]["prefix_left"]),
                         ["cat:m-a", "cat:m-b"], "预算变更必须出旗")
        self.assertIn("预算变更", a2["tail"]["text"])

    def test_content_changed_and_promoted_is_flagged(self):
        """复合场景（评审补）：内容被改 + 升档离开前缀——unstable 只扫 catalog
        档、left_prefix 要求 hash 相等，两头都漏则旧封存键零旗标失配。修法：
        升档段上比对封存 hash 记入 unstable；变动内容已在尾段 disc 段（新内容
        +新 hash），moved 段不重复物化。未变的同批升档段照旧走 prefix_left。"""
        self.seed()
        budget = self.cat_only_budget()
        a1 = self.assemble(budget_tokens=budget)
        manifest = inject.seal(a1)
        self.assertTrue({"cat:m-a", "cat:m-b"} <= set(manifest), "构造失效")
        self.write_entry("m-a", bodies_of(200, "甲改"),
                         created="2026-11-13T09:00:00")   # 内容被改
        a2 = self.assemble(budget_tokens=0, prefix_manifest=manifest)  # 且全升档
        self.assertIn("cat:m-a", a2["prefix"]["unstable"], "复合场景必须出旗")
        self.assertEqual(sorted(a2["accounting"].get("prefix_left", [])),
                         ["cat:m-b"])                     # 未变段走预算变更旗
        self.assertNotIn("cat:m-a", inject.seal(a2))     # 旧封存键已失效可观测
        # 新内容只在尾段 disc 段；moved 段不重复物化（同一内容不两段入账）
        self.assertIn("甲改", a2["tail"]["text"])
        disc_ids = [s["id"] for s in a2["tail"]["segments"]
                    if s.get("why") == "promotion"]
        moved_keys = [s["key"] for s in a2["tail"]["segments"]
                      if s.get("why") == "unstable"]
        self.assertIn("m-a", disc_ids)
        self.assertNotIn("moved:cat:m-a", moved_keys)

    def test_derivation_hash_stable(self):
        """abstract/overview 派生确定性：同正文 hash 恒等（hash 稳定才发布）。"""
        body = bodies_of(300, "稳")
        for tier in ("abstract", "overview"):
            p1 = inject.tier_payload("m-x", tier, body)
            p2 = inject.tier_payload("m-x", tier, body)
            self.assertEqual(p1["hash"], p2["hash"], "%s 派生 hash 不稳" % tier)
        p3 = inject.tier_payload("m-x", "abstract", body + "新增一句。")
        self.assertNotEqual(p1["hash"], p3["hash"])

    def test_empty_body_never_explodes(self):
        """空正文派生不炸（回归钉子：_pack 对空句表曾 IndexError——派生档返回
        空文本 tokens=0，披露载荷允许为空；evals 直接调本算子，正文形态不受
        store 装载滤空的保护）。"""
        self.assertEqual(inject.sentences(""), [])
        for tier in ("catalog", "abstract", "overview", "full"):
            p = inject.tier_payload("m-empty", tier, "")
            self.assertEqual(p["text"], "")
            self.assertEqual(p["tokens"], 0)
        self.assertEqual(inject.faithfulness(["事实"], ""), 0.0)
        self.assertEqual(inject.faithfulness([], ""), 1.0)


# ── G2 预算路由器 ────────────────────────────────────────────────────

class TestBudgetRouter(Base):
    def seed4(self):
        """优先序（目录序 = 新近在前）：e1 > e2 > e3 > e4，体量递减。"""
        self.write_entry("e1", bodies_of(600, "一"), created="2026-11-13T13:00:00")
        self.write_entry("e2", bodies_of(450, "二"), created="2026-11-13T12:00:00")
        self.write_entry("e3", bodies_of(150, "三"), created="2026-11-13T11:00:00")
        self.write_entry("e4", bodies_of(100, "四"), created="2026-11-13T10:00:00")

    def test_promotion_monotone_and_exact_ladder(self):
        """预算 = [full, overview, abstract, catalog] 阶梯总价：顺序贪心应恰好
        停在这个阶梯（同构差价语料下档位沿优先序单调不增；tier+overhead 对
        总账）。单调性不是普适承诺——差价不均的递增反例见下一条。"""
        self.seed4()
        c = self.costs()
        ladder = {"e1": "full", "e2": "overview", "e3": "abstract", "e4": "catalog"}
        budget = sum(c[e][t] for e, t in ladder.items())
        out = self.assemble(budget_tokens=budget)
        got = {seg["id"]: seg["tier"] for seg in out["tail"]["segments"]
               if seg.get("why") == "promotion"}
        for eid, tier in ladder.items():
            if tier == "catalog":
                self.assertNotIn(eid, got)
            else:
                self.assertEqual(got.get(eid), tier, "%s 应在 %s 档" % (eid, tier))
        idx = [inject.TIERS.index(t) for t in ladder.values()]
        self.assertEqual(idx, sorted(idx, reverse=True), "档位不沿优先序单调")
        # 预算按披露内容 token 计（overhead——骨架/charter/装饰——单列不参与路由）
        self.assertLessEqual(out["accounting"]["tier_tokens"], budget)
        self.assertFalse(out["accounting"]["over_budget"])

    def test_greedy_ladder_can_invert(self):
        """顺序贪心的已知边界（评审反例，budget=11）：各条逐档差价不均时，
        结果档位沿优先序**递增**（贵的前条升不动、便宜的后条升满）——
        route() 的 docstring 明文不做单调承诺，反例钉死在这里防写回。"""
        cands = [{"id": "hi", "tiers": {t: {"tokens": v} for t, v in
                                        zip(inject.TIERS, (2, 3, 5, 20))}},
                 {"id": "lo", "tiers": {t: {"tokens": v} for t, v in
                                        zip(inject.TIERS, (2, 2, 3, 4))}}]
        sel, dropped, over, used = inject.route(cands, 11)
        self.assertEqual([(s["id"], s["tier"]) for s in sel],
                         [("hi", "overview"), ("lo", "full")])
        idx = [inject.TIERS.index(s["tier"]) for s in sel]
        self.assertEqual(idx, sorted(idx), "反例失真：档位应沿优先序递增 2→3")
        self.assertFalse(over)
        self.assertLessEqual(used, 11)

    def test_over_budget_annotated_explicitly(self):
        """预算小到 catalog 行都放不全：显式 over_budget + 尾段标注行 + omitted；
        标注行本身在尾段（计入注入账，不装作免费）。"""
        self.seed4()
        out = self.assemble(budget_tokens=30)
        acc = out["accounting"]
        self.assertTrue(acc["over_budget"])
        self.assertTrue(acc["omitted"], "超预算必须给出被省略者")
        self.assertTrue(acc["note"])
        self.assertIn("超预算", out["tail"]["text"])
        self.assertTrue(any(s["why"] == "annotation"
                            for s in out["tail"]["segments"]))
        self.assertLess(out["count"], out["total"])

    def test_router_disabled_with_zero_budget(self):
        """预算 ≤0 = 路由器关闭：全量披露（顺序贪心会把每条升满），不丢弃。"""
        self.seed4()
        out = self.assemble(budget_tokens=0)
        self.assertFalse(out["accounting"]["over_budget"])
        self.assertEqual(out["count"], out["total"])
        self.assertEqual(out["accounting"]["budget_tokens"], 0)
        full = [s for s in out["tail"]["segments"] if s.get("tier") == "full"]
        self.assertEqual(len(full), out["total"])

    def test_query_reranks_priority(self):
        """--query 给出时宇宙走检索序：唯一命中的条目拿走预算升满档。

        检索词必须 ≥2 字符（retrieve.terms 的中文整串口径）；"二第"只出现在
        e2 的句子标记里（其余条目标记 一/三/四），命中唯一。"""
        self.seed4()
        budget = self.costs()["e2"]["full"]
        out = self.assemble(query="二第", budget_tokens=budget)
        got = [s for s in out["tail"]["segments"] if s.get("id") == "e2"]
        self.assertTrue(got and got[0]["tier"] == "full", "命中的 e2 应升满档")


# ── G3 四档披露 tier-accounting ──────────────────────────────────────

class TestFourTiers(Base):
    def test_all_four_tiers_tokens_out(self):
        """同一次组装里四档 tokens 同时出数（㉚ tier-accounting 判据）。"""
        self.write_entry("e1", bodies_of(600, "一"), created="2026-11-13T13:00:00")
        self.write_entry("e2", bodies_of(450, "二"), created="2026-11-13T12:00:00")
        self.write_entry("e3", bodies_of(150, "三"), created="2026-11-13T11:00:00")
        self.write_entry("e4", bodies_of(100, "四"), created="2026-11-13T10:00:00")
        cost = self.costs()
        budget = (cost["e1"]["full"] + cost["e2"]["overview"]
                  + cost["e3"]["abstract"] + cost["e4"]["catalog"])
        out = self.assemble(budget_tokens=budget)
        tiers = out["tiers"]
        for t in inject.TIERS:
            self.assertIn(t, tiers)
            self.assertIsInstance(tiers[t]["tokens"], int)
            self.assertIsInstance(tiers[t]["items"], int)
            self.assertGreater(tiers[t]["tokens"], 0, "%s 档 tokens 没出数" % t)
        self.assertEqual(tiers["catalog"]["items"] + tiers["abstract"]["items"]
                         + tiers["overview"]["items"] + tiers["full"]["items"],
                         out["total"], "四档 items 合计应覆盖全部入选条目")

    def test_catalog_line_caliber_identical_to_catalog(self):
        """catalog 档行口径与 retrieve.catalog_payload 逐字一致（同一把尺）。"""
        body = bodies_of(200, "同")
        self.write_entry("m-同", body)
        mine = inject.derive_tier(body, "catalog")
        theirs = retrieve.catalog_payload(
            self.root.items(), limit=10, scope=None, budget_chars=0)["items"][0]["line"]
        self.assertEqual(mine, theirs)

    def test_english_period_terminator(self):
        """英文句号是终止符（docstring「行内按中英终止符切」）：句界切得开；
        且句号后无空白不算终止——'v3.5.0' 这类版本号/小数不被误切（不然
        abstract 就把版本号装成三段）。"""
        text = "First fact. Second fact. The version is v3.5.0 today."
        self.assertEqual(inject.sentences(text),
                         ["First fact.", "Second fact.",
                          "The version is v3.5.0 today."])

    def test_tail_segment_hash_matches_text(self):
        """尾段单段凭据自洽：segments[].hash == fingerprint("inject", 段全文)
        [:16]——段文本带 [tier·id] 装饰，凭据对象就是这段 wire 字节，与前缀
        段/标注行同一口径（hash≠fingerprint(text) 的段无法独立验真）。"""
        self.write_entry("e1", bodies_of(300, "一"), created="2026-11-13T11:00:00")
        self.write_entry("e2", bodies_of(200, "二"), created="2026-11-13T10:00:00")
        out = self.assemble()
        segs = out["tail"]["segments"]
        self.assertTrue(any(s.get("why") == "promotion" for s in segs),
                        "构造失效：没有升档段")
        for s in segs:
            self.assertEqual(s["hash"],
                             paths.fingerprint("inject", s["text"])[:16],
                             "尾段 hash 与段文本不自洽：%s" % s["key"])

    def test_full_tier_capped_by_load_max(self):
        """full 档受 LOAD_MAX_CHARS 约束（换通道不绕过正文硬上限防线）。"""
        body = bodies_of(300, "帽")
        self.write_entry("m-帽", body)
        out = inject.derive_tier(body, "full", full_cap=100)
        self.assertLessEqual(len(out), 110)   # 100 + 截断标注
        self.assertIn("超上限截断", out)


# ── G4 faithfulness 曲线（≥95% 下限）────────────────────────────────

class TestFaithfulnessCurve(Base):
    # 4 字符事实串（norm_key 口径下唯一、互不为子串）
    FACTS = ["F%02dx" % i for i in range(1, 20)] + ["F20z"]

    def corpus(self):
        """合成语料：F01x-F19x 在前两句（abstract 帽 120 内），F20z 在第三句
        （abstract 装不下、overview 装得下）——曲线的阶梯由构造给出。
        s1=50 字 s2=45 字（连接后 96 ≤ 120）；s3=26 字（96+1+26 > 120 →
        abstract 丢第三句；123 ≤ 400 → overview 全保）。"""
        s1 = "。".join(self.FACTS[:10]) + "。"
        s2 = "。".join(self.FACTS[10:19]) + "。"
        s3 = "补" * 20 + "F20z。"
        return s1 + s2 + s3

    def test_curve_monotone_and_abstract_passes(self):
        body = self.corpus()
        curve = {t: inject.faithfulness(self.FACTS, inject.derive_tier(body, t))
                 for t in inject.TIERS}
        seq = [curve[t] for t in inject.TIERS]
        self.assertEqual(seq, sorted(seq), "保真曲线必须沿披露档位单调不减：%r" % curve)
        self.assertLess(curve["catalog"], 0.95, "构造失效：catalog 档应披露不全")
        self.assertGreaterEqual(curve["abstract"], 0.95, "abstract 档保真下限 0.95")
        self.assertEqual(curve["overview"], 1.0)
        self.assertEqual(curve["full"], 1.0)

    def test_faithfulness_empty_facts_is_one(self):
        self.assertEqual(inject.faithfulness([], "任意文本"), 1.0)


# ── 降级旗标透传：eco search 出旗、eco inject 也必须出旗 ─────────────

class TestQueryDegradedFlag(Base):
    """--query 混合检索的降级旗标要透传进 inject 载荷账：FTS 通道不可用/
    大库零命中静默 fail-open 到 scan 时，宿主拿到空注入必须能分辨「索引
    落后」还是「真没有」——与 retrieve.py 自标的『无旗标静默漏检洞』同款。"""

    def test_degraded_flag_reaches_accounting(self):
        """6 条已索引条目 + 压小 SCAN_JOIN_MAX + 零命中查询：引擎侧出旗，
        inject 的 accounting 同旗同因（count=0/total=6 不再装作一切正常）。"""
        from memory_ecology import fts_index
        for i in range(6):
            self.write_entry("m-%d" % i, bodies_of(80, "甲%d" % i),
                             created="2026-11-13T%02d:00:00" % i)
        conn = self.root.connect()
        try:
            fts_index.rebuild(conn, self.root.items())
        finally:
            conn.close()
        saved = retrieve.SCAN_JOIN_MAX
        retrieve.SCAN_JOIN_MAX = 1     # 压掉 scan 兜底：大库形态（条目数 > 阈）
        try:
            engine_meta: dict = {}
            hits = retrieve.search(self.root.items(), "查无此词", limit=8,
                                   meta=engine_meta)
            self.assertEqual(hits, [])
            self.assertTrue(engine_meta["degraded"], "构造失效：引擎侧没出旗")
            out = self.assemble(query="查无此词")
        finally:
            retrieve.SCAN_JOIN_MAX = saved
        self.assertEqual(out["count"], 0)
        self.assertEqual(out["total"], 6)
        self.assertTrue(out["accounting"]["degraded"])
        self.assertIn("未入索引", out["accounting"]["reason"])

    def test_normal_path_has_no_degraded_flag(self):
        """FTS 通道在位且有命中的常态路径不带 degraded/reason 键（账面只在
        不正常时响——索引新鲜时不冤枉引擎）。"""
        from memory_ecology import fts_index
        self.write_entry("m-hit", bodies_of(80, "甲"), created="2026-11-13T10:00:00")
        conn = self.root.connect()
        try:
            fts_index.rebuild(conn, self.root.items())
        finally:
            conn.close()
        out = self.assemble(query="记忆")
        self.assertEqual(out["count"], 1)
        self.assertNotIn("degraded", out["accounting"])
        self.assertNotIn("reason", out["accounting"])


# ── G5 总注入账分列（㉔）+ CLI 接线 ──────────────────────────────────

class TestAccountingAndCli(Base):
    def seed(self):
        self.write_entry("m-a", bodies_of(200, "甲"), created="2026-11-13T09:00:00")
        self.write_entry("m-b", bodies_of(150, "乙"), created="2026-11-13T10:00:00")

    def test_resident_on_demand_split(self):
        """总注入账分列：resident + on_demand = total；四档+overhead 对总账；
        小库常驻面 ≤200 tokens（内部结构目标，超标只旗标）。"""
        self.seed()
        out = self.assemble()
        acc = out["accounting"]
        self.assertEqual(acc["resident_tokens"] + acc["on_demand_tokens"],
                         acc["total_tokens"])
        self.assertEqual(acc["tier_tokens"] + acc["overhead_tokens"],
                         acc["total_tokens"], "总账必须一分不藏（tier+overhead）")
        self.assertEqual(acc["budget_tokens"], inject.DEFAULT_BUDGET_TOKENS)
        self.assertFalse(acc["resident_over_target"])
        self.assertLessEqual(acc["resident_tokens"], inject.RESIDENT_TARGET_TOKENS)
        self.assertGreater(acc["resident_tokens"], 0)
        self.assertGreater(acc["on_demand_tokens"], 0, "默认预算下应有升档按需披露")

    def test_cli_inject_and_ledger_row(self):
        """`eco inject` CLI 接线 + inject_event 落账（--no-log 关账）。"""
        self.seed()
        self.cli("init")
        out = self.cli("inject")
        self.assertTrue(out["ok"], out)
        for key in ("prefix", "tail", "tiers", "accounting"):
            self.assertIn(key, out)
        conn = self.root.connect()
        try:
            rows = conn.execute("SELECT source, form, items, tokens "
                                "FROM inject_event WHERE source='eco-inject'"
                                ).fetchall()
        finally:
            conn.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], "inject")
        self.assertEqual(rows[0][3], out["accounting"]["total_tokens"])
        out2 = self.cli("inject", "--no-log")
        self.assertTrue(out2["ok"])
        conn = self.root.connect()
        try:
            after = conn.execute("SELECT count(*) FROM inject_event "
                                 "WHERE source='eco-inject'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(after, 1, "--no-log 不应落账")

    def test_cli_budget_flag_reaches_router(self):
        """--budget-tokens 显式传参直达路由器（超预算标注出旗）；0 = 关闭路由器。"""
        self.seed()
        self.cli("init")
        out = self.cli("inject", "--budget-tokens", "20")
        self.assertTrue(out["accounting"]["over_budget"])
        self.assertEqual(out["accounting"]["budget_tokens"], 20)
        out0 = self.cli("inject", "--budget-tokens", "0")
        self.assertFalse(out0["accounting"]["over_budget"])
        self.assertEqual(out0["count"], out0["total"])

    def test_cli_prefix_manifest_roundtrip(self):
        """seal→prefix_manifest 回路 CLI 可达（V4 回路的宿主出口）：同状态带
        封存账重组装 → 前缀 hash/segments 不变、无降段；坏 JSON 报 invalid。"""
        self.seed()
        self.cli("init")
        out1 = self.cli("inject")
        manifest = inject.seal(out1)
        self.assertTrue(manifest, "封存账为空，构造失效")
        out2 = self.cli("inject", "--no-log",
                        "--prefix-manifest", json.dumps(manifest))
        self.assertEqual(out2["prefix"]["hash"], out1["prefix"]["hash"])
        self.assertEqual(out2["prefix"]["segments"], out1["prefix"]["segments"])
        self.assertEqual(out2["prefix"]["unstable"], [])
        out3 = self.cli("inject", "--no-log", "--prefix-manifest", "{oops")
        self.assertEqual(out3["error"], "invalid")
        # 合法 JSON 但不是对象（数组/标量）：坏在类型层，同归 invalid——
        # 漏进 assemble 的 .get() 就是 internal+trace（错型分层必须一致）
        out4 = self.cli("inject", "--no-log", "--prefix-manifest", "[1, 2]")
        self.assertEqual(out4["error"], "invalid")
        out5 = self.cli("inject", "--no-log", "--prefix-manifest", '"x"')
        self.assertEqual(out5["error"], "invalid")

    def test_inject_event_pruned_by_watermark(self):
        """inject_event 有水位归档（只增不删 × serve 常驻逐请求写 = 结构性
        无界爬升）：旧行删、新行留，口径同 hit/circle_hit（归档实现属
        ledger/gates，本仓树内已接线；这里钉 inject 写面消费的契约）。"""
        from memory_ecology import ledger
        self.seed()
        self.cli("init")
        self.cli("inject")                       # 落一行当下账
        conn = self.root.connect()
        try:
            conn.execute("INSERT INTO inject_event(ts, session, source, form, "
                         "items, chars, ids, tokens) VALUES "
                         "('2020-01-01T00:00:00','s','eco-inject','inject',1,2,'x',1)")
            conn.commit()
        finally:
            conn.close()
        conn = self.root.connect()
        try:
            n = ledger.prune_inject_event(conn, keep_days=180)
            left = conn.execute("SELECT count(*) FROM inject_event").fetchone()[0]
            old = conn.execute("SELECT count(*) FROM inject_event "
                               "WHERE ts < '2021-01-01'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(n, 1)
        self.assertEqual(left, 1)                # 当下行在水位居内，不动
        self.assertEqual(old, 0)

    def cli(self, *argv) -> dict:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root.path), *argv])
        lines = buf.getvalue().strip().splitlines()
        self.assertTrue(lines, "无输出：%s" % (argv,))
        d = json.loads(lines[-1])
        d["_code"] = code
        return d


if __name__ == "__main__":
    unittest.main(verbosity=2)
